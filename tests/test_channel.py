"""A button's channel is written (``hero_ability._continuous_attack``), not copied.

It replaces a copy of four parts of Piper's basic attack. That file is only the
reference here: no build reads it (``tests/test_step_donors.py``)."""

from __future__ import annotations

import pytest

from rsmm.engine import corpus
from rsmm.engine import entity_parts as P
from rsmm.engine import hero_ability as HA
from rsmm.engine import talent_writer as TW
from rsmm.engine.entity_graph_edit import EntityFile

#: The part as Piper names it -> as a button ``T`` does.
_PARTS = {
    "Basic Attack Default Delay": "T Delay",
    "Basic Attack Delay Operation Default": "T Delay Operation",
    "Basic Attack Release Duration Operation": "T Release Duration Operation",
    "Basic Attack Continuous Attack": "T Continuous Attack",
}


def _channel(**spec) -> tuple[dict, dict]:
    """(Piper's four parts, the four a channel of ``spec`` writes), by name."""
    rel = "EntitySettings/Heroes/Hero_Piper/Hero_Piper.entity.ot.EntitySettingsResource.gen"
    raw = corpus.read(rel)
    if raw is None:
        pytest.skip("Hero_Piper not available (no mirror or game install)")
    ef = EntityFile(raw, "Hero_Piper")
    HA._continuous_attack(ef, TW.TalentWriter(ef, "s", "G"), spec, tag="T",
                          state=TW.link_to(ef, "State Basic Attack"),
                          on_tick=TW.link_to(ef, "Event Basic Attack Shoot Active"))
    ef.set_ref("T Continuous Attack", "controller", "Basic Attack Controller")
    new = EntityFile(ef.to_bytes(), "Hero_Piper")
    written = {n: new.component(n) for n in _PARTS.values()}
    return {n: new.component(n) for n in _PARTS}, written


def _values(c, names: dict[bytes, str]) -> dict:
    def same(v):
        if isinstance(v, P.Link):
            return names.get(v.guid, v)
        if isinstance(v, P.Num) and v.source is not None:
            return (v.type, v.value, v.unit, v.key, names.get(v.source.guid, v.source))
        return v
    return {"cls": c.cls, "flags": c.flags, **{k: same(v) for k, v in P.decode(c).items()}}


def test_pipers_numbers_write_pipers_parts():
    """An interval of 0.15 s with no ``release`` is his attack, part for part."""
    piper, written = _channel(interval=0.15)
    names = {piper[a].guid: b for a, b in _PARTS.items()}
    names |= {written[b].guid: b for b in _PARTS.values()}
    for a, b in _PARTS.items():
        assert _values(piper[a], names) == _values(written[b], names), a


def test_a_release_replaces_the_delay_it_is_added_to():
    _, written = _channel(interval=0.2, release=1.5)
    op = P.decode(written["T Release Duration Operation"])
    assert (op["a"], op["b"]) == (P.Num.f32(0), P.Num.f32(1.5))
    assert P.decode(written["T Delay"])["value"] == P.Num.f32(0.2)
