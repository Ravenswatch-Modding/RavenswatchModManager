"""`rsmm checklist`: an in-game test plan written from the manifest."""
from types import SimpleNamespace

from rsmm.cli import cmd_checklist as CL


def _catalog(hero):
    return [SimpleNamespace(button="Secondary", names=["Secondary"],
                            spawns=["Heroes\\Hero_P\\Hero_P_Zone.entity.ot"],
                            clips=["Characters\\Heroes\\P\\P_Cast.fbx"])]


def _plan(frame, unplayed=lambda c: []):
    return "\n".join(CL.checklist([{"kind": "hero", "id": "H", "frame": frame}],
                                  _catalog, unplayed))


def test_a_lent_button_names_its_donor_clip_and_what_it_spawns():
    out = _plan({"abilities": {"power": {"template": "P: Secondary", "omit": ["vfx"]}}})
    assert "lent from P: Secondary" in out
    assert "donor's clip P_Cast.fbx" in out and "remap it with `clips`" in out
    assert "Hero_P_Zone" in out and "omit does not reach it" in out
    assert "own effects should be gone" in out


def test_own_hits_pulls_and_unspawned_entities_are_spelled_out():
    out = _plan({"abilities": {"power": {"clip": "X\\K_Power.fbx", "hits": [
        {"at": 0.2, "radius": 4, "damage": 150, "knockback": -25}]}},
        "entities": {"Pet": {}, "Bomb": {}}, "projectiles": {"p": {"burst": "own:Bomb"}}})
    assert "plays K_Power.fbx" in out and "pulls enemies in" in out
    assert "entity Pet: nothing spawns it" in out and "entity Bomb: spawned" in out


def test_unproven_features_are_named():
    out = _plan({}, unplayed=lambda c: [{"feature": "frame.edits lend", "source": "doc"}])
    assert "unproven: frame.edits lend" in out


def test_a_lent_button_names_the_donor_only_parts_it_lost():
    def cuts(hero, button):
        return [("Skill Chill: a donor talent; it won't change this button", 3),
                ("UI: donor-only, the button loses it", 2)]
    out = "\n".join(CL.checklist(
        [{"kind": "hero", "id": "H", "frame": {"abilities": {"power": {
            "template": "P: Secondary"}}}}], _catalog, lambda c: [], cuts))
    assert "loses donor-only parts it used (UI)" in out and "Skill Chill" not in out


def test_cut_groups_split_talents_from_donor_only_parts():
    from rsmm.cli.cmd_templates import _cut_groups
    got = dict(_cut_groups([
        "A -> [State] Hero_P\\Skill Chill\\Skill Chill",
        "B -> [FMod Event] Hero_P\\Skill Chill\\Chill Event",
        "C -> [Ui] Hero_P\\UI\\Bar"]))
    assert got == {"Skill Chill: a donor talent; it won't change this button": 2,
                   "UI: donor-only, the button loses it": 1}
