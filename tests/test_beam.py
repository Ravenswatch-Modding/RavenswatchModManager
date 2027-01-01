"""The parts of a beam (``beam``) are written, not copied.

Each must be the shipped part it replaced, field by field and with the objects
each owns: Merlin's two rays and his height limits, and the Snow Queen's line
and effect. Their files are only the reference here: no build reads them
(``tests/test_step_donors.py``).
"""

from __future__ import annotations

import struct

import pytest
from test_targeting import _plain, _read

from rsmm.engine import beam as BM
from rsmm.engine import corpus
from rsmm.engine import entity_fields as EF
from rsmm.engine import talent_writer as TW
from rsmm.engine.entity_graph_edit import EntityFile

_BEGIN = b"\x11\x11\xbb\xaa"


def _with_ours(hero: str, start: str) -> EntityFile:
    """``hero``'s entity with a beam of ours from its node ``start``, read back."""
    raw = corpus.read(f"EntitySettings/Heroes/{hero}/{hero}.entity.ot.EntitySettingsResource.gen")
    if raw is None:
        pytest.skip(f"{hero}'s entity not available (no mirror or game install)")
    ef = EntityFile(raw, hero)
    damage = next(c.name for c in ef.graph().components
                  if c.cls == "oCDtEntityCpntDamageSettings")
    BM.write(TW.TalentWriter(ef, "s", "Kit"), "Our", start=TW.link_to(ef, start),
             damage=TW.link_to(ef, damage), reach=14, width=2, seconds=1.2, tick=0.25)
    return EntityFile(ef.to_bytes(), hero)


@pytest.fixture(scope="module")
def merlin() -> EntityFile:
    return _with_ours("Hero_Merlin", "Secondary Primary Ability Start Socket")


@pytest.fixture(scope="module")
def queen() -> EntityFile:
    return _with_ours("Hero_Snow_Queen", "Ability Ultimate 1 Beam Starting Position Entity 3d Node")


def _differs(ef: EntityFile, ours: str, theirs: str) -> set[str]:
    a, b = _read(ef, ours), _read(ef, theirs)
    assert a[:2] == b[:2]
    return {k for k in b[2] if a[2][k] != b[2][k]}


def _tree(ef: EntityFile, name: str) -> list[bytes]:
    """An operation and every operation inside it, the outermost first, each
    with its links by kind and the ids of the ones inside it left out."""
    out, todo = [], [_read(ef, name)[2]["operations"][4:]]
    while todo:
        raw = todo.pop(0)
        n, at = struct.unpack_from("<I", raw, 8)[0], 12
        for _ in range(n):                       # u32 0, i32 child (-1: none), its number
            child = struct.unpack_from("<i", raw, at + 4)[0]
            if child >= 0:
                raw = raw[:at + 4] + b"\xfe" * 4 + raw[at + 8:]
                todo.append(bytes(ef.objects[child]))
            at = raw.find(struct.pack("<I", 0), _after(raw, at + 8))
        out.append(_plain(raw))
    return out


def _after(raw: bytes, at: int) -> int:
    """Where the object that begins at ``at`` ends."""
    depth = 0
    while True:
        mark = raw[at:at + 4]
        depth += (mark == _BEGIN) - (mark == b"\x22\x22\xbb\xaa")
        at += 4 if mark in (_BEGIN, b"\x22\x22\xbb\xaa") else 1
        if depth == 0:
            return at


def test_the_end_of_the_beam_is_found_as_merlin_finds_it(merlin):
    assert _differs(merlin, "Our End Raycast", "Secondary Primary Ability Ground Raycast") == set()
    # Only the range it falls back on when the part it reads it from is gone.
    assert _differs(merlin, "Our Wall Raycast", "Secondary Primary Ability Wall Raycast") == {"end"}


@pytest.mark.parametrize("end", ["Max", "Min"])
def test_a_beam_up_or_down_a_slope_hits_as_far_as_merlins(merlin, end):
    ours = _tree(merlin, f"Our {end} Height")
    assert ours == _tree(merlin, f"Secondary Primary Ability Beam Height {end} Detection Operation")
    assert len(ours) == 6                        # both bounds, three heights, one difference


def test_the_line_is_the_snow_queens(queen):
    ours = _read(queen, "Our Traverser")
    theirs = _read(queen, "Skill Ultimate 1 Ice Beam Traverser")
    assert ours[:2] == theirs[:2] and len(ours[3]) == len(theirs[3]) == 4
    assert _differs(queen, "Our Traverser", "Skill Ultimate 1 Ice Beam Traverser") == set()
    assert ours[3][1:] == theirs[3][1:]          # what it may hit


def test_the_beam_is_drawn_from_its_start_to_its_end(queen):
    assert _differs(queen, "Our Fx", "Ability Ultimate 1 Beam Fx") == set()
    (setup,) = _read(queen, "Our Fx")[3]
    assert BM.LOOK.encode() in setup and b"Hero_Snow_Queen_FX" not in setup
    raw = queen.objects[struct.unpack_from(
        "<I", queen.component("Our Fx").body, EF.named(
            queen.component("Our Fx"), "effects").offset + 4)[0]]
    assert bytes(raw).index(b"Starting Position") < bytes(raw).index(b"Our End Pos Op")
