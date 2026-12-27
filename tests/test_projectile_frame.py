"""A projectile written from data (engine/projectile_frame.py): built on the
shared hero projectile, it carries the same parts a shipped projectile does,
and nothing of any hero's projectile file."""

from __future__ import annotations

import re

import pytest

from rsmm.engine import corpus
from rsmm.engine import entity_fields as EF
from rsmm.engine import projectile_frame as PF
from rsmm.engine.entity_graph_edit import EntityFile

RED = ("EntitySettings/Heroes/Hero_Red/"
       "Hero_Red_Projectile_Spike.entity.ot.EntitySettingsResource.gen")


def _read(ref: str):
    return corpus.read(f"EntitySettings/{ref.replace(chr(92), '/')}.EntitySettingsResource.gen")


def _have() -> bool:
    try:
        return corpus.read(RED) is not None and _read(PF.MODEL) is not None
    except Exception:  # noqa: BLE001 — no corpus
        return False


needs_corpus = pytest.mark.skipif(not _have(), reason="no corpus")
_RED_MESH = "Characters\\Heroes\\RED\\Red_Dagger.fbx"
_RED_MAT = "Characters\\Heroes\\RED\\Textures\\M_Red_Dagger_Projectile.mat.ot"
_RED_TRAIL = "Settings\\Heroes\\Hero_Red_FX\\RED_Skill_Dash_Projectile_Trail_01.vfx.ot"
_RED_IMPACT = "Settings\\Heroes\\Hero_Red_FX\\RED_Impact_01.vfx.ot"


def _plain(o) -> bytes:
    """An object's bytes with its class indices (file-specific) blanked."""
    return re.sub(rb"\x11\x11\xbb\xaa....", b"\x11\x11\xbb\xaa", bytes(o), flags=re.S)[4:]


@needs_corpus
def test_written_from_data_it_is_reds_spike_part_for_part():
    """Given Red's mesh, material, lifetime and effects, the projectile written
    on the shared base has Red's spike's five parts field for field, its
    trail setup byte for byte; it is a new file (its own identity, no sounds
    or parts of Red's)."""
    me = EntityFile(PF.build(_read, stem="Hero_T_Spike", mesh=_RED_MESH, material=_RED_MAT,
                             lifetime=0.5, trail=_RED_TRAIL, impact=_RED_IMPACT), "Hero_T_Spike")
    red = EntityFile(corpus.read(RED), "Hero_Red_Projectile_Spike")
    assert sorted(c.name for c in me.graph().components) == [
        "Alive Fx Default", "Impact Fx Default", "Lifetime Duration", "Mesh",
        "Projectile Attack Selector"]
    for part in ("Mesh", "Projectile Attack Selector", "Lifetime Duration"):
        mine = {f.name: f.text for f in EF.fields(me.component(part))}
        theirs = {f.name: f.text for f in EF.fields(red.component(part))}
        assert mine == theirs, part
    assert _plain(me.objects[PF._fx_ids(me, "Alive Fx Default")[0]]) == \
        _plain(red.objects[PF._fx_ids(red, "Alive Fx Default")[0]])
    impact = bytes(me.objects[PF._fx_ids(me, "Impact Fx Default")[0]])
    assert _RED_IMPACT.encode() in impact
    raw = PF.build(_read, stem="Hero_T_Spike", mesh=_RED_MESH, material=_RED_MAT)
    assert b"Hero_Red_Projectile_Spike" not in raw and b"FMod" not in raw


@needs_corpus
def test_options_pierce_bare_and_base_impact():
    """`pierce = false` keeps the base's plain attack (stops at the first hit);
    no trail flies bare; no impact keeps the base's own burst."""
    me = EntityFile(PF.build(_read, stem="Hero_T_Bean", mesh="a.fbx", material="",
                             pierce=False), "Hero_T_Bean")
    sel = next(f.text for f in EF.fields(me.component("Projectile Attack Selector"))
               if f.name == "obj_2")
    assert "Projectile_Model\\Projectile Attack" in sel and "Piercing" not in sel
    assert PF._fx_ids(me, "Alive Fx Default") == []
    assert PF.BASE_IMPACT.encode() in bytes(me.objects[PF._fx_ids(me, "Impact Fx Default")[0]])


@needs_corpus
def test_a_projectile_counts_as_the_damage_of_the_button_that_fires_it():
    """``modifier_type`` overrides the base's constant 0 (a basic attack), as
    11 of 15 shipped hero projectiles do, so the firing button's talents reach
    its hits; left out, the base's selector stays. The selector is the shipped
    projectiles' own, byte for byte."""
    from rsmm.engine import entity_graph as EG

    def selector(raw):
        return {c.name: c for c in EG.parse(raw).components}["Modifier Type Selector"]
    for value, shipped in ((1, "Hero_Carmilla\\Hero_Carmilla_Power_Projectile"),
                           (2, "Hero_Merlin\\Hero_Merlin_Fireball"),
                           (3, "Hero_Carmilla\\Hero_Carmilla_Bat_Projectile"),
                           (5, "Hero_Beowulf\\Hero_Beowulf_Ultimate_2_Fireball")):
        sel = selector(PF.build(_read, stem="Hero_T_Axe", mesh="a.fbx", material="",
                                modifier_type=value))
        assert sel.override is not None
        assert EF.named(sel, "entries").text == f"bool True  int {value}"
        theirs = selector(_read(f"Heroes\\{shipped}.entity.ot"))
        assert _plain(b"\0" * 4 + sel.body) == _plain(b"\0" * 4 + theirs.body), shipped
    plain = EG.parse(PF.build(_read, stem="Hero_T_Axe", mesh="a.fbx", material=""))
    assert "Modifier Type Selector" not in {c.name for c in plain.components}


@needs_corpus
def test_splash_switches_on_the_base_splash():
    """`splash` fills the base's own splash slots the way Piper's Big Shots
    does (Splash Value 1, a radius); without it neither slot is overridden."""
    def values(raw):
        ef = EntityFile(raw, "P")
        return {c.name: next(f.text for f in EF.fields(c) if f.name == "value")
                for c in ef.graph().components if c.name in ("Splash Value", "Splash Radius")}
    kw = {"stem": "Hero_T_P", "mesh": _RED_MESH, "material": _RED_MAT}
    assert values(PF.build(_read, **kw)) == {}
    assert values(PF.build(_read, splash=2.5, **kw)) == {"Splash Value": "f32 1",
                                                         "Splash Radius": "f32 2.5"}
    with pytest.raises(PF.ProjectileError):
        PF.build(_read, splash=-1, **kw)


def test_parse_homing_validates_and_rejects_out_of_range():
    assert PF.parse_homing(None) is None
    assert PF.parse_homing(False) is None
    assert PF.parse_homing(True) == PF.HOMING_DEFAULTS
    assert PF.parse_homing({"range": 20, "turn": 540}) == {
        "range": 20.0, "turn": 540.0, "speed": PF.HOMING_DEFAULTS["speed"]}
    for bad in (
        "fast", 10, ["range"], {"unknown": 1},
        {"range": True}, {"turn": False}, {"speed": "10"},
        {"range": 0.5}, {"range": 51},
        {"turn": 9}, {"turn": 1441},
        {"speed": 0.5}, {"speed": 101},
    ):
        with pytest.raises(PF.ProjectileError):
            PF.parse_homing(bad)


def test_parse_width_validates_and_rejects_out_of_range():
    assert PF.parse_width(None) is None
    assert PF.parse_width(3) == 3.0
    assert PF.parse_width(0.1) == 0.1
    assert PF.parse_width(20.0) == 20.0
    for bad in ("wide", True, False, 0.0, -1.0, 20.5):
        with pytest.raises(PF.ProjectileError):
            PF.parse_width(bad)


@needs_corpus
def test_width_overrides_projectile_attack_width_slot():
    """Row 25 (#674): ``width`` fills ``Projectile Attack Width`` on
    ``Projectile_Model`` (feeding ``GpnProjectileAttack.width``); omitted,
    the base's slot is not overridden."""
    def width_val(raw):
        ef = EntityFile(raw, "P")
        c = next((x for x in ef.graph().components if x.name == "Projectile Attack Width"), None)
        if c is None:
            return None
        return next(f.text for f in EF.fields(c) if f.name == "value")

    kw = {"stem": "Hero_T_W", "mesh": _RED_MESH, "material": _RED_MAT}
    assert width_val(PF.build(_read, **kw)) is None
    assert width_val(PF.build(_read, width=3.5, **kw)) == "f32 3.5"


def test_parse_boomerang_validates_and_rejects_bad_values():
    assert PF.parse_boomerang(None) is None
    assert PF.parse_boomerang(False) is None
    assert PF.parse_boomerang(0.5) == {"after": 0.5, "speed": 15.0, "catch": 1.0}
    assert PF.parse_boomerang({"after": 0.4, "speed": 22, "catch": 0.75}) == {
        "after": 0.4, "speed": 22.0, "catch": 0.75}
    for bad in (
        True, "fast", [0.5], {}, {"speed": 20}, {"after": 0.5, "extra": 1},
        {"after": True}, {"after": 0.01}, {"after": 61},
        {"after": 0.5, "speed": 0.5}, {"after": 0.5, "speed": 101},
        {"after": 0.5, "catch": 0.1}, {"after": 0.5, "catch": 6.0},
    ):
        with pytest.raises(PF.ProjectileError):
            PF.parse_boomerang(bad)


@needs_corpus
def test_boomerang_wires_kintaro_snap_return_and_catch_despawn():
    """Row 33 (#674): ``boomerang`` clones Kintaro's instant-snap LookAt
    (``value_6 = True``, direction-to-owner accessor ``0x16a2b3f0``) and
    distance-to-owner catch tester wired to ``Event Despawn``."""
    import struct

    kw = {"stem": "Hero_T_Boom", "mesh": _RED_MESH, "material": _RED_MAT, "lifetime": 2.0}
    raw = PF.build(_read, boomerang={"after": 0.45, "speed": 18, "catch": 1.2}, **kw)
    assert b"Hero_Kintaro_Thrown_Axe" not in raw
    ef = EntityFile(raw, "Hero_T_Boom")
    look = ef.component("Kit Return Default Look At")
    assert EF.named(look, "value_6").text == "bool True"
    assert "Kit Return Owner Listener" in EF.named(look, "value_5").text
    buf = ef.objects[look.index - 1]
    owner_guid = ef.component("Kit Return Owner Listener").guid
    pos = bytes(buf).find(owner_guid)
    path_len = struct.unpack_from("<I", buf, pos + 16)[0]
    assert struct.unpack_from("<I", buf, pos + 16 + 4 + path_len + 4)[0] == 0x16A2B3F0

    timer = ef.component("Kit Return Timer")
    assert EF.named(timer, "duration").text == "f32 0.45"
    assert "Kit Return State" in EF.named(timer, "on_end").text
    assert EF.named(ef.component("Kit Return Move"), "value_2").text == "f32 18"
    assert EF.named(ef.component("Kit Return Retrieve Distance"), "value").text == "f32 1.2"
    tester = ef.component("Kit Return Axe Retrieved Tester")
    assert "Event Despawn" in EF.named(tester, "on_true").text

    with pytest.raises(PF.ProjectileError, match="below lifetime"):
        PF.build(_read, boomerang=2.0, **kw)
    with pytest.raises(PF.ProjectileError, match="choose one"):
        PF.build(_read, boomerang=0.5, return_after=0.5, **kw)
