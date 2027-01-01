"""The parts of a target search (``targeting``) are written, not copied.

Each must be the shipped part it replaced, field by field and with the objects
each owns: Kintaro's "Skill Attack Quest Lightning ..." set for a search, his
thrown axe's rebound for a chain. Their files are only the reference here: no
build reads them (``tests/test_step_donors.py``).
"""

from __future__ import annotations

import re
import struct

import pytest

from rsmm.engine import corpus
from rsmm.engine import entity_fields as EF
from rsmm.engine import entity_parts as P
from rsmm.engine import talent_writer as TW
from rsmm.engine import targeting as T
from rsmm.engine.entity_graph_edit import EntityFile

_KINTARO = "EntitySettings/Heroes/Hero_Kintaro/Hero_Kintaro.entity.ot.EntitySettingsResource.gen"
_DONOR = "Skill Attack Quest Lightning "
_ROLES = ("Radius", "Max Targets", "Traverser", "Target Computer", "Target Attack")


@pytest.fixture(scope="module")
def kintaro() -> EntityFile:
    """His entity with a search of ours in it, read back from finished bytes."""
    raw = corpus.read(_KINTARO)
    if raw is None:
        pytest.skip("Kintaro's entity not available (no mirror or game install)")
    ef = EntityFile(raw, "Hero_Kintaro")
    w = TW.TalentWriter(ef, "s", "Kit")
    computer = T.pick(w, {r: f"Our {r}" for r in _ROLES}, radius=5, count=3, repeat=True)
    T.attack(w, "Our Target Attack", computer, TW.link_to(ef, f"{_DONOR}Damage"))
    return EntityFile(ef.to_bytes(), "Hero_Kintaro")


def _owned(ef: EntityFile, name: str) -> list[int]:
    """The part and the sub-objects it owns, in the order it lists them."""
    c = ef.component(name)
    ids = []
    for f in EF.fields(c):
        raw = c.body[f.offset:f.offset + f.size]
        if f.kind == "ids":
            ids += struct.unpack_from(f"<{struct.unpack_from('<I', raw)[0]}I", raw, 4)
        elif f.name == "testers":               # ... any, count, ids, END
            n = next(n for n in range(1, 9)
                     if struct.unpack_from("<I", raw, len(raw) - 8 - 4 * n)[0] == n)
            ids += struct.unpack_from(f"<{n}I", raw, len(raw) - 4 - 4 * n)
    return ids


def _alike(ef: EntityFile, name: str) -> tuple:
    """Everything about a part but its name: the links to its set by role, and
    the number a linked slot falls back on (his are 10 and 8 for 5) left out."""
    def plain(raw: bytes) -> bytes:
        ours, theirs = "[{}] Hero_Kintaro\\Kit\\Our {}", \
            f"[{{}}] Hero_Kintaro\\{_DONOR.strip()}\\{_DONOR}{{}}"
        for label, role in (("Value", "Radius"), ("Value", "Max Targets"),
                            ("Gpn Traverser", "Traverser"),
                            ("Gpn Target Computer", "Target Computer")):
            part = ours if name.startswith("Our") else theirs
            link = P._lstr(part.format(label, role))
            while (i := raw.find(link)) >= 0:
                end = i + len(link) + 4                  # END of the picker
                fallback = end + 4 + 16 if raw[end:end + 4] in _READS else None
                tail = raw[end:] if fallback is None else (
                    raw[end:fallback] + bytes(4) + raw[fallback + 4:])
                raw = raw[:i - 16] + f"<{role}>".encode() + tail
        return raw

    c = ef.component(name)
    fields = {f.name: plain(c.body[f.offset:f.offset + f.size]) for f in EF.fields(c)
              if f.kind != "ids"}
    owned = _owned(ef, name)
    if "testers" in fields:                     # the ids themselves differ
        fields["testers"] = fields["testers"][:-4 - 4 * 3]
    return c.cls, c.flags, c.override, fields, [plain(bytes(ef.objects[i])) for i in owned]


_READS = {struct.pack("<I", k) for k in (TW.READ_VALUE, TW.READ_INT)}


@pytest.mark.parametrize("role", _ROLES)
def test_the_written_part_is_kintaros(kintaro, role):
    ours, theirs = _alike(kintaro, f"Our {role}"), _alike(kintaro, f"{_DONOR}{role}")
    if role == "Target Computer":
        # Between two strikes his waits on a random delay in an item's entity.
        assert b"Delay Random" in theirs[3].pop("on_each_target")
        assert P._link(ours[3].pop("on_each_target"), 0)[0].empty
    assert ours == theirs


def test_the_set_owns_what_his_does(kintaro):
    assert [len(_owned(kintaro, f"Our {r}")) for r in _ROLES] == [0, 0, 4, 1, 0]


def test_a_target_is_picked_twice_only_when_asked(kintaro):
    ef = EntityFile(kintaro.to_bytes(), "Hero_Kintaro")
    T.pick(TW.TalentWriter(ef, "t", "Kit"), {r: f"One {r}" for r in _ROLES},
           radius=5, count=1, repeat=False)
    assert ef.get_value("One Target Computer", "repeat_targets") is False
    assert ef.get_value("Our Target Computer", "repeat_targets") is True


def test_traverser_old_bytes_3_accepts_full_12_byte_span(kintaro):
    """Before the schema, `bytes_3` held both `layer` and `traversers` (12 B).
    A raw hex write to `bytes_3` still writes that full span."""
    ef = EntityFile(kintaro.to_bytes(), "Hero_Kintaro")
    c = ef.component("Our Traverser")
    span = EF.old_bytes(c, "bytes_3")
    assert span is not None and span.size == 12
    raw = bytearray(c.body[span.offset:span.offset + span.size])
    struct.pack_into("<I", raw, 0, 0x1AFFBE54)
    ef.set_value("Our Traverser", "bytes_3", raw.hex(" "))
    assert ef.get_value("Our Traverser", "layer") == 0x1AFFBE54


# -- a chain --

_AXE = "EntitySettings/Heroes/Hero_Kintaro/Hero_Kintaro_Thrown_Axe.entity.ot" \
       ".EntitySettingsResource.gen"
_WUKONG = "EntitySettings/Heroes/Hero_SunWukong/Hero_SunWukong.entity.ot" \
          ".EntitySettingsResource.gen"
_FROM_AXE = {"Counter": "Rebound Counter", "Inc": "Rebound Counter Increment Method",
             "Has First": "Flag Has First Target", "First Cond": "First Target Condition",
             "Next Computer": "Next Target Computer", "Next Traverser": "Next Target Traverser",
             "Pos Store": "Last Hit Target Position Store",
             "Radius Store": "Last Hit Target Radius Store",
             "First Gate": "Ellipse Or Target Tester"}


def _plain(raw: bytes) -> bytes:
    """``raw`` with each link cut down to the kind of part it names."""
    return re.sub(rb".{20}(\[[\w ]+\]) [\x20-\x7e]+", rb"\1", raw, flags=re.S)


def _read(ef: EntityFile, name: str) -> tuple:
    """A part's class, flags, fields and owned objects, links by kind."""
    c = ef.component(name)
    fields, ids = {}, []
    for f in EF.fields(c):
        raw = c.body[f.offset:f.offset + f.size]
        if f.kind == "ids":
            ids += struct.unpack_from(f"<{struct.unpack_from('<I', raw)[0]}I", raw, 4)
            continue
        if f.name in ("testers", "test", "teleported"):     # ... count, ids, END
            n = next(n for n in range(1, 9)
                     if struct.unpack_from("<I", raw, len(raw) - 8 - 4 * n)[0] == n)
            ids += struct.unpack_from(f"<{n}I", raw, len(raw) - 4 - 4 * n)
            raw = raw[:-4 - 4 * n]
        fields[f.name + "#" * (f.name in fields)] = _plain(raw)
    return c.cls, c.flags, fields, [_plain(bytes(ef.objects[i])) for i in ids]


@pytest.fixture(scope="module")
def axe() -> EntityFile:
    """Kintaro's thrown axe with a chain of ours in it, read back."""
    raw = corpus.read(_AXE)
    if raw is None or corpus.read(_WUKONG) is None:
        pytest.skip("the axe's entity not available (no mirror or game install)")
    ef = EntityFile(raw, "Hero_Kintaro_Thrown_Axe")
    hit = TW.link_to(ef, next(c.name for c in ef.graph().components
                              if c.cls == "oCDtEntityCpntDamageSettings"))
    T.chain(TW.TalentWriter(ef, "s", "Kit"), "Our", radius=9, jumps=3, reach=7, delay=0.2,
            damage=hit, jump_damage=hit)
    return EntityFile(ef.to_bytes(), "Hero_Kintaro_Thrown_Axe")


@pytest.mark.parametrize("part", _FROM_AXE)
def test_the_written_chain_part_is_the_axes(axe, part):
    ours, theirs = _read(axe, f"Our {part}"), _read(axe, _FROM_AXE[part])
    differs = {
        # Its own count and events; the axe returns when its count is full.
        "Counter": {"on_full", "max", "increment_event", "decrement_event", "set_event"},
        "Has First": {"while_active"},          # the axe's shows a debug mesh
        # Ours picks again for each jump, and looks at nothing (no score reads
        # where the hero faces); the axe keeps its target while it flies.
        "Next Computer": {"origin", "lock_targets", "prune_while_locked"}}
    assert {k for k in theirs[2] if ours[2][k] != theirs[2][k]} == differs.get(part, set())
    assert ours[:2] == theirs[:2] and len(ours[3]) == len(theirs[3])
    if part == "Next Computer":                 # the axe works out its distance
        reach = theirs[3][0].replace(b"[Multi values operations]", b"[Value]")
        assert ours[3] == [reach.replace(struct.pack("<I", 0x17AE7811),
                                         struct.pack("<I", TW.READ_VALUE))]
    elif part == "Next Traverser":              # the axe's first circle is the hero's
        wukong = EntityFile(corpus.read(_WUKONG), "Hero_SunWukong")
        around_last = _read(wukong, "Primary Ability Next Target Traverser")[3][0]
        ours[3][0] = ours[3][0].replace(b"[Value Selector]", b"[Value]")    # his is set outright
        assert _classless(ours[3][0]) == _classless(around_last)
        assert ours[3][1:] == theirs[3][1:]
    else:
        assert ours[3] == theirs[3]


def _classless(raw: bytes) -> bytes:
    """``raw`` without class indices, which differ from file to file."""
    return re.sub(re.escape(P._B) + b"....", P._B, raw[4:], flags=re.S)


def test_a_chain_counts_its_first_hit(axe):
    assert EF.named(axe.component("Our Counter"), "max").text == "int 4"
    assert axe.get_value("Our Chain Limit", "value") == 4


def test_a_new_chain_stops_the_one_still_running(axe):
    """Whatever ``End`` switches off, ``Start`` does before it searches."""
    off = {n: EF.named(axe.component(f"Our {n}"), "on_enter_deactivate").text
           for n in ("Start", "End")}
    assert off["Start"] == off["End"]
    for part in ("Active", "Computer", "Next Computer", "Has First", "Has Next", "Chain Timer"):
        assert f"Our {part}" in off["End"]
