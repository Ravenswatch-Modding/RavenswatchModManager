"""Run a playtest script against a running game, through `rsmm agent`.

A script is TOML: a list of `[[step]]` tables, run in order. Each step has one
action key:

    [[step]]
    until = { page = "HeroSelectPage" }   # wait until `state` matches (CHECK)
    timeout = 30                          # seconds, default 30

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

A step may carry `name = "..."` for the report. A failed `until` stops the
script, since what follows depends on reaching that state; every other check
fails and the script goes on. The result is one row per check.
"""

from __future__ import annotations

import time
import tomllib
from pathlib import Path

ACTIONS = ("until", "press", "wait", "call", "trace", "part", "expect")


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
    return steps


def _label(s: dict) -> str:
    if "name" in s:
        return str(s["name"])
    act = next(a for a in ACTIONS if a in s)
    return f"{act} {s[act]}"


def run(steps: list[dict], call, sleep=time.sleep, clock=time.monotonic) -> list[dict]:
    """Run `steps`; `call(name, args)` is one agent call returning its answer
    dict. Returns one {step, ok, detail} per check."""
    out: list[dict] = []
    seen = 0                                  # trace events already checked

    def check(s, ok, detail):
        out.append({"step": _label(s), "ok": bool(ok), "detail": detail})

    for s in steps:
        if "wait" in s:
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
                continue
            evs = ans.get("result") or []
            new, seen = evs[seen:], len(evs)
            states = [e["on"] for e in new if e.get("name") == s["part"]]
            ok = True in states and (not s.get("off") or False in states[states.index(True):])
            check(s, ok, f"{len(states)} change(s)")
        elif "expect" in s:
            ans = call(s["expect"], list(s.get("args", [])))
            v = ans.get("result")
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
            while True:
                ans = call("state", [])
                st = ans.get("result") or {}
                if ans.get("ok") and all(st.get(k) == v for k, v in want.items()):
                    check(s, True, None)
                    break
                if clock() >= deadline:
                    check(s, False, {"timed out, script stopped; state":
                                     {k: st.get(k) for k in want}})
                    return out
                sleep(0.25)
    return out
