"""The parts of a target search (``targeting``) are written, not copied.

Each must be the shipped part it replaced, Kintaro's "Skill Attack Quest
Lightning ..." set, field by field and with the objects each owns. His file is
only the reference here: no build reads it (``tests/test_step_donors.py``).
"""

from __future__ import annotations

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
