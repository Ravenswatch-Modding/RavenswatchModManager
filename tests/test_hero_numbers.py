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


def test_a_button_far_outside_the_shipped_range_is_named(monkeypatch):
    monkeypatch.setattr(HN, "shipped_range", lambda slot: ((4.0, 10.0), (1.0, 10.0)))
    notes = CL.off_balance({"abilities": {
        "power": {"cooldown": 40, "hits": [{"damage": 9000}]},
        "special": {"cooldown": 8, "hits": [{"damage": 500}]}}})
    assert len(notes) == 2 and all(n.startswith("ability power:") for n in notes)
