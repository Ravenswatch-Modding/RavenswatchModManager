"""The animatic and level-scaling ability steps (PR #149): `add_cinebloc`,
`animatic_speed`, `scale_with_level`, on a shipped hero."""

from __future__ import annotations

import struct

import pytest

from rsmm.engine import ability_edit as AE
from rsmm.engine import entity_check as EC
from rsmm.engine import entity_graph as EG

_RED = "EntitySettings/Heroes/Hero_Red/Hero_Red.entity.ot.EntitySettingsResource.gen"


def _raw():
    from rsmm.engine import corpus
    try:
        return corpus.read(_RED)
    except Exception:  # noqa: BLE001
        return None


needs_corpus = pytest.mark.skipif(_raw() is None, reason="no hero corpus")


def _apply(steps):
    raw = _raw()
    out = AE.apply({"Hero_Red": raw}, steps, main="Hero_Red", seed="t").files["Hero_Red"]
    assert EC.check(out, raw, name="Hero_Red") == []
    return out


def _timeline(ef, comp):
    """(bloc count, duration, play rate) of animatic ``comp``."""
    from rsmm.engine.entity_graph_edit import _B
    c, f, at = ef._field(comp, "bytes_8")
    p = ef.objects[c.index - 1]
    pos = p.find(_B + struct.pack("<I", [x.name for x in ef.cf.classes].index("oCCinematic")))
    n = struct.unpack_from("<I", p, pos + 8)[0]
    return (n, struct.unpack_from("<f", p, pos + 12 + 4 * n)[0],
            struct.unpack_from("<f", p, at + f.offset)[0])


@needs_corpus
def test_a_cine_bloc_is_added_at_its_start_and_the_animatic_rate_rescales_its_length():
    from rsmm.engine.entity_graph_edit import EntityFile
    anim = "Dash Ability Anim"
    n0, dur0, rate0 = _timeline(EntityFile(_raw(), "Hero_Red"), anim)
    out = _apply([
        {"add_cinebloc": anim, "to": "Agressive Defense FMod Event Active", "value": 0.2},
        {"animatic_speed": anim, "value": 2.0}])
    ef = EntityFile(out, "Hero_Red")
    n1, dur1, rate1 = _timeline(ef, anim)
    assert n1 == n0 + 1
    _c, sub = ef._cinebloc(anim, n0)
    assert struct.unpack_from("<f", ef.objects[sub], 4)[0] == pytest.approx(0.2)
    assert rate1 == 2.0
    assert dur1 == pytest.approx(dur0 * (rate0 if rate0 > 0 else 1.0) / 2.0)
    with pytest.raises(AE.AbilityEditError, match="value"):
        _apply([{"animatic_speed": anim}])
    with pytest.raises(AE.AbilityEditError, match="speed must be > 0"):
        _apply([{"animatic_speed": anim, "value": 0}])


@needs_corpus
def test_scale_with_level_on_a_hero_reads_its_own_level_damage():
    """On the hero's own file the owner reader walks to the player entity and
    reads 0 (a frame hero's Bleed ticked for 0, 2026-12-11). It links Level Damage
    Selector, as every shipped hero's own damage does."""
    mod = "Basic Wide Attacks AP Modifier"
    out = _apply([{"scale_with_level": mod, "value": 10.0}])
    g = {c.name: c for c in EG.parse(out, "Hero_Red").components}
    scaled = g[f"{mod} Level Scaled"]
    assert any(r.guid == scaled.guid for r in g[mod].refs)
    names = {r.path.rsplit("\\", 1)[-1] for r in scaled.refs}
    assert names == {"Level Damage Selector", f"{mod} Level Ratio"}
    assert "Owner Level Damage" not in g


@needs_corpus
def test_retarget_updates_owned_fx_subobjects():
    from rsmm.engine.entity_graph_edit import EntityFile
    out = _apply([
        {"clone": ["Fx Howl Hands Trails"], "from": "Heroes/Hero_Red/Hero_Red_FX",
         "rename": {"Fx Howl Hands Trails": "Wolf Innate Claw Trails"}},
        {"retarget": "Wolf Innate Claw Trails",
         "node": "Character_Common/Character_Common|Character Mesh"},
    ])
    ef = EntityFile(out, "Hero_Red")
    fx = ef.component("Wolf Innate Claw Trails")
    picker_cls = [c.name for c in ef.cf.classes].index("oCEntityCpntPicker")
    paths = [r.path for o in sorted(ef.subtree({fx.index - 1}))
             for _, r in EG._pickers(bytes(ef.objects[o]), picker_cls) if r.path]
    assert paths == [
        "[3d graphic object] Character_Common\\Base\\Character Mesh",
        "[3d graphic object] Character_Common\\Base\\Character Mesh",
    ]


@needs_corpus
def test_retarget_moves_the_parts_own_link_and_its_subobjects_together():
    """Carmilla's camera operation links Self Entity Listener directly AND in a
    sub-object it owns; a direct match must not hide the sub-object's."""
    from rsmm.engine import corpus
    from rsmm.engine.entity_graph_edit import EntityFile
    rel = "EntitySettings/Heroes/Hero_Carmilla/Hero_Carmilla.entity.ot.EntitySettingsResource.gen"
    raw = corpus.read(rel)
    if raw is None:
        pytest.skip("no Carmilla")
    part = "Primary Ability Camera Target Operation"
    ef0 = EntityFile(raw, "Hero_Carmilla")
    old = next(r.guid for r in ef0.component(part).refs if "Self Entity Listener" in r.path)
    cls = [c.name for c in ef0.cf.classes].index("oCEntityCpntPicker")

    def guids(ef):
        c = ef.component(part)
        return [r.guid for o in [c.index - 1, *sorted(ef.subtree({c.index - 1}))]
                for _, r in EG._pickers(bytes(ef.objects[o]), cls)]

    assert guids(ef0).count(old) >= 2, "needs a direct and an owned link"
    node = "Hero_Common|Hero To Give Magical Object Entity Listener"
    out = AE.apply({"Hero_Carmilla": raw},
                   [{"retarget": part, "node": node}],
                   main="Hero_Carmilla", seed="t").files["Hero_Carmilla"]
    assert old not in guids(EntityFile(out, "Hero_Carmilla"))


# --- graph editing ops (#202, from #192) --------------------------------------

_OP = "Ability Ultimate 1 Final Damage Multiplier Operation"
_VAL = "Ability Ultimate 1 Attack Radius"


def _part(out, name):
    return next(c for c in EG.parse(out, "Hero_Red").components if c.name == name)


@needs_corpus
def test_append_operand_reads_one_more_node():
    val = _part(_raw(), _VAL)
    assert val.guid not in {r.guid for r in _part(_raw(), _OP).refs}
    out = _apply([{"append_operand": _OP, "to": _VAL}])
    assert val.guid in {r.guid for r in _part(out, _OP).refs}
    with pytest.raises(AE.AbilityEditError, match="needs to"):
        _apply([{"append_operand": _OP}])


@needs_corpus
def test_swap_ref_repoints_a_link_across_kinds():
    old = _part(_raw(), _OP).refs[0]
    node = old.path.rsplit("\\", 1)[-1]
    out = _apply([{"swap_ref": _OP, "node": node, "to": _VAL}])
    guids = {r.guid for r in _part(out, _OP).refs}
    assert old.guid not in guids and _part(_raw(), _VAL).guid in guids


def _accessors(raw, comp, target):
    """The u32 accessor after each picker in ``comp`` (and its sub-objects) naming
    ``target``."""
    from rsmm.engine.entity_graph_edit import _B, EntityFile
    ef = EntityFile(raw, "Hero_Red")
    c, guid = ef.component(comp), ef.component(target).guid
    head = _B + struct.pack("<I", [x.name for x in ef.cf.classes].index("oCEntityCpntPicker"))
    found = []
    for o in [c.index - 1, *sorted(ef.subtree({c.index - 1}))]:
        p = ef.objects[o]
        i = p.find(head + guid)
        while i >= 0:
            end = i + 28 + struct.unpack_from("<I", p, i + 24)[0] + 4
            found.append(struct.unpack_from("<I", p, end)[0])
            i = p.find(head + guid, end)
    return found


@needs_corpus
def test_swap_ref_moves_links_to_the_part_an_override_overrides():
    """Beowulf's "Secondary Ability Wind Fx Selector" overrides Hero_Beowulf_FX's,
    and his states link to the FX part's GUID, not the override's own. Named by
    the override, swap_ref still moves those links (#577: it moved none)."""
    from rsmm.engine import corpus
    raw = corpus.read("EntitySettings/Heroes/Hero_Beowulf/Hero_Beowulf.entity.ot"
                      ".EntitySettingsResource.gen")
    if raw is None:
        pytest.skip("no Beowulf entity")
    sel, state = "Secondary Ability Wind Fx Selector", "State Secondary Ability Active In"
    fx_guid = next(c for c in EG.parse(raw).components if c.name == sel).override.guid
    out = AE.apply({"Hero_Beowulf": raw},
                   [{"swap_ref": state, "node": sel, "to": "Shield Mesh Selector"}],
                   main="Hero_Beowulf", seed="t").files["Hero_Beowulf"]
    st = next(c for c in EG.parse(out).components if c.name == state)
    assert fx_guid not in {r.guid for r in st.refs}
    assert any(r.path.endswith("Shield Mesh Selector") for r in st.refs)


@needs_corpus
def test_swap_ref_across_kinds_rewrites_the_accessor_after_the_link():
    """A read moved from a value selector to a value operation is read with the
    OPERATION's accessor; the selector's returns the wrong number in game."""
    reader, selector = "Albedo Mask Shader Param", "Albedo Mask Value Selector"
    op = "Skill Basic Wide Attacks Range Multiplier Operation"
    wanted = _accessors(_raw(), "Human Basic Wide Attacks Length Operation", op)
    assert len(set(wanted)) == 1
    assert _accessors(_raw(), reader, selector) != wanted
    out = _apply([{"swap_ref": reader, "node": selector, "to": op}])
    assert _accessors(out, reader, op) == wanted


@needs_corpus
def test_unlink_reads_drops_the_value_reads():
    assert _part(_raw(), _OP).refs
    out = _apply([{"unlink_reads": _OP}])
    assert len(_part(out, _OP).refs) < len(_part(_raw(), _OP).refs)


# --- talent scaling ops (#202, from #192) ---------------------------------------

_MEL = "EntitySettings/Heroes/Hero_Melusine/Hero_Melusine.entity.ot.EntitySettingsResource.gen"


def _mel_apply(steps):
    from rsmm.engine import corpus
    raw = corpus.read(_MEL)
    if raw is None:
        pytest.skip("no Melusine entity")
    out = AE.apply({"Hero_Melusine": raw}, steps, main="Hero_Melusine",
                   seed="t").files["Hero_Melusine"]
    assert EC.check(out, raw, name="Hero_Melusine") == []
    return {c.name: c for c in EG.parse(out).components}


def _names(c):
    return [r.path.rsplit("\\", 1)[-1] for r in c.refs]


@needs_corpus
def test_scale_by_talent_scales_a_node_by_the_talents_factor():
    node = "Secondary Ability Attack Width"
    g = _mel_apply([{"scale_by_talent": node, "talent": "Trait Dash",
                     "values": 0.3, "tag": "W", "percent": False}])
    assert _names(g[node]) == [f"{node} Scaled"]
    assert _names(g[f"{node} Scaled"])[0] == f"{node} Base"


@needs_corpus
def test_talent_number_adds_a_per_rarity_value_of_the_talent():
    g = _mel_apply([{"talent_number": "Dash Stacks", "talent": "Trait Dash",
                     "values": [1, 2, 3, 4]}])
    assert _names(g["Dash Stacks"]) == ["Dash Stacks Selector"]
    with pytest.raises(AE.AbilityEditError, match="talent = <name>"):
        _mel_apply([{"talent_number": "X", "values": [1]}])


@needs_corpus
def test_talent_number_int_writes_int_selector_value_and_format_slot():
    from rsmm.engine import corpus
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    mel = corpus.read(_MEL)
    out = AE.apply({"Hero_Melusine": mel},
                   [{"talent_number": "Quest Count", "talent": "Trait Dash",
                     "values": [10, 15, 20, 25], "int": True}],
                   main="Hero_Melusine", seed="t").files["Hero_Melusine"]
    assert EC.check(out, mel, name="Hero_Melusine") == []
    ef = EntityFile(out, "Hero_Melusine")
    sel_fields = EF.fields(ef.component("Quest Count Selector"))
    assert [f.text for f in sel_fields if f.name == "mode"][-1] == "1"
    sel_entries = next(f for f in sel_fields if f.name == "entries")
    assert all("  int " in it.text for it in sel_entries.items)
    val = next(f.text for f in EF.fields(ef.component("Quest Count")) if f.name == "value")
    assert val.startswith("int ") and "Quest Count Selector" in val
    fmt = ef.component("Skill String Desc Trait Dash")
    last_slot = [f for f in EF.fields(fmt) if f.name.startswith("obj_")][-1]
    assert last_slot.text.startswith("int ") and "Quest Count Selector" in last_slot.text


@needs_corpus
def test_talent_number_round_writes_the_damage_number_display_mode():
    from rsmm.engine import corpus
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    mel = corpus.read(_MEL)
    out = AE.apply({"Hero_Melusine": mel},
                   [{"talent_number": "Quest Count", "talent": "Trait Dash",
                     "values": [1.5, 2.5, 3.5, 4.5], "round": True}],
                   main="Hero_Melusine", seed="t").files["Hero_Melusine"]
    assert EC.check(out, mel, name="Hero_Melusine") == []
    fmt = EntityFile(out, "Hero_Melusine").component("Skill String Desc Trait Dash")
    f = [x for x in EF.fields(fmt) if x.name.startswith("obj_")][-1]
    body = fmt.body[f.offset:f.offset + f.size]
    assert struct.unpack("<I", body[-8:-4])[0] == 2


@needs_corpus
def test_a_card_text_slot_is_written_as_beowulfs_hero_name_slot():
    """Beowulf's "Skill String Desc Defense Dash" shows the hero's name as {0}
    through a text slot (#577). The slot RSMM writes is that one, byte for
    byte (with the row Beowulf's carries)."""
    from rsmm.engine import corpus
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    raw = corpus.read("EntitySettings/Heroes/Hero_Beowulf/Hero_Beowulf.entity.ot"
                      ".EntitySettingsResource.gen")
    if raw is None:
        pytest.skip("no Beowulf entity")
    ef = EntityFile(raw, "Hero_Beowulf")
    fmt = "Skill String Desc Defense Dash"
    c = ef.component(fmt)
    shipped = next(f for f in EF.fields(c) if f.name == "obj_4")
    assert ef.add_format_text_slot(fmt, "Hero_Beowulf_Common~GAM.xls", "Hero_Name", row=0) == 2
    c = ef.component(fmt)
    new = ef._format_slots(c)[0][-1]
    assert c.body[new.offset:new.offset + new.size] == \
        ef.component(fmt).body[shipped.offset:shipped.offset + shipped.size]
    assert EC.check(ef.to_bytes(), raw, name="Hero_Beowulf") == []


@needs_corpus
def test_talent_text_puts_a_text_before_a_number_on_the_card():
    """``talent_text`` then ``talent_number``: the card's {0} is the text (in
    the bank of the card's own text) and {1} the number."""
    from rsmm.engine import corpus
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    mel = corpus.read(_MEL)
    fmt_name = "Skill String Desc Trait Dash"
    before = len(EntityFile(mel, "Hero_Melusine")._format_slots(
        EntityFile(mel, "Hero_Melusine").component(fmt_name))[0])
    out = AE.apply({"Hero_Melusine": mel},
                   [{"talent_text": "Hero_Name", "talent": "Trait Dash"},
                    {"talent_number": "Dash Stacks", "talent": "Trait Dash",
                     "values": [1, 2, 3, 4]}],
                   main="Hero_Melusine", seed="t").files["Hero_Melusine"]
    assert EC.check(out, mel, name="Hero_Melusine") == []
    ef = EntityFile(out, "Hero_Melusine")
    fmt = ef.component(fmt_name)
    slots = ef._format_slots(fmt)[0]
    assert len(slots) == before + 2
    bank = next(f.text for f in EF.fields(fmt) if f.name == "value_2").split("'")[3]
    assert slots[before].text == f"text 'Text' '{bank}' 'Hero_Name'"
    assert "Dash Stacks Selector" in slots[before + 1].text
    with pytest.raises(AE.AbilityEditError, match="talent = <name>"):
        _mel_apply([{"talent_text": "Hero_Name"}])


@needs_corpus
def test_talent_number_round_with_percent_is_refused():
    with pytest.raises(AE.AbilityEditError, match="round.*percent"):
        _mel_apply([{"talent_number": "Quest Count", "talent": "Trait Dash",
                     "values": [1, 2, 3, 4], "round": True, "percent": True}])


# --- spawned entities: owner_read (#202, from #192) -----------------------------

_WISP = ("EntitySettings/Heroes/Hero_Melusine/Hero_Melusine_Wisp.entity.ot"
         ".EntitySettingsResource.gen")


@needs_corpus
def test_owner_read_reads_the_owners_part_and_switches_on_at_start_up():
    from rsmm.engine import corpus
    mel, wisp = corpus.read(_MEL), corpus.read(_WISP)
    if mel is None or wisp is None:
        pytest.skip("no Melusine family")
    files = {"Hero_Melusine": mel, "Hero_Melusine_Wisp": wisp}
    out = AE.apply(files, [{"owner_read": "Owner Max Health", "entity": "Wisp",
                            "node": "Raw Max Health"}],
                   main="Hero_Melusine", seed="t").files["Hero_Melusine_Wisp"]
    assert EC.check(out, wisp, name="Hero_Melusine_Wisp") == []
    g = {c.name: c for c in EG.parse(out).components}
    owner = next(c for c in EG.parse(mel).components if c.name == "Raw Max Health")
    assert [r.guid for r in g["Owner Max Health"].refs] == [owner.guid]
    assert any(r.guid == g["Owner Max Health"].guid
               for c in g.values() if c.name.endswith("Event Initialize") for r in c.refs)
    with pytest.raises(AE.AbilityEditError, match="node"):
        AE.apply(files, [{"owner_read": "X", "entity": "Wisp"}], main="Hero_Melusine", seed="t")
    with pytest.raises(AE.AbilityEditError, match="itself"):
        AE.apply(files, [{"owner_read": "X", "node": "Raw Max Health"}],
                 main="Hero_Melusine", seed="t")


# --- presentation (#202, from #192) ----------------------------------------------


@needs_corpus
def test_sound_volume_sets_the_decoded_volume_field():
    from rsmm.engine import entity_fields as EF
    snd = "Agressive Defense FMod Event Active"
    out = _apply([{"sound_volume": snd, "value": 0.5}])
    c = next(c for c in EG.parse(out, "Hero_Red").components if c.name == snd)
    assert next(f.text for f in EF.fields(c) if f.name == "volume") == "f32 0.5"
    with pytest.raises(AE.AbilityEditError, match="not a sound"):
        _apply([{"sound_volume": "Dash Ability Anim", "value": 0.5}])


@needs_corpus
def test_curve_rewrites_a_value_anims_keys_and_length():
    """A copied value anim takes new keys (straight lines: handles a third of
    the way to each neighbour) and length; the parts after its curve still
    read, and a part that animates no number is refused."""
    from rsmm.engine import entity_fields as EF
    out = _apply([{"clone": {"Level Up Render Setting Intensity Value Anim": "Pulse"},
                   "from": "Heroes/Hero_Common/Hero_Common"},
                  {"curve": "Pulse", "keys": [[0, 1], [0.5, 2], [1, 1]], "seconds": 0.8}])
    c = next(c for c in EG.parse(out, "Hero_Red").components if c.name == "Pulse")
    f = {x.name: x.text for x in EF.fields(c)}
    raw = bytes.fromhex(f["bytes_1"].replace(" ", ""))
    assert struct.unpack_from("<II", raw, 8) == (2, 3) and len(raw) == 16 + 3 * 29 + 14
    assert struct.unpack_from("<6f", raw, 16 + 29) == pytest.approx(
        (0.5, 2, 0.5 - 0.5 / 3, 2 - 1 / 3, 0.5 + 0.5 / 3, 2 - 1 / 3))
    assert f["value_4"] == "f32 0.8" and f["value_7"] == "f32 1"
    with pytest.raises(AE.AbilityEditError, match="not a value anim"):
        _apply([{"curve": "Dash Ability Anim", "keys": [[0, 0], [1, 1]]}])
    with pytest.raises(AE.AbilityEditError, match="rise"):
        _apply([{"clone": {"Level Up Render Setting Intensity Value Anim": "Pulse"},
                 "from": "Heroes/Hero_Common/Hero_Common"},
                {"curve": "Pulse", "keys": [[0.5, 0], [0.2, 1]]}])


@needs_corpus
def test_animatic_clip_swaps_the_clip_path():
    clip = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx"
    out = _apply([{"animatic_clip": "Dash Ability Anim", "value": clip}])
    c = next(c for c in EG.parse(out, "Hero_Red").components if c.name == "Dash Ability Anim")
    assert clip.encode() in c.body
    with pytest.raises(AE.AbilityEditError, match=".fbx"):
        _apply([{"animatic_clip": "Dash Ability Anim", "value": "x.png"}])
    with pytest.raises(AE.AbilityEditError, match="not an animatic"):
        _apply([{"animatic_clip": "Agressive Defense FMod Event Active", "value": clip}])


# --- level scaling (#202, from #192) ---------------------------------------------


@needs_corpus
def test_level_linear_is_base_plus_per_level_times_the_xp_level():
    mod = "Basic Wide Attacks AP Modifier"
    out = _apply([{"level_linear": mod, "value": 2.5, "base": 10}])
    g = {c.name: c for c in EG.parse(out, "Hero_Red").components}
    assert any(r.guid == g[f"{mod} Level Linear"].guid for r in g[mod].refs)
    mul = g[f"{mod} Level Mul"]
    assert bytes.fromhex(AE.XP_LEVEL[0]) in {r.guid for r in mul.refs}
    assert g[f"{mod} Per Level"].guid in {r.guid for r in mul.refs}
    with pytest.raises(AE.AbilityEditError, match="per level"):
        _apply([{"level_linear": mod}])


@needs_corpus
def test_the_shared_level_links_name_character_commons_values():
    """A game patch that moves one fails here, not as a mod reading nothing."""
    from rsmm.engine import corpus
    rel = next(iter(corpus.rels("EntitySettings/",
                                "/Character_Common.entity.ot.EntitySettingsResource.gen")))
    g = {c.guid: c for c in EG.parse(corpus.read(rel)).components}
    for (guid, label), kind in ((AE.LEVEL_DAMAGE, "Value"), (AE.XP_LEVEL, "Value"),
                                (AE.LEVEL_DAMAGE_SELECTOR, "Value Selector")):
        c = g[bytes.fromhex(guid)]
        assert label == f"[{kind}] Character_Common\\{c.path}"


# --- statuses (#202 A2, from #192) -----------------------------------------------


@needs_corpus
def test_add_status_step_goes_through_the_donors():
    from rsmm.engine import talent_add_stat as TA
    from rsmm.engine import talent_status as TS
    if TS.donor_of("Marked")[1] is None:
        pytest.skip("no Juliet")
    from rsmm.engine import corpus
    mel = corpus.read(_MEL)
    ctl = next(c for c in EG.parse(mel).components if c.name == "Skill Controller Attack Speed")
    state = TA.owned_state(EG.parse(mel), ctl, "Attack Speed").name
    dmg = "Skill Defense Block Attack Damage"
    step = {"add_status": [dmg], "status": "Marked", "switch": state,
            "talent": "Attack Speed", "duration": 4}
    g = _mel_apply([step])
    assert f"Skill Attack Speed Marked On {dmg}" in g
    with pytest.raises(AE.AbilityEditError, match="needs a duration"):
        _mel_apply([{**step, "duration": ""}])
    with pytest.raises(AE.AbilityEditError, match="needs status"):
        _mel_apply([{"add_status": dmg, "switch": state, "talent": "Attack Speed"}])


def _status_step(status, **extra):
    from rsmm.engine import corpus
    from rsmm.engine import talent_add_stat as TA
    mel = corpus.read(_MEL)
    if mel is None:
        pytest.skip("no Melusine entity")
    ctl = next(c for c in EG.parse(mel).components if c.name == "Skill Controller Attack Speed")
    state = TA.owned_state(EG.parse(mel), ctl, "Attack Speed").name
    dmg = "Skill Defense Block Attack Damage"
    return dmg, {"add_status": [dmg], "status": status, "switch": state,
                 "talent": "Attack Speed", **extra}


def _mel_file(steps):
    from rsmm.engine import corpus
    from rsmm.engine.entity_graph_edit import EntityFile
    raw = corpus.read(_MEL)
    out = AE.apply({"Hero_Melusine": raw}, steps, main="Hero_Melusine",
                   seed="t").files["Hero_Melusine"]
    return EntityFile(out, "Hero_Melusine")


@needs_corpus
def test_add_status_custom_key_copies_marked_with_the_keys_id():
    dmg, step = _status_step("blood-wolf:Frostbite", duration=4, amount=2.5)
    ef = _mel_file([step])
    mod = f"Skill Attack Speed Frostbite On {dmg}"
    assert ef.get_value(mod, "modifier_id") == 0xAF14EC8D
    assert ef.get_value(mod, "duration") == pytest.approx(4)
    assert ef.get_value(mod, "amount") == pytest.approx(2.5)
    with pytest.raises(AE.AbilityEditError, match="needs a duration"):
        _mel_apply([{**step, "duration": None}])
    with pytest.raises(AE.AbilityEditError, match="already applies"):
        _mel_apply([step, step])


@needs_corpus
def test_add_status_amount_is_refused_for_a_vanilla_status():
    _dmg, step = _status_step("Marked", duration=4, amount=2)
    with pytest.raises(AE.AbilityEditError, match="only a custom status takes one"):
        _mel_apply([step])


@needs_corpus
@pytest.mark.parametrize("key", [":X", "m:"])
def test_add_status_malformed_custom_key_fails(key):
    _dmg, step = _status_step(key, duration=4)
    with pytest.raises(AE.AbilityEditError, match="must be"):
        _mel_apply([step])


@needs_corpus
def test_add_status_vanilla_bleed_is_unchanged():
    dmg, step = _status_step("Bleed")
    g = _mel_apply([step])
    assert f"Skill Attack Speed Bleed On {dmg}" in g


@needs_corpus
def test_owner_read_activates_in_event_init_on_melody_zone():
    """Entities whose start-up state is ``Event Init`` (e.g. melody zone
    attacks) can use ``owner_read`` and activate the reader first."""
    from rsmm.engine import corpus
    red = corpus.read(
        "EntitySettings/Heroes/Hero_Red/Hero_Red.entity.ot.EntitySettingsResource.gen")
    zone = corpus.read(
        "EntitySettings/Objects/Melodies/Deal_Damage_Around_Zone_Attack.entity.ot.EntitySettingsResource.gen")
    assert red is not None and zone is not None
    res = AE.apply(
        {"Hero_Red": red, "Hero_Red_Zone": zone},
        [
            {"entity": "Hero_Red_Zone", "owner_read": "Zone Mult Reader",
             "node": "Primary Ability Damage Multiplier Default"},
            {"entity": "Hero_Red_Zone", "link": "Damage Multiplier Value.value",
             "to": "Zone Mult Reader"},
        ],
        main="Hero_Red",
        seed="test:event_init",
        refs={"Hero_Red": "Heroes\\Hero_Red\\Hero_Red.entity.ot",
              "Hero_Red_Zone": "Heroes\\Hero_Red\\Hero_Red_Zone.entity.ot"},
    )
    g = {c.name: c for c in EG.parse(res.files["Hero_Red_Zone"], "Hero_Red_Zone").components}
    assert g["Event Init"].refs[0].guid == g["Zone Mult Reader"].guid
    assert any(r.guid == g["Zone Mult Reader"].guid for r in g["Damage Multiplier Value"].refs)


@needs_corpus
def test_replace_subobject_supports_collector_selector_lists():
    """``replace_subobject`` handles ``oCEntityCollectorSelectorSettings`` fields
    like ``NamedEventSender.targets[0]`` and ``Modifier.sources?[0]``."""
    from rsmm.engine import corpus
    from rsmm.engine.entity_graph_edit import EntityFile
    rel = "EntitySettings/Character_Common/Character_Common.entity.ot.EntitySettingsResource.gen"
    cc = corpus.read(rel)
    assert cc is not None
    out = AE.apply(
        {"Character_Common": cc},
        [
            {"clone": ["ROSE_SEED_EXPLODE Event Sender"],
             "rename": {"ROSE_SEED_EXPLODE Event Sender": "Test All Heroes Sender"}},
            {"replace_subobject": "Test All Heroes Sender.targets[0]",
             "donor": "Shatter Applies VULNERABLE Modifier.sources?[0]"},
        ],
        main="Character_Common",
        seed="test:collector",
    ).files["Character_Common"]
    ef = EntityFile(out, "Character_Common")
    c = ef.component("Test All Heroes Sender")
    subs = ef.subtree({c.index - 1})
    assert len(subs) == 1
    assert ef._class(subs[0]) == "oCDtHeroEntityCollectorSettings"
    assert b"Hero_Romeo" not in ef.objects[subs[0]]


@needs_corpus
def test_read_supports_bool_value_slots():
    """``read`` can wire a bool value slot (union type 2) with an explicit accessor."""
    out = _apply([
        {"read": "Trait Ability Controller.value_10",
         "to": "Is Trait Ability Active Condition",
         "accessor": 0x103b05af},
    ])
    assert 0x103b05af in _accessors(out, "Trait Ability Controller",
                                    "Is Trait Ability Active Condition")


@needs_corpus
def test_animatic_clip_uses_custom_clip_lengths():
    """``animatic_clip`` sets ``oCCinematic`` duration from ``clip_lengths`` for custom clips."""
    from rsmm.engine import corpus
    from rsmm.engine.entity_graph_edit import _B, EntityFile
    rel = "EntitySettings/Enemies/Wolves/Wolves_Model.entity.ot.EntitySettingsResource.gen"
    wm = corpus.read(rel)
    assert wm is not None
    clip = "Characters\\Enemies\\Wolves\\Animations\\Hero_Test_Leap.fbx"
    out = AE.apply(
        {"Wolves_Model": wm},
        [{"animatic_clip": "Attack Giant Leap Anim", "value": clip}],
        main="Wolves_Model",
        seed="test:clip_len",
        clip_lengths={clip: 0.6667},
    ).files["Wolves_Model"]
    ef = EntityFile(out, "Wolves_Model")
    c = ef.component("Attack Giant Leap Anim")
    assert clip.encode("ascii") in c.body
    p = bytes(ef.objects[c.index - 1])
    pos = p.find(_B + struct.pack("<I", ef._class_index("oCCinematic")))
    cnt = struct.unpack_from("<I", p, pos + 8)[0]
    dur = struct.unpack_from("<f", p, pos + 12 + 4 * cnt)[0]
    assert dur == pytest.approx(0.6667)


@needs_corpus
def test_set_updates_resource_value_slots():
    """``set`` writes a new asset path into a ``resource`` value union slot."""
    from rsmm.engine import corpus
    from rsmm.engine import entity_fields as EF
    rel = "EntitySettings/Enemies/Wolves/Wolves_Model.entity.ot.EntitySettingsResource.gen"
    wm = corpus.read(rel)
    assert wm is not None
    mat = "Characters\\Enemies\\Wolves\\Textures\\M_Hero_Test_BigWolf.mat.ot"
    out = AE.apply(
        {"Wolves_Model": wm},
        [{"set": "Character Mesh.value_15", "value": mat}],
        main="Wolves_Model",
        seed="test:res_set",
    ).files["Wolves_Model"]
    c = next(c for c in EG.parse(out, "Wolves_Model").components if c.name == "Character Mesh")
    f15 = next(f for f in EF.fields(c) if f.name == "value_15")
    assert mat.replace("\\", "\\\\") in f15.text


@needs_corpus
def test_set_refuses_a_blank_resource_slot_and_leaves_it_intact():
    """A sourced resource slot has no package to keep: ``set`` refuses and rolls back."""
    from rsmm.engine import corpus
    from rsmm.engine.entity_graph_edit import EntityEditError, EntityFile
    rel = "EntitySettings/Heroes/Hero_Kintaro/Hero_Kintaro.entity.ot.EntitySettingsResource.gen"
    raw = corpus.read(rel)
    assert raw is not None
    ef = EntityFile(raw, "Hero_Kintaro")
    with pytest.raises(EntityEditError, match="blank resource"):
        ef.set_value("Character Mesh Kintaro", "value_21", "Characters\\X\\M_X.mat.ot")
    assert ef.to_bytes() == raw


@needs_corpus
def test_clone_as_new_clears_override():
    """``clone`` with ``as_new = True`` turns an override into a new component."""
    from rsmm.engine import corpus
    rel = "EntitySettings/Enemies/Wolves/Wolves_Model.entity.ot.EntitySettingsResource.gen"
    wm = corpus.read(rel)
    assert wm is not None
    res = AE.apply(
        {"Wolves_Model": wm},
        [{"clone": {"Character Mesh": "Alt Character Mesh"}, "as_new": True}],
        main="Wolves_Model",
        seed="test:as_new",
    )
    out = res.files["Wolves_Model"]
    assert EC.check(out, wm, name="Wolves_Model") == []
    by_name = {c.name: c for c in EG.parse(out, "Wolves_Model").components}
    assert by_name["Character Mesh"].override is not None
    alt = by_name["Alt Character Mesh"]
    assert alt.override is None
    assert "Wolf_Alpha_GEO.fbx" in "".join(alt.literals)


# --- text slots (#475) ------------------------------------------------------------

def _text_slot(raw, comp, field):
    """``(field text, union payload)`` of ``comp``'s text slot ``field``."""
    from rsmm.engine.entity_graph_edit import _B, EntityFile
    ef = EntityFile(raw, "Hero_Red")
    c, f, at = ef._field(comp, field)
    p = bytes(ef.objects[c.index - 1][at + f.offset:at + f.offset + f.size])
    union = _B + struct.pack("<I", [x.name for x in ef.cf.classes].index("oCEntityValueUnion"))
    u = p.find(union)
    return f.text, p[u + 16:-8]                     # up to the union's and picker's ENDs


def test_text_payload_size_reads_a_localized_key_and_fails_closed():
    from rsmm.engine.entity_graph_edit import _E, _TEXT_EMPTY, _text_payload_size

    def lstr(s):
        return struct.pack("<I", len(s)) + s
    beowulf = (lstr(b"") + struct.pack("<I", 3) + lstr(b"Text")
               + lstr(b"Hero_Beowulf_Common~GAM.xls") + struct.pack("<i", 2)
               + lstr(b"Ability_Trait_Desc"))
    assert _text_payload_size(b"xx" + beowulf + _E, 2) == len(beowulf)
    assert _text_payload_size(_TEXT_EMPTY + _E, 0) == len(_TEXT_EMPTY)
    assert _text_payload_size(beowulf + b"junk", 0) is None
    assert _text_payload_size(beowulf[:-3], 0) is None


@needs_corpus
def test_read_points_a_literal_text_slot_at_a_string_format():
    """A trait description shipped as a localized key reads a String Format,
    the way Hero_Piper's does: the accessor after the link, a blank payload."""
    from rsmm.engine.entity_graph_edit import _TEXT_EMPTY
    slot = ("Trait Ability Controller", "value_18")
    text, _ = _text_slot(_raw(), *slot)
    assert text.startswith("text 'Text'")
    out = _apply([{"read": ".".join(slot), "to": "Basic Attack Desc Format",
                   "accessor": 0x13800D8D}])
    assert _accessors(out, slot[0], "Basic Attack Desc Format") == [0x13800D8D]
    text, payload = _text_slot(out, *slot)
    assert "<- [String Format]" in text and payload == _TEXT_EMPTY


@needs_corpus
def test_label_format_builds_a_string_format_for_a_text_slot():
    slot = ("Trait Ability Controller", "value_18")
    out = _apply([{"label_format": ".".join(slot), "text": "Momentum +{0}",
                   "inputs": [{"node": "Combo Points Counter", "accessor": 0x1163B1E9,
                               "type": "int"}]}])
    fmt = _part(out, "Trait Ability Controller value_18 Format")
    assert fmt.cls == "oCEntityCpntStringFormatValueSettings"
    assert _accessors(out, slot[0], fmt.name) == [0x13800D8D]
    assert b"Momentum +{0}" in out


@needs_corpus
def test_label_format_rejects_a_slot_the_part_does_not_have():
    with pytest.raises(AE.AbilityEditError, match="no value field"):
        _apply([{"label_format": "Trait Ability Controller.value_999", "text": "{0}",
                 "inputs": [{"node": "Combo Points Counter", "accessor": 1, "type": "int"}]}])


@needs_corpus
def test_link_reads_a_string_format_into_a_literal_text_slot_by_default():
    out = _apply([{"link": "Trait Ability Controller.value_18",
                   "to": "Basic Attack Desc Format"}])
    assert _accessors(out, "Trait Ability Controller", "Basic Attack Desc Format") \
        == [0x13800D8D]


@needs_corpus
def test_parts_with_a_leftover_editor_path_can_be_copied():
    """#687: the Thieves' arrow glow and effects name the part they were made
    from beside a zero GUID. They override nothing, so they copy like any other
    part and leave the real `Mesh` and `Alive Fx Default` free to override."""
    from rsmm.engine import corpus

    def read(ref):
        return corpus.read(f"EntitySettings/{ref}.entity.ot.EntitySettingsResource.gen")

    hero = "Hero_Projectile_Model"
    raw = read(f"Projectile_Model/{hero}")
    parts = ["Mesh fresnel", "Impact Arrow Fx Default", "Expired Arrow Fx Default"]
    steps = [{"clone": parts, "suffix": "",
              "from": "Enemies\\Thieves\\Thieves_Arrow_Projectile.entity.ot"},
             *({"override": x, "from": "Projectile_Model\\Projectile_Model.entity.ot"}
               for x in ("Mesh", "Alive Fx Default"))]
    out = AE.apply({hero: raw}, steps, main=hero, seed="t").files[hero]
    assert [i for i in EC.check(out, raw, name=hero) if i.error] == []
    by_name = {c.name: c for c in EG.parse(out).components}
    assert all(by_name[x].override is None for x in parts)
    model = {c.name: c.guid for c in EG.parse(read("Projectile_Model/Projectile_Model")).components}
    for x in ("Mesh", "Alive Fx Default"):
        assert by_name[x].override.guid == model[x]
