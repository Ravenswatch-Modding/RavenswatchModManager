"""rsmm timings / clip_timeline: when a shipped move's hit, link and exit land."""
import pytest

from rsmm.engine import clip_timeline as CT
from rsmm.engine import corpus

_KINTARO = "EntitySettings/Heroes/Hero_Kintaro/Hero_Kintaro.entity.ot.EntitySettingsResource.gen"
needs = pytest.mark.skipif(corpus.read(_KINTARO) is None, reason="no Kintaro entity")


@needs
def test_a_shipped_combo_step_reads_its_hit_link_and_exit():
    t = CT.by_clip("Kintaro")["Kintaro_BasicAttack01"]
    assert (t.length, t.active_at, t.link_at, t.exit_at) == (1.233, 0.501, 0.607, 0.7)
    assert "Event Dismounted Basic Attack Active Step 1" in [m.what for m in t.moments]


@needs
def test_a_window_switched_on_at_the_start_is_not_the_hit():
    t = CT.by_clip("Kintaro")["Kintaro_Defense"]
    assert t.active_at is None and t.exit_at == 1.35


@needs
def test_the_rig_spelling_finds_the_hero():
    assert CT.hero_timelines("Sun_Wukong") and CT.hero_timelines("Hero_SunWukong")


def test_a_combo_step_takes_the_shipped_timing():
    from rsmm.cli.editor import herostarter as HS
    t = CT.Timeline("p", "X\\A.fbx", 1.2, [CT.Moment(0.5, "Event A Active"),
                                           CT.Moment(0.6, "COMBO_LINK"),
                                           CT.Moment(0.7, "ABILITY_EXIT")])
    st = HS.combo_step("X\\A.fbx", 2.5, 140, t)
    assert (st["hit_at"], st["link_at"], st["exit_at"]) == (0.5, 0.6, 0.7)
