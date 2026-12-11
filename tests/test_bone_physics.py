"""Bone physics edits (engine/bone_physics.py): byte-stable parse, add / set /
remove bodies, layer masks, and the header numbers that must never shift."""

from __future__ import annotations

import pytest

from rsmm.engine import ability_edit as AE
from rsmm.engine import bone_physics as BP
from rsmm.engine import corpus
from rsmm.engine import entity_check as CK
from rsmm.engine.entity_graph_edit import EntityFile

PIPER = "EntitySettings/Heroes/Hero_Piper/Hero_Piper.entity.ot.EntitySettingsResource.gen"
# A skin entity whose physics part and volumes sit near the start of the file:
# its collision group 16 / mask 8 read as pointers to those objects.
CARNIVAL = ("EntitySettings/Heroes/Hero_Juliet/"
            "Hero_Juliet_Carnival.entity.ot.EntitySettingsResource.gen")
needs = pytest.mark.skipif(corpus.read(PIPER) is None, reason="no Piper entity")


def _main(ef):
    return next(p for p in BP.physics(ef) if not p.ragdoll)


def _weight(ef, layer, bone):
    c, f, at = ef._field(layer, "bytes_7")
    lo = at + f.offset
    _flag, _s, w, names, _t = BP._mask_split(bytes(ef.objects[c.index - 1][lo:lo + f.size]))
    return w[names.index(bone)] if bone in names else None


@needs
def test_every_shipped_body_reencodes_byte_for_byte():
    ef = EntityFile(corpus.read(PIPER), "Hero_Piper")
    phs = BP.physics(ef)
    assert [(len(p.volumes), len(p.constraints)) for p in phs] == [(43, 23), (17, 15)]
    for p in phs:
        assert all(BP.encode_volume(v) == bytes(ef.objects[v.obj]) for v in p.volumes)
        assert all(BP.encode_constraint(c) == bytes(ef.objects[c.obj]) for c in p.constraints)


@needs
def test_a_chain_of_own_bones_is_added_and_holds_together():
    raw = corpus.read(PIPER)
    res = AE.apply({"Hero_Piper": raw}, [
        {"add_physics": "DEF.Own.Hair01", "parent": "DEF.Head"},
        {"add_physics": "DEF.Own.Hair02", "parent": "DEF.Own.Hair01", "preset": "hair",
         "values": {"link": 1, "shape": "capsule", "stiffness": 5.0}},
    ], main="Hero_Piper", seed="t")
    ef = EntityFile(res.files["Hero_Piper"], "Hero_Piper")
    ph, before = _main(ef), _main(EntityFile(raw, "Hero_Piper"))
    assert ph.head == before.head and ph.tail == before.tail
    v = ph.volume("DEF.Own.Hair02")
    assert not v.kinematic and v.shape == 4
    c = next(k for k in ph.constraints if k.b == "DEF.Own.Hair02")
    assert c.a == "DEF.Own.Hair01" and c.stiffness == pytest.approx(5.0 * 0.7)
    assert _weight(ef, "Physic Anims\\Physic Layer", "DEF.Own.Hair02") == 1.0
    assert _weight(ef, "Physic Anims\\Physic Layer_Ragdoll", "DEF.Own.Hair02") is None


@needs
def test_a_parent_without_a_body_gets_an_anchor():
    ef = EntityFile(corpus.read(PIPER), "Hero_Piper")
    assert _main(ef).volume("DEF.Pelvis") is None
    BP.add_bone(ef, "DEF.Own.Tail", "DEF.Pelvis", BP.params("tail", "DEF.Own.Tail"))
    ph = _main(ef)
    assert ph.volume("DEF.Pelvis").kinematic and not ph.volume("DEF.Own.Tail").kinematic
    assert not list(CK.errors(CK.check(ef.to_bytes(), corpus.read(PIPER), name="Hero_Piper")))


@needs
def test_removing_a_shipped_body_unweights_it_and_rehangs_its_children():
    ef = EntityFile(corpus.read(PIPER), "Hero_Piper")
    BP.remove_bone(ef, "DEF.PHY.FeatherHat02")
    ph = _main(ef)
    assert ph.volume("DEF.PHY.FeatherHat02") is None
    assert next(c for c in ph.constraints if c.b == "DEF.PHY.FeatherHat03").a == \
        "DEF.PHY.FeatherHat01"
    assert _weight(ef, "Physic Anims\\Physic Layer", "DEF.PHY.FeatherHat02") == 0.0
    assert not list(CK.errors(CK.check(ef.to_bytes(), corpus.read(PIPER), name="Hero_Piper")))
    with pytest.raises(AE.AbilityEditError, match="no body"):
        AE.apply({"Hero_Piper": corpus.read(PIPER)}, [{"remove_physics": "DEF.Nope"}],
                 main="Hero_Piper", seed="t")


@pytest.mark.skipif(corpus.read(CARNIVAL) is None, reason="no Juliet Carnival entity")
def test_header_numbers_that_look_like_pointers_stay_put():
    raw = corpus.read(CARNIVAL)
    ef = EntityFile(raw, "Hero_Juliet_Carnival")
    before = _main(ef)
    sim = [v.bone for v in before.volumes if not v.kinematic]
    BP.add_bone(ef, "DEF.Own.Feather", sim[0])
    BP.remove_bone(ef, sim[-1])
    out = ef.to_bytes()
    after = _main(EntityFile(out, "Hero_Juliet_Carnival"))
    assert after.head == before.head and after.tail == before.tail
    assert not list(CK.errors(CK.check(out, raw, name="Hero_Juliet_Carnival")))



def test_a_body_at_object_256_can_be_removed():
    """The PHYSIC part's ``_legacy`` (0) and ``mode`` (1) read one byte off are
    256. Once a body sat at #256 and left the lists, that was its only
    "pointer", and removing the bone failed: "object #256 is still
    referenced" (RW Mod Studio, a hero with 79 bodies)."""
    rel = next((r for r in corpus.rels("EntitySettings/", ".entity.ot.EntitySettingsResource.gen")
                if r.endswith("/NPC_Sandman.entity.ot.EntitySettingsResource.gen")), None)
    if rel is None:
        pytest.skip("no NPC_Sandman entity")
    raw = corpus.read(rel)
    ef = EntityFile(raw, "NPC_Sandman")
    parent = BP.physics(ef)[0].volumes[0].bone
    at_256 = None
    for i in range(60):
        BP.add_bone(ef, f"DEF.T{i}", parent)
        at_256 = next((v.bone for v in BP.physics(ef)[0].volumes
                       if v.obj == 256 and v.bone.startswith("DEF.T")), None)
        if at_256:
            break
    assert at_256, "no added body landed at #256"
    BP.remove_bone(ef, at_256)
    assert BP.physics(ef)[0].volume(at_256) is None
    assert not list(CK.errors(CK.check(ef.to_bytes(), raw, name="NPC_Sandman")))
