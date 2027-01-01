"""A projectile's boomerang is written (``projectile_frame._boomerang``), not copied.

It replaces a copy of seven parts of Kintaro's thrown axe. That file is only the
reference here: no build reads it (``tests/test_step_donors.py``)."""

from __future__ import annotations

import struct

import pytest

from rsmm.engine import corpus
from rsmm.engine import entity_parts as P
from rsmm.engine import projectile_frame as PF
from rsmm.engine.entity_check import _corpus_reader
from rsmm.engine.entity_graph_edit import EntityFile

_AXE = "Hero_Kintaro_Thrown_Axe"
_RED = "Characters\\Heroes\\RED\\"


@pytest.fixture(scope="module")
def files() -> tuple[EntityFile, EntityFile]:
    """(the shipped axe, a boomerang of the axe's own speed and catch)."""
    raw = corpus.read(
        f"EntitySettings/Heroes/Hero_Kintaro/{_AXE}.entity.ot.EntitySettingsResource.gen")
    if raw is None:
        pytest.skip("the axe is not available (no mirror or game install)")
    shot = PF.build(_corpus_reader, stem="Hero_T_Boom", lifetime=2.0,
                    mesh=_RED + "RED_Human_GEO.fbx", material=_RED + "Textures\\M_Red.mat.ot",
                    boomerang={"after": 0.5, "speed": 20, "catch": 0.5})
    return EntityFile(raw, _AXE), EntityFile(shot, "Hero_T_Boom")


def _shape(ef: EntityFile, blob: bytes) -> list:
    """``blob`` with each class index as its name, each link as its part's name,
    and each owned collector or test as its own shape."""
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
            out.append(by.get(link.guid, link.path).removeprefix("Kit Return "))
        elif cls in ("oCEntityCollectorSelectorSettings", "oCCombinerCpntTestSettings"):
            if cls.startswith("oCCombiner"):
                out.append(blob[at:at + 2])
                at += 2
            n = struct.unpack_from("<I", blob, at)[0]
            for i in struct.unpack_from(f"<{n}I", blob, at + 4):
                sub = bytes(ef.objects[i])
                out.append((ef.cf.classes[struct.unpack_from("<I", sub)[0]].name,
                            _shape(ef, sub[4:])))
            at += 4 + 4 * n
    return out


@pytest.mark.parametrize(("part", "differ"), [
    ("Owner Listener", set()),
    ("Self Listener", set()),
    ("Distance To Owner Operation", set()),
    ("Retrieve Distance", set()),
    # It despawns the shot, where the axe has a state of its own for it.
    ("Axe Retrieved Tester", {"on_true"}),
    # It looks at the owner, where the axe chooses by the throw it is on.
    ("Default Look At", {"direction", "start_orientation"}),
    # Its speed is a number, where the axe works its own out.
    ("Move", {"speed_z", "frame"}),
])
def test_a_written_part_is_the_axes(files, part, differ):
    """``start_orientation`` and ``frame`` are the same place: theirs has no
    offset, ours an offset of zero (``test_its_places_are_the_entitys_own``)."""
    axe, shot = files
    a, b = axe.component(part), shot.component(f"Kit Return {part}")
    assert (b.cls, b.flags) == (a.cls, a.flags)

    def fields(ef, c):
        return {k: _shape(ef, v) if isinstance(v, bytes) else
                _shape(ef, P.num_bytes(v, ef._class_index)) if isinstance(v, P.Num) else
                _shape(ef, P.link_bytes(v, ef._class_index)) if isinstance(v, P.Link) else v
                for k, v in P.decode(c).items()}
    fa, fb = fields(axe, a), fields(shot, b)
    assert {k for k in fa if fa[k] != fb[k]} == differ


@pytest.mark.parametrize(("part", "field"), [
    ("Default Look At", "start_orientation"), ("Move", "frame")])
def test_its_places_are_the_entitys_own(files, part, field):
    axe, shot = files
    a = _shape(axe, P.decode(axe.component(part))[field])
    b = _shape(shot, P.decode(shot.component(f"Kit Return {part}"))[field])
    assert len(a) == len(b)
    at = a.index("oCEntity3dTransformPicker") + 1       # the "offset is set" mark
    assert [i for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y] == [at]
    assert (a[at], b[at]) == (b"\x00", b"\x01")


def test_it_turns_towards_its_owner_and_flies_at_the_given_speed(files):
    _, shot = files
    look = P.decode(shot.component("Kit Return Default Look At"))
    assert look["direction"].source.guid == shot.component("Kit Return Owner Listener").guid
    assert look["direction"].key == 0x16A2B3F0
    assert P.decode(shot.component("Kit Return Move"))["speed_z"] == P.Num.f32(20)
