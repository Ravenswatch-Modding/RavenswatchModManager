"""rsmm observe: a recorded session checked against what a hero's mod built."""
from __future__ import annotations

import dataclasses
import json

import pytest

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


def test_on_sets_hero_capture_too_and_off_leaves_it(tmp_path):
    """A session needs the hero captured: without the capture flag auto-start
    gave up with no session and no reason."""
    flags = tmp_path / "rsmm_loader_flags.json"
    flags.write_text('["RSMM_ENABLE_UI_HOOK"]', encoding="utf-8")
    assert CO.main(["--game-dir", str(tmp_path), "on"]) == 0
    assert sorted(json.loads(flags.read_text(encoding="utf-8"))) == [
        "RSMM_ENABLE_HERO_CAPTURE", "RSMM_ENABLE_UI_HOOK", "RSMM_OBSERVE"]
    assert CO.main(["--game-dir", str(tmp_path), "off"]) == 0
    assert sorted(json.loads(flags.read_text(encoding="utf-8"))) == [
        "RSMM_ENABLE_HERO_CAPTURE", "RSMM_ENABLE_UI_HOOK"]


def test_the_switch_keeps_flags_this_cli_does_not_know(tmp_path):
    """The loader takes any name in the file, so `on` and `off` must not drop
    the ones missing from the CLI's own table."""
    flags = tmp_path / "rsmm_loader_flags.json"
    flags.write_text('["RSMM_CUSTOM_DEBUG", "RSMM_DISABLE_UI_HUD"]', encoding="utf-8")
    CO.set_flag(tmp_path, True)
    assert json.loads(flags.read_text(encoding="utf-8")) == [
        "RSMM_CUSTOM_DEBUG", "RSMM_DISABLE_UI_HUD", "RSMM_ENABLE_HERO_CAPTURE", "RSMM_OBSERVE"]
    CO.set_flag(tmp_path, False)
    assert json.loads(flags.read_text(encoding="utf-8")) == [
        "RSMM_CUSTOM_DEBUG", "RSMM_DISABLE_UI_HUD", "RSMM_ENABLE_HERO_CAPTURE"]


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
        (d / f"Hero_{mod}.entity.ot.EntitySettingsResource.gen").write_text(
            f"{parts}|{OR._CONTROLLER}")
    monkeypatch.setenv("RSMM_MODS_DIR", str(tmp_path))
    monkeypatch.setattr(EG, "parse", lambda raw, *a: SimpleNamespace(components=[
        SimpleNamespace(name=n) for n in raw.decode().split("|")]))
    rec = [{"type": "header", "mods": [{"id": "stale"}, {"id": "played"}]},
           _part(1.0, "Kit Hit", True), _part(1.1, "Fury Current", True)]
    assert CO._mod_dir(rec, None).name == "played"


def _hero_mods(tmp_path, monkeypatch, mods):
    from types import SimpleNamespace

    from rsmm.engine import entity_graph as EG
    for mod, hero, parts in mods:
        d = tmp_path / mod / "assets" / "EntitySettings" / "Heroes" / hero
        d.mkdir(parents=True)
        (d / f"{hero}.entity.ot.EntitySettingsResource.gen").write_text(
            f"{parts}|{OR._CONTROLLER}")
    monkeypatch.setenv("RSMM_MODS_DIR", str(tmp_path))
    monkeypatch.setattr(EG, "parse", lambda raw, *a: SimpleNamespace(components=[
        SimpleNamespace(name=n) for n in raw.decode().split("|")]))


def test_the_header_hero_template_picks_the_mod(tmp_path, monkeypatch):
    """The played hero's template (a skin of Hero_<id>) names the mod, whatever
    the part scores say."""
    _hero_mods(tmp_path, monkeypatch, [("other", "Hero_Other", "Kit Hit"),
                                       ("frame", "Hero_Frame", "Nothing seen")])
    rec = [{"type": "header", "mods": [{"id": "other"}, {"id": "frame"}],
            "hero_template": "Heroes\\Hero_Frame\\Hero_Frame_Default.entity.ot"},
           _part(1.0, "Kit Hit", True)]
    assert CO._mod_dir(rec, None).name == "frame"
    rec[0]["hero_template"] = "Heroes\\Hero_Beowulf\\Hero_Beowulf_Default.entity.ot"
    import pytest
    with pytest.raises(FileNotFoundError, match="Hero_Beowulf_Default"):
        CO._mod_dir(rec, None)


def test_a_tie_or_no_part_seen_is_not_a_pick(tmp_path, monkeypatch):
    import pytest
    _hero_mods(tmp_path, monkeypatch, [("a", "Hero_A", "X"), ("b", "Hero_B", "X")])
    rec = [{"type": "header", "mods": [{"id": "a"}, {"id": "b"}]}, _part(1.0, "X", True)]
    with pytest.raises(FileNotFoundError, match="pass --mod"):
        CO._mod_dir(rec, None)
    with pytest.raises(FileNotFoundError, match="pass --mod"):
        CO._mod_dir(rec[:1], None)


def test_a_swing_beside_a_point_blank_shot_keeps_its_hits():
    """Power swings (power damage) and fires a shot that ends at point blank:
    the swing's hits stay the swing's (Windows session 2026-12-13_031638_163)."""
    power = OR.Button("P", "State Power", hits=[
        OR.Hit("Event Power Hit", 0.2, damage="D", kind="power", landed="L")],
        looks=[OR.Look("Shot", "spawn")])
    r = [{"type": "header", "t": 0.0},
         _part(147.6, "State Power", True), _part(147.8, "Event Power Hit", True),
         _part(148.2, "State Power", False)]
    r += [{"type": "hit", "t": t, "kind": "dealt", "damage": "power", "amount": 10}
          for t in (147.846, 147.868, 147.890)]
    r += [{"type": "event", "t": 147.893, "name": "PROJECTILE_DESTROYED"}]
    r += [{"type": "hit", "t": 147.9, "kind": "dealt", "damage": "attack", "amount": 30}]
    for i, x in enumerate(r, 1):
        x["seq"] = i
    rows = OR.report([power], r)
    v = _verdicts(rows)
    assert v[("P", "hit 1 (Event Power Hit) dealt power damage")] is True
    assert "1 ended, 1 hit(s) 30 total" in OR.render(rows)


def test_hits_sharing_a_type_are_checked_once_for_the_button():
    """Four combo steps all deal "attack": the trace cannot say which landed,
    so no step passes on the others' evidence."""
    steps = [OR.Hit(f"Event Step {i}", None, damage="D", kind="attack", landed="L")
             for i in range(1, 5)]
    b = OR.Button("A", "State Attack", hits=steps)
    r = [{"type": "header", "t": 0.0}, _part(1.0, "State Attack", True),
         _part(1.5, "State Attack", False),
         {"type": "hit", "t": 1.2, "kind": "dealt", "damage": "attack", "amount": 5}]
    for i, x in enumerate(r, 1):
        x["seq"] = i
    v = _verdicts(OR.report([b], r))
    assert v[("A", "hits 1, 2, 3, 4 dealt attack damage")] is True
    assert not any("hit 1 (Event Step 1) dealt" in c for _, c in v)
    assert v[("A", "hit 2 (Event Step 2) fired")] is None


def test_fired_counts_presses_not_impacts():
    """An impact on three enemies in one press is one press that fired (the
    report printed "17 of 8 press(es)")."""
    b = OR.Button("C", "State X", hits=[OR.Hit("Event X Impact", None)])
    r = [_part(1.0, "State X", True), _part(1.5, "State X", False)]
    r += [_part(1.2, "Event X Impact", True), _part(1.2, "Event X Impact", False)] * 3
    rows = OR.report([b], r)
    assert _verdicts(rows)[("C", "hit 1 (Event X Impact) fired")] is True
    assert "1 of 1 press(es)" in OR.render(rows)


def test_every_press_cut_short_is_no_verdict():
    b = OR.Button("C", "State X", hits=[OR.Hit("Event X Hit", 0.3, timer="X Timer")])
    rec = [_part(1.0, "State X", True), _part(1.05, "State X", False)]
    assert _verdicts(OR.report([b], rec))[("C", "hit 1 (Event X Hit) fired")] is None


def test_a_stagger_that_did_not_break_is_not_a_fail():
    """Stagger fills a bar over many hits; one press need not break it."""
    b = OR.Button("P", "State P", hits=[
        OR.Hit("Event P Hit", None, damage="D", kind="power", landed="L",
               shows={"stagger": 15.0})])
    r = [_part(1.0, "State P", True), _part(1.5, "State P", False)]
    assert _verdicts(OR.report([b], r))[("P", "hit 1 (Event P Hit) staggers (stagger 15)")] is None


def test_health_moving_while_held_does_not_prove_a_buff():
    b = OR.Button("D", "State D", held=[OR.Held("State Buff", None, [OR.Status("M", AP, None)])])
    r = [_part(1.0, "State D", True), _part(1.0, "State Buff", True),
         {"type": "stat", "t": 1.2, "name": "hp", "value": 80, "was": 100},
         _part(2.0, "State Buff", False), _part(2.0, "State D", False)]
    v = _verdicts(OR.report([b], r))
    assert v[("D", "stats while held")] is False
    assert v[("D", "Attack power modifier reached the hero")] is False


def _press(t, action, down, by="player", device="key"):
    return {"type": "input", "t": t, "action": action, "down": down, "by": by,
            "device": device}


def test_a_button_and_its_input_action_share_a_key():
    assert OR.button_key("Primary Ability Controller") == OR.button_key("PrimaryAbility")
    assert OR.button_key("Alt Primary Ability Controller") == OR.button_key("Explo::PrimaryAbility")
    assert OR.button_key("Dash Controller") != OR.button_key("BasicAttack")
    for n in (1, 2):                             # two ultimates, one key
        assert OR.button_key(f"Ultimate Power {n} Controller") == OR.button_key("UltimateAbility")
        assert OR.button_key(f"Alt Ultimate Power Controller {n}") == "ultimate"


def test_a_press_pairs_its_down_with_the_up_of_the_same_device():
    recs = [_press(1.0, "PrimaryAbility", True, by="agent"),
            _press(1.1, "PrimaryAbility", True, device="pad"),
            _press(1.4, "PrimaryAbility", False),
            _press(1.6, "PrimaryAbility", False, device="pad"),
            _press(2.0, "PrimaryAbility", True)]
    got = OR.key_presses(recs, "Primary Ability Controller")
    assert [(p["t"], p["by"]) for p in got] == [(1.0, "agent"), (1.1, "player"), (2.0, "player")]
    assert abs(got[0]["hold"] - 0.4) < 1e-9 and abs(got[1]["hold"] - 0.5) < 1e-9
    assert got[2]["hold"] is None


def test_a_press_that_started_no_state_fails_the_first_link():
    recs = [*_session(True), _press(0.95, "PrimaryAbility", True, by="agent"),
                             _press(1.05, "PrimaryAbility", False, by="agent"),
                             _press(6.0, "PrimaryAbility", True),
                             _press(6.1, "PrimaryAbility", False)]
    rows = {r["button"]: r for r in OR.report(_buttons(), recs)}
    c = next(c for c in rows["Primary Ability Controller"]["checks"]
             if c["check"] == "presses started its state")
    assert c["ok"] is False
    assert "1 of 2" in c["detail"] and "1 by the agent" in c["detail"] and "6 s" in c["detail"]


def test_presses_that_all_started_the_state_pass():
    recs = [*_session(True), _press(0.95, "PrimaryAbility", True),
                             _press(1.05, "PrimaryAbility", False)]
    v = _verdicts(OR.report(_buttons(), recs))
    assert v[("Primary Ability Controller", "presses started its state")] is True


#: The row of a button that never started, when a press of its key started
#: neither it nor the other button on the key.
_UNCLEAR = ("pressed", None,
            "1 press(es) of its key started neither this nor another button on it")


def _ultimates(*started, second="Ultimate Power 2 Controller", again=True):
    """Two ultimates' checks after a press at 5 s, which starts `started`, and
    (with `again`) one at 8 s, which starts nothing: (check, verdict, detail)
    for each."""
    both = [OR.Button(c, f"State Ultimate {n}")
            for n, c in enumerate(("Ultimate Power 1 Controller", second), 1)]
    recs = [_press(5.0, "UltimateAbility", True, by="agent"),
            _press(5.05, "UltimateAbility", False, by="agent")]
    for n in started:
        recs += [_part(5.1, f"State Ultimate {n}", True), _part(6.0, f"State Ultimate {n}", False)]
    if again:                                    # during the cooldown
        recs += [_press(8.0, "UltimateAbility", True), _press(8.05, "UltimateAbility", False)]
    return [[(c["check"], c["ok"], c["detail"]) for c in r["checks"]]
            for r in OR.report(both, recs)]


def test_an_ultimate_press_counts_for_the_ultimate_it_started():
    """The ultimate's controller is named "Ultimate Power 1", so its presses
    were never found. A hero can have two, and the player picks one: the other
    must not fail for presses that were never its own."""
    first, second = _ultimates(1)
    assert first[0][:2] == ("presses started its state", False)      # the second press
    assert "1 of 2" in first[0][2] and "8 s: not unlocked yet, on cooldown" in first[0][2]
    assert second == [_UNCLEAR]
    first, second = _ultimates(2)
    assert first == [_UNCLEAR]
    assert "1 of 2" in second[0][2]


def test_a_button_is_not_pressed_when_another_on_its_key_explains_every_press():
    first, second = _ultimates(1, again=False)
    assert first[0][:2] == ("presses started its state", True)
    assert second == [("pressed", None, "not pressed in this session")]


def test_a_dead_alt_button_reports_the_presses_that_started_neither():
    """Three presses of one key: the first starts the base state, the others
    start nothing. Any of them could have been meant for the alt button."""
    both = [OR.Button("Primary Ability Controller", "State Primary Ability"),
            OR.Button("Alt Primary Ability Controller", "State Alt Primary Ability")]
    recs = [_part(5.1, "State Primary Ability", True), _part(6.0, "State Primary Ability", False)]
    for t in (5.0, 8.0, 11.0):
        recs += [_press(t, "PrimaryAbility", True), _press(t + 0.05, "PrimaryAbility", False)]
    base, alt = [r["checks"] for r in OR.report(both, sorted(recs, key=lambda r: r["t"]))]
    assert base[0]["ok"] is False and "1 of 3" in base[0]["detail"]
    assert [(c["check"], c["ok"]) for c in alt] == [("pressed", None)]
    assert alt[0]["detail"].startswith("2 press(es) of its key started neither")


def test_an_alt_forms_ultimate_does_not_fail_the_base_one():
    """Red's wolf form has its own, with the number last in its name."""
    base, alt = _ultimates(2, second="Alt Ultimate Power Controller 1")
    assert base == [_UNCLEAR]
    assert "1 of 2" in alt[0][2]


def test_an_ultimate_that_never_started_says_it_may_be_locked():
    for (check, ok, detail), in _ultimates():
        assert (check, ok) == ("presses started its state", False)
        assert "0 of 2" in detail and "not unlocked" in detail


def test_props_are_split_from_enemies_in_the_summary():
    recs = [*_session(True),
        {"type": "enemy", "t": 2.0, "label": "prop 1", "name": "Props\\Barrel.entity.ot"},
        {"type": "hit", "t": 2.0, "kind": "dealt", "damage": "basic", "amount": 5,
         "target": "prop 1", "enemy": False},
        {"type": "hit", "t": 2.1, "kind": "dealt", "damage": "basic", "amount": 9,
         "target": "enemy 1", "enemy": True},
        _press(2.0, "BasicAttack", True, by="agent"), _press(2.2, "BasicAttack", False)]
    assert OR.props(recs) == {"prop 1"}
    text = "\n".join(OR.summary(recs))
    assert "props hit: 1" in text and "(1 on props)" in text
    assert "presses: BasicAttack 1x (1 by the agent)" in text


def test_a_piercing_shot_can_hit_before_it_ends():
    fire = OR.Button("F", "Fire", looks=[OR.Look("Shot", "spawn")])
    power = OR.Button("P", "Power", hits=[OR.Hit("Swing", None, kind="power")])
    rec = [_part(1.0, "Fire", True), _part(1.1, "Fire", False),
           {"type": "event", "t": 2.0, "name": "PROJECTILE_DESTROYED"}]
    check = ("F", "its projectiles hit")
    hit = {"type": "hit", "t": 1.2, "kind": "dealt", "damage": "power", "local_hero": True}
    rows = OR.report([fire, power], [*rec, hit])
    assert _verdicts(rows)[check] is None
    assert "cannot be tied to the shot" in OR.render(rows)
    swing = [*rec, hit, _part(1.1, "Power", True)]
    assert _verdicts(OR.report([fire, power], swing))[check] is False
    for irrelevant in (dict(hit, local_hero=False), dict(hit, t=0.9), dict(hit, t=2.3)):
        assert _verdicts(OR.report([fire], [*rec, irrelevant]))[check] is False
    assert _verdicts(OR.report([fire], rec))[check] is False


def test_a_channel_tracks_the_held_state_and_follows_the_shoot_event(tmp_path):
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import heros

    if not heros.shipped_heroes():
        pytest.skip("no hero corpus")
    frame = {"rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
             "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
             "abilities": {"power": {
                 "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
                 "channel": 0.3, "hits": [{"at": 0.0, "radius": 3.5, "damage": 40}],
                 "steps": [{"beam": {"damage": 35}}]}}}
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": frame}), tmp_path)
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    buttons = OR.expectations(main.read_bytes())
    b = next(b for b in buttons if b.controller == "Primary Ability Controller")
    assert b.state == "State Power Ability"
    assert any(x.part == "Kit Talent 1 Beam 1 Fx" for x in b.looks)
    assert any(h.damage == "Kit Talent 1 Beam 1 Damage" for h in b.hits)


def test_pipers_basic_attack_follows_the_continuous_attack():
    from rsmm.engine import enemy_pools as EP
    from rsmm.sdk.kinds import heros

    if not heros.shipped_heroes():
        pytest.skip("no hero corpus")
    rel = "EntitySettings/Heroes/Hero_Piper/Hero_Piper.entity.ot.EntitySettingsResource.gen"
    raw = EP.corpus_read(rel)
    b = next(b for b in OR.expectations(raw) if b.controller == "Basic Attack Controller")
    assert b.state == "State Basic Attack"
    assert any(x.kind == "spawn" and "Shoot Projectile" in x.part for x in b.looks)


def test_the_template_picks_one_hero_in_a_mod_even_with_mod_given(tmp_path, monkeypatch):
    _hero_mods(tmp_path, monkeypatch, [("short", "Hero_Second", "X"),
                                       ("pair", "Hero_One", "Y"),
                                       ("pair", "Hero_Second_Long", "Z")])
    pair = tmp_path / "pair"
    played = "Heroes\\Hero_Second_Long\\Hero_Second_Long_Default.entity.ot"
    head = {"type": "header", "hero_template": played, "mods": [{"id": "short"}, {"id": "pair"}]}
    path = tmp_path / "s.jsonl"
    path.write_text(json.dumps(head), encoding="utf-8")
    monkeypatch.setattr(OR, "expectations", lambda raw: [])
    for mod in (None, "pair"):
        rep = CO.build_report(tmp_path, path, mod)
        assert rep["mod"] == "pair"
        assert rep["hero_file"].endswith("Hero_Second_Long.entity.ot.EntitySettingsResource.gen")
    assert OR.hero_file(pair, "Hero_One.entity.ot").name.startswith("Hero_One.")
    for template in (None, "Hero_Ones_Default.entity.ot"):
        with pytest.raises(FileNotFoundError, match="Hero_One.*Hero_Second_Long"):
            OR.hero_file(pair, template)


def test_a_heros_own_entities_are_not_heroes(tmp_path, monkeypatch):
    """A session that names no template still finds a mod's one hero beside the
    shots, summons and named entities built for it."""
    _hero_mods(tmp_path, monkeypatch, [("solo", "Hero_Solo", "X")])
    main = OR.hero_file(tmp_path / "solo")
    for child in ("Kit1", "Lent1", "Summon1", "Bolt", "Default", "FX"):
        (main.parent / f"Hero_Solo_{child}.entity.ot.EntitySettingsResource.gen").write_text("X")
    assert OR.hero_files(tmp_path / "solo") == [main]
    path = tmp_path / "s.jsonl"
    path.write_text(json.dumps({"type": "header", "mods": [{"id": "solo"}]}), encoding="utf-8")
    monkeypatch.setattr(OR, "expectations", lambda raw: [])
    for mod in (None, "solo"):
        assert CO.build_report(tmp_path, path, mod)["hero_file"].endswith(main.name)


def test_only_confirmed_damage_over_time_needs_a_tick():
    special = _buttons()[1]
    check = (special.controller, "damage over time after it")
    for key in (384688232, 440415869, 384688224, 384688226):  # Weak, Marked, Rooted, Vulnerable
        special.hits[0].statuses = [OR.Status("Mod", key, 5.0)]
        assert check not in _verdicts(OR.report([special], _session(False)))
    special.hits[0].statuses = [OR.Status("Custom", 0x12345678, 5.0)]
    rows = OR.report([special], _session(True))
    assert _verdicts(rows)[check] is None
    assert "cannot confirm damage over time for 0x12345678" in OR.render(rows)


@pytest.mark.parametrize("key", [BLEED, 390057386, 384688228])  # Poison, Ignite
def test_ticks_must_come_from_the_local_hero_on_the_affected_enemy(key):
    special = _buttons()[1]
    special.hits[0].statuses = [OR.Status("Mod", key, 5.0)]
    check = (special.controller, "damage over time after it")
    rec = _session(False)
    rec.append({"type": "event", "t": 3.31, "name": "ADD_MODIFIER", "entity": "enemy 1",
                "key": f"0x{key:08x}"})
    tick = {"type": "hit", "t": 4.3, "kind": "dealt", "damage": "other", "amount": 30,
            "target": "enemy 1", "local_hero": True}
    rec += [dict(tick, local_hero=False), dict(tick, target="enemy 2")]
    assert _verdicts(OR.report([special], rec))[check] is False
    rows = OR.report([special], [*rec, tick])
    assert _verdicts(rows)[check] is True
    assert "1 tick(s), 30 total" in OR.render(rows)


def test_ticks_count_while_a_channel_is_still_held():
    """A 5 s channel applies Bleed as it starts, and its last tick lands at 3 s."""
    channel = OR.Button("C", "Channel", hits=[
        OR.Hit("Pulse", None, kind="special", statuses=[OR.Status("Mod", BLEED, 2.5)])])
    check = ("C", "damage over time after it")
    tick = {"type": "hit", "t": 4.0, "kind": "dealt", "damage": "other", "amount": 30,
            "target": "enemy 1", "local_hero": True}
    rec = [_part(1.0, "Channel", True),
           {"type": "event", "t": 1.2, "name": "ADD_MODIFIER", "entity": "enemy 1",
            "key": f"0x{BLEED:08x}"}]
    let_go = _part(6.0, "Channel", False)
    assert _verdicts(OR.report([channel], [*rec, tick, let_go]))[check] is True
    for other in (dict(tick, t=1.1), dict(tick, local_hero=False), dict(tick, target="enemy 2")):
        assert _verdicts(OR.report([channel], [*rec, other, let_go]))[check] is False
