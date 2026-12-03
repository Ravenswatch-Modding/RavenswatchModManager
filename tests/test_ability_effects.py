"""add_effect / set_effect steps (engine/ability_edit.py): a new effect part
on an animatic, another look on an existing one, and the preload guard."""

from __future__ import annotations

import pytest

from rsmm.engine import ability_edit as AE
from rsmm.engine import corpus
from rsmm.engine.entity_graph_edit import EntityFile

PIPER = "EntitySettings/Heroes/Hero_Piper/Hero_Piper.entity.ot.EntitySettingsResource.gen"
AURA = "Settings\\Heroes\\Hero_Piper_FX\\Piper_Ultimate_2_Aura.vfx.ot"
EVASION = "Settings\\Heroes\\Hero_Piper_FX\\Piper_Primary_Evasion_Loop.vfx.ot"
pytestmark = pytest.mark.skipif(corpus.read(PIPER) is None, reason="no Piper entity")


def _apply(steps):
    return AE.apply({"Hero_Piper": corpus.read(PIPER)}, steps, main="Hero_Piper", seed="t")


def test_a_new_effect_plays_its_own_look_and_leaves_the_donor_alone():
    res = _apply([{"add_effect": "My Fx", "donor": "Fx Primary Evasion", "value": AURA,
                   "to": "Default Move Anim", "start": 0.1}])
    ef = EntityFile(res.files["Hero_Piper"], "Hero_Piper")
    assert AE._looks(ef, "Skill Primary Evasion\\My Fx") == {AURA}
    assert AE._looks(ef, "Fx Primary Evasion") == {EVASION}
    # Its GUID: the part itself plus the new cine bloc that starts it.
    assert res.files["Hero_Piper"].count(ef.component("Skill Primary Evasion\\My Fx").guid) >= 2


def test_set_effect_swaps_every_look_of_the_part():
    res = _apply([{"set_effect": "Fx Ultimate 1 Trigger", "value": AURA}])
    ef = EntityFile(res.files["Hero_Piper"], "Hero_Piper")
    assert AE._looks(ef, "Fx Ultimate 1 Trigger") == {AURA}


def test_a_look_the_hero_does_not_preload_is_refused():
    foreign = "Settings\\Avalon\\Ambient_Flames_Small_01.vfx.ot"   # a map's, not Piper's
    with pytest.raises(AE.AbilityEditError, match="not preloaded"):
        _apply([{"set_effect": "Fx Ultimate 1 Trigger", "value": foreign}])
    with pytest.raises(AE.AbilityEditError, match="not an effect"):
        _apply([{"set_effect": "Default Move Anim", "value": AURA}])
