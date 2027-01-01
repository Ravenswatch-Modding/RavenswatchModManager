"""A projectile's follow steering is written (``projectile_frame._follow``), not copied.

It replaces a copy of eight parts of Merlin's frost orb. That file is only the
reference here: no build reads it (``tests/test_step_donors.py``)."""

from __future__ import annotations

import struct

import pytest

from rsmm.engine import corpus
from rsmm.engine import entity_parts as P
from rsmm.engine import projectile_frame as PF
from rsmm.engine.entity_check import _corpus_reader
from rsmm.engine.entity_graph_edit import EntityFile

_ORB = "Hero_Merlin_FrostOrb"
#: What owns a list of other objects: an entity search, and a traverser's testers.
_OWNERS = ("oCEntityCollectorSelectorSettings", "oCEntityGpnTesterCombinerSettings",
           "oCCombinerCpntTestSettings")
#: A combiner's own fields before that list: whether it is on, inverted, and "all".
_COMBINER = 2 * len(P.num_bytes(P.Num(P.BOOL, b"\x01"), lambda _: 0)) + 1
#: The game's pi and half pi are one bit under the nearest float.
_PI = [(b"\xda" + b, b"\xdb" + b) for b in (b"\x0f\x49\x40", b"\x0f\xc9\x3f")]
_RED = "Characters\\Heroes\\RED\\"


@pytest.fixture(scope="module")
def files() -> tuple[EntityFile, EntityFile]:
    """(the shipped orb, a projectile that follows)."""
    raw = corpus.read(
        f"EntitySettings/Heroes/Hero_Merlin/{_ORB}.entity.ot.EntitySettingsResource.gen")
    if raw is None:
        pytest.skip("the orb is not available (no mirror or game install)")
    shot = PF.build(_corpus_reader, stem="Hero_T_Follow", lifetime=4.0,
                    mesh=_RED + "RED_Human_GEO.fbx", material=_RED + "Textures\\M_Red.mat.ot",
                    follow=True)
    return EntityFile(raw, _ORB), EntityFile(shot, "Hero_T_Follow")


def _shape(ef: EntityFile, blob: bytes) -> list:
    """``blob`` with each class index as its name, each link as its part's name,
    and each owned collector or tester as its own shape."""
    for theirs, ours in _PI:
        blob = blob.replace(theirs, ours)
    out, at, by = [], 0, {c.guid: c.name for c in ef.graph().components}
    while at < len(blob):
        if blob[at:at + 4] != P._B:
            out.append(blob[at:at + 1])
            at += 1
            continue
        cls = ef.cf.classes[struct.unpack_from("<I", blob, at + 4)[0]].name
        at += 8
        out.append(cls)
        if cls == P.PICKER:
            link, at = P._link(blob, at - 8)
            out.append(by.get(link.guid, link.path).removeprefix("Kit Steering "))
        elif cls in _OWNERS:
            head = {_OWNERS[1]: _COMBINER, _OWNERS[2]: 2}.get(cls, 0)
            out += _shape(ef, blob[at:at + head])
            at += head
            n = struct.unpack_from("<I", blob, at)[0]
            out += [_owned(ef, i) for i in struct.unpack_from(f"<{n}I", blob, at + 4)]
            at += 4 + 4 * n
    return out


def _owned(ef: EntityFile, i: int) -> tuple:
    sub = bytes(ef.objects[i])
    return ef.cf.classes[struct.unpack_from("<I", sub)[0]].name, _shape(ef, sub[4:])


def _fields(ef: EntityFile, part: str) -> dict:
    """``part``'s fields, comparable between two files."""
    def one(v):
        if isinstance(v, P.Num):
            return _shape(ef, P.num_bytes(v, ef._class_index))
        if isinstance(v, P.Link):
            return _shape(ef, P.link_bytes(v, ef._class_index))
        return _shape(ef, v) if isinstance(v, bytes) else v
    decoded = P.decode(ef.component(part))
    return {k: [_owned(ef, i) for i in v] if k in ("traversers", "scores") else one(v)
            for k, v in decoded.items()}


@pytest.mark.parametrize(("part", "differ"), [
    ("Owner Entity Listener", set()),
    ("Follow Traverser", set()),
    ("Follow Target Computer", set()),
    ("Follow Target Pos Selector", set()),
    ("Pathfinding Profile", set()),
    ("Attack Pos Computer", set()),
    ("Look At TopDown", set()),
    # Its speed is a number, where the orb chooses by its talents.
    ("Basic Move", {"speed_z"}),
])
def test_a_written_part_is_the_orbs(files, part, differ):
    orb, shot = files
    a, b = orb.component(part), shot.component(f"Kit Steering {part}")
    assert (b.cls, b.flags) == (a.cls, a.flags)
    fa, fb = _fields(orb, part), _fields(shot, f"Kit Steering {part}")
    assert {k for k in fa if fa[k] != fb[k]} == differ


def test_it_steers_while_it_lives(files):
    _, shot = files
    assert P.decode(shot.component("Kit Steering Basic Move"))["speed_z"] == P.Num.f32(8)
    state = P.decode(shot.component("Kit Steering Active"))
    assert {k.guid for k in state["while_active"]} == {
        c.guid for c in shot.graph().components
        if c.name.startswith("Kit Steering ") and c.name != "Kit Steering Active"}
    alive = P.decode(shot.component("Child State Alive"))
    assert shot.component("Kit Steering Active").guid in {k.guid for k in alive["while_active"]}
