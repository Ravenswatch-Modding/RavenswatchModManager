"""`rsmm.engine.entity_scope`: a skin's hero entity files are presentation, a
changed one is gameplay. The game-backed tests skip without a game or mirror;
the table check is slow (it re-learns the pointer slots from every entity)."""

from __future__ import annotations

import pytest

from rsmm.engine import corpus
from rsmm.engine import entity_scope as ES
from rsmm.engine.entity_append import component_vector

GEN = ".entity.ot.EntitySettingsResource.gen"
SKIN = "EntitySettings/Heroes/Hero_Piper/Hero_Piper_Albino" + GEN
SUMMON = "EntitySettings/Heroes/Hero_Piper/Hero_Piper_Rat_Pet" + GEN

needs_game = pytest.mark.skipif(corpus.source() == "none", reason="needs a game install or mirror")


def test_entity_key():
    assert ES.entity_key("Heroes\\Hero_Piper\\Hero_Piper.entity.ot") == \
        "heroes/hero_piper/hero_piper.entity"
    assert ES.entity_key("EntitySettings/Heroes/Hero_Piper/X" + GEN) == "heroes/hero_piper/x.entity"
    assert ES.entity_key("Characters/Heroes/Piper.fbx") is None


def test_missing_table_means_gameplay(monkeypatch):
    monkeypatch.setattr(ES, "load_table", lambda: None)
    v = ES.check({SKIN: b"anything"})
    assert v.accepted == set() and SKIN in v.reasons


def test_outside_heroes_and_unreadable_are_gameplay():
    path = "EntitySettings/Objects/Magical_Objects/Rare/Damage_Attack" + GEN
    v = ES.check({path: b"\0" * 64, SKIN: b"not a cooked file"})
    assert v.accepted == set()
    assert set(v.reasons) == {path, SKIN}


def _gameplay_byte(raw: bytes) -> int:
    """Offset in ``raw`` of a raw data byte inside a non-presentation record."""
    f = ES.EntityFile(raw, ES.load_table()["slots"])
    pos, starts = 0, []
    for sec in f.cf.sections:
        pos = raw.find(sec.payload, pos)
        starts.append(pos)
        pos += len(sec.payload)
    for c in f.components:
        if c.cls in ES.PRESENTATION_CLASSES:
            continue
        p = f.cf.sections[c.index].payload
        head = len(p) - len(c.body)
        for tok in f.scan(p):
            if tok[0] == "byte" and tok[1] >= head:
                return starts[c.index] + tok[1]
    raise AssertionError("no gameplay record")


@needs_game
def test_shipped_skin_is_cosmetic_and_a_changed_one_is_not():
    raw = corpus.read(SKIN)
    v = ES.check({SKIN: raw})
    assert SKIN in v.accepted, v.reasons
    assert SKIN.replace(".ot.EntitySettingsResource.gen", ".UsedRscCache.ot") in v.accepted

    b = bytearray(raw)
    b[_gameplay_byte(raw)] ^= 1
    v = ES.check({SKIN: bytes(b)})
    assert SKIN not in v.accepted and SKIN in v.reasons


@needs_game
def test_summon_copy_at_a_new_path_matches_its_twin():
    raw = corpus.read(SUMMON)
    copy = SUMMON.replace("Hero_Piper_Rat_Pet", "Hero_Piper_Test_Rat_Pet")
    v = ES.check({copy: raw})
    assert copy in v.accepted, v.reasons

    b = bytearray(raw)
    b[_gameplay_byte(raw)] ^= 1
    assert copy in ES.check({copy: bytes(b)}).reasons


def test_oversized_file_is_gameplay_unread():
    v = ES.check({SKIN: bytes(ES.MAX_BYTES + 1)})
    assert v.reasons[SKIN] == "is larger than any hero entity the check reads"


@needs_game
def test_component_left_out_of_the_vector_is_gameplay():
    """Every record still matches, but the game no longer attaches one."""
    raw = corpus.read(SKIN)
    f = ES.EntityFile(raw)
    trailer = f.cf.sections[-1].payload
    o, ids = component_vector(trailer)
    gone = next(c.index - 1 for c in f.components if c.cls not in ES.PRESENTATION_CLASSES)
    kept = [x for x in ids if x != gone]
    new = (trailer[:o] + len(kept).to_bytes(4, "little")
           + b"".join(x.to_bytes(4, "little") for x in kept) + trailer[o + 4 + 4 * len(ids):])
    at = raw.rfind(trailer)
    v = ES.check({SKIN: raw[:at] + new + raw[at + len(trailer):]})
    assert SKIN not in v.accepted and SKIN in v.reasons


@needs_game
@pytest.mark.slow
def test_table_matches_the_game():
    assert ES.main(["--check"]) == 0


def test_an_editor_leftover_keeps_the_key_the_table_has():
    """A record with a zero GUID and a path overrides nothing (#687), but the
    table and the store's copy of the check key it by that zero GUID and count
    it as linked; both sides must keep agreeing."""
    from rsmm.engine import entity_graph as EG

    def record(**kw):
        return EG.Component(1, "oCEntityCpntStateSettings", "S", "", b"\2" * 16,
                            kw.pop("override", None), **kw)

    leftover = record(leftover="[State] Hero_Common\\Base\\S")
    assert ES._record_key(leftover) == "00" * 16 and ES._has_link(leftover)
    override = record(override=EG.Ref(b"\3" * 16, "[State] Hero_Common\\Base\\S"))
    assert ES._record_key(override) == "03" * 16 and ES._has_link(override)
    assert ES._record_key(record()) == "02" * 16 and not ES._has_link(record())
