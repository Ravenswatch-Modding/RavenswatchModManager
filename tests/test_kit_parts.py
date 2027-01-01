"""The parts every kit step shares are written (``hero_frame``, ``hero_kit``),
not copied.

Each must be the shipped part it replaced, field by field: the aim is Piper's
"Attack Shoot 3d Node Random", the whole-number spawner value Juliet's "Common
Ability Modifier Type Spawner Value", the timer Sun Wukong's clone's "Life
Timer". Their files are only the reference here: no build reads them for these
parts (``tests/test_step_donors.py``).
"""

from __future__ import annotations

import pytest

from rsmm.engine import corpus
from rsmm.engine import entity_parts as P
from rsmm.engine import hero_frame as HF
from rsmm.engine import hero_kit as HK
from rsmm.engine import talent_writer as TW
from rsmm.engine.ability_edit import WRITE
from rsmm.engine.entity_graph_edit import EntityFile

_CLONE = "Hero_SunWukong_Ultimate_1_AI_Clone"


def _hero(folder: str, stem: str) -> EntityFile:
    raw = corpus.read(f"EntitySettings/Heroes/{folder}/{stem}.entity.ot.EntitySettingsResource.gen")
    if raw is None:
        pytest.skip(f"{stem} not available (no mirror or game install)")
    return EntityFile(raw, stem)


def _part(ef: EntityFile, name: str) -> tuple:
    """A part's class, header flags, override and fields. It is read back from
    the finished file; nested objects are compared as the bytes they are."""
    c = EntityFile(ef.to_bytes(), ef.name).component(name)
    return c.cls, c.flags, c.override, P.decode(c)


def test_the_written_aim_is_pipers():
    ef = _hero("Hero_Piper", "Hero_Piper")
    HF._write_aim(TW.TalentWriter(ef, "s", "Kit"), "Kit Aim",
                  TW.link_to(ef, "Auto Target Angle Random"), forward=0.5)
    assert _part(ef, "Kit Aim") == _part(ef, "Attack Shoot 3d Node Random")


def test_the_written_whole_number_value_is_juliets():
    ef = _hero("Hero_Juliet", "Hero_Juliet")
    shipped = _part(ef, "Common Ability Modifier Type Spawner Value")
    HK._write_int_value(TW.TalentWriter(ef, "s", "Kit"), "Kit Type", 3,
                        "Heroes\\Hero_Juliet\\Hero_Juliet_Spawned_Attack_Base.entity.ot")
    cls, flags, override, fields = _part(ef, "Kit Type")
    # Hers reads its number from a selector and names its target; the kit's
    # step gives the one and links the other.
    assert fields.pop("value") == P.Num.int(3) and shipped[3].pop("value").type == P.INT
    assert fields.pop("target_value").empty and not shipped[3].pop("target_value").empty
    assert (cls, flags, override, fields) == shipped


def test_the_written_timer_is_the_clones():
    ef = _hero("Hero_SunWukong", _CLONE)
    shipped = _part(ef, "Life Timer")
    HK._write_timer("Kit Timer", 3.0)[WRITE](TW.TalentWriter(ef, "s", "Kit"))
    cls, flags, override, fields = _part(ef, "Kit Timer")
    # The clone's reads its seconds from a value that holds 3.
    assert fields.pop("duration") == P.Num.f32(3) and shipped[3].pop("duration").number() == 3
    assert (cls, flags, override, fields) == shipped
