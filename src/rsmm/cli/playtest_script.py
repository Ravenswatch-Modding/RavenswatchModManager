"""Run a playtest script against a running game, through `rsmm agent`.

A script is TOML: a list of `[[step]]` tables, run in order. Each step has one
action key:

    [[step]]
    until = { page = "HeroSelectPage" }   # wait until `state` matches (CHECK)
    timeout = 30                          # seconds, default 30
    nudge = "Validate"                    # optional: press this (pad) every
    every = 2                             # `every` s until it matches

    [[step]]
    press = "SecondaryAbility"            # R.input.press
    seconds = 0.2                         # held time, default 0 (a tap)
    device = "pad"                        # optional: "pad" or "key" binding

    [[step]]
    wait = 1.0                            # seconds

    [[step]]
    call = "xp.grant"                     # any allowlisted call (CHECK: it answers ok)
    args = [100]

    [[step]]
    trace = "^Kit "                       # start watching the hero's parts

    [[step]]
    part = "Kit Fire"                     # CHECK: switched on (and off) since the
    off = true                            # last `trace` or `part` step

    [[step]]
    expect = "damage.total"               # CHECK: a call's result
    above = 0                             # or below = N, equals = V

    [[step]]
    expect = "damage.engine_totals"       # a call that answers a table:
    field = "dealt"                       # check this key of it
    above = 0

    [[step]]
    hero = "Jack"                         # CHECK: from the lobby (PlayPage), pick
                                          # this hero: a name or a lobby hero id

    [[step]]
    plan = [                              # CHECK: the game plays these presses
      { press = "BasicAttack", hold = 1.5, device = "pad" },   # itself, ~50 ms
      { wait = 0.3 },                     # steps (R.plan): their timing is kept, not
      { press = "DashAbility", device = "pad" },  # an agent round trip apart
      { until_part = "Hit", timeout = 2 },# a traced part switched on
      { reset_cooldown = true },
    ]
    timeout = 20                          # optional; default: the plan's own
                                          # waits, holds and timeouts + 10 s

    [[step]]
    clear = true                          # CHECK: wait out loading, press through
    timeout = 60                          # modals, cutscenes and menus until
    settle = 2                            # nothing blocks the hero for `settle` s

A step may carry `name = "..."` for the report. A failed `until`, `hero` or
`clear` stops the script, since what follows depends on reaching that state;
every other check fails and the script goes on. So does a game that is no
longer running. The result is one row per check.

Both menu steps act on what they see: after every press they read `state`
and choose the next press from what changed. A press that changed nothing is
not repeated: `clear` tries the other key once (Validate or Cancel), then
fails naming the screen. `hero` opens hero select and reads
`state.hero_cursor` (the portrait the cursor is on) after every pad move,
learning the grid as it goes, until the cursor is on the hero asked for,
then confirms. It presses nothing for a hero not in the installed hero list
or when the cursor cannot be read.
"""

from __future__ import annotations

import re
import time
import tomllib
from pathlib import Path

ACTIONS = ("until", "press", "wait", "call", "trace", "part", "expect", "hero", "clear", "plan")
STOPS = ("until", "hero", "clear")          # a failure here ends the script


class _Gone(Exception):
    """The game stopped answering because it is no longer running."""


class ScriptError(ValueError):
    """The script itself is wrong (not the game)."""


def load(path: Path) -> list[dict]:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ScriptError(f"{path}: {e}") from e
    steps = data.get("step")
    if not isinstance(steps, list) or not steps:
        raise ScriptError(f"{path}: no [[step]] tables")
    for i, s in enumerate(steps, 1):
        acts = [a for a in ACTIONS if a in s]
        if len(acts) != 1:
            raise ScriptError(f"{path}: step {i} needs exactly one of {', '.join(ACTIONS)}")
        if "expect" in s and not any(k in s for k in ("above", "below", "equals")):
            raise ScriptError(f"{path}: step {i}: expect needs above, below or equals")
        if "until" in s and not isinstance(s["until"], dict):
            raise ScriptError(f"{path}: step {i}: until is a table of state fields")
        if "plan" in s and not (isinstance(s["plan"], list) and s["plan"]
                                and all(isinstance(x, dict) for x in s["plan"])):
            raise ScriptError(f"{path}: step {i}: plan is a list of step tables")
    return steps


def _label(s: dict) -> str:
    if "name" in s:
        return str(s["name"])
    act = next(a for a in ACTIONS if a in s)
    if act == "plan":
        return f"plan of {len(s['plan'])} step(s)"
    return f"{act} {s[act]}"


def _plan_seconds(plan: list[dict]) -> float:
    """How long a plan can take on its own: every wait, hold and timeout."""
    return sum(float(x.get("wait", 0)) + float(x.get("hold", 0))
               + (float(x.get("timeout", 3)) if "until_part" in x else 0.0) for x in plan)


def _play(s, call, check, sleep, clock) -> None:
    """A `plan` step: hand the whole plan to R.plan, then watch its status."""
    ans = call("plan.play", [s["plan"], {"name": _label(s)}])
    if not ans.get("ok"):
        check(s, False, ans.get("error"))
        return
    deadline = clock() + float(s.get("timeout", _plan_seconds(s["plan"]) + 10))
    st: dict = {}
    while True:
        sleep(0.25)
        st = call("plan.status", []).get("result") or {}
        if st.get("state") != "running":
            break
        if clock() >= deadline:
            call("plan.stop", [])
            check(s, False, f"still playing step {st.get('step')} of {st.get('n')} "
                            f"after the timeout; stopped")
            return
    log = st.get("log") or []
    bad = next((x for x in log if not x.get("ok")), None)
    if st.get("state") == "done":
        check(s, True, f"{st.get('n')} step(s) in {float(st.get('t') or 0):.2f} s"
                       + (f"; {bad.get('what')}: {bad.get('why')}" if bad else ""))
    else:
        where = f"step {bad.get('step')} {bad.get('what')}: {bad.get('why')}" if bad else ""
        check(s, False, f"{st.get('state')} {where}".strip())


def _norm(name) -> str:
    """Hero names compare without case, separators or the `_Update6` suffix:
    the herodef says `Snow_Queen_Update6`, the portrait folder `SnowQueen`."""
    s = re.sub(r"[^a-z0-9]", "", str(name).lower())
    return s.removesuffix("update6")


def hero_id(want, heroes: dict[str, int] | None) -> int | None:
    """A `hero` step's target as a lobby hero id: an int as is, a name through
    `heroes` (compared as `_norm` does), else None."""
    if isinstance(want, int) and not isinstance(want, bool):
        return want
    return {_norm(k): v for k, v in (heroes or {}).items()}.get(_norm(want))


def _act(ask, sleep, clock, action, changed, timeout=3.0):
    """Press `action` (pad), then watch `state` until `changed(state)` or
    `timeout`. Returns (state after, whether it changed). Every press is
    followed by a look, so the caller decides its next move from what
    happened rather than repeating a press that did nothing."""
    ans = ask("input.press", [action, 0.0, "pad"])
    if not ans.get("ok"):
        raise _Refused(ans.get("error"))
    deadline = clock() + timeout
    while True:
        sleep(0.25)
        st = ask("state", []).get("result") or {}
        if changed(st):
            return st, True
        if clock() >= deadline:
            return st, False


def _cursor_key(cur):
    if not cur or "why" in cur:
        return None
    return "random" if cur.get("random") else cur.get("id")


_MOVES = ("Right", "Down", "Left", "Up")


def _route(here, edges):
    """The known moves from `here` to the nearest portrait with a move not
    tried yet, then that move; None when every reachable move is known."""
    from collections import deque
    prev, todo = {here: None}, deque([here])
    while todo:
        at = todo.popleft()
        untried = next((m for m in _MOVES if (at, m) not in edges), None)
        if untried:
            route = [untried]
            while prev[at] is not None:
                at, m = prev[at]
                route.append(m)
            return route[::-1]
        for m in _MOVES:
            nxt = edges[(at, m)]
            if nxt not in prev:
                prev[nxt] = (at, m)
                todo.append(nxt)
    return None


def _pick_hero(s, ask, sleep, clock, heroes) -> tuple[bool, object]:
    """From the lobby, open hero select, move the cursor to the hero
    `s["hero"]` and confirm it. The cursor is read after every press
    (`state.hero_cursor`); each move goes where the cursor has not been yet,
    so the step walks the grid by what it sees, never by counting presses."""
    want_id, want_name = hero_id(s["hero"], heroes), _norm(s["hero"])
    if heroes and want_id is None:
        return False, f"no hero named {s['hero']!r} (known: {', '.join(sorted(heroes))})"

    def is_target(cur):
        return bool(cur) and not cur.get("random") and (
            cur.get("id") == want_id or _norm(cur.get("name") or "") == want_name)

    st = ask("state", []).get("result") or {}
    if st.get("page") != "HeroSelectPage":
        page = st.get("page")
        st, ok = _act(ask, sleep, clock, "Validate", lambda x: x.get("page") == "HeroSelectPage")
        if not ok:
            return False, f"Validate on {page} did not open hero select"
    # The page can open a moment before its controller is filled in.
    deadline = clock() + 3.0
    while _cursor_key(st.get("hero_cursor")) is None and clock() < deadline:
        sleep(0.25)
        st = ask("state", []).get("result") or {}
    cur = st.get("hero_cursor")
    if _cursor_key(cur) is None:
        why = (cur or {}).get("why") or "state.hero_cursor is empty"
        return False, f"hero select is open but its cursor cannot be read: {why}"
    # Learn the grid from what each press does: edges[(at, move)] = where it
    # went (`at` itself at an edge). Head for the nearest portrait with a move
    # not tried yet, try it, look again; stop when every move is known.
    edges, path = {}, []
    while not is_target(cur):
        route = _route(_cursor_key(cur), edges)
        if route is None:
            seen = {k for k, _ in edges} | set(edges.values())
            return False, {"hero not on the grid; looked at": sorted(map(str, seen)),
                           "presses": len(path)}
        for action in route:
            before = _cursor_key(cur)
            st, moved = _act(ask, sleep, clock, action,
                             lambda x, b=before: _cursor_key(x.get("hero_cursor")) not in (b, None),
                             timeout=1.5)
            if moved:
                cur = st["hero_cursor"]
            edges[(before, action)] = _cursor_key(cur)
            path.append(action)
            if is_target(cur) or not moved:
                break                       # arrived, or the map was wrong: plan again
        if len(path) > 200:
            return False, {"gave up after 200 presses; presses": len(path)}
    name = cur.get("name") or cur.get("id")
    # Confirm: the page should hand back to the lobby.
    for _ in range(2):
        st, left = _act(ask, sleep, clock, "Validate",
                        lambda x: x.get("page") != "HeroSelectPage", timeout=5.0)
        if left:
            got = st.get("lobby_hero")
            if got is not None and want_id is not None and got != want_id:
                return False, f"confirmed {name}, but the lobby says hero {got}"
            return True, f"{name} after {len(path)} move(s)"
    return False, f"the cursor is on {name} but Validate does not leave hero select"


class _Refused(Exception):
    """A press the game refused while a step drove the menus."""


_BACK = {"menu"}                                # Cancel closes these first; Validate the rest


def _top(st):
    blk = st.get("blocking") or []
    return blk[-1] if blk else None


def _clear(s, ask, sleep, clock) -> tuple[bool, object]:
    """Wait out loading and press through what else blocks the hero. Each
    screen gets its likely key; if it is still there, the other key once;
    a screen that outlasts both fails the step and is named."""
    timeout, settle = float(s.get("timeout", 60)), float(s.get("settle", 2))
    deadline, quiet, pressed = clock() + timeout, None, []
    while clock() < deadline:
        st = ask("state", []).get("result") or {}
        blk = st.get("blocking")
        if blk is None:
            return False, "this game's agent cannot see screens (state.blocking is missing)"
        if st.get("loading") or any(b.get("kind") == "loading" for b in blk):
            quiet = None
        elif blk:
            top = _top(st)
            first = "Cancel" if top.get("kind") in _BACK and top.get("class") != "SelectionMenu" \
                else "Validate"
            for action in (first, "Validate" if first == "Cancel" else "Cancel"):
                st, gone = _act(ask, sleep, clock, action, lambda x, t=top: _top(x) != t)
                pressed.append(f"{action} on {top.get('class')}")
                if gone:
                    break
            else:
                return False, {f"{top.get('class')} stays open after Validate and Cancel; "
                               "pressed": pressed}
            quiet = None
            continue
        elif quiet is None:
            quiet = clock()
        elif clock() - quiet >= settle:
            return True, pressed or "nothing to dismiss"
        sleep(0.25)
    return False, {"still blocked after timeout; pressed": pressed}
def run(steps: list[dict], call, sleep=time.sleep, clock=time.monotonic,
        heroes: dict[str, int] | None = None) -> list[dict]:
    """Run `steps`; `call(name, args)` is one agent call returning its answer
    dict (`gone: true` in it when the game is no longer running). `heroes` maps
    lowercase hero names to lobby hero ids for `hero` steps. Returns one
    {step, ok, detail} per check."""
    out: list[dict] = []
    seen = 0                                  # last trace event seq checked

    def check(s, ok, detail):
        out.append({"step": _label(s), "ok": bool(ok), "detail": detail})

    def ask(name, args):
        ans = call(name, args)
        if ans.get("gone"):
            raise _Gone(ans.get("error") or "the game is not running")
        return ans

    for s in steps:
        try:
            if "hero" in s or "clear" in s:
                ok, detail = (_pick_hero(s, ask, sleep, clock, heroes) if "hero" in s
                              else _clear(s, ask, sleep, clock))
                check(s, ok, detail)
                if not ok:
                    return out
                continue
            seen = _basic(s, ask, check, sleep, clock, seen)
        except (_Gone, _Refused) as e:
            check(s, False, f"{e}; script stopped")
            return out
        except _Stop:
            return out
    return out


class _Stop(Exception):
    """A failed `until`: the rest of the script depends on that state."""


def _basic(s, call, check, sleep, clock, seen: int) -> int:
    """Run one plain step; returns the last trace event seq checked."""
    if "plan" in s:
        _play(s, call, check, sleep, clock)
    elif "wait" in s:
        sleep(float(s["wait"]))
    elif "press" in s:
        args = [s["press"], float(s.get("seconds", 0))]
        if "device" in s:
            args.append(s["device"])
        ans = call("input.press", args)
        if not ans.get("ok"):
            check(s, False, ans.get("error"))
    elif "call" in s:
        ans = call(s["call"], list(s.get("args", [])))
        check(s, ans.get("ok"), ans.get("error") or ans.get("result"))
    elif "trace" in s:
        ans = call("trace.start", [s["trace"]])
        seen = 0
        if not ans.get("ok") or not ans.get("result"):
            check(s, False, ans.get("error") or "no matching part")
    elif "part" in s:
        ans = call("trace.events", [])
        if not ans.get("ok"):
            check(s, False, ans.get("error"))
            return seen
        evs = ans.get("result") or []
        # By sequence number, not index: R.trace keeps only the newest events,
        # so the list's indices shift once it is full.
        # (An SDK older than `seq` never trims below its index, so i + 1 stands in.)
        seqs = [e.get("seq", i + 1) for i, e in enumerate(evs)]
        new = [e for e, q in zip(evs, seqs, strict=True) if q > seen]
        seen = max([seen, *seqs])
        states = [e["on"] for e in new if e.get("name") == s["part"]]
        ok = True in states and (not s.get("off") or False in states[states.index(True):])
        check(s, ok, f"{len(states)} change(s)")
    elif "expect" in s:
        ans = call(s["expect"], list(s.get("args", [])))
        v = ans.get("result")
        if "field" in s:
            v = v.get(s["field"]) if isinstance(v, dict) else None
        if not ans.get("ok"):
            check(s, False, ans.get("error"))
        elif "equals" in s:
            check(s, v == s["equals"], v)
        else:
            ok = isinstance(v, (int, float)) and not isinstance(v, bool)
            ok = ok and ("above" not in s or v > s["above"])
            ok = ok and ("below" not in s or v < s["below"])
            check(s, ok, v)
    elif "until" in s:
        want, deadline = s["until"], clock() + float(s.get("timeout", 30))
        nudge, every = s.get("nudge"), float(s.get("every", 2))
        last, nudges = clock(), 0
        while True:
            ans = call("state", [])
            st = ans.get("result") or {}
            if ans.get("ok") and all(st.get(k) == v for k, v in want.items()):
                check(s, True, f"{nudges} nudge(s)" if nudges else None)
                break
            if clock() >= deadline:
                check(s, False, {"timed out, script stopped; state":
                                 {k: st.get(k) for k in want}, "nudges": nudges})
                raise _Stop
            # Not there yet: press `nudge` (pad) every `every` s, only while
            # the game answers. Boot needs it: the intro video and the title
            # screen each wait for a press, and neither shows in `state`.
            if nudge and ans.get("ok") and clock() - last >= every:
                call("input.press", [nudge, 0.0, "pad"])
                last, nudges = clock(), nudges + 1
            sleep(0.25)
    return seen
