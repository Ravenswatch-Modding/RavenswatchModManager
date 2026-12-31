"""`rsmm update-loader` refreshes the pattern DB alongside a new SDK."""

import json

from rsmm.cli import cmd_update_loader as cmd
from rsmm.engine import data_update


def _stub(monkeypatch, db_status):
    calls = []
    monkeypatch.setattr(cmd, "check", lambda g, c="stable": {"status": "update_available"})
    updated = {"status": "updated", "installed_version": 50}
    monkeypatch.setattr(cmd, "apply_update", lambda g, s: updated)
    monkeypatch.setattr(data_update, "check", lambda g: {"status": db_status})
    monkeypatch.setattr(data_update, "apply_update", lambda g, s: calls.append(g))
    return calls


def test_update_refreshes_a_stale_pattern_db_and_keeps_json_clean(tmp_path, monkeypatch, capsys):
    calls = _stub(monkeypatch, "update_available")
    assert cmd.main(["--json", "--game-dir", str(tmp_path)]) == 0
    assert calls == [tmp_path]
    assert json.loads(capsys.readouterr().out)["status"] == "updated"


def test_update_leaves_a_current_pattern_db_alone(tmp_path, monkeypatch):
    calls = _stub(monkeypatch, "up_to_date")
    assert cmd.main(["--game-dir", str(tmp_path)]) == 0
    assert calls == []


def test_pattern_db_fetch_failure_does_not_fail_the_update(tmp_path, monkeypatch):
    _stub(monkeypatch, "up_to_date")

    def boom(g):
        raise data_update.DataUpdateError("offline")
    monkeypatch.setattr(data_update, "check", boom)
    assert cmd.main(["--game-dir", str(tmp_path)]) == 0


_BREAKING = [{"target": "R.old", "kind": "r", "effect": "load_error",
              "replacement": "R.new", "loader_version": 7}]


def test_breaking_block_prints_before_install_and_on_check(tmp_path, monkeypatch, capsys):
    order = []
    state = {"status": "update_available", "breaking": _BREAKING,
             "installed_version": 1, "remote_version": 7}
    monkeypatch.setattr(cmd, "check", lambda g, c="stable": state)
    monkeypatch.setattr(cmd, "apply_update",
                        lambda g, s: order.append(capsys.readouterr().out) or
                        {"status": "updated", "installed_version": 7, "breaking": _BREAKING})
    monkeypatch.setattr(cmd, "_refresh_pattern_db", lambda g: None)
    assert cmd.main(["--game-dir", str(tmp_path)]) == 0
    heading = "Breaking changes for mods in this update:"
    line = "  ! breaking: R.old (load error) -> R.new (loader v7)"
    assert heading in order[0] and line in order[0]
    assert heading not in capsys.readouterr().out  # not repeated after the install

    assert cmd.main(["--check", "--game-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert heading in out and line in out


def test_json_carries_breaking_and_stays_parseable(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cmd, "check",
                        lambda g, c="stable": {"status": "update_available", "breaking": _BREAKING})
    assert cmd.main(["--check", "--json", "--game-dir", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["breaking"] == _BREAKING


def test_no_breaking_block_without_items(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cmd, "check", lambda g, c="stable": {
        "status": "update_available", "installed_version": 1, "remote_version": 2})
    assert cmd.main(["--check", "--game-dir", str(tmp_path)]) == 0
    assert "Breaking" not in capsys.readouterr().out


def test_unavailable_feed_still_installs(tmp_path, monkeypatch):
    from rsmm.engine import changelog_feed, loader_update
    monkeypatch.setattr(changelog_feed, "check", lambda force=False: {
        "status": "unavailable", "generated": "", "entries": [], "error": "offline"})
    assert loader_update.breaking_between(1, 2) == []
    _stub(monkeypatch, "up_to_date")
    assert cmd.main(["--game-dir", str(tmp_path)]) == 0


def test_channel_defaults_to_stable_and_pre_is_passed_through(tmp_path, monkeypatch, capsys):
    seen = []

    def fake(g, c="stable"):
        seen.append(c)
        return {"status": "up_to_date", "installed_version": 1, "channel": c}
    monkeypatch.setattr(cmd, "check", fake)
    assert cmd.main(["--check", "--game-dir", str(tmp_path)]) == 0
    capsys.readouterr()
    assert cmd.main(["--check", "--channel", "pre", "--json", "--game-dir", str(tmp_path)]) == 0
    assert seen == ["stable", "pre"]
    assert json.loads(capsys.readouterr().out)["channel"] == "pre"


def test_unknown_channel_is_refused(tmp_path):
    import pytest
    with pytest.raises(SystemExit):
        cmd.main(["--channel", "nightly", "--game-dir", str(tmp_path)])
