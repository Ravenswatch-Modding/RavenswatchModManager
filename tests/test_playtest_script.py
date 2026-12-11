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
    assert cmd_playtest.main(["--script", str(f), "--no-install", "--launch"]) == 1
    assert ("run",) not in ran and (tmp_path / "mods" / cmd_agent.AGENT_ID).is_dir()
