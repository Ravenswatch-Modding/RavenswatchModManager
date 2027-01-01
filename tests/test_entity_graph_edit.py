"""Graph edits on an entity file: the ability editor's primitives.

Every test works on Piper, whose file has 787 components and 468 owned
sub-objects: the case where a copy that forgot its sub-objects, or remapped a
number that was not a pointer, would load and misbehave silently."""

from __future__ import annotations

import pytest

from rsmm.engine import corpus
from rsmm.engine import entity_check as CK
from rsmm.engine import entity_fields as EF
from rsmm.engine import entity_graph_edit as EE

PIPER = "EntitySettings/Heroes/Hero_Piper/Hero_Piper.entity.ot.EntitySettingsResource.gen"
JULIET = "EntitySettings/Heroes/Hero_Juliet/Hero_Juliet.entity.ot.EntitySettingsResource.gen"
needs = pytest.mark.skipif(corpus.read(PIPER) is None, reason="no hero corpus")


def _piper() -> EE.EntityFile:
    return EE.EntityFile(corpus.read(PIPER), "Hero_Piper")


def _field(ef: EE.EntityFile, comp: str, name: str) -> EF.Field:
    return next(f for f in EF.fields(ef.component(comp)) if f.name == name)


@needs
def test_an_unedited_file_writes_back_byte_identical():
    raw = corpus.read(PIPER)
    assert EE.EntityFile(raw).to_bytes() == raw


@needs
def test_every_sub_object_in_piper_has_one_known_owner():
    owned, ambiguous = _piper().pointers()
    assert len(owned) == 466 and ambiguous == {}       # 468 before Update 6


@needs
def test_subtree_sees_an_in_place_edit_of_the_same_length():
    """``subtree``'s cached scan is dropped when a pointer is re-packed in
    place (the file keeps its size, as every clone's re-pointing does)."""
    import struct

    ef = _piper()
    owned, _ = ef.pointers()
    x, ptr = min(owned.items())
    assert x in ef.subtree({ptr.owner})
    # point it at a component instead: a component is never a sub-object
    struct.pack_into("<I", ef.objects[ptr.owner], ptr.offset, ef.component_ids[0])
    assert x not in ef.subtree({ptr.owner})
    assert x not in ef.pointers()[0]


@needs
def test_a_scan_shared_by_two_loads_of_one_file_does_not_leak_an_edit():
    """Scans are shared across EntityFile instances of the same bytes (a kit
    reloads the same entities hundreds of times); an edit to one load must
    not reach the other, and the shared answer must be the fresh one."""
    import struct

    a, b = _piper(), _piper()
    assert a.pointers() == b.pointers() == a._scan_pointers()
    owned, _ = a.pointers()
    x, ptr = min(owned.items())
    struct.pack_into("<I", a.objects[ptr.owner], ptr.offset, a.component_ids[0])
    assert x not in a.pointers()[0]
    assert x in b.pointers()[0] and x in b.subtree({ptr.owner})
    assert a.pointers() == a._scan_pointers()


@needs
def test_writing_with_the_emitted_cf_matches_a_reparse_and_leaves_it_alone():
    from rsmm.engine import cooked
    from rsmm.engine.entity_append import place_new_components

    ef = _piper()
    names = [c.name for c in ef.graph().groups()["Ability Secondary"]]
    ef.clone(names, rename={n: n + " B" for n in names},
             group={"Ability Secondary": "Ability Secondary B"}, seed="t")
    names = {c.index - 1: c.name for c in ef.graph().components}
    raw = ef._emit()
    trailer = bytes(ef.cf.sections[-1].payload)
    emitted = cooked.emit(ef.cf)
    assert place_new_components(emitted, ef._first_new, names, cf=ef.cf) == raw
    assert place_new_components(emitted, ef._first_new, names) == raw
    assert bytes(ef.cf.sections[-1].payload) == trailer


@needs
def test_a_cloned_ability_links_to_its_copies_and_owns_its_own_sub_objects():
    ef = _piper()
    n0 = len(ef.objects)
    names = [c.name for c in ef.graph().groups()["Ability Secondary"]]
    ef.clone(names, rename={n: n + " B" for n in names},
             group={"Ability Secondary": "Ability Secondary B"}, seed="t")
    g = ef.graph()
    idx = g.by_guid()
    new = [c for c in g.components if c.group == "Ability Secondary B"]
    assert len(new) == len(names)
    targets = [idx[r.guid].group for c in new for r in c.refs if r.guid in idx]
    assert "Ability Secondary B" in targets and "Ability Secondary" not in targets
    for c in new:                                    # paths name the copies too
        for r in c.refs:
            if r.guid in idx and idx[r.guid].group == "Ability Secondary B":
                assert "\\Ability Secondary B\\" in r.path and r.path.endswith(" B")
    owned, ambiguous = ef.pointers()
    copied = [x for x in owned if x >= n0]
    assert copied and all(owned[x].owner >= n0 for x in copied)
    assert not [x for x in owned if x < n0 and owned[x].owner >= n0]
    assert ambiguous == {}
    # The copy can itself be copied: nothing about it is special.
    again = [c.name for c in new]
    ef.clone(again, rename={n: n + "2" for n in again},
             group={"Ability Secondary B": "Ability Secondary C"}, seed="t2")
    assert len(ef.graph().groups()["Ability Secondary C"]) == len(names)


@needs
def test_literals_and_references_are_edited_by_field_name():
    ef = _piper()
    ef.set_value("Primary Ability Shots Delay", "value", 0.2)
    assert _field(ef, "Primary Ability Shots Delay", "value").text == "f32 0.2"
    ef.set_ref("Primary Ability Shoot Timer", "on_end", "State Secondary Ability")
    assert _field(ef, "Primary Ability Shoot Timer", "on_end").text.endswith(
        "\\Ability Secondary\\State Secondary Ability")
    ef.add_ref("State Secondary Ability", "activates", "Primary Ability Shoot Timer")
    assert len(_field(ef, "State Secondary Ability", "activates").items) == 1
    ef.remove_ref("State Secondary Ability", "activates", 0)
    assert _field(ef, "State Secondary Ability", "activates").items == []
    ef.set_ref("Primary Ability Shoot Timer", "on_end", None)
    assert _field(ef, "Primary Ability Shoot Timer", "on_end").text == "(none)"


@needs
def test_a_value_repoint_that_would_misread_its_target_is_refused_and_undone():
    """An int count re-pointed at an f32 value would read the float's bits as
    a count (the ~22-rats bug). The edit is refused and the file untouched."""
    raw = corpus.read(PIPER)
    ef = EE.EntityFile(raw, "Hero_Piper")
    with pytest.raises(EE.EntityEditError):
        ef.set_ref("Primary Ability Shoot Timer", "count", "Primary Ability Shots Delay")
    assert ef.to_bytes() == raw


BEOWULF = "EntitySettings/Heroes/Hero_Beowulf/Hero_Beowulf.entity.ot.EntitySettingsResource.gen"


@pytest.mark.skipif(corpus.read(BEOWULF) is None, reason="no Beowulf")
def test_a_scalar_inside_an_object_field_is_set_by_index():
    # A spawner's transform: position (0-2), a vec3, rotation in radians
    # (4-6, yaw = 5), a vec3, scale (8-10). Turning the shockwave sideways is
    # its yaw, and nothing else in the file may move.
    raw = corpus.read(BEOWULF)
    ef = EE.EntityFile(raw, "Hero_Beowulf")
    spawner = "Primary Ability Effect Spawner"
    ef.set_value(spawner, "transform[5]", 1.5707964)
    lits = _field(ef, spawner, "transform").text.split("  ")
    assert lits[5] == "f32 1.5708"
    assert lits[4] == "f32 0" and lits[6] == "f32 0" and lits[8] == "f32 1"
    out = ef.to_bytes()
    assert len(out) == len(raw)
    assert sum(a != b for a, b in zip(out, raw, strict=True)) <= 4   # one f32
    ef = EE.EntityFile(raw, "Hero_Beowulf")
    # The yaw a hero's ability spawn honours is the one in `position`.
    ef.set_value(spawner, "position[8]", -1.5707964)
    pos = _field(ef, spawner, "position").text.split("  ")
    assert pos[8] == "f32 -1.5708" and pos[7] == "f32 0" and pos[9] == "f32 0"
    # A vector inside an object: position's `vec3 0 0 1` (its local forward).
    ef.set_value(spawner, "position[1]", [1, 0, 0])
    assert _field(ef, spawner, "position").text.split("  ")[1] == "vec3 1 0 0"
    with pytest.raises(EE.EntityEditError, match="give 3 numbers"):
        ef.set_value(spawner, "position[1]", 1.0)
    with pytest.raises(EE.EntityEditError, match="no index 11"):
        ef.set_value(spawner, "transform[11]", 1.0)


@needs
def test_a_reference_and_a_string_inside_an_object_field_are_edited_by_index():
    # How a spawn is turned in the shipped data: the spawner reads a 3D node
    # whose Y angle comes from a value (reference 5 inside locator, which an
    # edit may still call by its former name, obj_4), and the
    # spawner's template says what it spawns (string 1).
    ef = _piper()
    node, spawner = "Attack Shoot 3d Node 02", "Attack Shoot Projectile Spawner 02"
    ef.set_ref(node, "obj_4[5]", "Primary Ability Shots Delay")
    assert _field(ef, node, "locator").text.endswith("\\Primary Ability Shots Delay")
    shock = "Heroes\\Hero_Beowulf\\Hero_Beowulf_Shockwave.entity.ot"
    ef.set_value(spawner, "template[1]", shock)
    assert repr(shock) in _field(ef, spawner, "template").text
    again = EE.EntityFile(ef.to_bytes(), "Hero_Piper")      # re-framed file parses
    assert repr(shock) in _field(again, spawner, "template").text
    with pytest.raises(EE.EntityEditError, match="no index 9"):
        ef.set_ref(node, "obj_4[9]", "Primary Ability Shots Delay")


@needs
@pytest.mark.skipif(corpus.read(JULIET) is None, reason="no Juliet")
def test_components_copy_across_entities_with_the_classes_they_need():
    ef = _piper()
    jul = EE.EntityFile(corpus.read(JULIET), "Hero_Juliet")
    names = [c.name for c in jul.graph().groups()["Ability Secondary"]]
    before = {c.name for c in ef.cf.classes}
    ef.clone(names, group={"Ability Secondary": "Juliet Secondary"}, seed="j", source=jul)
    assert len(ef.graph().groups()["Juliet Secondary"]) == len(names)
    assert {c.name for c in ef.cf.classes} > before     # e.g. her two-speed animatic


@pytest.mark.slow
@needs
def test_every_shipped_entity_round_trips_through_the_editor():
    for rel in corpus.rels("EntitySettings/"):
        if rel.endswith(".EntitySettingsResource.gen"):
            raw = corpus.read(rel)
            assert EE.EntityFile(raw).to_bytes() == raw, rel


ICE_CLONE = ("EntitySettings/Heroes/Hero_Snow_Queen/"
             "Hero_Snow_Queen_Ice_Clone.entity.ot.EntitySettingsResource.gen")


@pytest.mark.skipif(corpus.read(ICE_CLONE) is None, reason="no Snow Queen")
def test_setting_a_linked_number_replaces_the_link():
    """A linked value picker never reads its inline number, so writing only
    that would change nothing in game. Setting it makes it a literal, in the
    `00` + union shape every shipped literal picker has."""
    raw = corpus.read(ICE_CLONE)
    ef = EE.EntityFile(raw, "Hero_Snow_Queen_Ice_Clone")
    # Linked to a number in this file, and to one in a shared parent file.
    for part, fld, v in (("Lifetime Timer", "duration", 7.0), ("GPN Body", "value_2", 2.5)):
        assert "<-" in _field(ef, part, fld).text
        ef.set_value(part, fld, v)
        assert _field(ef, part, fld).text == f"f32 {v:g}"
    out = ef.to_bytes()
    assert len(out) < len(raw)
    # Untouched fields keep their links.
    assert "<- [Value]" in _field(ef, "Melting Timer", "duration").text


HERO_RED = "EntitySettings/Heroes/Hero_Red/Hero_Red.entity.ot.EntitySettingsResource.gen"
needs_red = pytest.mark.skipif(corpus.read(HERO_RED) is None, reason="no Red in corpus")
_ANIM = "Wolf Secondary Ability Default Anim"


def _red() -> EE.EntityFile:
    return EE.EntityFile(corpus.read(HERO_RED), "Hero_Red")


def _clean(ef: EE.EntityFile) -> EE.EntityFile:
    """``ef`` written and read back, after the checker found nothing wrong."""
    out = ef.to_bytes()
    assert not list(CK.errors(CK.check(out, corpus.read(HERO_RED), name="Hero_Red")))
    return EE.EntityFile(out, "Hero_Red")


@needs_red
def test_a_cine_bloc_start_moves_and_its_part_unlinks():
    """An animatic's timeline: bloc 1 of Red's wolf secondary fires at 0.6 s;
    moved to 0, and bloc 2's part (an Activate Entity Component bloc) cleared."""
    import struct
    ef = _red()
    _c, b1 = ef._cinebloc(_ANIM, 1)
    assert struct.unpack_from("<f", ef.objects[b1], 4)[0] == pytest.approx(0.6)
    ef.set_value(_ANIM, "cinebloc[1].start", 0.0)
    ef.set_ref(_ANIM, "cinebloc[2]", None)
    back = _clean(ef)
    _c, b1 = back._cinebloc(_ANIM, 1)
    assert struct.unpack_from("<f", back.objects[b1], 4)[0] == 0.0
    _c, b2 = back._cinebloc(_ANIM, 2)
    a, _b = back._only_picker(b2, "bloc 2")
    assert back.objects[b2][a + 8:a + 24] == bytes(16)


@needs_red
def test_a_cine_bloc_sets_only_its_start():
    with pytest.raises(EE.EntityEditError, match="only its start"):
        _red().set_value(_ANIM, "cinebloc[1].end", 1.0)
    with pytest.raises(EE.EntityEditError, match="5 cine blocs, no 9"):
        _red().set_value(_ANIM, "cinebloc[9].start", 1.0)


@needs_red
def test_a_tester_condition_can_be_retargeted():
    """A tester's `test` is a Simple Bool Test reading one state; pointing it
    elsewhere rewrites that reference, accessor and all."""
    ef = _red()
    want = ef.component("Skill Defensive Human Quest").guid
    ef.set_ref("Skill Defensive Combo Trigger Tester", "test", "Skill Defensive Human Quest")
    back = _clean(ef)
    c = back.component("Skill Defensive Combo Trigger Tester")
    at = len(back.objects[c.index - 1]) - len(c.body)
    sub = back._pointee(c, _field(back, c.name, "test"), at)
    a, _b = back._only_picker(sub, "test")
    assert bytes(back.objects[sub][a + 8:a + 24]) == want


@needs
def test_raw_bytes_take_hex_of_their_exact_size():
    ef = _piper()
    c = next(c for c in ef.graph().components
             if any(f.kind == "bytes" and f.size == 4 for f in EF.fields(c)))
    f = next(f for f in EF.fields(c) if f.kind == "bytes" and f.size == 4)
    ef.set_value(c.name, f.name, "de ad be ef")
    assert _field(ef, c.name, f.name).text.startswith("de ad be ef")
    with pytest.raises(EE.EntityEditError, match="4 byte"):
        ef.set_value(c.name, f.name, "dead")
    with pytest.raises(EE.EntityEditError, match="not hex"):
        ef.set_value(c.name, f.name, "zz zz zz zz")


@needs_red
def test_prepend_selector_entry_branches_on_state():
    import struct

    ef = _red()
    sel = "Wolf Basic Attack Clip Selector 2"
    old_n = struct.unpack_from("<I", ef.component(sel).body, _field(ef, sel, "bytes_1").offset)[0]
    ef.prepend_selector_entry(sel, "Wolf Basic Attack Clip 1", "Skill Basic Cleave")
    back = _clean(ef)
    body = back.component(sel).body
    assert struct.unpack_from("<I", body, _field(back, sel, "bytes_1").offset)[0] == old_n + 1
    assert "Wolf Basic Attack Clip 1" in _field(back, sel, "obj_2").text
    assert "Skill Basic Cleave" in _field(back, sel, "obj_2").text


def test_raw_spans_skips_node_operator_id():
    import struct

    # `0x17B29BE2` (_MUL) followed by `4` has unaligned `0x00000417` (1047) at +11.
    payload = EE._B + struct.pack("<IIII", 5, 0x17B29BE2, 4, 0) + EE._E
    spans = EE._raw_spans(payload, frozenset(), node_cls=5)
    assert all(not (a <= 11 < b) for a, b in spans)


@needs
def test_get_value_reads_what_set_value_writes_on_every_form():
    """get, set, get on each addressable form; the second get returns the new value."""
    ef = _piper()
    selector = "Albedo Mix Smooth Speed Selector"
    forms = [
        ("Primary Ability Shots Delay", "value", 0.25),          # value union (f32)
        ("Ability Trait Seed 3d Node", "value_5", False),        # value union (bool)
        ("Ability Trait Seed 3d Node", "mode", 3),               # raw u32
        ("Ability Trait Seed 3d Node", "flag_81", True),         # raw bool
        ("Smooth Value Physic Anim", "epsilon?", 0.5),           # raw f32
        (selector, "entries[0][1]", 7.0),                        # a list item's literal
    ]
    for comp, field, new in forms:
        before = ef.get_value(comp, field)
        assert before != new, (comp, field)
        ef.set_value(comp, field, new)
        assert ef.get_value(comp, field) == pytest.approx(new), (comp, field)
    assert ef.get_value(selector, "entries[0][1]") == 7.0
    assert ef.get_value("Primary Ability Shots Delay", "value") == 0.25
    back = EE.EntityFile(ef.to_bytes(), "Hero_Piper")
    assert back.get_value("Primary Ability Shots Delay", "value") == 0.25


@pytest.mark.skipif(corpus.read(BEOWULF) is None, reason="no Beowulf")
def test_get_value_reads_an_object_literal_by_index():
    ef = EE.EntityFile(corpus.read(BEOWULF), "Hero_Beowulf")
    spawner = "Primary Ability Effect Spawner"
    assert ef.get_value(spawner, "transform[5]") == 0.0
    ef.set_value(spawner, "transform[5]", 1.5)
    assert ef.get_value(spawner, "transform[5]") == 1.5
    assert ef.get_value(spawner, "transform[8]") == 1.0
    with pytest.raises(EE.EntityEditError, match="no index 11"):
        ef.get_value(spawner, "transform[11]")


@needs
def test_clone_renames_duplicate_names_by_path():
    """Two components in different groups can share a name; path-keyed
    ``rename`` renames each independently without overwriting the other."""
    src = _piper()
    c1 = src.component("Primary Ability Shots Delay")
    c2 = next(c for c in src.graph().components
              if c.group and c.group != c1.group and c.cls == c1.cls)
    assert c1.group != c2.group
    src.objects[c2.index - 1][:] = EE._rewrite_header(
        bytes(src.objects[c2.index - 1]), c1.name, c2.group)
    src = EE.EntityFile(src.to_bytes(), "Hero_Piper")
    p1 = f"{c1.group}\\{c1.name}"
    p2 = f"{c2.group}\\{c1.name}"

    dst = _piper()
    paths = dst.clone([p1, p2], rename={p1: "Dup A", p2: "Dup B"}, seed="dup", source=src)
    assert paths == {p1: f"{c1.group}\\Dup A", p2: f"{c2.group}\\Dup B"}
    back = EE.EntityFile(dst.to_bytes(), "Hero_Piper")
    assert back.component("Dup A").group == c1.group
    assert back.component("Dup B").group == c2.group


@needs
def test_a_link_to_an_override_part_carries_the_guid_it_overrides():
    """Piper's Base\\Mesh Skeleton overrides Character_Common's; the engine
    registers it only under that GUID, so a link must use it. Re-pointing the
    physics skeleton at it rewrites the shipped bytes exactly."""
    raw = corpus.read(PIPER)
    ef = EE.EntityFile(raw, "Hero_Piper")
    ef.set_ref("Piper PHYSIC", "ref_5", "Mesh Skeleton")
    assert ef.to_bytes() == raw


@needs
def test_accessors_know_an_override_part_by_the_guid_it_overrides():
    """A value picker links an override part by the GUID it overrides, so the
    accessor tables must answer for that GUID too, or repointing a picker at
    one raises "no value picker in this file reads a None"."""
    from rsmm.engine import cooked
    from rsmm.engine import entity_append as EA
    from rsmm.engine import entity_graph as EG

    raw = corpus.read(PIPER)
    acc = EA._Accessors(cooked.parse(raw))
    overrides = [c for c in EG.parse(raw, "Hero_Piper").components
                 if c.override is not None and any(c.override.guid)]
    assert overrides
    for c in overrides:
        assert acc.cls_of[c.override.guid] == c.cls
        assert acc.value_type(c.override.guid) == acc.value_type(c.guid)


@needs_red
def test_a_prepended_selector_entry_keeps_its_siblings_switch_mode():
    """An entry's last byte: 1 = picked again when a condition changes, 0 =
    kept until its target signals. Every shipped controller selector entry
    is 1; a 0 there kept the button on the first stance it picked (RW Mod
    Studio, 2026-12-08). Clip selectors are mostly 0 and stay that way."""
    from rsmm.engine import cooked

    def first_mode(ef, sel):
        c = ef.component(sel)
        _c, f, at = ef._field(sel, "bytes_1")
        p = bytes(ef.objects[c.index - 1])
        end = cooked._find_section_end(p, at + f.offset + 4 + len(EE._B))
        return p[end - len(EE._E) - 1]

    ef = _red()
    for sel, mode in (("Other Move Selector", 1), ("Wolf Basic Attack Clip Selector 2", 0)):
        assert first_mode(ef, sel) == mode
        ef.prepend_selector_entry(sel, "Wolf Basic Attack Clip 1", "Skill Basic Cleave")
        assert first_mode(ef, sel) == mode
