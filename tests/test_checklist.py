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
    out = _plan({"abilities": {"power": {"template": "P: Secondary"}}})
    assert "lent from P: Secondary" in out
    assert "donor's clip P_Cast.fbx" in out and "remap it with `clips`" in out
    assert "Hero_P_Zone" in out and "its own look and sound stay" in out
    assert "omit" not in out


def test_omit_only_removes_the_casts_own_effects_and_sounds():
    out = _plan({"abilities": {"power": {"template": "P: Secondary", "omit": ["vfx", "sfx"]}}})
    assert "the cast's own effects and sounds should be gone" in out
    assert "Hero_P_Zone" in out and "its own look and sound stay (omit does not reach it)" in out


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


def test_thin_spots_name_what_still_feels_like_a_stand_in():
    stat = {"add_stats": [{"stat": "Armour", "values": [1, 2, 3, 4]}]}
    hero = {"kind": "hero", "id": "H", "memoirs": [{"text": "Write your hero's story here."}],
            "frame": {"talents": [stat, stat, {"actions": [{"on": "power"}]}],
                      "abilities": {"attack": {"combo": [{"clip": "X\\\\A_Hit.fbx"}]},
                                    "trait": {"clip": "X\\\\A_Hit.fbx"}}}}
    out = "\n".join(CL.thin_spots(hero))
    assert "2 of 3 talents only add a stat" in out
    assert "3 talents; a shipped hero has 22" in out
    assert "1 still placeholder" in out
    assert "attack and trait play the same clip A_Hit.fbx" in out
    empty = CL.thin_spots({"frame": {}})
    assert any("0 talents" in x for x in empty) and any("0 page(s)" in x for x in empty)


def test_build_findings_go_under_their_button_and_ends_uses_its_numbers():
    hero = {"kind": "hero", "id": "H", "frame": {"abilities": {
        "power": {"clip": "X\\A.fbx", "duration": 0.9, "cooldown": 6, "hits": []},
        "special": {"clip": "X\\B.fbx", "hold": True}}}}
    lines = CL.checklist([hero], lambda h: [], lambda c: [], findings=[
        "ability power: a hit at 1.2 s comes after the button ends",
        "Hero_H: 'State Special Ability' is built as a one-frame event",
        "Hero_H: 'Event Other' is built as a lasting state"])
    text = "\n".join(lines)
    power = text.index("POWER"), text.index("SPECIAL")
    assert power[0] < text.index("BUILD: ability power") < power[1]
    assert text.index("BUILD: Hero_H: 'State Special") > power[1]
    assert "  BUILD: Hero_H: 'Event Other'" in text
    assert "ends after 0.9 s" in text and "greys out for 6 s" in text
    assert "ends when you let go" in text


def test_a_failed_feature_is_called_known_not_to_work():
    out = _plan({}, unplayed=lambda c: [{"feature": "gauge", "source": "#608", "status": "failed"}])
    assert "known not to work: gauge" in out and "unproven" not in out
