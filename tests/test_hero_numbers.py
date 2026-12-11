"""rsmm numbers / hero_numbers: shipped cooldowns and damage per button."""
import pytest

from rsmm.cli import cmd_checklist as CL
from rsmm.engine import corpus
from rsmm.engine import hero_numbers as HN

_KINTARO = "EntitySettings/Heroes/Hero_Kintaro/Hero_Kintaro.entity.ot.EntitySettingsResource.gen"


@pytest.mark.skipif(corpus.read(_KINTARO) is None, reason="no Kintaro entity")
def test_kintaro_reads_its_cooldowns_and_damage():
    n = HN.hero_numbers("Kintaro")
    assert (n["power"].cooldown, n["special"].cooldown, n["ultimate"].cooldown) == (6, 8, 90)
    assert ("Primary Ability Damage Multiplier", 9.0) in n["power"].damage
    assert n["ultimate2"].cooldown is None and n["ultimate2"].cooldown_from


@pytest.mark.skipif(corpus.read(_KINTARO) is None, reason="no Kintaro entity")
def test_computed_cooldowns_are_followed_to_numbers():
    # Kintaro's ultimate 2: an operation over Min (25) / Max (75) Cooldown
    # values and the ultimate's active timer.
    k = HN.hero_numbers("Kintaro")["ultimate2"]
    assert k.cooldown_text == "25-75 s by how long Ultimate Ability 2 Active Timer ran"
    # Beowulf's ultimate 2: a selector, 6 s once the combo flag is set, else 45 s.
    b = HN.hero_numbers("Beowulf")["ultimate2"]
    assert b.cooldown_text == "6 s with Ultimate Power 2 Has Made Combo Flag, 45 s"
    # Red's trait: a per-rarity talent selector, read as the rarity names.
    r = HN.hero_numbers("Red")["trait"].cooldown_text
    assert "18 s while Skill Trait Active and at Legendary" in r
    # every computed cooldown of every shipped hero is followed or says why
    for h in HN.heroes():
        for n in HN.hero_numbers(h).values():
            if n.cooldown_from:
                assert n.cooldown_text or n.cooldown_why, (h, n.cooldown_from)


def test_a_button_far_outside_the_shipped_range_is_named(monkeypatch):
    monkeypatch.setattr(HN, "shipped_range", lambda slot: ((4.0, 10.0), (1.0, 10.0)))
    notes = CL.off_balance({"abilities": {
        "power": {"cooldown": 40, "hits": [{"damage": 9000}]},
        "special": {"cooldown": 8, "hits": [{"damage": 500}]}}})
    assert len(notes) == 2 and all(n.startswith("ability power:") for n in notes)
