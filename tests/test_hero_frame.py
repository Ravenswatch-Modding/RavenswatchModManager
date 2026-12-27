"""A hero written from scratch (engine/hero_frame.py): the FX frame inherits the
shared base through an alias, and a filled slot is exactly what a shipped hero
writes for it."""

from __future__ import annotations

import pytest

from rsmm.engine import cooked
from rsmm.engine import hero_frame as HF

_GEPPETTO = "Heroes\\Hero_Geppetto\\Hero_Geppetto.entity.ot"


def _read(ref: str):
    from rsmm.engine import corpus
    return corpus.read("EntitySettings/" + ref.replace("\\", "/") + ".EntitySettingsResource.gen")


def _install():
    from rsmm.cli.apply_mods import find_game_dir
    try:
        return find_game_dir()
    except Exception:  # noqa: BLE001 — no install reachable
        return None


def _corpus() -> bool:
    try:
        return _read(HF.HERO_COMMON) is not None
    except Exception:  # noqa: BLE001
        return False


needs_install = pytest.mark.skipif(_install() is None, reason="no game install")
needs_corpus = pytest.mark.skipif(not _corpus(), reason="no hero corpus")



@needs_corpus
def test_fx_frame_inherits_through_one_alias():
    alias, identity = bytes(range(16)), bytes(range(16, 32))
    raw = HF.fx_frame(alias, identity)
    cf = cooked.parse(raw)
    assert cooked.emit(cf) == raw
    names = [c.name for c in cf.classes]
    picker = names.index("AliasPicker")
    # One object, the picker, holding the alias; the trailer lists it as the
    # alias parent after an empty parent list (Hero_Geppetto_FX's shape).
    assert cf.sections[0].payload == bytes.fromhex("01000000") + picker.to_bytes(4, "little")
    assert cf.sections[1].payload == picker.to_bytes(4, "little") + alias
    t = cf.sections[-1].payload
    assert t.endswith(identity + bytes(4) + b"\xff" * 4 + bytes.fromhex("0100000000000000")
                      + bytes(4) + cooked.MARK_END)


@needs_corpus
@needs_install
@pytest.mark.parametrize("slot, fill", [
    ("Deathdoor Anim In", {"clip": "Characters\\Heroes\\Geppetto\\Animations\\"
                                   "Geppetto_Deathdoor_In.fbx", "duration": 1.7166666}),
    ("Portrait Picture", {"texture": ("Ui", "Heroes\\Geppetto\\Portrait_Geppetto_01.png")}),
])
def test_a_filled_slot_is_what_a_shipped_hero_writes(slot, fill):
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine.entity_graph_edit import EntityFile
    ef = EntityFile(HF.main_frame("Heroes\\Hero_Jack\\Hero_Jack_FX.entity.ot",
                                  HF.guid("Jack", "main")), "Hero_Jack")
    HF.fill_slot(ef, HF.common(_read), slot, seed="t", **fill)
    mine = next(c for c in EG.parse(ef.to_bytes(), "Hero_Jack").components if c.name == slot)
    shipped = next(c for c in EG.parse(_read(_GEPPETTO), "Hero_Geppetto").components
                   if c.name == slot)
    assert mine.override.guid == shipped.override.guid
    assert mine.override.path == shipped.override.path
    assert [(f.name, f.text) for f in EF.fields(mine)] == \
        [(f.name, f.text) for f in EF.fields(shipped)]


@needs_corpus
@needs_install
def test_a_slot_is_filled_once_and_only_with_its_own_kind():
    from rsmm.engine.entity_graph_edit import EntityFile
    ef = EntityFile(HF.main_frame("Heroes\\Hero_Jack\\Hero_Jack_FX.entity.ot",
                                  HF.guid("Jack", "main")), "Hero_Jack")
    base = HF.common(_read)
    with pytest.raises(HF.FrameError, match="not an animation"):
        HF.fill_slot(ef, base, "Portrait Picture", clip="x.fbx", seed="t")
    ef = EntityFile(HF.main_frame("Heroes\\Hero_Jack\\Hero_Jack_FX.entity.ot",
                                  HF.guid("Jack", "main")), "Hero_Jack")
    HF.fill_slot(ef, base, "Deathdoor Anim In", clip="x.fbx", seed="t")
    with pytest.raises(HF.FrameError, match="already filled"):
        HF.fill_slot(ef, base, "Deathdoor Anim In", clip="y.fbx", seed="t")
    with pytest.raises(HF.FrameError, match="no slot"):
        HF.fill_slot(ef, base, "Nope", seed="t")


def _hero(scope: str = "Hero_Geppetto"):
    from rsmm.engine.entity_graph_edit import EntityFile
    return EntityFile(HF.main_frame(f"Heroes\\{scope}\\{scope}_FX.entity.ot",
                                    HF.guid(scope, "main")), scope)


def _same(mine, shipped, names):
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    a = {c.name: c for c in EG.parse(mine, "Hero_Geppetto").components}
    b = {c.name: c for c in EG.parse(shipped, "Hero_Geppetto").components}
    for n in names:
        assert [(f.name, f.text) for f in EF.fields(a[n])] == \
            [(f.name, f.text) for f in EF.fields(b[n])], n


@needs_corpus
def test_a_body_gets_one_material_slot_per_submesh():
    """Merlin's mesh has three submeshes. The base slot names two materials, so
    his third drew with none: a dark, unanimated head, coat and arms. The body
    takes as many slots as the mesh has submeshes, the extras on the main
    material, as Merlin's own body is written."""
    from rsmm.engine import entity_fields as EF
    mesh = "Characters\\Heroes\\Merlin\\Merlin_GEO.fbx"
    assert HF.mesh_slots(mesh) == 3
    assert HF.mesh_slots("Characters\\Heroes\\RED\\RED_Human_GEO.fbx") == 2
    ef = _hero("Hero_T")
    HF.fill_body(ef, HF.common(_read, "Character_Common"), mesh=mesh,
                 material="Characters\\Heroes\\Merlin\\Textures\\M_Merlin.mat.ot", seed="t")
    f = {x.name: x.text for x in EF.fields(ef.component("Character Mesh"))}
    assert f["bytes_14"].split()[-4:] == ["03", "00", "00", "00"]
    assert f["value_17"].endswith("Hero_T\\Base\\Character Mesh Material Value")
    ef.to_bytes()


@needs_corpus
@needs_install
def test_body_and_talent_card_are_what_a_shipped_hero_writes():
    """Geppetto's own values through the writers come out as Geppetto's parts."""
    from rsmm.engine import entity_graph as EG
    from rsmm.engine.entity_graph_edit import EntityFile
    ef = _hero()
    HF.fill_body(ef, HF.common(_read, "Character_Common"),
                 mesh="Characters\\Heroes\\Geppetto\\Geppetto_GEO.fbx",
                 material="Dt_SkinnedGreyColor.mat.ot", seed="t")
    HF.add_talent(ef, HF.common(_read), "Dash Deals Damage",
                  bank="Hero_Geppetto_Common~GAM.xls",
                  name_key="Skill_Dash_Deals_Damage_Name",
                  desc_key="Skill_Dash_Deals_Damage_Desc",
                  icon="Heroes\\Geppetto\\Skill Dash Deals Damage.png", seed="t",
                  pool=HF.POOL_STARTER)   # one of Geppetto's starting cards
    out = ef.to_bytes()
    filled = {c.override.guid: (c.override.path.split("]")[0][1:], c.path)
              for c in EG.parse(out, "Hero_Geppetto").components if c.override}
    ef = EntityFile(out, "Hero_Geppetto")
    assert HF.relabel_base_links(ef, filled, "Hero_Geppetto") == 1
    _same(ef.to_bytes(), _read(_GEPPETTO),
          ["Mesh Skeleton", "Character Mesh", "Skill Controller Dash Deals Damage"])


@needs_corpus
@needs_install
def test_a_skin_is_what_a_shipped_skin_is():
    import re

    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    raw = _read("Heroes\\Hero_Geppetto\\Hero_Geppetto_Default.entity.ot")
    alias = cooked.parse(raw).sections[5].payload[4:]
    shipped = EG.parse(raw, "Hero_Geppetto_Default").components
    values = []
    for c in shipped:
        root, path = re.findall(r"'([^']*)'",
                                next(f.text for f in EF.fields(c) if f.name == "value"))
        values.append((c.name, c.group, c.override.guid, c.override.path, root,
                       path.replace("\\\\", "\\")))
    out = HF.skin_frame(alias, bytes(16), values, seed="t")
    assert alias in out
    mine = {c.name: c for c in EG.parse(out, "Hero_Geppetto_Default").components}
    for c in shipped:
        assert mine[c.name].override.path == c.override.path
        assert [(f.name, f.text) for f in EF.fields(mine[c.name])] == \
            [(f.name, f.text) for f in EF.fields(c)]


@needs_corpus
@needs_install
def test_an_ability_is_written_from_data():
    """A button = the base's controller slot -> a state of the hero's own that
    aims, plays its clip, hits at its times and ends (hero_ability)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    ef = _hero("Hero_T")
    ab = HA.Ability.parse("power", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.9, "cooldown": 6, "hits": [{"at": 0.35, "radius": 3.5, "damage": 150}]})
    assert HA.build(ef, HF.common(_read), ab, seed="t") == "State Power Ability"
    out = ef.to_bytes()
    g = {c.name: c for c in EG.parse(out, "Hero_T").components}

    def f(name):
        return {x.name: x.text for x in EF.fields(g[name])}
    ctl = f("Primary Ability Controller")
    assert ctl["ref_2"].endswith("\\State Power Ability") and ctl["value_4"] == "f32 6"
    assert g["Primary Ability Controller"].override.path.startswith("[Ability Controller]") \
        or g["Primary Ability Controller"].override is not None
    state = f("State Power Ability")
    assert "Power Ability Hit 1 Timer" in state["activates"]
    assert "Power Ability End Timer" in state["activates"]
    assert "Power Ability Clip Selector" in state["while_active"]
    # The body goes to the ability, as every shipped ability state does it;
    # without this the clip never took over from walk/idle (frozen pose).
    assert "[Cpnt Value Tester] Hero_Common\\Move\\Move Inertia Activation Tester" \
        in state["activates"]
    # Its timeline is its own, not the dash's: ABILITY_EXIT late in ITS clip,
    # the dash's whoosh and dodge invulnerability pushed past its end.
    import struct

    from rsmm.engine import entity_parts as P
    from rsmm.engine.entity_graph_edit import EntityFile
    e2 = EntityFile(out, "Hero_T")
    names = [x.name for x in e2.cf.classes]
    anim = e2.objects[e2.component("Power Ability Anim").index - 1]
    at = anim.find(P._B + struct.pack("<I", names.index("oCCinematic")))
    n = struct.unpack_from("<I", anim, at + 8)[0]
    starts = {}
    for i in struct.unpack_from(f"<{n}I", anim, at + 12):
        b = bytes(e2.objects[i])
        key = ("exit" if b"ABILITY_EXIT" in b else "intangible" if b"State Intangible" in b
               else "dash sound" if b"Dash Ability FMod Event" in b else "other")
        starts[key] = struct.unpack_from("<f", b, 4)[0]
    assert starts["exit"] == pytest.approx(HA.EXIT_SHARE * 0.9, abs=1e-4)
    assert starts["intangible"] > 0.9 and starts["dash sound"] > 0.9
    assert f("Power Ability Hit 1 Timer")["on_end"].endswith("\\Event Power Ability Hit 1")
    # The circle it searches reads the hit's radius; the donor's held a 3 m of
    # its own, so every all-round hit reached 3 m (played 2026-12-26).
    circle = next(bytes(e2.objects[i]) for i in range(len(e2.objects))
                  if e2._class(i) == "oCEntityGpnAroundPositionTraverserSettings"
                  and b"\\Power Ability Hit 1 Radius" in bytes(e2.objects[i]))
    assert circle.count(b"Power Ability Hit 1 Radius") == 1
    assert f("Power Ability End Timer")["on_end_deactivate"].endswith("\\State Power Ability")
    assert f("Power Ability Hit 1 Radius")["value"] == "f32 3.5"
    assert f("Power Ability Hit 1 Damage")["value_28"] == "f32 1.5"
    assert f("Power Ability Clip")["ref_11"].endswith("\\State Power Ability")
    # Nothing of any hero's: only the shared base and the hero itself.
    import re
    assert set(re.findall(rb"\] (Hero_[A-Za-z_0-9]+)\\", out)) <= {
        b"Hero_Common", b"Hero_Common_Update5", b"Hero_T"}
    with pytest.raises(HA.AbilityError, match="clip"):
        HA.Ability.parse("power", {"cooldown": 1})


@needs_corpus
@needs_install
def test_a_rush_ends_in_a_strike_like_scarlets_wolf_bite():
    """``strike``: the lunge holds the in-range detector (its root motion stops
    at the enemy) and, once an enemy is in reach, an event switches the rush off
    and the strike on; the hits are the strike's. ``intangible`` holds
    Character_Common's State Intangible through both."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    red = "Characters\\Heroes\\RED\\Animations\\Skills\\"
    ab = HA.Ability.parse("power", {
        "clip": red + "RED_Wolf_Pimary_Bite_In.fbx", "intangible": True,
        "strike": {"clip": red + "RED_Wolf_Pimary_Bite_Out.fbx", "after": 0.25},
        "hits": [{"at": 0.23, "radius": 3}]})
    ef = _hero("Hero_T")
    assert HA.build(ef, HF.common(_read), ab, seed="t") == "State Power Ability"
    out = ef.to_bytes()
    g = {c.name: c for c in EG.parse(out, "Hero_T").components}

    def f(name):
        return {x.name: x.text for x in EF.fields(g[name])}
    rush, strike = f("State Power Ability"), f("State Power Ability Strike")
    for st in (rush, strike):
        assert HA.IN_RANGE_DETECTOR in st["while_active"]
        assert "Character_Common\\Base\\State Intangible" in st["while_active"]
    assert "Power Ability Hit 1 Timer" in strike["activates"]
    assert "Power Ability Hit 1 Timer" not in rush["activates"]
    assert "Power Ability Strike Window Timer" in rush["activates"]
    ev = f("Event Power Ability Strike")
    assert g["Event Power Ability Strike"].is_event
    assert "State Power Ability Strike" in ev["activates"]
    assert "State Power Ability\"" in ev["on_enter_deactivate"] or \
        ev["on_enter_deactivate"].count("State Power Ability") >= 2
    tester = g["Power Ability Strike Tester"]
    assert tester.flags == 0x1                              # a trigger, not a read
    assert f("Power Ability Strike Tester")["on_true"].endswith("\\Event Power Ability Strike")
    assert "Power Ability Strike Tester" in f("State Power Ability Strike Window")["while_active"]
    # a lunge that reaches no one ends the rush AND closes the window
    assert f("Power Ability End Timer")["on_end"].endswith("\\Event Power Ability Rush End")
    assert "Strike Window" in f("Event Power Ability Rush End")["on_enter_deactivate"]
    with pytest.raises(HA.AbilityError, match="strike"):
        HA.Ability.parse("power", {"clip": red + "RED_Wolf_Pimary_Bite_In.fbx",
                                   "strike": {"clip": red + "x.fbx"}})   # no hits


@needs_corpus
def test_a_hit_can_stun_knock_back_stagger_and_apply_a_status():
    """A hit's extras land in its damage record: stun / knockback / stagger
    fields (``HIT_FIELDS``) and, for ``status``, a copied shipped debuff whose
    switch is the ability's own state (on only while the button runs)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import entity_graph_edit as GE
    from rsmm.engine import hero_ability as HA
    ef = _hero("Hero_T")
    ab = HA.Ability.parse("power", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.9, "cooldown": 6,
        "hits": [{"at": 0.35, "radius": 3.5, "damage": 150, "stun": 1.5, "knockback": 40,
                  "stagger": 10, "status": "Rooted"}]})
    HA.build(ef, HF.common(_read), ab, seed="t")
    out = ef.to_bytes()
    g = {c.name: c for c in EG.parse(out, "Hero_T").components}
    dmg = {x.name: x.text for x in EF.fields(g["Power Ability Hit 1 Damage"])}
    assert dmg["value_27"] == "f32 1.5"
    assert dmg["value_4"] == "f32 40"
    assert dmg["value_31"] == "f32 10"
    mod = "Skill Power Ability Rooted On Power Ability Hit 1 Damage"
    assert mod in g
    # the damage's debuff list now holds a debuff naming that modifier
    ef2 = GE.EntityFile(out, "Hero_T")
    debuffs = [p for i, p in enumerate(ef2.objects)
               if ef2._class(i) == "oCDtDamageDebuffSettings" and g[mod].guid in p]
    assert debuffs
    with pytest.raises(HA.AbilityError, match="status"):
        HA.parse_hits([{"at": 0.1, "status": "Sleepy"}], "x")
    with pytest.raises(HA.AbilityError, match="stun"):
        HA.parse_hits([{"at": 0.1, "stun": 99}], "x")


@needs_corpus
def test_a_hit_with_negative_knockback_pulls_enemies_in():
    """A negative ``knockback`` is written as-is to the damage record's
    ``value_4``, the field Piper's inverted pushback feeds while Implosive is on."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    ef = _hero("Hero_T")
    ab = HA.Ability.parse("power", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.9, "hits": [{"at": 0.35, "radius": 3.5, "damage": 150, "knockback": -40}]})
    HA.build(ef, HF.common(_read), ab, seed="t")
    g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}
    dmg = {x.name: x.text for x in EF.fields(g["Power Ability Hit 1 Damage"])}
    assert dmg["value_4"] == "f32 -40"
    with pytest.raises(HA.AbilityError, match="knockback"):
        HA.parse_hits([{"at": 0.1, "knockback": -250}], "x")


def _pull_damage(hit: dict) -> dict:
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    ef = _hero("Hero_T")
    ab = HA.Ability.parse("power", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.9, "hits": [{"at": 0.35, "radius": 3.5, "damage": 150, **hit}]})
    HA.build(ef, HF.common(_read), ab, seed="t")
    parts = {x.name: x for x in EG.parse(ef.to_bytes(), "Hero_T").components}
    c = parts["Power Ability Hit 1 Damage"]
    return {f.name: f.text for f in EF.fields(c)}


@needs_corpus
def test_a_hit_can_pull_enemies_to_the_hero():
    """``pull_to = "hero"`` switches the damage record to pull-to-target and reads
    ``pull_target`` from Character_Common's Entity Node, as the tentacle's grapnel
    reads a node; the pull fields default to the tentacle's."""
    dmg = _pull_damage({"pull_to": "hero"})
    assert dmg["bytes_19"].endswith("01 00 00 00")
    assert dmg["value_18"].endswith("<- [Entity 3d Node] Character_Common\\Base\\Entity Node")
    assert [dmg[k].split(" <-")[0] for k in
            ("value_17", "value_20", "value_21", "value_22", "value_23", "value_24",
             "value_25")] == ["f32 10", "f32 50", "f32 0.6", "f32 100", "f32 2", "bool True",
                              "f32 150"]
    dmg = _pull_damage({"pull_to": "hero", "pull_speed": 60, "pull_duration": 1,
                        "pull_acceleration": 200})
    assert [dmg[k] for k in ("value_20", "value_21", "value_22")] == ["f32 60", "f32 1",
                                                                      "f32 200"]


@needs_corpus
def test_a_hit_without_pull_to_keeps_the_base_damage_record():
    """No ``pull_to``: the record keeps the base's displacement mode and
    ``pull_target``, and links no Entity Node."""
    plain = _pull_damage({})
    assert plain["bytes_19"].endswith("00 00 00 00")
    assert "Entity Node" not in plain["value_18"]
    assert _pull_damage({"knockback": 40})["bytes_19"] == plain["bytes_19"]


def test_pull_to_is_checked():
    from rsmm.engine import hero_ability as HA
    for bad, word in (({"pull_to": "center"}, "pull_to"),
                      ({"pull_to": "hero", "knockback": 10}, "knockback"),
                      ({"pull_to": "hero", "while_values": {
                          "when": {"during": "POWER"}, "knockback": 5}}, "knockback"),
                      ({"pull_to": "hero", "pushback_duration": 0.2}, "pushback_duration"),
                      ({"pull_to": "hero", "full_force_distance": 0}, "full_force_distance"),
                      ({"pull_to": "hero", "pull_speed": 5}, "pull_speed"),
                      ({"pull_to": "hero", "pull_duration": 2}, "pull_duration"),
                      ({"pull_to": "hero", "pull_acceleration": 0}, "pull_acceleration"),
                      ({"pull_speed": 50}, "pull_speed")):
        with pytest.raises(HA.AbilityError, match=word):
            HA.parse_hits([{"at": 0.1, **bad}], "x")
    assert HA.parse_hits([{"at": 0.1, "pull_to": "hero", "knockback": 0}], "x")[0].pull_to == "hero"
    assert HA.parse_hits([{"at": 0.1, "knockback": -40}], "x")[0].pull_to == ""


_KINTARO_CLIP = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx"


def _two_buttons(power_hit: dict):
    from rsmm.engine import hero_ability as HA
    ef = _hero("Hero_T")
    for slot, hit in (("power", power_hit), ("special", {"at": 0.3})):
        ab = HA.Ability.parse(slot, {"clip": _KINTARO_CLIP, "duration": 0.9, "hits": [hit]})
        HA.build(ef, HF.common(_read), ab, seed="t")
    return ef


@needs_corpus
def test_a_hit_value_can_change_while_another_buttons_state_is_on():
    """A hit's ``while_values`` write Piper's Defensive pushback shape
    ("Defensive Ability Pushback Selector"): ``[state on -> the while number],
    [True -> the plain number]``, read by the damage record's own field."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    ef = _two_buttons({"at": 0.3, "damage": 100, "knockback": 10,
                       "while_values": {"when": {"state": "State Special Ability"},
                                        "knockback": -10, "damage": 200, "stun": 2}})
    HA.resolve_conditions(ef)
    g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}

    def f(name):
        return {x.name: x.text for x in EF.fields(g[name])}
    dmg = f("Power Ability Hit 1 Damage")
    for fld, sel in (("value_4", "Knockback"), ("value_27", "Stun"),
                     ("value_28", "Damage Multiplier")):
        assert dmg[fld].endswith(f"Power Ability Hit 1 {sel} Selector")
    pre = "Power Ability Hit 1"
    assert f(f"{pre} Knockback While Value")["value"] == "f32 -10"
    assert f(f"{pre} Damage Multiplier While Value")["value"] == "f32 2"
    entries = f(f"{pre} Knockback Selector")["entries"]
    assert "[State] Hero_T\\Ability Special\\State Special Ability" in entries
    assert entries.endswith("bool True  f32 10")          # the plain number otherwise
    assert f(f"{pre} Damage Multiplier Selector")["entries"].endswith("bool True  f32 1")
    assert f(f"{pre} Stun Selector")["entries"].endswith("bool True  f32 0")


@needs_corpus
def test_a_hit_without_while_values_builds_the_same_bytes():
    from rsmm.engine import hero_ability as HA
    ef = _two_buttons({"at": 0.3, "damage": 100, "knockback": 10})
    before = ef.to_bytes()
    HA.resolve_conditions(ef)
    assert ef.to_bytes() == before
    assert b"Selector" in before                        # the base's own, no hit's
    assert b"Hit 1 Knockback Selector" not in before


@needs_corpus
def test_an_unknown_while_state_is_refused_with_the_valid_names():
    from rsmm.engine import hero_ability as HA
    ef = _two_buttons({"at": 0.3, "while_values": {"when": {"state": "State Nope"}, "stun": 1}})
    with pytest.raises(HA.AbilityError, match="State Nope") as e:
        HA.resolve_conditions(ef)
    assert "State Special Ability" in str(e.value)
    assert "Event Power Ability Hit 1" not in str(e.value)    # one-frame events cannot be read


def test_while_values_keep_the_ranges_of_their_plain_keys():
    from rsmm.engine import hero_ability as HA
    when = {"when": {"state": "State Special Ability"}}
    hit = HA.parse_hits([{"at": 0.1, "while_values": {
        **when, "knockback": -200, "stun": 10, "damage": 0}}], "x")[0]
    assert hit.while_when == {"state": "State Special Ability"}
    assert hit.while_values == {"knockback": -200.0, "stun": 10.0, "damage": 0.0}
    for bad in ({"knockback": -201}, {"stun": 11}, {"stagger": 101}, {"damage": float("inf")},
                {"radius": 3}, {}):
        with pytest.raises(HA.AbilityError, match="while_"):
            HA.parse_hits([{"at": 0.1, "while_values": {**when, **bad}}], "x")
    with pytest.raises(HA.AbilityError, match="while_values is"):
        HA.parse_hits([{"at": 0.1, "while_values": {"stun": 1}}], "x")
    # a button's hit has no talent to run what the others need
    for when in ({"near": {"enemies": 2}}, {"health": {"below": 0.5}}, {"status": "Haste"},
                 {"during": "POWER", "status": "Strength"}):
        with pytest.raises(HA.AbilityError, match="takes one condition here"):
            HA.parse_hits([{"at": 0.1, "while_values": {"when": when, "stun": 1}}], "x")


@needs_corpus
def test_build_hero_writes_a_conditional_value_after_every_button():
    """A hit may name a button built after it; a name no button has is a build
    error that lists the valid ones."""
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA

    def build(state):
        abilities = [HA.Ability.parse(slot, {"clip": _KINTARO_CLIP, "duration": 0.9, "hits": [h]})
                     for slot, h in (("power", {"at": 0.3, "while_values": {
                         "when": {"state": state}, "knockback": -25}}),
                                     ("special", {"at": 0.3}))]
        return HF.build_hero(
            _read, scope="Hero_T", fx_ref="Heroes\\Hero_T\\Hero_T_FX.entity.ot",
            common_alias=bytes(range(16)),
            mesh="Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            material="Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            slots={}, talents=[], abilities=abilities, seed="t")[0]
    names = {c.name for c in EG.parse(build("State Special Ability"), "Hero_T").components}
    assert "Power Ability Hit 1 Knockback Selector" in names
    with pytest.raises(HF.FrameError, match="State Special Ability"):
        build("State Nope")


@needs_corpus
def test_a_hit_sets_the_push_direction_falloff_and_duration_even_at_zero():
    """The four push keys write value_6, value_7, value_8 and value_5 whenever
    given (0 included); a hit that omits them leaves the donor's 0 and builds the
    same bytes as before."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA

    def damage(hit):
        ef = _hero("Hero_T")
        ab = HA.Ability.parse("power", {
            "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
            "duration": 0.9, "hits": [hit]})
        HA.build(ef, HF.common(_read), ab, seed="t")
        g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}
        return ef.to_bytes(), {x.name: x.text for x in EF.fields(g["Power Ability Hit 1 Damage"])}

    plain = {"at": 0.35, "radius": 3.5, "damage": 150}
    base_bytes, base = damage(plain)
    assert [base[k] for k in ("value_5", "value_6", "value_7", "value_8")] == ["f32 0"] * 4
    omitted_bytes, _ = damage(dict(plain))
    assert omitted_bytes == base_bytes
    _, given = damage({**plain, "pushback_direction_mix": 1, "full_force_distance": 1.5,
                       "zero_force_distance": 6, "pushback_duration": 0.2})
    assert given["value_6"] == "f32 1"
    assert given["value_7"] == "f32 1.5"
    assert given["value_8"] == "f32 6"
    assert given["value_5"] == "f32 0.2"
    _, neg = damage({**plain, "pushback_direction_mix": -1})
    assert neg["value_6"] == "f32 -1"
    _, zero = damage({**plain, "pushback_direction_mix": 0, "pushback_duration": 0})
    assert zero["value_6"] == "f32 0" and zero["value_5"] == "f32 0"


def test_a_hit_push_key_outside_its_range_is_refused():
    from rsmm.engine import hero_ability as HA
    for key, bad in (("pushback_direction_mix", 1.5), ("pushback_direction_mix", -2),
                     ("full_force_distance", -1), ("zero_force_distance", 31),
                     ("pushback_duration", 1.5), ("pushback_duration", True)):
        with pytest.raises(HA.AbilityError, match=key):
            HA.parse_hits([{"at": 0.1, key: bad}], "x")
    assert HA.parse_hits([{"at": 0.1}], "x")[0].push == {}
    assert HA.parse_hits([{"at": 0.1, "pushback_duration": 0}], "x")[0].push == {
        "pushback_duration": 0.0}


@needs_corpus
def test_a_hit_bleeds_for_a_damage_of_its_own():
    """#626: ``bleed = 30`` on a button hit is a Bleed whose amount reads the
    hero's Level Damage x 0.3 and that lasts 5 s. The hit is the hero's own, so
    the hero's Remote Damage Owner (Character_Common) deals it."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    ef = _hero("Hero_T")
    ab = HA.Ability.parse("power", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.9, "hits": [{"at": 0.35, "damage": 150, "bleed": 30}]})
    HA.build(ef, HF.common(_read), ab, seed="t")
    g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}
    mod = "Skill Power Ability Bleed On Power Ability Hit 1 Damage"
    f = {x.name: x.text for x in EF.fields(g[mod])}
    assert f"{mod} Level Scaled" in f["amount"]
    assert f["duration"].startswith("f32 5")
    for bad, match in (({"bleed": 30, "status": "Rooted"}, "either bleed"),
                       ({"status": "Rooted", "status_damage": 30}, "damage over time"),
                       ({"status": "Bleed", "status_duration": 3}, "needs status_damage"),
                       ({"bleed": 0}, "0..5000")):
        with pytest.raises(HA.AbilityError, match=match):
            HA.parse_hits([{"at": 0, **bad}], "x")
    hit, = HA.parse_hits([{"at": 0, "status": "Poison", "status_damage": 20,
                           "status_duration": 4}], "x")
    assert (hit.status, hit.status_damage, hit.status_duration) == ("Poison", 20.0, 4.0)


@needs_corpus
def test_a_duration_past_the_clip_keeps_the_button_on():
    """#523: a 0.2 s jump clip with ``duration = 1.3``. The clip ending the
    state cut the button at 0.2 s, so later hits' statuses found their switch
    off. Past its clip, only the end timer ends the state; a button that lasts
    its clip is still ended by it."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    jump = "Characters\\Heroes\\Carmilla\\Animation\\Carmilla_Special_JumpToTarget.fbx"
    assert HF.clip_length(jump) < 1.3

    def ends(spec):
        ef = _hero("Hero_T")
        HA.build(ef, HF.common(_read), HA.Ability.parse("power", spec), seed="t")
        g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}
        f = {x.name: x.text for x in EF.fields(g["Power Ability Clip"])}
        timer = {x.name: x.text for x in EF.fields(g["Power Ability End Timer"])}
        assert timer["on_end_deactivate"].endswith("\\State Power Ability")
        return f["ref_11"]

    hits = [{"at": 0.42, "radius": 4, "damage": 100, "status": "Bleed"}]
    assert ends({"clip": jump, "duration": 1.3, "cooldown": 5, "hits": hits}) == "(none)"
    assert ends({"clip": jump, "cooldown": 5}).endswith("\\State Power Ability")


@needs_corpus
def test_a_hit_can_apply_a_status_of_a_mods_own():
    """A hit's ``status`` takes a custom ``"<mod id>:<Name>"`` (#541): a copy of
    the Marked donor with the key's id, its own duration and amount."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    from rsmm.engine import named_id
    ef = _hero("Hero_T")
    ab = HA.Ability.parse("power", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.9, "cooldown": 6,
        "hits": [{"at": 0.3, "radius": 4, "damage": 100, "status": "mymod:Marked",
                  "status_duration": 4, "status_amount": 0.25}]})
    HA.build(ef, HF.common(_read), ab, seed="t")
    name = "Skill Power Ability Marked On Power Ability Hit 1 Damage"
    g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}
    mod = {x.name: x.text for x in EF.fields(g[name])}
    assert mod["duration"] == "f32 4"
    assert mod["amount"] == "f32 0.25"
    assert ef.get_value(name, "modifier_id") == named_id.of("mymod:Marked")
    # shipped Marked takes a duration too, the others none
    assert HA.parse_hits([{"at": 0, "status": "Marked", "status_duration": 3}], "x")
    for bad, match in (({"status": "mymod:Marked"}, "status_duration"),
                       ({"status": "Rooted", "status_duration": 3}, "status_duration"),
                       ({"status": "Rooted", "status_amount": 1}, "status_amount"),
                       ({"status": ":Marked", "status_duration": 3}, "mod id"),
                       ({"status": "mymod:M", "status_duration": 500}, "0..120")):
        with pytest.raises(HA.AbilityError, match=match):
            HA.parse_hits([{"at": 0, **bad}], "x")


@needs_corpus
def test_a_hit_fills_a_resource_of_the_heros_own():
    """``frame.resources`` + a hit's ``gain`` (#542): each enemy the hit reaches
    runs its impact event, which picks the hit's amount in the gain selector
    and runs ``Event <R> Gain``: Current = min(Max, Current + amount)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    from rsmm.engine import hero_resource as HR
    ef = _hero("Hero_T")
    HR.add(ef, "Energy", 30, seed="t")
    ab = HA.Ability.parse("power", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.9, "cooldown": 6,
        "hits": [{"at": 0.3, "radius": 4, "damage": 100, "gain": {"Energy": 2}},
                 {"at": 0.6, "radius": 4, "damage": 100}]})
    HA.build(ef, HF.common(_read), ab, seed="t")
    g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}

    def f(name):
        return {x.name: x for x in EF.fields(g[name])}
    imp = f("Event Power Ability Hit 1 Character Impact")["activates"]
    assert any(it.text.endswith("\\Event Energy Gain") for it in imp.items)
    assert not any("Energy" in it.text
                   for it in f("Event Power Ability Hit 2 Character Impact")["activates"].items)
    entries = f("Energy Gain Selector")["entries"].items
    assert len(entries) == 2                         # this hit's amount, else 0
    assert "f32 2" in entries[0].text and "Hit 1 Character Impact" in entries[0].text
    gain = [it.text.rsplit("\\", 1)[-1] for it in f("Event Energy Gain")["activates"].items]
    assert gain == ["Energy Gain Selector", "Energy Gain Sum", "Energy Gain Store",
                    "Energy Current"]
    assert g["Energy Current"].flags == HR.SNAPSHOT and g["Energy Ratio"].flags == HR.LIVE
    assert ef.get_value("Energy Max", "value") == 30
    with pytest.raises(HA.AbilityError, match="no resource 'Rage'"):
        HA.build(_hero("Hero_T"), HF.common(_read), HA.Ability.parse("power", {
            "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
            "duration": 0.9, "hits": [{"at": 0.3, "gain": {"Rage": 1}}]}), seed="t")
    with pytest.raises(HA.AbilityError, match="gain"):
        HA.parse_hits([{"at": 0, "gain": {"Energy": -1}}], "x")
    with pytest.raises(HR.ResourceError, match="max"):
        HR.parse({"Energy": {"max": 0}})
    with pytest.raises(HR.ResourceError, match="one per hero"):
        HR.parse({"A": {"max": 1}, "B": {"max": 1}})


_POWER = {"clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
          "duration": 0.9, "cooldown": 6, "hits": [{"at": 0.3, "radius": 4}]}


def test_a_button_cost_is_checked_when_parsed():
    """``cost`` (#622): a table of resource -> amount above 0; the error names
    the key. Combos, passives and the dash cannot carry one."""
    from rsmm.engine import hero_ability as HA
    from rsmm.engine import hero_resource as HR
    assert HA.Ability.parse("power", {**_POWER, "cost": {"Energy": 10}}).cost == {"Energy": 10.0}
    assert HA.Ability.parse("power", _POWER).cost == {}
    for bad in (0, -1, True, "5", float("nan"), 10001):
        with pytest.raises(HA.AbilityError, match="cost.Energy"):
            HA.Ability.parse("power", {**_POWER, "cost": {"Energy": bad}})
    with pytest.raises(HA.AbilityError, match="cost is a table"):
        HA.Ability.parse("power", {**_POWER, "cost": [5]})
    with pytest.raises(HA.AbilityError, match="single-state"):
        HA.Ability.parse("dash", {**_POWER, "cost": {"Energy": 1}})
    with pytest.raises(HA.AbilityError, match="single-state"):
        HA.Ability.parse("power", {"passive": True, "cost": {"Energy": 1}})
    assert "cost" in HA.ABILITY_KEYS and HR.COST_HOOKS["power"].startswith("Child Enable")


@needs_corpus
def test_a_button_cost_gates_and_spends_the_gauge():
    """The hero's override of the button's enable hook holds a test that
    ``<R> Current`` >= the cost; the button's state runs ``Event <button> Spend``,
    which sets Current to max(Current - cost, 0); the file serializes."""
    import struct

    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    from rsmm.engine import hero_resource as HR
    from rsmm.engine.entity_graph_edit import EntityFile
    ef = _hero("Hero_T")
    HR.add(ef, "Energy", 30, seed="t")
    HA.build(ef, HF.common(_read), HA.Ability.parse("power", {**_POWER, "cost": {"Energy": 10}}),
             seed="t")
    raw = ef.to_bytes()
    g = {c.name: c for c in EG.parse(raw, "Hero_T").components}

    def f(name):
        return {x.name: x for x in EF.fields(g[name])}
    names = lambda comp, fld: [it.text.rsplit("\\", 1)[-1] for it in f(comp)[fld].items]  # noqa: E731
    assert "Event Power Ability Spend" in names("State Power Ability", "activates")
    assert names("Event Power Ability Spend", "activates") == [
        "Power Ability Energy Cost Difference", "Power Ability Energy Cost Store",
        "Energy Current"]
    assert g["Power Ability Energy Cost Difference"].flags == HR.SNAPSHOT
    assert g["Power Ability Energy Cost Store"].flags == HR.SNAPSHOT
    sel = f("Energy Current Selector")["entries"].items
    assert len(sel) == 2 and "Event Power Ability Spend" in sel[0].text \
        and "Cost Store" in sel[0].text and "Event Energy Gain" in sel[1].text
    # the hook: an override of Hero_Common's, its combiner now holding every
    # one of two tests, the second a float test with operator >= and the cost
    assert g[HR.COST_HOOKS["power"]].override is not None
    back = EntityFile(raw, "Hero_T")
    p = bytes(back.objects[back.component(HR.COST_HOOKS["power"]).index - 1])
    mark = b"\x11\x11\xbb\xaa" + struct.pack("<I", back._class_index("oCCombinerCpntTestSettings"))
    at = p.find(mark) + len(mark)
    assert p[at:at + 2] == b"\x00\x01" and struct.unpack_from("<I", p, at + 2)[0] == 2
    first, mine = struct.unpack_from("<2I", p, at + 6)
    # The wiring check pins a sub-object by its neighbours in the owner's id
    # list, so the test must follow the copied hook's own (a real emit hit
    # "sub-object #512 has 214 possible owners" when it came first).
    assert mine == first + 1
    from rsmm.engine import entity_check as EC
    assert [i for i in EC._ownership(back, None) if i.error] == []
    test = bytes(back.objects[mine])
    assert struct.unpack_from("<I", test)[0] == back._class_index("oCEntityCpntFloatTestSettings")
    assert struct.unpack_from("<I", test, len(test) - 4)[0] == HR._AT_LEAST
    assert struct.pack("<f", 10.0) in test
    # a cost no gauge could pay, and a gauge nobody declared
    small = _hero("Hero_T")
    HR.add(small, "Energy", 30, seed="t")
    with pytest.raises(HA.AbilityError, match="more than the resource's max"):
        HA.build(small, HF.common(_read), HA.Ability.parse(
            "special", {**_POWER, "cost": {"Energy": 31}}), seed="t")
    with pytest.raises(HA.AbilityError, match="no resource 'Rage'"):
        HA.build(_hero("Hero_T"), HF.common(_read), HA.Ability.parse(
            "power", {**_POWER, "cost": {"Rage": 1}}), seed="t")


@needs_corpus
def test_a_hit_counts_as_its_buttons_damage():
    """Per-ability stats key on the damage record's type (value_35): a button's
    hits carry its ability's, not the donor explosion's -1 (none)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    for slot, want in (("attack", 0), ("special", 2), ("trait", 4), ("ultimate2", 5)):
        ef = _hero("Hero_T")
        ab = HA.Ability.parse(slot, {
            "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
            "duration": 0.9, "hits": [{"at": 0.3}]})
        HA.build(ef, HF.common(_read), ab, seed="t")
        g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}
        word = slot.title()
        dmg = {x.name: x.text for x in EF.fields(g[f"{word} Ability Hit 1 Damage"])}
        assert dmg["value_35"] == f"int {want}", slot


@needs_corpus
def test_a_talent_card_is_dealt_at_level_up():
    """A talent controller's ``bytes_4`` is its offer pool: 1 = the level-up
    pool, as on every ordinary shipped talent; 0 = the starting pick. All-0 cards
    gave an empty level-up pick in game; none in 0, an empty starting pick."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    ef = _hero("Hero_T")
    hc = HF.common(_read)
    HF.add_talent(ef, hc, "Attack Sharp", bank="B", name_key="n", desc_key="d", icon="", seed="t")
    HF.add_talent(ef, hc, "Attack Quest", bank="B", name_key="n", desc_key="d", icon="",
                  seed="t", pool=HF.POOL_STARTER)
    g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}

    def pool(n):
        return next(f.text for f in EF.fields(g[f"Skill Controller {n}"]) if f.name == "bytes_4")
    assert pool("Attack Sharp") == "01 00 00 00"
    assert pool("Attack Quest") == "00 00 00 00"


@needs_corpus
def test_a_projectile_of_the_heros_own_wears_its_own_look():
    """attack_build.projectile_entity: the generic hero projectile with the
    mod's mesh, material, trail, impact and lifetime (no base hero needed)."""
    import re

    from rsmm.engine import attack_build as AB
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    raw = AB.projectile_entity(
        {"model": "bean.glb", "albedo": "bean.png", "lifetime": 0.6,
         "trail": "Settings\\Heroes\\Hero_Kintaro_FX\\Kintaro_Skill_Forest_Spirit_Trail.vfx.ot"},
        stem="Hero_T_Bean", tag="T_Bean", what="projectiles.Bean",
        mesh=lambda *a: "Characters\\Heroes\\T\\T_Bean_GEO.fbx",
        material=lambda *a: "Characters\\Heroes\\T\\Textures\\M_T_Bean.mat.ot")
    names = {m.decode() for m in re.findall(rb"[ -~]+?\.(?:fbx|mat\.ot|vfx\.ot)", raw)}
    assert "Characters\\Heroes\\T\\T_Bean_GEO.fbx" in names
    assert "Characters\\Heroes\\T\\Textures\\M_T_Bean.mat.ot" in names
    assert "Settings\\Heroes\\Hero_Kintaro_FX\\Kintaro_Skill_Forest_Spirit_Trail.vfx.ot" in names
    assert AB.TEMPLATE_MESH not in names and AB.TEMPLATE_MAT not in names
    g = EG.parse(raw)
    life = next(c for c in g.components if c.name == "Lifetime Duration")
    assert next(f.text for f in EF.fields(life) if f.name == "value") == "f32 0.6"
    with pytest.raises(AB.AttackError, match="model"):
        AB.projectile_entity({}, stem="x", tag="x", what="x", mesh=None, material=None)


def test_kit_forward_is_checked():
    from rsmm.engine import hero_kit as HK
    assert HK.timeline([{"hit": {"radius": 3}, "forward": 2.5}])[0][1]["forward"] == 2.5
    with pytest.raises(HK.KitError, match="forward"):
        HK.timeline([{"hit": {"radius": 3}, "forward": 99}])


@needs_corpus
def test_a_talent_controller_starts_active_like_a_shipped_one():
    """Only ultimate upgrades start inactive; a talent copied from one must not,
    or it never registers in the offer pools (empty pick, compendium crash)."""
    from rsmm.engine import talent_add_stat as TA
    ef = _hero("Hero_T")
    HF.add_talent(ef, HF.common(_read), "Attack Sharp", bank="B", name_key="n", desc_key="d",
                  icon="", seed="t")
    assert TA._flags_of(ef, "Skill Controller Attack Sharp") == 0x1000101   # = Kintaro's talents


@needs_corpus
def test_an_attack_slot_is_switched_like_a_shipped_basic_attack():
    """A state-driven attack is interruptible and takes the basic-attack input,
    as Carmilla's and Melusine's are (the base's empty slot has both the other
    way: the hero could not attack). Its cooldown is the manifest's: those two
    have 0 because their state paces them, and a from-scratch hero's at 0
    could be spammed every frame (playtest 2026-11-08)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    ef = _hero("Hero_T")
    ab = HA.Ability.parse("attack", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.6, "cooldown": 0.1, "hits": [{"at": 0.3}]})
    HA.build(ef, HF.common(_read), ab, seed="t")
    g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}
    ctl = {x.name: x.text for x in EF.fields(g["Basic Attack Controller"])}
    assert (ctl["value_4"], ctl["value_8"], ctl["value_11"], ctl["value_14"]) == \
        ("f32 0.1", "bool True", "bool False", "bool True")


@needs_corpus
def test_a_hit_wears_its_own_look():
    """`fx` swaps the donor explosion's look (Red's bomb) in that hit's own
    effect copies only; another hit keeps the default."""
    import re

    from rsmm.engine import hero_ability as HA
    ef = _hero("Hero_T")
    vfx = "Settings\\Heroes\\Hero_Kintaro_FX\\Kintaro_Axe_impact_01.vfx.ot"
    ab = HA.Ability.parse("power", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.9, "hits": [{"at": 0.2, "fx": vfx}, {"at": 0.5}]})
    HA.build(ef, HF.common(_read), ab, seed="t")
    names = [m.decode() for m in re.findall(rb"[ -~]+?\.vfx\.ot", ef.to_bytes())]
    assert names.count(vfx) == 1 and names.count(HA.DONOR_FX) == 1
    with pytest.raises(HA.AbilityError, match="fx"):
        HA.parse_hits([{"at": 0.1, "fx": "fire.png"}], "x")


@needs_corpus
def test_hits_do_not_shake_unless_asked_and_a_button_shows_its_range():
    """Every hit shook the camera (the donor explosion's shake); now none does
    unless `shake` says so. `indicator` adds Red's warning disc, sized, placed
    ahead and tinted, shown while the button's state runs."""
    import re

    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    ef = _hero("Hero_T")
    ab = HA.Ability.parse("power", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.9, "hits": [{"at": 0.2}, {"at": 0.5, "shake": "light"}],
        "indicator": {"radius": 3.5, "forward": 2.5, "color": [0.5, 0.9, 0.3, 1]}})
    HA.build(ef, HF.common(_read), ab, seed="t")
    out = ef.to_bytes()
    from rsmm.engine import projectile_frame as PF
    played = []                          # each hit's Fx part: the effects it plays
    for c in ef.graph().components:
        if c.cls == "oCEntityCpntFxSettings" and c.name.endswith(" Fx"):
            played.append(sorted(m.decode() for i in PF._fx_ids(ef, c.name)
                                 for m in re.findall(rb"[ -~]+?\.vfx\.ot", ef.objects[i])))
    shakes = [[n for n in p if "Camera_Shake" in n] for p in played]
    assert sorted(shakes) == [[], [HA.SHAKES["light"]]]
    assert not any("Kintaro" in n for p in played for n in p)
    g = {c.name: c for c in EG.parse(out, "Hero_T").components}
    disc = {f.name: f.text for f in EF.fields(g["Power Ability Indicator"])}
    assert disc["obj_3"].count("Power Ability Indicator Size") == 2 and "f32 2.5" in disc["obj_4"]
    assert "Kintaro" not in disc["obj_3"] + disc["obj_4"] and disc["value_10"] == "f32 3.5"
    size = {f.name: f.text for f in EF.fields(g["Power Ability Indicator Size"])}
    assert size["value"] == "f32 7"
    # its colour is its own recoloured copy of the ring's material: the
    # material's u_color, not value_7, decides it (a red ring drew teal)
    assert disc["value_15"] == "resource 'FX' 'Materials\\\\Hero_T_Indicator_80e64c.mat.ot'"
    from rsmm.sdk.kinds import heros as K
    put, art = {}, []
    assert K._indicator_materials([out], put.__setitem__, art, set())
    (rel, mat), = put.items()
    assert rel.endswith("Hero_T_Indicator_80e64c.mat.ot.Material.gen")
    assert art == ["FX|Materials\\Hero_T_Indicator_80e64c.mat.ot|oCMaterial"]
    import struct
    at = mat.find(struct.pack("<I", 7) + b"u_color") + 4 + 7 + 4
    r, gr, b = struct.unpack_from("<3f", mat, at)
    assert gr > r > b                                       # green-dominant, as asked
    assert "Power Ability Indicator" in {f.name: f.text for f in
                                         EF.fields(g["State Power Ability"])}["while_active"]
    with pytest.raises(HA.AbilityError, match="shake"):
        HA.parse_hits([{"at": 0.1, "shake": "huge"}], "x")


@needs_corpus
def test_screen_looks_and_slow_motion_play_on_press_and_on_impact():
    """`screen` links the button's state (or a hit's event) to Hero_Common's own
    cinematic of that look, switched off first so it restarts; `slow_motion`
    is a copy of the death's TimeScale event with its three floats set."""
    import struct

    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    ef = _hero("Hero_T")
    ab = HA.Ability.parse("power", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.9, "screen": "level_up",
        "hits": [{"at": 0.2, "slow_motion": {"scale": 0.2, "ramp": 0.3}, "screen": "hit"}]})
    HA.build(ef, HF.common(_read), ab, seed="t")
    g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}

    def f(n):
        return {x.name: x.text for x in EF.fields(g[n])}
    state, hit = f("State Power Ability"), f("Event Power Ability Hit 1")
    for part, look in ((state, "Level Up"), (hit, "Hit Vignetting")):
        cine = f"Hero_Common\\Render Settings\\{look} Render Settings Cinematic"
        assert cine in part["activates"] and cine in part["on_enter_deactivate"]
    assert "Power Ability Hit 1 Slow Motion" in hit["activates"]
    slow = f("Power Ability Hit 1 Slow Motion")["bytes_1"]
    assert struct.unpack("<3f", bytes.fromhex(slow.replace(" ", ""))) == \
        pytest.approx((0.2, 0.1, 0.3))
    assert "Slow Motion" not in state["activates"]
    with pytest.raises(HA.AbilityError, match="screen"):
        HA.parse_hits([{"at": 0.1, "screen": "rainbow"}], "x")
    with pytest.raises(HA.AbilityError, match="slow_motion"):
        HA.parse_hits([{"at": 0.1, "slow_motion": {"scale": 0}}], "x")


@needs_corpus
def test_ultimate_cards_and_hand_weapon_are_the_heros_own():
    """The six ultimate cards are overrides of Hero_Common's (as Kintaro's are),
    with the hero's text (power cards: through their name format too) and an
    upgrade's own state; the hand weapon is a shipped hero's override hung on
    the shared Character Mesh at the donor's bone."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine.entity_graph_edit import EntityFile
    ef = _hero("Hero_T")
    hc, cc = HF.common(_read), HF.common(_read, "Character_Common")
    for n in HF.ULTIMATES:
        HF.fill_ultimate(ef, hc, n, bank="B", name_key=f"{n}_N", desc_key=f"{n}_D", seed="t")
    kin = EntityFile(_read("Heroes\\Hero_Kintaro\\Hero_Kintaro.entity.ot"), "Hero_Kintaro")
    HF.add_weapon(ef, kin, cc, seed="t")
    g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}

    def f(n):
        return {x.name: x.text for x in EF.fields(g[n])}
    for n in HF.ULTIMATES:
        assert g[f"Skill Controller {n}"].override is not None
        assert f"'{n}_D'" in f(f"Skill String Desc {n}")["value_2"]
    upgrade = f("Skill Controller Ultimate 1 Upgrade 1")
    assert upgrade["ref_3"].endswith("\\Skill Ultimate 1 Upgrade 1")
    assert "'Ultimate Power 1_N'" in f("Skill String Name Ultimate Power 1")["value_2"]
    w = f(HF.WEAPON_SLOT)
    assert w["obj_2"].startswith("<- [3d graphic object] Character_Common\\Base\\Character Mesh")
    assert "'DEF.Weapon.R'" in w["obj_2"] and b"Kintaro_Axe_GEO.fbx" in g[HF.WEAPON_SLOT].body
    with pytest.raises(HF.FrameError, match="one of"):
        HF.fill_ultimate(ef, hc, "Ultimate 3", bank="B", name_key="n", desc_key="d")


@needs_corpus
def test_a_hand_weapon_links_nothing_of_its_donor():
    """A donor lends only the hand-weapon layout. Aladdin's sword links his own
    material Value (named "Weapon Mesh Material Value", not Kintaro's name)
    and his own "Weapons Emissive" shader params; left as they were, those are
    links into a file the hero never loads and the weapon draws nothing."""
    import re

    from rsmm.engine.entity_graph_edit import EntityFile
    ef = _hero("Hero_T")
    cc = HF.common(_read, "Character_Common")
    ala = EntityFile(_read("Heroes\\Hero_Aladdin\\Hero_Aladdin.entity.ot"), "Hero_Aladdin")
    HF.add_weapon(ef, ala, cc, mesh="Characters\\Heroes\\T\\T_Weapon_GEO.fbx",
                  material="Characters\\Heroes\\T\\Textures\\M_T_Weapon.mat.ot", seed="t")
    out = ef.to_bytes()
    assert not re.findall(rb"\] Hero_Aladdin\\", out)
    assert b"T_Weapon_GEO.fbx" in out and b"M_T_Weapon.mat.ot" in out


@needs_corpus
@pytest.mark.parametrize("hero", ["Geppetto", "Juliet", "SunWukong"])
def test_every_hand_weapon_is_lent(hero):
    """Geppetto's weapon hangs off the skeleton with no body-mesh link; Juliet's
    and Wukong's link tints of their own ("WPN Emissive Mul", "Staff Fresnel")
    that no shared base has: dropped, never a link into the donor's file."""
    import re

    from rsmm.engine.entity_graph_edit import EntityFile
    ef = _hero("Hero_T")
    cc = HF.common(_read, "Character_Common")
    donor = EntityFile(_read(f"Heroes\\Hero_{hero}\\Hero_{hero}.entity.ot"), f"Hero_{hero}")
    HF.add_weapon(ef, donor, cc, seed="t")
    assert not re.findall(rb"\] Hero_" + hero.encode() + rb"\\", ef.to_bytes())


@needs_corpus
def test_romeos_hand_weapon_is_lent():
    """Romeo's weapon links his body mesh by label with a NULL guid, beside two
    unset pickers (null guid, no label): re-pointing that link must leave the
    unset ones alone, and his "WPN Emissive Mix" shader param is the shared
    base's "Emissive Mix" (Puss in Boots mod, 2026-11-21)."""
    import re

    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    ef = _hero("Hero_T")
    cc = HF.common(_read, "Character_Common")
    rom = EntityFile(_read("Heroes\\Hero_Romeo\\Hero_Romeo.entity.ot"), "Hero_Romeo")
    HF.add_weapon(ef, rom, cc, seed="t")
    out = ef.to_bytes()
    assert not re.findall(rb"\] Hero_Romeo\\", out)
    w = {f.name: f.text for f in EF.fields(ef.component(HF.WEAPON_SLOT))}
    assert any("Character_Common\\Base\\Character Mesh" in v for v in w.values())


@needs_corpus
def test_a_donors_other_weapon_parts_are_copied_only_when_named():
    """Beowulf's shield hangs on his back as a weapon part of his own (#577).
    ``parts`` copies it like the hand weapon: hung on the shared Character
    Mesh, its material read from a Value of the hero's own, no link left into
    Hero_Beowulf. Without ``parts`` nothing else is copied: Aladdin's lamp
    stays his."""
    import re

    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    cc = HF.common(_read, "Character_Common")
    hc = HF.common(_read)
    beo = EntityFile(_read("Heroes\\Hero_Beowulf\\Hero_Beowulf.entity.ot"), "Hero_Beowulf")
    shield = "Weapon Shield Back Mesh"
    assert shield in HF.weapon_parts(beo)
    ef = _hero("Hero_T")
    HF.add_weapon(ef, beo, cc, seed="t", hero_common=hc, parts=[shield])
    out = ef.to_bytes()
    assert not re.findall(rb"\] Hero_Beowulf\\", out)
    w = {f.name: f.text for f in EF.fields(ef.component(shield))}
    assert any("Character_Common\\Base\\Character Mesh" in v for v in w.values())
    assert any("Weapon Shield Back Mesh Material Value" in v for v in w.values())
    assert b"M_BeowulfAcc.mat.ot" in out
    assert shield in {f.name: f.text for f in
                      EF.fields(ef.component(HF.PREVIEW_STATE))}["while_active"]

    ala = EntityFile(_read("Heroes\\Hero_Aladdin\\Hero_Aladdin.entity.ot"), "Hero_Aladdin")
    plain = _hero("Hero_T")
    HF.add_weapon(plain, ala, cc, seed="t")
    assert not any(c.name == "Lamp Mesh" for c in plain.graph().components)
    with pytest.raises(HF.FrameError, match="Lamp Mesh"):
        HF.add_weapon(_hero("Hero_T"), ala, cc, seed="t", parts=["Shield"])


@needs_corpus
@needs_install
def test_an_ability_plays_its_own_sound():
    """``sound`` copies a shipped FMod event part into the hero as its own
    ("<Tag> Sound") and the ability's timeline starts it at 0 s, in place of
    the dash's whoosh the timeline was copied with."""
    import struct

    from rsmm.engine import entity_parts as P
    from rsmm.engine import hero_ability as HA
    from rsmm.engine.entity_graph_edit import EntityFile
    ef = _hero("Hero_T")
    ab = HA.Ability.parse("power", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.9, "hits": [{"at": 0.3}],
        "sound": "DarkHills\\Jack\\Jack_NPC_Model.entity.ot | Beanstalk ShakeImpact FMod Event"})
    HA.build(ef, HF.common(_read), ab, seed="t")
    e2 = EntityFile(ef.to_bytes(), "Hero_T")
    assert e2.component("Power Ability Sound").cls == "oCEntityCpntFModEventSettings"
    names = [x.name for x in e2.cf.classes]
    anim = e2.objects[e2.component("Power Ability Anim").index - 1]
    at = anim.find(P._B + struct.pack("<I", names.index("oCCinematic")))
    n = struct.unpack_from("<I", anim, at + 8)[0]
    blocs = [bytes(e2.objects[i]) for i in struct.unpack_from(f"<{n}I", anim, at + 12)]
    mine = [b for b in blocs if b"Power Ability Sound" in b]
    assert len(mine) == 1 and struct.unpack_from("<f", mine[0], 4)[0] == 0.0
    assert not any(b"Dash Ability FMod Event" in b for b in blocs)
    with pytest.raises(HA.AbilityError, match="sound"):
        HA.Ability.parse("power", {"clip": "x.fbx", "sound": "no bar"})


@needs_corpus
@needs_install
def test_the_basic_attack_is_a_combo_of_the_heros_own():
    """``combo``: the basic attack as shipped heroes build it. A shipped hero
    lends only the layout (COMBO_DONOR); the combo answers the hero's own
    state and controller, each step plays its own clip, and its timeline lands
    the hero's own hit, sound and whoosh at the step's times. Nothing links
    into the layout's hero once built."""
    import re
    import struct

    from rsmm.engine import entity_parts as P
    from rsmm.engine import hero_ability as HA
    from rsmm.engine.entity_graph_edit import EntityFile
    clip = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_BasicAttack01.fbx"
    snd = "DarkHills\\Jack\\Jack_NPC_Model.entity.ot | Voice Walla Jack Dodge FMod Event"
    ab = HA.Ability.parse("attack", {"combo": [
        {"clip": clip, "hit_at": 0.3, "link_at": 0.4, "exit_at": 0.5, "sound": snd,
         "hits": [{"radius": 2.5, "damage": 100}]},
        {"clip": clip, "hit_at": 0.35, "hits": [{"radius": 3}]}]})
    ef = _hero("Hero_T")
    assert HA.build(ef, HF.common(_read), ab, seed="t") == "State Attack Ability"
    out = ef.to_bytes()
    assert not re.findall(rb"\] Hero_(?!T\\|Common)[A-Za-z_]+\\", out)
    e2 = EntityFile(out, "Hero_T")
    combo = [r.path for r in e2.component("Attack Ability Combo").refs]
    assert combo == ["[State] Hero_T\\Ability Attack\\State Attack Ability",
                     "[Dt Ability Controller] Hero_T\\Hero Controller\\Basic Attack Controller"]
    # ... by the SHARED BASE's slot GUID, as all 17 shipped main-slot combos:
    # by the override's own GUID the combo never matched its button and every
    # press restarted it at step 1 (Blood Wolf 0.2, playtest 2026-11-14).
    ctl_ref = e2.component("Attack Ability Combo").refs[1]
    assert ctl_ref.guid == HF.common(_read).component("Basic Attack Controller").guid
    assert ctl_ref.guid != e2.component("Basic Attack Controller").guid
    # the steps' in-range root motion reads a detector the parent must hold on
    st_refs = [r.path for r in e2.component("State Attack Ability").refs]
    assert any(p.endswith("\\" + HA.IN_RANGE_DETECTOR) for p in st_refs)
    # the button and the state reach the combo through its selector only: a
    # state that started the combo itself re-entered forever (game hung)
    from rsmm.engine import entity_fields as EF
    ctl = {f.name: f.text for f in EF.fields(e2.component("Basic Attack Controller"))}
    assert ctl["ref_2"].endswith("\\Attack Ability Combo Selector")
    st = {f.name: f.text for f in EF.fields(e2.component("State Attack Ability"))}
    exit_off = st["on_exit_deactivate"]
    assert "Combo Selector" in exit_off and "Combo\"" not in exit_off
    names = [x.name for x in e2.cf.classes]
    anim = e2.component("Attack Ability Anim Step 1")
    assert b"Kintaro_BasicAttack01.fbx" in anim.body
    p = e2.objects[anim.index - 1]
    at = p.find(P._B + struct.pack("<I", names.index("oCCinematic")))
    n = struct.unpack_from("<I", p, at + 8)[0]
    t = {}
    for i in struct.unpack_from(f"<{n}I", p, at + 12):
        b = bytes(e2.objects[i])
        keys = (b"Step 1 Hit 1", b"COMBO_LINK", b"ABILITY_EXIT", b"Attack Ability Sound Step 1")
        for key in keys:
            if key in b:
                t[key] = struct.unpack_from("<f", b, 4)[0]
    assert t == pytest.approx({b"Step 1 Hit 1": 0.3, b"COMBO_LINK": 0.4, b"ABILITY_EXIT": 0.5,
                               b"Attack Ability Sound Step 1": 0.0})
    with pytest.raises(HA.AbilityError, match="at least 2 steps"):
        HA.Ability.parse("attack", {"combo": [{"clip": clip, "hits": [{}]}]})


@needs_corpus
@needs_install
@pytest.mark.parametrize("steps", [4, 5, 10])
def test_combo_supports_extra_steps_and_step_timings(steps):
    """Steps past COMBO_STEPS clone step 2's entry rather than indexing by
    current count (which failed at 4 steps with #202), and combos have no
    upper step cap (#565, #566)."""
    import re
    import struct

    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_parts as P
    from rsmm.engine import hero_ability as HA
    from rsmm.engine.entity_graph_edit import EntityFile
    clip = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_BasicAttack01.fbx"
    combo_spec = [
        {"clip": clip, "hit_at": 0.15 + 0.02 * i, "link_at": 0.25 + 0.02 * i,
         "exit_at": 0.4 + 0.02 * i, "hits": [{"radius": 2.5, "damage": 100}]}
        for i in range(steps)
    ]
    combo_spec[-1]["exit_at"] = 0.9
    combo_spec[-1]["duration"] = 1.4
    ab = HA.Ability.parse("attack", {"combo": combo_spec})
    ef = _hero("Hero_T")
    HA.build(ef, HF.common(_read), ab, seed="t")
    out = ef.to_bytes()
    assert not re.findall(rb"\] Hero_(?!T\\|Common)[A-Za-z_]+\\", out)
    e2 = EntityFile(out, "Hero_T")
    c = e2.component("Attack Ability Combo")
    f = next(x for x in EF.fields(c) if x.name == "bytes_4")
    assert struct.unpack_from("<I", c.body, f.offset)[0] == steps
    names = [x.name for x in e2.cf.classes]
    last_anim = e2.component(f"Attack Ability Anim Step {steps}")
    p = e2.objects[last_anim.index - 1]
    at = p.find(P._B + struct.pack("<I", names.index("oCCinematic")))
    n = struct.unpack_from("<I", p, at + 8)[0]
    found = {}
    for oid in struct.unpack_from(f"<{n}I", p, at + 12):
        b = bytes(e2.objects[oid])
        for key in (b"COMBO_LINK", b"ABILITY_EXIT"):
            if key in b:
                found[key] = struct.unpack_from("<f", b, 4)[0]
    assert found[b"ABILITY_EXIT"] == pytest.approx(0.9)


@needs_corpus
@needs_install
def test_a_button_shows_its_icon_and_its_cooled_down_twin():
    """``icon``: the HUD picture lives in the object the controller owns
    (oCDtAbilityAlternateIconSettings), left empty by Hero_Common: without it a
    scratch hero's buttons were blank."""
    from rsmm.engine import hero_ability as HA
    from rsmm.engine.entity_graph_edit import EntityFile
    ef = _hero("Hero_T")
    ab = HA.Ability.parse("power", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.9, "icon": ("Ui", "Heroes\\Kintaro\\Ability_Kintaro_Dismounted_Power.png"),
        "icon_disabled": ("Ui", "Heroes\\Kintaro\\Ability_Kintaro_Dismounted_Power_Disabled.png")})
    HA.build(ef, HF.common(_read), ab, seed="t")
    e2 = EntityFile(ef.to_bytes(), "Hero_T")
    icons = [bytes(p) for i, p in enumerate(e2.objects) if e2._class(i) == HA.ICON_CLASS
             and b"Kintaro_Dismounted_Power" in p]
    assert len(icons) == 1
    from rsmm.engine import entity_parts as P
    assert icons[0].endswith(
        P._lstr("Ui") + P._lstr("Heroes\\Kintaro\\Ability_Kintaro_Dismounted_Power.png")
        + P._lstr("Ui") + P._lstr("Heroes\\Kintaro\\Ability_Kintaro_Dismounted_Power_Disabled.png"))
    with pytest.raises(HA.AbilityError, match="icon"):
        HA.Ability.parse("power", {"clip": "x.fbx", "icon": "just a string"})


@needs_corpus
@needs_install
def test_bisection_variants_combine():
    """TEMPORARY (freeze bisection): ``variant`` joins options with ``+``;
    ``look_enter`` aims once on entry, as Geppetto's power does."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    ef = _hero("Hero_T")
    ab = HA.Ability.parse("power", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.9, "variant": "released+look_enter+no_end_state"})
    HA.build(ef, HF.common(_read), ab, seed="t")
    g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}
    state = {x.name: x.text for x in EF.fields(g["State Power Ability"])}
    assert "Power Ability Look At" in state["on_exit_deactivate"]
    assert "Power Ability Look At" not in state["while_active"]
    assert "Input Has Been Released Tester" in state["while_active"]
    assert "Input Has Been Released Flag" in state["on_enter_deactivate"]
    timer = {x.name: x.text for x in EF.fields(g["Power Ability End Timer"])}
    assert timer["on_end_deactivate"] == "(none)"
    with pytest.raises(HA.AbilityError, match="variant"):
        HA.Ability.parse("power", {"clip": "x.fbx", "variant": "released+nonsense"})


@needs_corpus
@needs_install
def test_a_hit_effect_faces_where_its_attack_faces():
    """A hit with its own `fx` plays it through Scarlet's slash layout, its
    position and rotation read from the hit's own zone attack. The donor
    explosion's constant 90 degree rotation made every claw slash play at one
    world angle (Blood Wolf playtest 2026-11-14)."""
    from rsmm.engine import ability_template as AT
    from rsmm.engine import hero_ability as HA
    clip = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_BasicAttack01.fbx"
    slash = "Settings\\Heroes\\Hero_Red_FX\\WOLF_Basic_Attack_Slash_01_L.vfx.ot"
    ab = HA.Ability.parse("attack", {"combo": [
        {"clip": clip, "hits": [{"radius": 2.5, "fx": slash}]},
        {"clip": clip, "hits": [{"radius": 3}]}]})
    ef = _hero("Hero_T")
    HA.build(ef, HF.common(_read), ab, seed="t")
    kids = AT._children(ef)
    fx = ef.component("Attack Ability Step 1 Hit 1 Fx")
    links = {pk.path for pk in AT.deep_picks(ef, fx, kids) if pk.path}
    assert "[Gpn Zone Attack] Hero_T\\Ability Attack\\Attack Ability Step 1 Hit 1 Attack" in links
    assert not any("Hero_Red" in p for p in links)          # only the vfx asset is hers
    first = kids[fx.index - 1][0]
    assert slash.encode() in bytes(ef.objects[first])


@needs_corpus
def test_a_copied_sound_stands_alone():
    """A sound whose FMod parameter reads a part of its hero (Scarlet's wolf
    slash reads her Wide Attacks talent) keeps the parameter's own number."""
    from rsmm.engine import ability_template as AT
    from rsmm.engine import hero_ability as HA
    ef = _hero("Hero_T")
    HA.own_sound(ef, "Heroes\\Hero_Red\\Hero_Red.entity.ot | Wolf Basic Attack Active FMod Event",
                 name="Slash", group="Ability Attack", seed="t")
    assert not [pk.path for pk in AT.deep_picks(ef, ef.component("Slash")) if pk.path]


@needs_corpus
def test_timed_intangible_loop_and_passive_buttons():
    """PR #149: ``intangible = <s>`` holds State Intangible through a sub-state
    a timer ends; ``loop`` puts the clip in the animatic's loop slot for the
    whole duration; ``passive`` is a state switched on at hero init."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    clip = "Characters\\Heroes\\RED\\Animations\\Skills\\RED_Wolf_Defensive_Howl.fbx"
    ab = HA.Ability.parse("ultimate2", {"clip": clip, "duration": 6.0, "loop": True,
                                        "intangible": 2.0, "hits": [{"at": 0.5, "radius": 3}]})
    assert ab.intangible == 2.0 and ab.loop
    psv = HA.Ability.parse("trait", {"passive": True})
    assert psv.passive and psv.cooldown == 0.0 and psv.clip == ""
    ef = _hero("Hero_T")
    hc = HF.common(_read)
    state = HA.build(ef, hc, ab, seed="t")
    assert HA.build(ef, hc, psv, seed="t") == "State Trait Ability Passive"
    g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}

    def f(name):
        return {x.name: x.text for x in EF.fields(g[name])}
    tag = state.removeprefix("State ")
    sub = f"State {tag} Intangible"
    assert sub in f(state)["while_active"]
    assert "Character_Common\\Base\\State Intangible" not in f(state)["while_active"]
    assert "Character_Common\\Base\\State Intangible" in f(sub)["while_active"]
    timer = f(f"{tag} Intangible Timer")
    assert timer["duration"].startswith("f32 2") and timer["on_end_deactivate"].endswith(sub)
    clip_part = f(f"{tag} Clip")
    assert clip_part["ref_4"].endswith(f"{tag} Anim")
    assert clip_part["value_6"].startswith("f32 6")
    assert "State Trait Ability Passive" in f("Child Event Initialize Hero Common")["activates"]
    for bad in ({"clip": clip, "intangible": 0}, {"clip": clip, "intangible": 61},
                {"clip": clip, "intangible": "x"}, {"passive": "yes"},
                {"clip": clip, "loop": True, "combo": [{"clip": clip}]},
                {"loop": True, "passive": True}):
        with pytest.raises(HA.AbilityError):
            HA.Ability.parse("power", bad)


@needs_corpus
def test_a_copied_sound_overrides_nothing():
    """A donor FMod event that is itself an override (Jack NPC's voice walla
    overrides Character_Common's footstep) is copied as an ordinary part: the
    copy kept the header and replaced the hero's footsteps (audit 2026-11-16)."""
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    ef = _hero("Hero_T")
    donor = "DarkHills\\Jack\\Jack_NPC_Model.entity.ot | Voice Walla Jack Dodge FMod Event"
    HA.own_sound(ef, donor, name="T Sound", group="Ability Dash", seed="t")
    g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}
    assert g["T Sound"].override is None


@needs_corpus
def test_an_attack_hit_reaches_a_cone_ahead_not_all_round():
    """A combo step's hit takes Geppetto's cone shape (default 90 degrees),
    its range and angle read from the hit's own parts; a hit with arc = 0
    keeps the all-round circle (audit 2026-11-16: the chop hit enemies behind)."""
    import math
    import struct

    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_ability as HA
    clip = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_BasicAttack01.fbx"
    ab = HA.Ability.parse("attack", {"combo": [
        {"clip": clip, "hits": [{"radius": 2.5}]},
        {"clip": clip, "hits": [{"radius": 3, "arc": 0}]}]})
    ef = _hero("Hero_T")
    HA.build(ef, HF.common(_read), ab, seed="t")

    def shape(pre):
        c = ef.component(f"{pre} Traverser")
        f = next(x for x in EF.fields(c) if x.name == "bytes_3")
        oid = struct.unpack_from("<I", c.body, f.offset + 8)[0]
        return oid, ef._class(oid)
    oid, cls = shape("Attack Ability Step 1 Hit 1")
    assert cls == "oCEntityGpnInConeTraverserSettings"
    body = bytes(ef.objects[oid])
    assert b"Hero_Geppetto" not in body and b"Step 1 Hit 1 Angle" in body
    angle = next(f.text for f in EF.fields(ef.component("Attack Ability Step 1 Hit 1 Angle"))
                 if f.name == "value")
    assert float(angle.split()[-1]) == pytest.approx(math.radians(90), abs=1e-4)
    assert shape("Attack Ability Step 2 Hit 1")[1] == "oCEntityGpnAroundPositionTraverserSettings"


@needs_corpus
def test_a_hit_shows_an_impact_on_each_enemy_it_hits():
    """Every hit's damage links an impact event (ref_32): an Fx on the enemy
    hit, placed by reads of the hit's OWN damage (both re-pointed), the shared
    impact look by default, Character_Common's light shake, no donor sound."""
    import struct

    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_ability as HA
    clip = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_BasicAttack01.fbx"
    ab = HA.Ability.parse("power", {"clip": clip, "duration": 1.0,
                                    "hits": [{"at": 0.3, "radius": 3}]})
    ef = _hero("Hero_T")
    HA.build(ef, HF.common(_read), ab, seed="t")
    ef.to_bytes()
    pre = "Power Ability Hit 1"
    dmg = next(f.text for f in EF.fields(ef.component(f"{pre} Damage")) if f.name == "ref_32")
    assert dmg.endswith(f"Event {pre} Character Impact")
    acts = next(f.text for f in EF.fields(ef.component(f"Event {pre} Character Impact"))
                if f.name == "activates")
    assert "FMod" not in acts and "Camera Shake" in acts
    fx = ef.component(f"{pre} Fx Character Impact")
    oid = struct.unpack_from("<I", fx.body, next(
        x for x in EF.fields(fx) if x.name == "bytes_1").offset + 4)[0]
    setup = bytes(ef.objects[oid])
    assert b"Hero_Geppetto" not in setup and setup.count(f"{pre} Damage".encode()) == 2
    assert HA.IMPACT_FX.encode() in setup


@needs_corpus
def test_a_locator_rebinds_to_a_bone_the_skeleton_has():
    """``bone`` re-binds a shared locator (the torso's DEF.SpineMiddle is not
    in Kintaro's bone set; Juliet re-binds hers to DEF.Chest); a non-locator
    slot refuses it."""
    import re

    from rsmm.engine.entity_graph_edit import EntityFile
    ef = _hero("Hero_T")
    cc = EntityFile(_read("Character_Common\\Character_Common.entity.ot"), "Character_Common")
    HF.fill_slot(ef, cc, "Locator Torso", bone="DEF.Chest")
    c = ef.component("Locator Torso")
    assert c.override is not None
    assert re.findall(rb"DEF\.[A-Za-z0-9_.]+", bytes(ef.objects[c.index - 1])) == [b"DEF.Chest"]
    with pytest.raises(HF.FrameError):
        HF.fill_slot(ef, HF.common(_read), "Preview Camera Distance", bone="DEF.Chest")


@needs_corpus
def test_level_up_plays_the_shared_flash_and_the_heros_own():
    """The level-up Fx overrides the shared (empty) slot with the shared flash
    and the hero's own effect in place of the donor's (empty by default)."""
    import re

    from rsmm.engine import vfx_writer as VW
    ef = _hero("Hero_T")
    HF._level_up_fx(ef, _read, "", seed="t")
    c = ef.component("Level Up Fx")
    assert c.override is not None and c.override.path.endswith("Hero_Common\\Base\\Level Up Fx")
    vfx = {m.group(0).decode() for o in ef.subtree({c.index - 1})
           for m in re.finditer(rb"[ -~]+\.vfx\.ot", bytes(ef.objects[o]))}
    assert vfx == {"Settings\\FX\\Common_FX\\Heroes_Level_Up_Base.vfx.ot", VW.NO_EFFECT}


@needs_corpus
def test_a_button_starts_with_its_own_charges():
    """``charges`` overrides the slot's shared max-charges counter (1 by
    default); both ultimates share one counter, so they must agree."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_ability as HA
    clip = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_BasicAttack01.fbx"
    hc = HF.common(_read)
    ef = _hero("Hero_T")
    HA.build(ef, hc, HA.Ability.parse("power", {"clip": clip, "charges": 3}), seed="t")
    c = ef.component("Primary Ability Max Charges Counter")
    assert c.override is not None
    assert next(f.text for f in EF.fields(c) if f.name == "value_2") == "int 3"
    HA.build(ef, hc, HA.Ability.parse("ultimate", {"clip": clip, "charges": 2}), seed="u")
    with pytest.raises(HA.AbilityError):
        HA.build(ef, hc, HA.Ability.parse("ultimate2", {"clip": clip, "charges": 3}), seed="v")
    with pytest.raises(HA.AbilityError):
        HA.Ability.parse("attack", {"clip": clip, "charges": 2})


@needs_corpus
def test_a_button_grants_a_timed_buff():
    """``buffs``: each cast switches on a state holding a modifier of the stat
    (a constant one-entry selector) and restarts the timer that ends it;
    an on-hit-only stat is refused."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_ability as HA
    clip = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_BasicAttack01.fbx"
    ef = _hero("Hero_T")
    HA.build(ef, HF.common(_read), HA.Ability.parse("defense", {
        "clip": clip, "buffs": [{"stat": "Armour", "value": 20, "seconds": 4}]}), seed="t")
    acts = next(f.text for f in EF.fields(ef.component("State Defense Ability"))
                if f.name == "activates")
    assert "State Defense Ability Buff 1" in acts and "Defense Ability Buff 1 Timer" in acts
    held = next(f.text for f in EF.fields(ef.component("State Defense Ability Buff 1"))
                if f.name == "while_active")
    assert "Defense Ability Buff 1 Modifier" in held
    with pytest.raises(HA.AbilityError):
        HA.Ability.parse("defense", {"clip": clip, "buffs": [{"stat": "Armour", "value": 1}]})


@needs_corpus
def test_a_held_button_ends_when_let_go():
    """``hold``: the button's state holds Geppetto's release tester, its input
    read re-pointed at THIS button's accessor (special 0x15e13a3f, not the
    donor's power 0x15e13a3d); letting go fires an event that ends the state."""
    import struct

    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_ability as HA
    clip = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_BasicAttack01.fbx"
    ef = _hero("Hero_T")
    n0 = len(ef.objects)
    HA.build(ef, HF.common(_read), HA.Ability.parse("special", {
        "clip": clip, "duration": 3.0, "hold": True}), seed="t")
    ef.to_bytes()
    held = next(f.text for f in EF.fields(ef.component("State Special Ability"))
                if f.name == "while_active")
    assert "Special Ability Released Tester" in held
    on_true = next(f.text for f in EF.fields(ef.component("Special Ability Released Tester"))
                   if f.name == "on_true")
    assert on_true.endswith("Event Special Ability Released")
    ends = next(f.text for f in EF.fields(ef.component("Event Special Ability Released"))
                if f.name == "on_enter_deactivate")
    assert ends.endswith("State Special Ability")
    new = [bytes(ef.objects[o]) for o in range(n0, len(ef.objects))]
    assert sum(struct.pack("<I", 0x15E13A3F) in p for p in new) == 1
    assert not any(struct.pack("<I", 0x15E13A3D) in p for p in new)
    with pytest.raises(HA.AbilityError):
        HA.Ability.parse("attack", {"clip": clip, "hold": True})


@needs_corpus
def test_a_custom_dash_replaces_the_shared_one():
    """``dash``: the dash controller points at the hero's own state (named
    "Custom Dash", so the hero's "Dash Ability Anim" slot still fills); with no
    cooldown given it keeps the shared Dash Cooldown Default read."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_ability as HA
    clip = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_BasicAttack01.fbx"
    hc = HF.common(_read)
    ef = _hero("Hero_T")
    HF.fill_slot(ef, hc, "Dash Ability Anim", clip=clip)
    HA.build(ef, hc, HA.Ability.parse("dash", {"clip": clip, "intangible": 0.3,
                                                "hits": [{"at": 0.1, "radius": 2}]}), seed="t")
    ctl = {f.name: f.text for f in EF.fields(ef.component("Dash Ability Controller"))}
    assert ctl["ref_2"].endswith("State Custom Dash Ability")
    assert "Dash Cooldown Default" in ctl["value_4"]
    assert ef.component("Dash Ability Anim").override is not None


@needs_corpus
@needs_install
def test_show_counter_sets_the_flag_after_the_cards_icon():
    """The byte after a skill controller's icon is its counter badge: set on
    the 29 shipped quest / stack cards, 0 on the other 391 (#192)."""
    icon = "Heroes\\Geppetto\\Skill Dash Deals Damage.png"
    ef = _hero("Hero_T")
    hc = HF.common(_read)
    for name, on in (("Attack Plain", False), ("Attack Quest", True)):
        HF.add_talent(ef, hc, name, bank="B", name_key="n", desc_key="d", icon=icon,
                      seed="t", show_counter=on)
        p = bytes(ef.objects[ef.component(f"Skill Controller {name}").index - 1])
        assert p[p.find(icon.encode()) + len(icon)] == int(on)
    with pytest.raises(HF.FrameError, match="counter"):
        HF.add_talent(ef, hc, "Attack Blank", bank="B", name_key="n", desc_key="d",
                      icon="", seed="t", show_counter=True)


@needs_corpus
@needs_install
def test_moving_or_loop_ability_sound_sets_event_flag():
    """A sound a state's ``activates`` switches on (moving / loop) must be a
    one-frame event, or it stays on after the first cast and never replays
    (#192)."""
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    from rsmm.engine.entity_graph_edit import EntityFile
    for slot, extra in (("defense", {"moving": True}), ("ultimate2", {"loop": True})):
        ef = _hero("Hero_T")
        ab = HA.Ability.parse(slot, {
            "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
            "duration": 0.9,
            "sound": "DarkHills\\Jack\\Jack_NPC_Model.entity.ot | Beanstalk ShakeImpact FMod Event",
            **extra,
        })
        HA.build(ef, HF.common(_read), ab, seed="t")
        e2 = EntityFile(ef.to_bytes(), "Hero_T")
        tag = slot.capitalize() if slot != "ultimate2" else "Ultimate2"
        assert e2.component(f"{tag} Ability Sound").flags & EG.EVENT_FLAG, slot


def test_resource_and_hit_status_validation_rejects_bad_types_and_non_finite():
    """``hero_resource.parse`` / ``_check_name`` and ``hero_ability.parse_hits``
    raise ``ResourceError`` / ``AbilityError`` on bools, strings, non-finite
    floats, and stray spaces in resource names."""
    from rsmm.engine import hero_ability as HA
    from rsmm.engine import hero_resource as HR

    for bad_name in (" Energy ", " Energy", "Energy ", "Blood  Gauge", "", "   ", 123):
        with pytest.raises(HR.ResourceError, match="resource"):
            HR._check_name(bad_name)
    assert HR.parse({"Blood Gauge": {"max": 100}}) == {
        "Blood Gauge": HR.ResourceSpec(maximum=100)}
    assert HR.parse({"Energy_2": {"max": 50.5, "color": "#336699", "show_value": True}}) == {
        "Energy_2": HR.ResourceSpec(
            maximum=50.5, color=(0x33 / 255.0, 0x66 / 255.0, 0x99 / 255.0, 1.0), show_value=True)}

    for bad_max in (True, False, "30", None, [], float("nan"), float("inf"), float("-inf"),
                    0, -5, 10001):
        with pytest.raises(HR.ResourceError, match="max"):
            HR.parse({"Energy": {"max": bad_max}})
    for bad_color in ("red", "#12345", [1.5, 0, 0], [0.5, 0.5]):
        with pytest.raises(HR.ResourceError, match="color"):
            HR.parse({"Energy": {"max": 30, "color": bad_color}})
    with pytest.raises(HR.ResourceError, match="show_value"):
        HR.parse({"Energy": {"max": 30, "show_value": "yes"}})

    for bad_dur in (True, False, "4", float("nan"), float("inf"), float("-inf"), 0, -1, 121):
        with pytest.raises(HA.AbilityError, match="status_duration"):
            HA.parse_hits([{"at": 0, "status": "mymod:M", "status_duration": bad_dur}], "x")

    for bad_amt in (True, False, "0.25", [], float("nan"), float("inf"), float("-inf")):
        with pytest.raises(HA.AbilityError, match="status_amount"):
            HA.parse_hits([{"at": 0, "status": "mymod:M", "status_duration": 3,
                            "status_amount": bad_amt}], "x")

    ok = HA.parse_hits([{"at": 0, "status": "mymod:M", "status_duration": 3,
                         "status_amount": -0.5}], "x")
    assert ok[0].status_amount == -0.5


@needs_corpus
def test_build_hero_calls_use_life_bar_once_for_multiple_resources():
    """``use_life_bar`` runs once after adding all resources, not inside the
    resource loop (where a second resource would fail trying to find the
    already-replaced default life bar)."""
    main, _fx, _skin = HF.build_hero(
        _read, scope="Hero_T", fx_ref="Heroes\\Hero_T\\Hero_T_FX.entity.ot",
        common_alias=bytes(range(16)),
        mesh="Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        material="Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        slots={}, talents=[], abilities=[], seed="t",
        resources={"Energy": 30.0, "Fury": 50.0})
    assert b"Life_Bar_Hero_T.entity.ot" in main


@needs_corpus
@pytest.mark.parametrize("rig", ["Hero_Romeo", "Hero_Juliet"])
def test_rig_slots_include_intermediate_common_idle_and_move(rig):
    """Heroes inheriting shared locomotion slots through an intermediate base
    (Hero_Romeo_Juliet_Common) still lend Default Idle Anim and Default Move
    Anim (#563)."""
    slots = HF.rig_slots(_read, rig)
    assert isinstance(slots["Default Idle Anim"]["clip"], str)
    assert isinstance(slots["Default Move Anim"]["clip"], list)
    assert len(slots["Default Move Anim"]["clip"]) == 2


@needs_corpus
@needs_install
def test_hit_outputs_are_events_on_the_damage_record():
    """``outputs`` links each named damage-record field to a bare one-frame
    event of the hit's own, for ``frame.hooks`` to hang steps on (#679)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    clip = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx"
    ef = _hero("Hero_T")
    ab = HA.Ability.parse("power", {"clip": clip, "hits": [
        {"at": 0.3, "outputs": ["kill", "first_hit"]}]})
    HA.build(ef, HF.common(_read), ab, seed="t")
    g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}
    dmg = {f.name: f.text for f in EF.fields(g["Power Ability Hit 1 Damage"])}
    assert dmg["ref_33"].endswith("\\Event Power Ability Hit 1 Kill")
    assert dmg["ref_41"].endswith("\\Event Power Ability Hit 1 First Hit")
    assert dmg["ref_43"] == "(none)"
    for name in ("Event Power Ability Hit 1 Kill", "Event Power Ability Hit 1 First Hit"):
        assert g[name].flags & 0x10000                       # a one-frame event
        assert EF.named(g[name], "activates").items == []    # bare: no spark, sound, shake
    with pytest.raises(HA.AbilityError, match="outputs"):
        HA.Ability.parse("power", {"clip": clip, "hits": [{"at": 0.3, "outputs": ["crit"]}]})


@needs_corpus
@needs_install
def test_gain_on_first_hit_pays_once_per_use():
    """``gain_on = "first_hit"``: the gauge fills from the hit's First Hit
    event (once per use), not from each enemy's impact (#679)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    from rsmm.engine import hero_resource as HR
    clip = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx"
    ef = _hero("Hero_T")
    HR.add(ef, "Energy", 30, seed="t")
    ab = HA.Ability.parse("power", {"clip": clip, "hits": [
        {"at": 0.3, "gain": {"Energy": 5}, "gain_on": "first_hit"}]})
    HA.build(ef, HF.common(_read), ab, seed="t")
    g = {c.name: c for c in EG.parse(ef.to_bytes(), "Hero_T").components}
    act = {n: EF.named(g[n], "activates").text
           for n in ("Event Power Ability Hit 1 First Hit",
                     "Event Power Ability Hit 1 Character Impact")}
    assert "Event Energy Gain" in act["Event Power Ability Hit 1 First Hit"]
    assert "Event Energy Gain" not in act["Event Power Ability Hit 1 Character Impact"]
    with pytest.raises(HA.AbilityError, match="gain_on"):
        HA.Ability.parse("power", {"clip": clip, "hits": [{"at": 0.3, "gain_on": "kill"}]})


@needs_corpus
@needs_install
def test_resource_life_bar_color_show_value_and_combo_gain():
    """``life_bar`` sets ``Blood Gauge Ui.value_25`` when ``color`` is given,
    re-parents ``Blood Label`` onto ``Character Specific Game Ui`` when
    ``show_value`` is true, and combo step hits wire ``gain`` into
    ``<R> Gain Selector`` (#567)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_ability as HA
    from rsmm.engine import hero_resource as HR
    clip = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_BasicAttack01.fbx"
    ef = _hero("Hero_T")
    HR.add(ef, "Energy", 30.5, seed="t")
    ab = HA.Ability.parse("attack", {"combo": [
        {"clip": clip, "hits": [{"gain": {"Energy": 0.5}}]},
        {"clip": clip, "hits": [{"gain": {"Energy": 3}}]}]})
    HA.build(ef, HF.common(_read), ab, seed="t")
    main = ef.to_bytes()
    g = {c.name: c for c in EG.parse(main, "Hero_T").components}
    sel_entries = next(
        f for f in EF.fields(g["Energy Gain Selector"]) if f.name == "entries").items
    assert len(sel_entries) == 3
    assert any(
        "f32 0.5" in it.text and "Step 1 Hit 1 Character Impact" in it.text
        for it in sel_entries)
    assert any(
        "f32 3" in it.text and "Step 2 Hit 1 Character Impact" in it.text
        for it in sel_entries)
    assert next(f.text for f in EF.fields(g["Energy Max"]) if f.name == "value") == "f32 30.5"

    color = (0.2, 0.6, 1.0, 1.0)
    bar = HR.life_bar(_read, "Hero_T", "Heroes\\Hero_T\\Hero_T.entity.ot", main, "Energy",
                      color=color, show_value=True)
    bg = {c.name: c for c in EG.parse(bar, "Life_Bar_Hero_T").components}
    gauge_val = next(f.text for f in EF.fields(bg["Blood Gauge Ui"]) if f.name == "value_25")
    assert gauge_val.startswith("vec4 0.2 0.6 1 1") and "<-" not in gauge_val
    lbl_parent = next(f.text for f in EF.fields(bg["Blood Label"]) if f.name == "ref_3")
    assert lbl_parent.endswith("\\Character Specific Game Ui")


@needs_corpus
@needs_install
def test_add_talent_and_fill_ultimate_populate_ability_tags_obj_11():
    """``add_talent`` and ``fill_ultimate`` populate ``obj_11`` ability tags so
    items like Moonstone count Defense and other ability talents (#577)."""
    import struct

    from rsmm.engine import entity_fields as EF
    icon = "Heroes\\Geppetto\\Skill Dash Deals Damage.png"
    ef = _hero("Hero_T")
    hc = HF.common(_read)

    def tags_of(ctl: str) -> list[int]:
        c = ef.component(ctl)
        f = next(x for x in EF.fields(c) if x.name == "obj_11")
        raw = bytes(c.body[f.offset:f.offset + f.size])
        n = struct.unpack_from("<I", raw, 8)[0]
        return list(struct.unpack_from(f"<{n}I", raw, 12))

    c_def = HF.add_talent(ef, hc, "Defense Shield Charge", bank="B",
                          name_key="n1", desc_key="d1", icon=icon, seed="t")
    c_pas = HF.add_talent(ef, hc, "Passive Something", bank="B",
                          name_key="n2", desc_key="d2", icon=icon, seed="t")
    c_u1 = HF.fill_ultimate(ef, hc, "Ultimate Power 1", bank="B",
                            name_key="n3", desc_key="d3", icon=icon, seed="t")
    c_up = HF.fill_ultimate(ef, hc, "Ultimate 1 Upgrade 1", bank="B",
                            name_key="n4", desc_key="d4", icon=icon, seed="t")
    assert tags_of(c_def) == [3]
    assert tags_of(c_pas) == []
    assert tags_of(c_u1) == []
    assert tags_of(c_up) == [5]
    ef.to_bytes()


@needs_corpus
def test_a_hit_after_the_button_ends_is_warned_about(caplog):
    """A state's timers run only while it is on, so a hit timed past the
    button's end never lands: the build says so (a warning for one release,
    then a refusal)."""
    from rsmm.engine import hero_ability as HA
    ab = HA.Ability.parse("power", {
        "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
        "duration": 0.9, "hits": [{"at": 1.2, "radius": 3, "damage": 100}]})
    with caplog.at_level("WARNING", logger="rsmm"):
        HA.build(_hero("Hero_T"), HF.common(_read), ab, seed="t")
    assert "at 1.2 s comes after the button ends" in caplog.text
