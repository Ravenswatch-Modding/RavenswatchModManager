"""``fire.spread`` is written (``targeting.spread``), not copied.

It replaces a copy of eighteen parts of Merlin's starfall spawner. That file is
only the reference here: no build reads it (``tests/test_step_donors.py``)."""

from __future__ import annotations

import pytest
from test_follow import _fields

from rsmm.engine import corpus
from rsmm.engine import entity_parts as P
from rsmm.engine import talent_writer as TW
from rsmm.engine import targeting as T
from rsmm.engine.entity_graph_edit import EntityFile

_RAIN = "Hero_Merlin_Starfall_Spawner"
_OURS = "Shot Spread "


def _entity(hero: str, stem: str) -> EntityFile:
    raw = corpus.read(
        f"EntitySettings/Heroes/{hero}/{stem}.entity.ot.EntitySettingsResource.gen")
    if raw is None:
        pytest.skip(f"{stem} is not available (no mirror or game install)")
    return EntityFile(raw, stem)


@pytest.fixture(scope="module")
def files() -> tuple[EntityFile, EntityFile]:
    """(the shipped starfall spawner, a hero with a spread of 3 within 10 m)."""
    rain, hero = _entity("Hero_Merlin", _RAIN), _entity("Hero_Juliet", "Hero_Juliet")
    spawner = next(c.name for c in hero.graph().components
                   if c.cls == "oCEntityCpntEntitySpawnerSettings")
    w = TW.TalentWriter(hero, "t", "Kit")
    T.spread(w, _OURS.strip(), TW.link_to(hero, spawner), count=3, radius=10)
    return rain, hero


def _plain(ef: EntityFile, part: str) -> dict:
    """``part``'s fields, each link as the name of the part it points at, and
    each number read from a part without the spare number beside it."""
    c, by = ef.component(part), {c.guid: c.name for c in ef.graph().components}

    def name(link: P.Link) -> str:
        return by.get(link.guid, link.path).removeprefix(_OURS)

    def strip(v):
        if isinstance(v, (list, tuple)):
            return type(v)(strip(x) for x in v)
        return v.removeprefix(_OURS) if isinstance(v, str) else v

    out = {k: strip(v) for k, v in _fields(ef, part).items()}
    for k, v in P.decode(c).items():
        if isinstance(v, P.Num) and v.source is not None:
            out[k] = (name(v.source), v.key, v.type, v.unit)
        elif isinstance(v, list) and v and isinstance(v[0], P.Link):
            out[k] = [name(x) for x in v]
    return out


#: The number of shots is a plain value, where the spawner chooses by a rune.
_COUNT = {"Target Count Selector": "Target Count"}


@pytest.mark.parametrize(("part", "differ"), [
    ("Radius Value", set()),
    ("Spawn Delay", set()),
    ("Spawn Delay Bias", set()),
    ("Starfall Delay Timer", set()),
    ("Counter Inc Method", set()),
    ("State Target Found", set()),
    ("State No Target Found", set()),
    ("No Target Spread Pos Rot Random", set()),
    # Its events have names of their own.
    ("Counter", {"increment_event", "decrement_event", "set_event"}),
    # It reads the count through the operation, by the part's new name.
    ("Counter Max Operation", {"operations"}),
    # It tells no one which enemies it picked: the spawner does, for its talent.
    ("Target Computer", {"on_each_target"}),
    # The same three testers, in another order.
    ("Traverser", {"testers"}),
    # The same turn about the same place: theirs has no offset, ours one of zero.
    ("No Target Spread Pos", {"origin"}),
    ("Not Enough Target Spread Pos", set()),
    ("Target Pos Selector", set()),
    ("Has Target Tester", set()),
    # It fires the step's own spawner.
    ("Event Spawn Starfall", {"activates"}),
])
def test_a_written_part_is_the_spawners(files, part, differ):
    rain, hero = files
    a, b = rain.component(part), hero.component(_OURS + part)
    assert (b.cls, b.flags) == (a.cls, a.flags)
    fa, fb = _plain(rain, part), _plain(hero, _OURS + part)
    for k, v in fa.items():
        if isinstance(v, tuple):
            fa[k] = (_COUNT.get(v[0], v[0]), *v[1:])
    assert {k for k in fa if fa[k] != fb[k]} == differ


def test_its_testers_are_the_spawners(files):
    rain, hero = files
    a = _plain(rain, "Traverser")["testers"]
    b = _plain(hero, _OURS + "Traverser")["testers"]
    assert sorted(map(repr, a)) == sorted(map(repr, b))


def test_it_starts_from_the_top_and_fires_the_given_spawner(files):
    _, hero = files
    start, fire = _plain(hero, _OURS + "Start"), _plain(hero, _OURS + "Event Spawn Starfall")
    assert set(start["on_enter_deactivate"]) == {
        "State Target Found", "State No Target Found", "Counter", "Starfall Delay Timer",
        "No Target Spread Pos", "Target Computer"}
    assert start["activates"][-1] == "Has Target Tester"
    spawner = hero.component(fire["activates"][1])
    assert spawner.cls == "oCEntityCpntEntitySpawnerSettings"
    assert P.decode(hero.component(_OURS + "Target Count"))["value"] == P.Num.int(3)
