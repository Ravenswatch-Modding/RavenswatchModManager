"""``fire.select``'s spawn selector is written (``hero_kit``), not copied.

It must be the shipped part it replaced, Kintaro's "Skill Power Throws Axe
Entity Selector", byte for byte apart from its name. His file is only the
reference here: no build reads it (``tests/test_step_donors.py``).
``tests/test_entity_parts.py`` decodes and re-encodes every shipped selector;
this does the same for the entries they own.
"""

from __future__ import annotations

import struct

import pytest

from rsmm.engine import cooked, corpus
from rsmm.engine import entity_parts as P
from rsmm.engine import hero_kit as HK
from rsmm.engine import talent_writer as TW
from rsmm.engine.entity_graph_edit import EntityFile

_GEN = ".entity.ot.EntitySettingsResource.gen"
_KINTARO = f"EntitySettings/Heroes/Hero_Kintaro/Hero_Kintaro{_GEN}"
_AXE = "Heroes\\Hero_Kintaro\\Hero_Kintaro_Thrown_Axe.entity.ot"


def _parts(ef: EntityFile, name: str) -> tuple:
    """A selector's header flags, its fields, and its entries' bytes."""
    c = ef.component(name)
    fields = P.decode(c)
    return c.cls, c.flags, c.override, fields, [
        bytes(ef.objects[i]) for i in fields.pop("entries")]


def test_the_written_selector_is_kintaros():
    raw = corpus.read(_KINTARO)
    if raw is None:
        pytest.skip("Kintaro's entity not available (no mirror or game install)")
    ef = EntityFile(raw, "Hero_Kintaro")
    HK._write_spawn_selector(TW.TalentWriter(ef, "s", "Kit"), "Kit Power Select 1")
    ef.set_spawn_entry("Kit Power Select 1", 0, _AXE)
    ef = EntityFile(ef.to_bytes(), "Hero_Kintaro")
    assert _parts(ef, "Kit Power Select 1") == _parts(
        ef, "Skill Power Throws Axe Entity Selector")


@pytest.mark.slow
def test_every_shipped_entry_round_trips():
    """2026-12-31: 571 entries of 271 selectors, all exact."""
    n = 0
    for rel in corpus.rels("EntitySettings/", ".EntitySettingsResource.gen"):
        raw = corpus.read(rel)
        if not raw or HK._SPAWN_ENTRY.encode() not in raw:
            continue
        ef = EntityFile(raw)
        ci = [c.name for c in ef.cf.classes].index
        for obj in ef.objects:
            if struct.unpack_from("<I", obj)[0] != ci(HK._SPAWN_ENTRY):
                continue
            b = bytes(obj)
            when = P.num_bytes(P._num(b, 4), ci)
            weight = P.num_bytes(P._num(b, 4 + len(when)), ci)
            entity = b[4 + len(when) + len(weight):]
            assert b == b[:4] + when + weight + entity, rel
            assert entity.startswith(cooked.MARK_BEGIN + struct.pack(
                "<I", ci("oCResourceWeakRef"))) and entity.endswith(cooked.MARK_END), rel
            n += 1
    if not n:
        pytest.skip("shipped entities not available")
    assert n > 500
