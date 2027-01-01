"""Readable names for positional entity fields (#628)."""

from __future__ import annotations

import re
import struct

import pytest

from rsmm.engine import ability_edit as AE
from rsmm.engine import corpus
from rsmm.engine import entity_fields as EF
from rsmm.engine import entity_graph as EG
from rsmm.engine import entity_graph_edit as EE

RED = "EntitySettings/Heroes/Hero_Red/Hero_Red.entity.ot.EntitySettingsResource.gen"
_POSITIONAL = re.compile(r"^(value|ref|bytes|obj)_\d+$")


def test_each_alias_names_one_positional_field_and_looks_like_none():
    for cls, names in EF.ALIASES.items():
        assert len(set(names.values())) == len(names), cls
        for alias, pos in names.items():
            assert _POSITIONAL.match(pos), (cls, pos)
            assert not _POSITIONAL.match(alias), (cls, alias)
            assert EF.canonical(cls, alias) == pos
            assert EF.canonical(cls, f"{alias}[2]") == f"{pos}[2]"
            assert EF.readable(cls, pos) == alias
    assert EF.canonical("oCEntityCpntTimerSettings", "value_28") == "value_28"


@pytest.mark.slow
@pytest.mark.skipif(corpus.read(RED) is None, reason="no hero corpus")
def test_every_alias_is_a_field_of_its_kind_on_every_shipped_part():
    seen: dict[str, int] = {}
    for rel in corpus.rels():
        if not rel.endswith(".entity.ot.EntitySettingsResource.gen"):
            continue
        try:
            g = EG.parse(corpus.read(rel))
        except Exception:     # noqa: BLE001 - files the parser declines are not ours to judge
            continue
        for c in g.components:
            names = EF.ALIASES.get(c.cls)
            if not names:
                continue
            seen[c.cls] = seen.get(c.cls, 0) + 1
            kinds = {f.name: f.kind for f in EF.fields(c)}
            for alias, pos in names.items():
                assert kinds.get(pos) == pos.rsplit("_", 1)[0], (rel, c.name, alias, pos)
    assert set(seen) == set(EF.ALIASES)


@pytest.mark.skipif(corpus.read(RED) is None, reason="no hero corpus")
def test_an_edit_reads_and_writes_a_field_by_either_name():
    ef = EE.EntityFile(corpus.read(RED), "Hero_Red")
    ctl = "Primary Ability Controller"
    assert ef.get_value(ctl, "cooldown") == ef.get_value(ctl, "value_4")
    ef.set_value(ctl, "cooldown", 7.5)
    assert ef.get_value(ctl, "value_4") == 7.5
    with pytest.raises(EE.EntityEditError, match=r"cooldown \(value_4\)"):
        ef.set_value(ctl, "cooldwn", 1.0)


def test_lint_suggests_the_names_the_last_apply_noted(tmp_path, capsys):
    import json

    from rsmm.cli import lint
    assert lint._lint_field_names(tmp_path) == 0          # never applied: quiet
    (tmp_path / ".rsmm_fields.json").write_text(json.dumps(
        ["Bleed Damage.value_28 -> damage"]), encoding="utf-8")
    assert lint._lint_field_names(tmp_path) == 1
    assert "Bleed Damage.value_28 -> damage" in capsys.readouterr().out


def test_corrected_aliases_keep_their_former_names():
    """Aliases the controller's field order corrected still resolve."""
    cls = "oCDtEntityCpntAbilityControllerSettings"
    for old, new, pos in (("has_cooldown?", "has_cooldown", "value_16"),
                          ("snap_direction?", "snap_direction", "value_10"),
                          ("alternate_input", "use_alternate_input", "value_21")):
        assert EF.canonical(cls, old) == EF.canonical(cls, new) == pos
        assert EF.readable(cls, pos) == new


def test_the_damage_records_former_names_still_resolve():
    """Three damage aliases moved to the names of the fields' meaning; the
    former names keep building."""
    cls = "oCDtEntityCpntDamageSettings"
    for old, new, pos in (("base_damage", "flat_damage", "value_2"),
                          ("damage", "damage_multiplier", "value_28"),
                          ("on_kill", "on_character_killed", "ref_33")):
        assert EF.canonical(cls, old) == EF.canonical(cls, new) == pos
        assert EF.readable(cls, pos) == new
    assert EF.canonical(cls, "on_kill_or_destroy") == "ref_14"


# --- old positional names, once a class has a schema -------------------------

_GRAPHIC = "oCEntityCpnt3dGraphicObjectSettings"
#: A class whose shader parameters move the number of every field after them.
#: No shipping schema has such a list ahead of a named field, so this one is
#: here for the lookup alone.
_GRAPHIC_SCHEMA = [
    ("transform_mode", "u32"), ("parent", "obj"), ("transform", "obj"), ("locator", "obj"),
    ("enabled", "value"), ("always_update", "bool"), ("uniform_scale", "bool"),
    ("has_color", "bool"), ("color", "value"), ("shader_params", "ref[]"), ("skeleton", "ref"),
    ("scale", "value"), ("scale_x", "value"), ("scale_y", "value"), ("scale_z", "value"),
    ("mesh_type", "str"), ("mesh", "str"), ("materials", "value[]")]
_CLASSES = ["oCEntityCpntValuePicker", "oCEntityCpntPicker", "oCSomeObject"]


def _obj(kind: str, tag: int) -> bytes:
    """A nested object of ``kind`` holding ``tag``, which tells it apart."""
    ci = {"value": 0, "ref": 1, "obj": 2}[kind]
    return EG._BEGIN + struct.pack("<II", ci, tag) + EG._END


def _graphic(params: int) -> EG.Component:
    def lstr(s: str) -> bytes:
        return struct.pack("<I", len(s)) + s.encode()
    body = (bytes(EF.BASE_BYTES) + struct.pack("<I", 1)
            + _obj("obj", 1) + _obj("obj", 2) + _obj("obj", 3) + _obj("value", 4)
            + b"\x01\x00\x01" + _obj("value", 5)
            + struct.pack("<I", params) + b"".join(_obj("ref", 100 + i) for i in range(params))
            + _obj("ref", 6) + b"".join(_obj("value", 7 + i) for i in range(4))
            + lstr("3D") + lstr("Meshes\\A.fbx")
            + struct.pack("<I", 2) + _obj("value", 20) + _obj("value", 21))
    return EG.Component(0, _GRAPHIC, "", "", b"", None, body=body, classes=_CLASSES)


def _positional(c: EG.Component) -> list[EF.Field]:
    return [f for f in EF._generic(c, EF._items(c)) if _POSITIONAL.match(f.name)]


@pytest.mark.parametrize("params", [0, 1, 3])
def test_an_old_name_finds_its_bytes_behind_a_list_that_moves_the_numbers(monkeypatch, params):
    c = _graphic(params)
    before = {f.name: (f.offset, f.size) for f in _positional(c)}
    monkeypatch.setitem(EF.SCHEMAS, _GRAPHIC, _GRAPHIC_SCHEMA)
    assert [f.name for f in EF.fields(c)][4:] == [n for n, _k in _GRAPHIC_SCHEMA]
    found = {n: EF.named(c, n) for n in before}
    gone = {n for n, f in found.items() if f is None}
    assert {n: (f.offset, f.size) for n, f in found.items() if f} \
        == {n: at for n, at in before.items() if n not in gone}
    # Three flags; then the two strings with the count of materials, and the
    # count of shader parameters when it is not the whole (empty) list.
    assert gone == {"bytes_6", f"bytes_{14 + params}"} | ({"bytes_8"} if params else set())
    # The same number is another field, or none, on another part.
    at_15 = found.get("value_15")
    assert (at_15 and at_15.name) == {0: "materials[0]", 1: None, 3: "scale_y"}[params]


def test_a_current_name_wins_over_an_old_one(monkeypatch):
    c = _graphic(0)
    assert EF.named(c, "value_5").offset != EF.named(c, "value_7").offset
    was = EF.named(c, "value_5").offset
    schema = [("value_5" if n == "color" else n, k) for n, k in _GRAPHIC_SCHEMA]
    monkeypatch.setitem(EF.SCHEMAS, _GRAPHIC, schema)
    f = EF.named(c, "value_5")
    assert f.name == "value_5" and f.offset != was     # the color, which has that name now
    assert EF.named(c, "enabled").offset == was


def test_a_former_name_wins_over_the_bytes_at_that_number():
    """The tester's first schema numbered two fields its own way, and manifests
    use those numbers: RENAMED is asked before the bytes are."""
    body = bytes(EF.BASE_BYTES) + b"".join(_obj("ref", i) for i in range(4)) + _obj("obj", 4) \
        + _obj("ref", 5) + _obj("ref", 6)
    c = EG.Component(0, "oCEntityCpntTesterSettings", "", "", b"", None, body=body,
                     classes=_CLASSES)
    assert EF.named(c, "ref_2").name == "deactivate_on_false"
    assert EF.named(c, "ref_4").name == "deactivate_on_true"


def test_an_unknown_name_is_still_none(monkeypatch):
    monkeypatch.setitem(EF.SCHEMAS, _GRAPHIC, _GRAPHIC_SCHEMA)
    for name in ("value_99", "bytes_6", "nope", "value_5x", "xvalue_5"):
        assert EF.named(_graphic(1), name) is None, name


#: A 3D graphic object of Red's with one shader parameter.
_MESH = "Character Mesh"


@pytest.mark.skipif(corpus.read(RED) is None, reason="no hero corpus")
def test_edits_by_an_old_name_write_what_they_wrote_before_the_schema(monkeypatch):
    def build() -> bytes:
        ef = EE.EntityFile(corpus.read(RED), "Hero_Red")
        part = _MESH
        nums = [f.name for f in EF._generic(ef.component(part), EF._items(ef.component(part)))
                if f.kind == "value" and f.text.startswith("f32")]
        assert "value_14" in nums                      # one on from a part without it
        for i, name in enumerate(nums):
            ef.set_value(part, name, 2.5 + i)
            assert ef.get_value(part, name) == 2.5 + i
        ef.set_value(part, "bytes_1", "01 00 00 00")
        ef.set_ref(part, "obj_2[0]", None)
        return ef.to_bytes()

    before = build()
    monkeypatch.setitem(EF.SCHEMAS, _GRAPHIC, _GRAPHIC_SCHEMA)
    assert build() == before


@pytest.mark.skipif(corpus.read(RED) is None, reason="no hero corpus")
@pytest.mark.parametrize("schema", [False, True])
def test_a_read_step_points_the_field_it_names(monkeypatch, schema):
    """Its slot is found by place: the number slots inside the part's object
    fields, and the values in a list, must not shift it onto another."""
    if schema:
        monkeypatch.setitem(EF.SCHEMAS, _GRAPHIC, _GRAPHIC_SCHEMA)
    ef = EE.EntityFile(corpus.read(RED), "Hero_Red")
    before = {f.name: f.text for f in _positional(ef.component(_MESH))}
    number = next(c.name for c in ef.graph().components if c.cls == "oCEntityCpntValueSettings"
                  and EF.named(c, "value").text.startswith("f32"))
    AE._read(ef, {"read": f"{_MESH}.value_14", "to": number, "accessor": 0x0FD2C964})
    after = {f.name: f.text for f in _positional(ef.component(_MESH))}
    assert {n for n in before if before[n] != after[n]} == {"value_14"}
    assert number in after["value_14"]


_COUNTER = "oCEntityCpntCounterSettings"
#: A counter's fields, from its layout. Its old ``bytes_6`` is two event names.
_COUNTER_SCHEMA = [
    ("wrap", "bool"), ("start", "value"), ("on_full", "ref"), ("on_zero", "ref"),
    ("max", "value"), ("increment_event", "str"), ("decrement_event", "str"),
    ("on_full_method", "obj"), ("on_zero_method", "obj"), ("on_change_method", "obj"),
    ("set_event", "str")]
#: What blood-wolf-pam and bloodwolf write over that span.
_GLUTTONY = " ".join((struct.pack("<I", 35) + s).hex(" ") for s in (
    b"OVERFLOWING_GLUTTONY_BLEED_KILL_INC", b"OVERFLOWING_GLUTTONY_BLEED_KILL_DEC"))
_QUEST_COUNTER = "Skill Primary Wolf Quest Proc Counter"
_LISTENER = "Preview Wolf Despawn Listener"
_SELECTOR = "Life Bar Entity to spawn"

#: class, its schema here (None: the shipped one), part, old name, hex to
#: write, and the fields those bytes are now.
_SPANS = {
    "three flags": (_GRAPHIC, _GRAPHIC_SCHEMA, _MESH, "bytes_6", "00 01 01",
                    ["always_update", "uniform_scale", "has_color"]),
    "two strings": (_COUNTER, _COUNTER_SCHEMA, _QUEST_COUNTER, "bytes_6", _GLUTTONY,
                    ["increment_event", "decrement_event"]),
    "a string": ("oCEntityCpntNamedEventListenerSettings", None, _LISTENER, "bytes_1",
                 (struct.pack("<I", 20) + b"DESPAWN_BEAR_PREVIEW").hex(" "), ["event"]),
    "an id list": ("oCEntitySelectorToSpawnEntityCpntSettings", None, _SELECTOR, "bytes_3",
                   None, ["entries"]),
}


def _span_case(monkeypatch, what: str):
    cls, schema, part, name, raw, now = _SPANS[what]
    if schema:
        monkeypatch.setitem(EF.SCHEMAS, cls, schema)
    ef = EE.EntityFile(corpus.read(RED), "Hero_Red")
    c = ef.component(part)
    old = next(f for f in EF._generic(c, EF._items(c)) if f.name == name)
    assert [f.name for f in EF.fields(c)
            if old.offset <= f.offset < old.offset + old.size] == now
    if raw is None:                                     # the same ids, the other way round
        ids = struct.unpack_from("<2I", c.body, old.offset + 4)
        raw = struct.pack("<3I", 2, *reversed(ids)).hex(" ")
    assert raw != old.text
    return cls, part, name, raw, ef


@pytest.mark.skipif(corpus.read(RED) is None, reason="no hero corpus")
@pytest.mark.parametrize("what", _SPANS)
def test_hex_over_an_old_span_writes_what_it_wrote_before_the_schema(monkeypatch, what):
    """Whatever the bytes are now. Published mods name both of a counter's
    events this way, and a listener must not take the hex for its event."""
    cls, part, name, raw, ef = _span_case(monkeypatch, what)
    ef.set_value(part, name, raw)
    after = ef.to_bytes()
    monkeypatch.delitem(EF.SCHEMAS, cls)
    ef = EE.EntityFile(corpus.read(RED), "Hero_Red")
    assert ef.to_bytes() != after
    ef.set_value(part, name, raw)
    assert ef.to_bytes() == after


@pytest.mark.skipif(corpus.read(RED) is None, reason="no hero corpus")
@pytest.mark.parametrize("what", _SPANS)
def test_an_old_span_refuses_what_it_cannot_hold_and_writes_nothing(monkeypatch, what):
    _cls, part, name, raw, ef = _span_case(monkeypatch, what)
    before = ef.to_bytes()
    size = len(bytes.fromhex(raw))
    bad = [(raw[:-3], f"is {size} byte"), (raw + " 00", f"is {size} byte"),
           ("zz", "not hex"), (3, f"is {size} bytes: give them as hex")]
    if what != "three flags":                           # a count or a length that is off
        bad.append(("01" + raw[2:], "does not read as " + ", ".join(_SPANS[what][5])))
    for value, why in bad:
        with pytest.raises(EE.EntityEditError, match=why):
            ef.set_value(part, name, value)
    if len(_SPANS[what][5]) > 1:                        # no one field to read or link
        for use in (lambda: ef.get_value(part, name), lambda: ef.set_ref(part, name, None)):
            with pytest.raises(EE.EntityEditError, match=f"has no field '{name}'; have "):
                use()
    assert ef.to_bytes() == before


@pytest.mark.skipif(corpus.read(RED) is None, reason="no hero corpus")
def test_an_old_span_keeps_a_flag_that_decides_what_is_stored(monkeypatch):
    schema = [(n, k, "!has_color") if n == "color" else (n, k) for n, k in _GRAPHIC_SCHEMA]
    monkeypatch.setitem(EF.SCHEMAS, _GRAPHIC, schema)
    ef = EE.EntityFile(corpus.read(RED), "Hero_Red")
    c = ef.component(_MESH)
    flags = [f for f in EF.fields(c) if f.name in _SPANS["three flags"][5]]
    assert [f.name for f in flags] == _SPANS["three flags"][5] and flags[2].text == "False"
    before = ef.to_bytes()
    with pytest.raises(EE.EntityEditError, match="does not read as .*has_color"):
        ef.set_value(_MESH, "bytes_6", "01 01 01")
    assert ef.to_bytes() == before
    ef.set_value(_MESH, "bytes_6", "00 01 00")
    assert ef.get_value(_MESH, "always_update") is False


@pytest.mark.skipif(corpus.read(RED) is None, reason="no hero corpus")
def test_a_field_named_as_the_bytes_it_was_still_takes_hex():
    """``bytes_6 = "00"`` on a 3D node meant false; read as text it is true."""
    ef = EE.EntityFile(corpus.read(RED), "Hero_Red")
    node = next(c.name for c in ef.graph().components if c.cls == "oCEntityCpnt3dNodeSettings")
    for raw, want in (("01", True), ("00", False)):
        ef.set_value(node, "bytes_6", raw)
        assert ef.get_value(node, "always_update") is want
    ef.set_value(node, "bytes_1", "01 00 00 00")
    assert ef.get_value(node, "transform_mode") == 1
    for bad in ("01 00", "zz"):
        with pytest.raises(EE.EntityEditError, match="bytes"):
            ef.set_value(node, "bytes_1", bad)


@pytest.mark.slow
@pytest.mark.skipif(corpus.read(RED) is None, reason="no hero corpus")
def test_old_names_find_their_bytes_on_every_shipped_layout(monkeypatch):
    """One part of each layout a class ships with: the numbers and the spans
    follow from it, and a sweep of every part takes eight minutes."""
    monkeypatch.setitem(EF.SCHEMAS, _GRAPHIC, _GRAPHIC_SCHEMA)
    layouts, moved = set(), 0
    for rel in corpus.rels("EntitySettings/", ".EntitySettingsResource.gen"):
        try:
            g = EG.parse(corpus.read(rel))
        except Exception:     # noqa: BLE001 - files the parser declines are not ours to judge
            continue
        for c in g.components:
            if c.cls not in EF.SCHEMAS:
                continue
            layout = (c.cls, *((kind, cls, end - start if kind == "raw" else 0)
                               for kind, start, end, cls in EF._items(c)))
            if layout in layouts:
                continue
            layouts.add(layout)
            fs = EF.fields(c)
            now = {f.name for f in fs}
            spans = {(x.offset, x.size) for f in fs for x in (f, *f.items)}
            for old in _positional(c):
                if EF.canonical(c.cls, old.name) in now:
                    continue                            # a current or a former name
                f = EF.named(c, old.name)
                at = (old.offset, old.size)
                assert (f and (f.offset, f.size)) == (at if at in spans else None), \
                    (rel, c.name, old.name)
                moved += c.cls == _GRAPHIC and f is not None and "[" in f.name
    assert {cls for cls, *_ in layouts} == set(EF.SCHEMAS) and moved > 50
