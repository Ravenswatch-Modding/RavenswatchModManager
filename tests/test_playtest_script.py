"""rsmm playtest --script: the step runner against a fake game."""
import pytest

from rsmm.cli import cmd_playtest
from rsmm.cli.playtest_script import ScriptError, load, run

EVENTS = [{"t": 0.1, "on": True, "name": "Kit Fire"}, {"t": 0.2, "on": False, "name": "Kit Fire"}]


def _game(**over):
    answers = {
        "state": {"ok": True, "result": {"run": True, "page": None}},
        "input.press": {"ok": True, "result": True},
        "trace.start": {"ok": True, "result": 3},
        "trace.events": {"ok": True, "result": EVENTS},
        "damage.total": {"ok": True, "result": 12.5},
        "xp.grant": {"ok": False, "error": "no hero"},
    }
    answers.update(over)
    calls = []

    def call(name, args):
        calls.append((name, args))
        return answers[name]
    return call, calls


def test_checks_pass_and_fail_per_step():
    call, calls = _game()
    steps = [
        {"until": {"run": True}}, {"trace": "^Kit "},
        {"press": "SecondaryAbility", "seconds": 0.5}, {"wait": 1},
        {"part": "Kit Fire", "off": True}, {"part": "Kit Fire", "name": "again"},
        {"expect": "damage.total", "above": 0}, {"expect": "damage.total", "below": 1},
        {"call": "xp.grant", "args": [10]},
    ]
    res = run(steps, call, sleep=lambda _: None)
    assert [(r["step"], r["ok"]) for r in res] == [
        ("until {'run': True}", True), ("part Kit Fire", True), ("again", False),
        ("expect damage.total", True), ("expect damage.total", False), ("call xp.grant", False)]
    assert ("input.press", ["SecondaryAbility", 0.5]) in calls
    run([{"press": "Validate", "device": "pad"}], call, sleep=lambda _: None)
    assert calls[-1] == ("input.press", ["Validate", 0.0, "pad"])
    assert res[-1]["detail"] == "no hero"


def test_expect_field_checks_one_key_of_a_table():
    call, _ = _game(**{"damage.engine_totals": {"ok": True, "result": {"dealt": 78, "best": 9.0}}})
    res = run([{"expect": "damage.engine_totals", "field": "dealt", "above": 0},
               {"expect": "damage.engine_totals", "field": "missing", "above": 0},
               {"expect": "damage.total", "field": "dealt", "above": 0}],
              call, sleep=lambda _: None)
    assert [(r["ok"], r["detail"]) for r in res] == [(True, 78), (False, None), (False, None)]


def test_part_needs_on_before_off():
    call, _ = _game(**{"trace.events": {"ok": True, "result": EVENTS[::-1]}})
    res = run([{"trace": "x"}, {"part": "Kit Fire", "off": True}], call, sleep=lambda _: None)
    assert res[0]["ok"] is False


def test_refused_press_is_a_failure():
    call, _ = _game(**{"input.press": {"ok": False, "error": "Nope has no key bound"}})
    res = run([{"press": "Nope"}], call, sleep=lambda _: None)
    assert res == [{"step": "press Nope", "ok": False, "detail": "Nope has no key bound"}]


def test_until_times_out_and_stops_the_script():
    call, calls = _game()
    t = [0.0]
    res = run([{"until": {"run": False}, "timeout": 1}, {"press": "X"}], call,
              sleep=lambda d: t.__setitem__(0, t[0] + d), clock=lambda: t[0])
    assert len(res) == 1 and not res[0]["ok"]
    assert not any(n == "input.press" for n, _ in calls)


def test_load_rejects_bad_steps(tmp_path):
    f = tmp_path / "s.toml"
    f.write_text('[[step]]\npress = "X"\nwait = 1\n')
    with pytest.raises(ScriptError, match="exactly one"):
        load(f)
    f.write_text('[[step]]\nexpect = "damage.total"\n')
    with pytest.raises(ScriptError, match="above"):
        load(f)
    f.write_text('[[step]]\npress = "BasicAttack"\nseconds = 0.5\n')
    assert load(f) == [{"press": "BasicAttack", "seconds": 0.5}]


def test_cli_bad_script_exits_2_before_installing(tmp_path, monkeypatch):
    f = tmp_path / "s.toml"
    f.write_text("nothing = 1\n")
    monkeypatch.setattr(cmd_playtest, "_rsmm", lambda *a: pytest.fail("installed"))
    assert cmd_playtest.main(["--script", str(f)]) == 2


class _Proc:
    def __init__(self, polls_until_gone):
        self.left, self.stopped = polls_until_gone, False

    def is_game_running(self):
        self.left -= 1
        return self.left >= 0

    def stop_game(self):
        self.stopped = True
        return True


def test_close_quits_through_the_agent(monkeypatch):
    monkeypatch.setattr(cmd_playtest.time, "sleep", lambda _: None)
    calls, proc = [], _Proc(2)
    cmd_playtest._close(lambda n, a: calls.append(n) or {"ok": True}, proc)
    assert calls == ["quit"] and not proc.stopped


def test_close_stops_a_game_that_ignores_quit(monkeypatch):
    monkeypatch.setattr(cmd_playtest.time, "sleep", lambda _: None)
    proc = _Proc(10**9)
    cmd_playtest._close(lambda n, a: {"ok": False, "error": "no game window found"}, proc,
                        grace=0)
    assert proc.stopped


def test_launch_leaves_a_running_game_alone(tmp_path, monkeypatch):
    from rsmm.cli import cmd_agent
    from rsmm.engine import game_proc
    f = tmp_path / "s.toml"
    f.write_text('[[step]]\nwait = 0\n')
    ran = []
    monkeypatch.setattr(cmd_playtest, "_rsmm", lambda *a: ran.append(a) or 0)
    monkeypatch.setattr(game_proc, "is_game_running", lambda: True)
    monkeypatch.setattr(cmd_agent, "_game_dir", lambda _: tmp_path)
    monkeypatch.setattr(cmd_agent, "call", lambda g, n, a, timeout: {"ok": True, "result": {}})
    monkeypatch.setattr(cmd_playtest, "_close",
                        lambda *a: pytest.fail("closed a game it did not start"))
    monkeypatch.setattr(cmd_playtest, "_evidence", lambda *a, **k: None)
    assert cmd_playtest.main(["--script", str(f), "--no-install", "--launch"]) == 1
    assert ("run",) not in ran and (tmp_path / "mods" / cmd_agent.AGENT_ID).is_dir()


class _Grid:
    """A fake hero select: Random then heroes 0..n-1 in rows of `width`.
    Validate on the lobby opens it, the pad moves the cursor (no wrap), and
    Validate there picks the hero and returns to the lobby."""

    NAMES = ["Red", "Piper", "Beowulf", "SnowQueen", "Aladdin", "Melusine", "Geppetto"]

    def __init__(self, width=4, readable=True):
        self.page, self.pos, self.width, self.readable = "PlayPage", 1, width, readable
        self.picked, self.presses = None, []

    def cursor(self):
        if self.page != "HeroSelectPage" or not self.readable:
            return None
        if self.pos == 0:
            return {"random": True}
        return {"id": self.pos - 1, "name": self.NAMES[self.pos - 1]}

    def __call__(self, name, args):
        if name == "input.press":
            a, n, w = args[0], len(self.NAMES) + 1, self.width
            self.presses.append(a)
            if a == "Validate":
                if self.page == "PlayPage":
                    self.page = "HeroSelectPage"
                elif self.pos:
                    self.page, self.picked = "PlayPage", self.pos - 1
            elif a == "Right" and self.pos % w < w - 1 and self.pos + 1 < n:
                self.pos += 1
            elif a == "Left" and self.pos % w:
                self.pos -= 1
            elif a == "Down" and self.pos + w < n:
                self.pos += w
            elif a == "Up" and self.pos >= w:
                self.pos -= w
            return {"ok": True, "result": True}
        return {"ok": True, "result": {"page": self.page, "hero_cursor": self.cursor(),
                                       "lobby_hero": None}}


def _clock():
    t = [0.0]
    return (lambda d: t.__setitem__(0, t[0] + d)), (lambda: t[0])


def test_hero_step_walks_the_grid_by_the_cursor():
    game, (sleep, clock) = _Grid(), _clock()
    res = run([{"hero": "Snow_Queen_Update6"}], game, sleep=sleep, clock=clock,
              heroes={"snow_queen": 3})
    assert res[0]["ok"] and game.picked == 3 and game.page == "PlayPage"
    game.page = "PlayPage"
    res = run([{"hero": "Geppetto"}], game, sleep=sleep, clock=clock)   # second row, by name
    assert res[0]["ok"] and game.picked == 6
    assert "Down" in game.presses


def test_hero_step_fails_on_an_unknown_hero_and_stops():
    game, (sleep, clock) = _Grid(), _clock()
    res = run([{"hero": "Nobody"}, {"press": "X"}], game, sleep=sleep, clock=clock,
              heroes={"red": 0})
    assert len(res) == 1 and not res[0]["ok"] and game.presses == []
    # Without the hero list it looks at every portrait before saying no.
    res = run([{"hero": "Nobody"}], game, sleep=sleep, clock=clock)
    assert not res[0]["ok"] and "not on the grid" in str(res[0]["detail"])
    assert game.page == "HeroSelectPage"


def test_hero_step_stops_when_it_cannot_read_the_cursor():
    game, (sleep, clock) = _Grid(readable=False), _clock()
    res = run([{"hero": "Piper"}], game, sleep=sleep, clock=clock)
    assert not res[0]["ok"] and game.presses == ["Validate"]


def _screens(stays_for):
    """A fake game with one dialog that closes after `stays_for` presses."""
    left, pressed = [stays_for], []

    def call(name, args):
        if name == "input.press":
            pressed.append(args[0])
            left[0] -= 1
            return {"ok": True, "result": True}
        blk = [{"kind": "modal", "class": "Modal"}] if left[0] > 0 else []
        return {"ok": True, "result": {"blocking": blk}}
    return call, pressed


def test_clear_tries_the_other_key_when_the_first_does_nothing():
    call, pressed = _screens(2)
    t = [0.0]
    res = run([{"clear": True}], call, sleep=lambda d: t.__setitem__(0, t[0] + d),
              clock=lambda: t[0])
    assert res[0]["ok"] and pressed == ["Validate", "Cancel"]


def test_clear_names_a_screen_that_outlasts_both_keys():
    call, pressed = _screens(99)
    t = [0.0]
    res = run([{"clear": True}], call, sleep=lambda d: t.__setitem__(0, t[0] + d),
              clock=lambda: t[0])
    assert not res[0]["ok"] and pressed == ["Validate", "Cancel"]
    assert "Modal stays open" in str(res[0]["detail"])


def test_clear_presses_through_screens_then_settles():
    screens = [[{"kind": "loading", "class": "LoadingScreen"}],
               [{"kind": "modal", "class": "Modal"}],
               [{"kind": "menu", "class": "EscapeGameMenu"}]]
    pressed, t = [], [0.0]

    def call(name, args):
        if name == "input.press":
            pressed.append(args[0])
            screens.pop(0)
            return {"ok": True, "result": True}
        blk = screens[0] if screens else []
        if blk and blk[0]["kind"] == "loading":
            screens.pop(0)
        return {"ok": True, "result": {"blocking": blk}}
    res = run([{"clear": True, "settle": 1}], call,
              sleep=lambda d: t.__setitem__(0, t[0] + d), clock=lambda: t[0])
    assert res[0]["ok"] and pressed == ["Validate", "Cancel"]
    assert res[0]["detail"] == ["Validate on Modal", "Cancel on EscapeGameMenu"]


def test_clear_fails_without_screen_state():
    res = run([{"clear": True}], lambda n, a: {"ok": True, "result": {}}, sleep=lambda _: None)
    assert not res[0]["ok"] and "blocking" in res[0]["detail"]


def test_a_gone_game_stops_the_script():
    def call(name, args):
        return {"ok": False, "gone": True, "error": "the game is no longer running"}
    res = run([{"press": "X"}, {"wait": 0}, {"press": "Y"}], call, sleep=lambda _: None)
    assert res == [{"step": "press X", "ok": False,
                    "detail": "the game is no longer running; script stopped"}]


def _mod(mods, mid, enabled=True, requires=(), folder=None):
    d = mods / (folder or mid)
    d.mkdir(parents=True)
    req = ", ".join(f'"{r}"' for r in requires)
    (d / "manifest.toml").write_text(
        f'[mod]\nid = "{mid}"\nversion = "1.0.0"\nenabled = {str(enabled).lower()}\n'
        f'requires = [{req}]\n', encoding="utf-8")


def test_isolate_keeps_the_mod_its_requires_the_arena_and_with(tmp_path):
    from rsmm.cli import cmd_agent
    from rsmm.cli.cmd_mods import _states
    _mod(tmp_path, "hero", requires=["lib >=1.0"])
    _mod(tmp_path, "lib", requires=["base"])
    _mod(tmp_path, "base")
    _mod(tmp_path, cmd_agent.ARENA_ID)
    _mod(tmp_path, "extra")
    _mod(tmp_path, "other")
    _mod(tmp_path, "off", enabled=False)
    off = cmd_playtest._isolate(tmp_path, "hero", ["extra"])
    assert off == ["other"]
    st = _states(tmp_path)
    assert not st["other"] and not st["off"]
    assert all(st[m] for m in ("hero", "lib", "base", "extra", cmd_agent.ARENA_ID))


def test_isolate_follows_requires_when_folder_and_id_differ(tmp_path):
    from rsmm.cli.cmd_mods import _states
    _mod(tmp_path, "my-hero", requires=["lib"], folder="my-hero-main")
    _mod(tmp_path, "lib")
    _mod(tmp_path, "other")
    assert cmd_playtest._isolate(tmp_path, "my-hero-main", []) == ["other"]
    assert _states(tmp_path)["lib"]


def test_part_counts_by_seq_once_the_trace_list_is_trimmed():
    # R.trace keeps the newest 4000: a full list stays the same length.
    old = [{"seq": i, "t": 0, "on": False, "name": "x"} for i in range(1, 4001)]
    new = [*old[2:], {"seq": 4001, "t": 1, "on": True, "name": "Kit Fire"},
           {"seq": 4002, "t": 2, "on": False, "name": "Kit Fire"}]
    answers = iter([old, new])

    def call(name, args):
        if name == "trace.events":
            return {"ok": True, "result": next(answers)}
        return {"ok": True, "result": 3}
    res = run([{"trace": "x"}, {"part": "nothing", "name": "first"},
               {"part": "Kit Fire", "off": True}], call, sleep=lambda _: None)
    assert [r["ok"] for r in res] == [False, True]


def test_wait_for_game_times_out():
    class P:
        @staticmethod
        def probe_game():
            return False
    assert cmd_playtest._wait_for_game(P, 0) is False
    P.probe_game = staticmethod(lambda: True)
    assert cmd_playtest._wait_for_game(P, 5) is True


def test_evidence_keeps_results_log_errors_and_canary(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    game = tmp_path / "game"
    (game / "mods").mkdir(parents=True)
    (game / "mods" / "_log.txt").write_text(
        "[2026-12-11 10:00:00.000 abcd 1] [lua] fine\n"
        "[2026-12-11 10:00:01.000 abcd 1] [err] [lua] x init failed: boom\n", encoding="utf-8")
    (game / "mods" / "_health.json").write_text('{"canary": {"step": "per_mod:x"}}')
    out = cmd_playtest._evidence(game, [{"step": "s", "ok": False, "detail": None}], shot=False)
    assert out.parent == tmp_path / "cache" / "rsmm" / "playtest"
    errs = (out / "errors.txt").read_text()
    assert "boom" in errs and "fine" not in errs
    assert (out / "health.json").is_file() and (out / "results.json").is_file()


def test_until_nudges_only_until_the_state_is_reached():
    screens, pressed = ["video", "title", "PlayPage"], []
    sleep, clock = _clock()

    def call(name, args):
        if name == "input.press":
            pressed.append(args)
            if screens[0] != "PlayPage":
                screens.pop(0)
            return {"ok": True, "result": True}
        return {"ok": True, "result": {"page": screens[0] if screens[0] == "PlayPage" else None}}
    res = run([{"until": {"page": "PlayPage"}, "nudge": "Validate", "every": 1}], call,
              sleep=sleep, clock=clock)
    assert res[0]["ok"] and pressed == [["Validate", 0.0, "pad"]] * 2
    assert res[0]["detail"] == "2 nudge(s)"


PLAN = [{"press": "BasicAttack", "hold": 1.5, "device": "pad"}, {"wait": 0.3},
        {"until_part": "Hit", "timeout": 2}]


def test_plan_hands_the_whole_plan_to_the_game_and_reports_it():
    statuses = iter([{"state": "running", "step": 2, "n": 3},
                     {"state": "done", "step": 3, "n": 3, "t": 1.84,
                      "log": [{"step": 1, "ok": True, "what": "press BasicAttack"}]}])
    game, calls = _game(**{"plan.play": {"ok": True, "result": "p"}})

    def call(name, args):           # the status answer changes from poll to poll
        if name == "plan.status":
            calls.append((name, args))
            return {"ok": True, "result": next(statuses)}
        return game(name, args)
    res = run([{"plan": PLAN}], call, sleep=lambda _: None)
    assert calls[0] == ("plan.play", [PLAN, {"name": "plan of 3 step(s)"}])
    assert res == [{"step": "plan of 3 step(s)", "ok": True, "detail": "3 step(s) in 1.84 s"}]


def test_a_failed_plan_names_the_step_that_failed():
    done = {"state": "failed", "step": 3, "n": 3, "log": [
        {"step": 1, "ok": True, "what": "press BasicAttack"},
        {"step": 3, "ok": False, "what": "until_part Hit", "why": "no matching part"}]}
    call, _ = _game(**{"plan.play": {"ok": True, "result": "p"},
                       "plan.status": {"ok": True, "result": done}})
    (r,) = run([{"plan": PLAN, "name": "combo"}], call, sleep=lambda _: None)
    assert r["ok"] is False and r["detail"] == "failed step 3 until_part Hit: no matching part"


def test_a_plan_that_overruns_is_stopped():
    t = [0.0]

    def clock():
        t[0] += 5
        return t[0]
    call, calls = _game(**{"plan.play": {"ok": True, "result": "p"},
                           "plan.status": {"ok": True, "result": {"state": "running",
                                                                  "step": 1, "n": 3}},
                           "plan.stop": {"ok": True, "result": True}})
    (r,) = run([{"plan": PLAN, "timeout": 12}], call, sleep=lambda _: None, clock=clock)
    assert r["ok"] is False and "stopped" in r["detail"]
    assert ("plan.stop", []) in calls


def test_a_refused_plan_and_a_bad_plan_step(tmp_path):
    call, _ = _game(**{"plan.play": {"ok": False, "error": "step 2: wait is 0..60 seconds"}})
    (r,) = run([{"plan": PLAN}], call, sleep=lambda _: None)
    assert r == {"step": "plan of 3 step(s)", "ok": False,
                 "detail": "step 2: wait is 0..60 seconds"}
    f = tmp_path / "s.toml"
    f.write_text('[[step]]\nplan = "BasicAttack"\n')
    with pytest.raises(ScriptError, match="plan is a list"):
        load(f)
    f.write_text('[[step]]\nplan = [{ press = "BasicAttack", hold = 1.5 }, { wait = 0.3 }]\n')
    assert load(f)[0]["plan"][0]["hold"] == 1.5
