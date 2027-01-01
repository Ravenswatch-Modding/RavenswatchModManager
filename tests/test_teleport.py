"""The parts of a teleport (``teleport``) are written, not copied.

Each must be the shipped part it replaced, field by field: Sun Wukong's
teleport with its profile and ground ray, and Merlin's two rays. Their files
are only the reference here: no build reads them (``tests/test_step_donors.py``).
"""

from __future__ import annotations

import pytest
from test_targeting import _read

from rsmm.engine import corpus
from rsmm.engine import entity_fields as EF
from rsmm.engine import entity_parts as P
from rsmm.engine import talent_writer as TW
from rsmm.engine import teleport as TP
from rsmm.engine.entity_graph_edit import EntityFile


def _with_ours(hero: str) -> EntityFile:
    """``hero``'s entity with both teleports of ours in it, read back."""
    raw = corpus.read(f"EntitySettings/Heroes/{hero}/{hero}.entity.ot.EntitySettingsResource.gen")
    if raw is None:
        pytest.skip(f"{hero}'s entity not available (no mirror or game install)")
    ef = EntityFile(raw, hero)
    w = TW.TalentWriter(ef, "s", "Kit")
    TP.forward(w, "Ahead", P.Num.f32(6))
    TP.to_enemy(w, "Enemy", 12)
    return EntityFile(ef.to_bytes(), hero)


@pytest.fixture(scope="module")
def wukong() -> EntityFile:
    return _with_ours("Hero_SunWukong")


@pytest.fixture(scope="module")
def merlin() -> EntityFile:
    return _with_ours("Hero_Merlin")


@pytest.mark.parametrize("ours, theirs", [
    ("Ahead", "Primary Ability Teleport To Target Destination"),
    ("Enemy", "Primary Ability Teleport To Target Destination"),
    ("Ahead Profile", "Ability Primary Pathfinding Profile"),
    ("Enemy Ground", "Primary Ability Teleport Destination Raycast")])
def test_the_written_part_is_sun_wukongs(wukong, ours, theirs):
    assert _read(wukong, ours) == _read(wukong, theirs)


def test_the_ground_ahead_is_found_as_merlins_dash_finds_it(merlin):
    assert _read(merlin, "Ahead Ground") == _read(merlin, "Defense Defense Ability Ground Raycast")


def test_the_wall_ahead_is_found_as_merlins_beam_finds_it(merlin):
    """Ours starts at the hero; his starts at the hand that casts the beam."""
    ours = _read(merlin, "Ahead Wall")
    theirs = _read(merlin, "Secondary Primary Ability Wall Raycast")
    assert ours[:2] == theirs[:2]
    assert {k for k in theirs[2] if ours[2][k] != theirs[2][k]} == {"start", "end"}
    numbers = {n: EF.named(merlin.component("Ahead Wall"), n).text for n in ("start", "end")}
    assert "f32 0  f32 0.5  f32 0 " in numbers["start"]
    assert "f32 0  f32 0.5  f32 6 " in numbers["end"]


def test_an_enemy_teleport_forgets_its_target(wukong):
    """Before each search and after each teleport: a flag left on would send the
    next cast to an enemy that is no longer there."""
    for state, field in (("Start", "on_enter_deactivate"), ("Go", "on_exit_deactivate")):
        off = EF.named(wukong.component(f"Enemy {state}"), field).text
        assert "Enemy Computer" in off and "Enemy Has First" in off
    assert "Enemy Go" in EF.named(wukong.component("Enemy Gate"), "on_true").text
    assert "Enemy" not in EF.named(wukong.component("Enemy Gate"), "on_false").text
