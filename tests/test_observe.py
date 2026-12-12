"""rsmm observe: a recorded session checked against what a hero's mod built."""
from __future__ import annotations

import dataclasses
import json

from rsmm.cli import cmd_observe as CO
from rsmm.cli import observe_report as OR

BLEED = 390057388           # the Bleed status key (named_id)
AP = 363103940              # Attack power


def _buttons():
    power = OR.Button("Primary Ability Controller", "State Power Ability", hits=[
        OR.Hit("Event Power Hit 1", 0.27, damage="Power Damage", kind="power",
               landed="Event Power Impact", shows={"stun": 3.0})])
    special = OR.Button("Secondary Ability Controller", "State Special Ability", hits=[
        OR.Hit("Event Special Hit 1", 0.25, damage="Special Damage", kind="special",
               landed="Event Special Impact", statuses=[OR.Status("Bleed Mod", BLEED, 5.0)])])
    defense = OR.Button("Defensive Ability Controller", "State Defense Ability", held=[
        OR.Held("State Buff 1", 20.0, [OR.Status("Buff Mod", AP, None)])])
    return [power, special, defense]


def _part(t, name, on, entity=None):
    return {"type": "epart" if entity else "part", "t": t, "name": name, "on": on,
            "entity": entity}


def _session(working: bool) -> list[dict]:
    """A player pressing power, special, then defense: working or not."""
    r = [{"type": "header", "t": 0.0, "hero": "PayloadTest", "mods": [{"id": "hero-mod"}],
          "started_local": "2026-12-11 19:00:00"},
         {"type": "enemy", "t": 1.0, "label": "enemy 1", "name": "Enemies\\X\\Wolf.entity.ot"}]
    r += [_part(1.0, "State Power Ability", True), _part(1.27, "Event Power Hit 1", True),
          _part(1.3, "Event Power Impact", True), _part(1.6, "State Power Ability", False),
          {"type": "hit", "t": 1.3, "kind": "dealt", "damage": "power", "amount": 100,
           "target": "enemy 1", "local_hero": True}]
    if working:
        r.append(_part(1.35, "Stun State", True, entity="enemy 1"))
    r += [_part(3.0, "State Special Ability", True), _part(3.25, "Event Special Hit 1", True),
          _part(3.3, "Event Special Impact", True), _part(3.5, "State Special Ability", False),
          {"type": "hit", "t": 3.3, "kind": "dealt", "damage": "special", "amount": 100,
           "target": "enemy 1", "local_hero": True}]
    if working:
        r += [{"type": "event", "t": 3.31, "name": "ADD_MODIFIER", "entity": "enemy 1",
               "key": f"0x{BLEED:08x}", "duration": 5.0},
              {"type": "hit", "t": 4.3, "kind": "dealt", "damage": "other", "amount": 30}]
    r += [_part(10.0, "State Defense Ability", True), _part(10.1, "State Buff 1", True),
          _part(10.4, "State Defense Ability", False)]
    if working:
        r += [{"type": "event", "t": 10.1, "name": "ADD_MODIFIER", "entity": "hero",
               "key": f"0x{AP:08x}", "duration": 0.0},
              {"type": "stat", "t": 10.5, "name": "attack_power", "value": 2.0, "was": 1.0},
              _part(30.2, "State Buff 1", False)]
    else:
        r.append(_part(11.6, "State Buff 1", False))     # the 1.5 s while_active cut
    for i, x in enumerate(r, 1):
        x["seq"] = i
    return r


def _verdicts(rows):
    return {(r["button"], c["check"]): c["ok"] for r in rows for c in r["checks"]}


def test_a_working_session_passes_every_check():
    v = _verdicts(OR.report(_buttons(), _session(True)))
    assert v and all(ok is not False for ok in v.values()), v
    assert v[("Primary Ability Controller", "hit 1 (Event Power Hit 1) stuns (stun 3)")] is True
    assert v[("Secondary Ability Controller", "damage over time after it")] is True


def test_a_broken_session_names_each_broken_link():
    rows = OR.report(_buttons(), _session(False))
    v = _verdicts(rows)
    power, special, defense = (b.controller for b in _buttons())
    assert v[(power, "hit 1 (Event Power Hit 1) fired")] is True
    assert v[(power, "hit 1 (Event Power Hit 1) dealt power damage")] is True
    assert v[(power, "hit 1 (Event Power Hit 1) stuns (stun 3)")] is False
    assert v[(special, "hit 1 (Event Special Hit 1) puts Bleed on the target for 5 s")] is False
    assert v[(special, "damage over time after it")] is False
    assert v[(defense, "held State Buff 1 for 20 s")] is False
    assert v[(defense, "Attack power modifier reached the hero")] is False
    assert "lasted 1.5 s" in OR.render(rows)


def test_compare_marks_fixed_and_broken_checks():
    before = OR.report(_buttons(), _session(False))
    after = OR.report(_buttons(), _session(True))
    lines = OR.compare(before, after)
    assert any(x.startswith("++") and "stuns" in x for x in lines)
    assert not any(x.startswith("--") for x in lines)
    assert any(x.startswith("--") for x in OR.compare(after, before))


def test_load_skips_a_line_cut_by_a_crash(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text(json.dumps({"seq": 2, "type": "note"}) + "\n"
                 + json.dumps({"seq": 1, "type": "header"}) + '\n{"seq": 3, "ty',
                 encoding="utf-8")
    assert [r["seq"] for r in OR.load(p)] == [1, 2]


def test_summary_names_modifiers_and_enemy_parts():
    text = "\n".join(OR.summary(_session(True)))
    assert "modifier Bleed on enemy 1: 1x, duration 5 s" in text
    assert "Stun State 1x" in text and "Wolf.entity.ot" in text


def test_report_reuses_the_pinned_build_and_slices_the_log(tmp_path):
    game = tmp_path / "game"
    obs = game / "rsmm" / "observe"
    obs.mkdir(parents=True)
    s = obs / "2026-12-11_190000_001.jsonl"
    s.write_text("\n".join(json.dumps(r) for r in _session(False)), encoding="utf-8")
    s.with_suffix(".report.json").write_text(json.dumps(
        {"expectations": [dataclasses.asdict(b) for b in _buttons()], "hero_file": "h",
         "hero_sha256": "a" * 64, "mod": "hero-mod"}), encoding="utf-8")
    logs = game / "rsmm" / "logs"
    logs.mkdir()
    (logs / "2026-12-11_185900_abcd.log").write_text(
        "[2026-12-11 19:00:05.000 a 1] [lua] error: boom\n"
        "[2026-12-11 19:00:06.000 a 1] all fine\n"
        "[2026-12-11 20:00:00.000 a 1] [lua] error: later\n", encoding="utf-8")
    rep = CO.build_report(game, CO._session(game, None))
    assert rep["mod"] == "hero-mod" and rep["hero_sha256"] == "a" * 64
    assert rep["records"] == len(_session(False))
    assert any(c["ok"] is False for r in rep["rows"] for c in r["checks"])
    assert rep["log"] == ["[2026-12-11 19:00:05.000 a 1] [lua] error: boom"]
    assert json.loads(s.with_suffix(".report.json").read_text(encoding="utf-8"))["rows"]


def test_on_and_off_set_only_the_observe_flag(tmp_path):
    flags = tmp_path / "rsmm_loader_flags.json"
    flags.write_text('["RSMM_ENABLE_UI_HOOK"]', encoding="utf-8")
    assert CO.main(["--game-dir", str(tmp_path), "on"]) == 0
    assert sorted(json.loads(flags.read_text(encoding="utf-8"))) == [
        "RSMM_ENABLE_UI_HOOK", "RSMM_OBSERVE"]
    assert CO.main(["--game-dir", str(tmp_path), "off"]) == 0
    assert json.loads(flags.read_text(encoding="utf-8")) == ["RSMM_ENABLE_UI_HOOK"]


def test_trace_times_are_moved_onto_the_recorder_clock(tmp_path):
    """Part changes carry uptime stamps; they land on the recorder's clock,
    within the gap to the next record written."""
    rows = [{"seq": 1, "type": "header", "t": 10.0},
            {"seq": 2, "type": "part", "name": "A", "on": True, "ms": 5_000_000},
            {"seq": 3, "type": "hit", "t": 12.05},
            {"seq": 4, "type": "part", "name": "A", "on": False, "t": 5001.0}]   # old style
    p = tmp_path / "s.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    got = {r["seq"]: r["t"] for r in OR.load(p)}
    assert abs(got[2] - 12.05) < 1e-9 and abs(got[4] - 13.05) < 1e-9


def test_a_hit_fires_when_its_timer_runs_out():
    """An event state never shows in the part trace; its timer does."""
    b = OR.Button("C", "State X", hits=[OR.Hit("Event X Hit", 0.3, timer="X Timer")])
    rec = [_part(1.0, "State X", True), _part(1.0, "X Timer", True),
           _part(1.31, "X Timer", False), _part(1.5, "State X", False),
           _part(2.0, "State X", True), _part(2.0, "X Timer", True),
           _part(2.1, "X Timer", False), _part(2.2, "State X", False)]   # cut short
    v = _verdicts(OR.report([b], rec))
    assert v[("C", "hit 1 (Event X Hit) fired")] is False      # 1 of 2 presses
    assert "1 of 2" in OR.render(OR.report([b], rec))


def _looks_session(pulses: bool, played: bool) -> list[dict]:
    r = [{"type": "header", "t": 0.0, **({"pulses": True} if pulses else {})},
         _part(1.0, "State Power Ability", True), _part(1.6, "State Power Ability", False)]
    if played:
        r += [_part(1.3, "Power Hit Fx", True), _part(1.3, "Power Hit Fx", False)]
    for i, x in enumerate(r, 1):
        x["seq"] = i
    return r


def test_a_look_counts_only_when_the_loader_records_one_frame_parts():
    b = OR.Button("P", "State Power Ability", looks=[OR.Look("Power Hit Fx", "effect")])
    check = ("P", "effect Power Hit Fx started")
    assert _verdicts(OR.report([b], _looks_session(True, True)))[check] is True
    assert _verdicts(OR.report([b], _looks_session(True, False)))[check] is False
    # An older loader lost one-frame parts: absence proves nothing there.
    assert _verdicts(OR.report([b], _looks_session(False, False)))[check] is None


def test_a_projectile_hit_belongs_to_the_button_that_fired_it():
    """The shot's damage says "attack"; it lands on the firing button, not the
    basic attack."""
    attack = OR.Button("A", "State Attack", hits=[
        OR.Hit("Event Attack Hit", None, damage="D", kind="attack", landed="L")])
    fire = OR.Button("F", "State Fire", looks=[OR.Look("Shot", "spawn")])
    r = [{"type": "header", "t": 0.0},
         _part(1.0, "State Attack", True), _part(1.2, "State Attack", False),
         {"type": "hit", "t": 1.1, "kind": "dealt", "damage": "attack", "amount": 10},
         _part(2.0, "State Fire", True), _part(2.3, "State Fire", False),
         {"type": "event", "t": 2.9, "name": "PROJECTILE_DESTROYED"},
         {"type": "hit", "t": 2.95, "kind": "dealt", "damage": "attack", "amount": 7,
          "target": "enemy 1"}]
    rows = OR.report([attack, fire], r)
    text = OR.render(rows)
    assert "1 hit(s), 10 total" in text                  # the attack keeps only its own
    assert _verdicts(rows)[("F", "its projectiles hit")] is True
    assert "1 ended, 1 hit(s) 7 total on enemy 1" in text


def test_the_newest_played_session_is_the_default(tmp_path):
    obs = tmp_path / "rsmm" / "observe"
    obs.mkdir(parents=True)
    played, empty = obs / "a.jsonl", obs / "b.jsonl"
    played.write_text('{"type": "header"}\n{"type": "hit"}\n', encoding="utf-8")
    empty.write_text('{"type": "header"}\n{"type": "note"}\n', encoding="utf-8")
    import os
    os.utime(played, (1, 1))                            # the empty one is newer
    assert CO._session(tmp_path, None) == played
    assert CO._empty(empty) and not CO._empty(played)


def test_looks_survive_the_pinned_report():
    b = OR.Button("P", "S", looks=[OR.Look("Fx", "effect")])
    assert CO._button(dataclasses.asdict(b)).looks == b.looks


def test_a_summon_is_not_checked_as_a_shot():
    b = OR.Button("S", "State S", looks=[OR.Look("Spawn", "spawn",
                  "'EntitySettings'  'Heroes\\\\Hero_Common\\\\Hero_X_Summon1.entity.ot'")])
    r = [{"type": "header", "t": 0.0, "seq": 1}, {**_part(1.0, "State S", True), "seq": 2},
         {**_part(1.5, "State S", False), "seq": 3},
         {"type": "event", "t": 2.0, "name": "PROJECTILE_DESTROYED", "seq": 4}]
    assert ("S", "its projectiles hit") not in _verdicts(OR.report([b], r))


def test_a_press_cut_short_before_the_hit_is_not_a_miss():
    b = OR.Button("C", "State X", hits=[OR.Hit("Event X Hit", 0.3, timer="X Timer")])
    rec = [_part(1.0, "State X", True), _part(1.0, "X Timer", True),
           _part(1.31, "X Timer", False), _part(1.5, "State X", False),
           _part(2.0, "State X", True), _part(2.02, "State X", False)]   # cancelled at once
    rows = OR.report([b], rec)
    assert _verdicts(rows)[("C", "hit 1 (Event X Hit) fired")] is True
    assert "1 cut short" in OR.render(rows)


def test_the_report_picks_the_mod_whose_hero_was_played(tmp_path, monkeypatch):
    """Two mods with a built hero: the one whose parts the session saw wins,
    not the first in the header (a stale mod took the report, 2026-12-12)."""
    from types import SimpleNamespace

    from rsmm.engine import entity_graph as EG
    for mod, parts in (("stale", "Old Part"), ("played", "Kit Hit|Fury Current")):
        d = tmp_path / mod / "assets" / "EntitySettings" / "Heroes" / mod
        d.mkdir(parents=True)
        (d / f"Hero_{mod}.entity.ot.EntitySettingsResource.gen").write_text(parts)
    monkeypatch.setenv("RSMM_MODS_DIR", str(tmp_path))
    monkeypatch.setattr(EG, "parse", lambda raw, *a: SimpleNamespace(components=[
        SimpleNamespace(name=n) for n in raw.decode().split("|")]))
    rec = [{"type": "header", "mods": [{"id": "stale"}, {"id": "played"}]},
           _part(1.0, "Kit Hit", True), _part(1.1, "Fury Current", True)]
    assert CO._mod_dir(rec, None).name == "played"
