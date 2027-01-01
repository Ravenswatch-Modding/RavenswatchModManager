"""The Hero tab's server side (`rsmm.cli.editor.herobuilder`): heroes written
from scratch, listed, checked and saved without losing a hand-written line."""

from __future__ import annotations

import os
import re
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

from rsmm.cli.editor import herobuilder as HB
from rsmm.sdk.kinds import heros

needs_corpus = pytest.mark.skipif(not heros.shipped_heroes(), reason="no hero corpus")

MANIFEST = '''[mod]
id = "m"

# Jack, by hand.
[[content]]
kind        = "hero"
id          = "Nyx"
name        = "Nyx"

[content.frame]
rig      = "Hero_Kintaro"
mesh     = "Characters\\\\Heroes\\\\Kintaro\\\\Kintaro_GEO.fbx"
material = "Characters\\\\Heroes\\\\Kintaro\\\\Textures\\\\M_Kintaro.mat.ot"

[content.frame.abilities.power]
clip     = "anim:Chop"     # his own clip
cooldown = 6
hits     = [ { at = 0.4, radius = 3, damage = 200, fx = "fx:Burst" } ]

[content.frame.animations.Chop]
source   = "art/chop.glb"
template = "Kintaro_BasicAttack01"

[content.frame.effects.Burst]
layers = [ { light = 3, burst = 1, size = 2 } ]

[[content]]
kind = "hero"
id   = "Clone"
base = "Red"
'''


@pytest.fixture
def mods(tmp_path, monkeypatch):
    (tmp_path / "m").mkdir()
    (tmp_path / "m" / "manifest.toml").write_text(MANIFEST, encoding="utf-8")
    (tmp_path / "m" / "art").mkdir()
    (tmp_path / "m" / "art" / "chop.glb").write_bytes(b"glTF")
    # No install needed: the check reads the rig list from here.
    monkeypatch.setattr(HB, "schema", lambda: {"rigs": ["Hero_Kintaro", "Hero_Juliet"]})
    return tmp_path


def _req(mods, body=None, **query):
    return SimpleNamespace(ctx=SimpleNamespace(mods_dir=mods), body=body or {},
                           arg=lambda k, d="": query.get(k, d))


def _block(mods, hid="Nyx") -> dict:
    text = (mods / "m" / "manifest.toml").read_text(encoding="utf-8")
    return next(c for c in tomllib.loads(text)["content"] if c.get("id") == hid)


@pytest.mark.parametrize("draft", [False, True])
def test_source_files_are_listed_read_and_deleted_in_mods_and_drafts(mods, draft):
    root = mods / ".hero-drafts" / "draft123" if draft else mods / "m"
    query = {"draft": "draft123"} if draft else {"mod": "m"}
    if draft:
        assert HB._files(_req(mods, **query)) == {"files": []}
        assert not root.exists()
    art = root / "art"
    art.mkdir(parents=True, exist_ok=True)
    icon = art / "icon.PNG"
    icon.write_bytes(b"png")

    assert HB._files(_req(mods, **query))["sizes"]["art/icon.PNG"] == 3
    assert HB._file(_req(mods, **query, path="art\\icon.PNG")).data == b"png"
    assert HB._delete_file(_req(mods, {**query, "path": "art/icon.PNG"})) == {
        "deleted": "art/icon.PNG",
    }
    assert not icon.exists()


@pytest.mark.parametrize(("path", "why"), [
    ("Assets/icon.PNG", "not a file of the mod"),
    ("art/icon.PNG:preview", "not a file of the mod"),
    ("art/AUX.PNG", "reserved device name"),
    ("C:art/chop.glb", "path separator or reserved char"),
])
def test_source_file_routes_reject_cooked_and_unsafe_windows_names(mods, path, why):
    cooked = mods / "m" / "Assets" / "icon.PNG"
    cooked.parent.mkdir()
    cooked.write_bytes(b"cooked")

    assert HB._files(_req(mods, mod="m"))["files"] == ["art/chop.glb"]
    with pytest.raises(ValueError, match=why):
        HB._file(_req(mods, mod="m", path=path))
    with pytest.raises(ValueError, match=why):
        HB._delete_file(_req(mods, {"mod": "m", "path": path}))
    assert cooked.read_bytes() == b"cooked"


def test_source_file_routes_do_not_follow_file_links(mods):
    root = mods / "m"
    source = root / "art" / "chop.glb"
    alias = root / "art" / "alias.glb"
    try:
        alias.symlink_to(source)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks unavailable")

    assert HB._files(_req(mods, mod="m"))["files"] == ["art/chop.glb"]
    with pytest.raises(ValueError, match="linked source file"):
        HB._file(_req(mods, mod="m", path="art/alias.glb"))
    with pytest.raises(ValueError, match="linked source file"):
        HB._delete_file(_req(mods, {"mod": "m", "path": "art/alias.glb"}))
    assert alias.is_symlink() and source.read_bytes() == b"glTF"


def test_source_file_routes_do_not_follow_linked_directories(mods):
    root = mods / "m"
    linked_mod = mods / "linked"
    linked_art = root / "linked-art"
    try:
        if os.name == "nt":
            from _winapi import CreateJunction
            CreateJunction(str(root), str(linked_mod))
            CreateJunction(str(root / "art"), str(linked_art))
        else:
            linked_mod.symlink_to(root, target_is_directory=True)
            linked_art.symlink_to(root / "art", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("directory links unavailable")

    assert HB._files(_req(mods, mod="m"))["files"] == ["art/chop.glb"]
    with pytest.raises(ValueError, match="linked source file"):
        HB._delete_file(_req(mods, {"mod": "m", "path": "linked-art/chop.glb"}))
    with pytest.raises(ValueError, match="linked mod or draft"):
        HB._files(_req(mods, mod="linked"))
    assert (root / "art" / "chop.glb").read_bytes() == b"glTF"


def test_the_tab_lists_heroes_written_from_scratch_and_names_the_others(mods):
    got = HB._heroes(_req(mods, mod="m"))
    assert [h["id"] for h in got["heroes"]] == ["Nyx"]
    assert got["heroes"][0]["frame"]["abilities"]["power"]["cooldown"] == 6
    assert got["others"] == [{"id": "Clone", "base": "Red"}]


def test_a_sound_hero_has_no_problems_and_broken_references_are_named(mods):
    nyx = _block(mods)
    assert HB.problems(nyx, mods / "m") == []
    nyx["frame"]["abilities"]["power"]["clip"] = "anim:Nope"
    nyx["frame"]["abilities"]["power"]["hits"][0]["fx"] = "fx:Gone"
    nyx["frame"]["animations"]["Chop"]["source"] = "art/missing.glb"
    nyx["frame"]["abilities"]["power"]["sideways"] = True
    nyx["frame"]["talents"] = [{"name": "Sharp Axe"}, {"name": "Attack X"}, {"name": "Attack X"}]
    got = "\n".join(HB.problems(nyx, mods / "m"))
    assert "no animations.Nope" in got and "no effects.Gone" in got
    assert "no file art/missing.glb" in got
    assert "sideways" in got                                  # Ability.parse's own refusal
    assert "starts with its column" in got and "a second talent named 'Attack X'" in got


def test_the_check_refuses_the_unlock_ranks_the_build_refuses(mods):
    nyx = _block(mods)
    nyx["frame"]["talents"] = [
        {"name": "Attack Start", "starter": True, "unlock_rank": 2},
        {"name": "Attack Late", "unlock_rank": 12},
        {"name": "Attack Fine", "unlock_rank": 3},
        {"name": "Attack Open", "starter": True, "unlock_rank": 0}]
    nyx["memoirs"] = [{"title": "a", "text": "b", "unlock_rank": -1},
                      {"title": "a", "text": "b", "unlock_rank": 4}]
    got = [p for p in HB.problems(nyx, mods / "m") if "unlock_rank" in p or "starter" in p]
    assert got == ["frame.talents[0] is a starter: a locked one is never dealt at the start "
                   "of a run",
                   "frame.talents[1].unlock_rank is a hero rank 0..9 (0 = open)",
                   "memoirs[0].unlock_rank is a hero rank 0..9 (0 = open)"]


def test_the_check_refuses_ids_and_keys_the_build_refuses(mods):
    bad = {"kind": "hero", "id": "9lives", "base": "Red", "frame": {"rig": "Hero_Nobody"}}
    got = "\n".join(HB.problems(bad))
    assert "id:" in got and "takes no base" in got and "frame.mesh" in got
    assert "'Hero_Nobody' is not a shipped hero" in got


def test_saving_an_edit_keeps_every_hand_written_line(mods):
    nyx = _block(mods)
    nyx["frame"]["abilities"]["power"]["cooldown"] = 8
    got = HB._save(_req(mods, {"mod": "m", "block": "Nyx", "hero": nyx}))
    assert got == {"mod": "m", "block": "Nyx", "problems": [],
                   "saved": str(mods / "m" / "manifest.toml")}
    text = (mods / "m" / "manifest.toml").read_text(encoding="utf-8")
    assert "# Jack, by hand." in text and '"anim:Chop"     # his own clip' in text
    assert "cooldown = 8" in text and _block(mods) == nyx
    # a hero written from scratch marks its mod experimental (rsmm lint)
    assert tomllib.loads(text)["mod"]["experimental"] is True


def test_a_new_hero_is_appended_and_a_taken_id_refused(mods):
    hero = {"id": "Vex", "name": "Vex", "frame": {"rig": "Hero_Juliet", "mesh": "a\\b.fbx",
                                                    "material": "a\\m.mat.ot"}}
    got = HB._save(_req(mods, {"mod": "m", "block": "", "hero": hero}))
    assert got["block"] == "Vex" and _block(mods, "Vex")["frame"]["rig"] == "Hero_Juliet"
    with pytest.raises(ValueError, match="already"):
        HB._save(_req(mods, {"mod": "m", "block": "", "hero": hero}))
    with pytest.raises(ValueError, match="already has a hero 'Vex'"):
        HB._save(_req(mods, {"mod": "m", "block": "Nyx", "hero": {**_block(mods), "id": "Vex"}}))
    with pytest.raises(ValueError, match="id"):
        HB._save(_req(mods, {"mod": "m", "block": "", "hero": {"id": "", "frame": {}}}))


def test_removing_a_hero_takes_only_its_block(mods):
    HB._delete(_req(mods, {"mod": "m", "block": "Nyx"}))
    ids = [c["id"] for c in tomllib.loads((mods / "m" / "manifest.toml").read_text())["content"]]
    assert ids == ["Clone"]
    with pytest.raises(ValueError, match="written from scratch"):
        HB._delete(_req(mods, {"mod": "m", "block": "Clone"}))


def test_the_page_is_offered_the_mods_own_art(mods):
    (mods / "m" / "assets").mkdir()
    (mods / "m" / "assets" / "cooked.png").write_bytes(b"")
    assert HB._files(_req(mods, mod="m"))["files"] == ["art/chop.glb"]


def test_every_step_in_the_schema_has_a_form_and_a_default():
    page = Path(HB.__file__).parent / "pages" / HB.PAGE
    html = page.read_text(encoding="utf-8")
    types = set(HB.schema()["keys"]["steps"])
    for name in ("STEP_SPEC", "STEP_DEFAULT"):
        table = html.split(f"const {name} = {{", 1)[1].split("\n};", 1)[0]
        entries = set(re.findall(r"^  (\w+):", table, re.MULTILINE))
        assert types <= entries, f"{name} is missing {types - entries}"


@needs_corpus
def test_the_schema_is_the_engines_own():
    from rsmm.engine import hero_ability as HA
    HB.schema.cache_clear()
    s = HB.schema()
    assert set(s["keys"]["button"]) >= {"hold", "charges", "buffs", "combo", "steps", "icon"}
    assert "variant" not in s["keys"]["button"]
    assert {"quest", "proc"} <= set(s["keys"]["talent"])
    assert s["enums"]["quest_by"][-1] == "bleed"
    assert s["slots"] == list(HA.CONTROLLERS) and "Hero_Kintaro" in s["rigs"]
    assert s["combo"] == {"min": HA.COMBO_STEPS}
    assert "Invulnerable" in s["enums"]["stat"] and "Crit chance basic" in s["enums"]["stat"]


@needs_corpus
def test_a_rig_suggests_its_on_foot_body_and_its_clips():
    kin = HB.rig("Hero_Kintaro")
    assert kin["mesh"].endswith("Kintaro_GEO.fbx") and "Bear" not in kin["mesh"]
    assert kin["material"].endswith(".mat.ot") and "Default Idle Anim" in kin["slots"]
    clips = HB.clips(kin["mesh"])
    assert "Kintaro_FightingIdle_Loop" in clips["templates"]
    assert any(t["name"] == "Red: Wolf Primary" or "Red: Wolf Primary" in t["names"]
               for t in HB.templates())


@needs_corpus
def test_only_options_the_build_can_take_are_offered():
    """weapon.from lists only heroes holding a hand weapon (Red, Piper, Carmilla
    and Melusine hold none), and no paid DLC button is offered as a template:
    each of those failed the build however it was set."""
    donors = HB.weapon_donors()
    assert {"Romeo", "Juliet", "Geppetto", "SunWukong", "Kintaro"} <= set(donors)
    assert not {"Red", "Piper", "Carmilla", "Melusine", "Merlin"} & set(donors)
    assert not any(t["name"].startswith("Merlin:") for t in HB.templates())
    if any(t["name"].startswith("Merlin:") for t in HB.templates(offered=False)):
        assert HB._is_template("Merlin: Primary")  # still known: the build says why


@needs_corpus
def test_the_shipped_lists_offer_names_in_the_form_the_build_reads(install_only):
    HB.shipped.cache_clear()
    HB.rig.cache_clear()
    from rsmm.engine import hero_ability as HA
    from rsmm.engine import vfx_writer as VW
    s = HB.shipped()
    assert HA.IMPACT_FX in s["effects"]
    assert "decal" in s["fx_meshes"] and all(VW.mesh_ref(m) for m in s["fx_meshes"][:20])
    assert all(x.count("|") == 1 and x.split("|")[0].strip().endswith(".entity.ot")
               for x in s["sounds"])
    assert not any("Merlin" in x for x in s["sounds"])     # DLC hero: not handed out
    assert "DEF.Chest" in HB.rig("Hero_Kintaro")["bones"]
    assert "Heroes\\Kintaro\\Portrait_Kintaro_01.png" in s["pictures"]


def test_a_saved_hero_is_handed_to_the_web_editor_as_a_download(mods):
    """The web editor keeps a saved mod only in page memory and zips it for the
    player when the save answer names `<mods>/<id>/manifest.toml` (`afterSave`
    in apps/docs/src/pages/editor/index.astro). The Hero tab's answer did not,
    so "Save hero" there created the mod and nothing ever reached the disk."""
    from pathlib import Path
    page = (Path(__file__).resolve().parents[1] / "apps/docs/src/pages/editor/index.astro"
            ).read_text(encoding="utf-8")
    assert "j.mod" in page and "j.saved" in page            # what afterSave reads
    got = HB._save(_req(mods, {"mod": "m", "block": "Nyx", "hero": _block(mods)}))
    assert got["mod"] == "m"
    assert got["saved"] == str(mods / "m" / "manifest.toml")    # <mods>/<id>/manifest.toml


def test_a_none_button_passes_the_check_and_survives_a_save(mods):
    nyx = _block(mods)
    nyx["frame"]["abilities"]["dash"] = "none"
    assert HB.problems(nyx, mods / "m") == []
    HB._save(_req(mods, {"mod": "m", "block": "Nyx", "hero": nyx}))
    assert _block(mods)["frame"]["abilities"]["dash"] == "none"
    again = HB._heroes(_req(mods, mod="m"))["heroes"][0]
    assert again["frame"]["abilities"]["dash"] == "none"
    nyx["frame"]["abilities"]["dash"] = 3
    assert any("dash" in p and "none" in p for p in HB.problems(nyx, mods / "m"))


def test_the_check_refuses_anim_steps_and_a_release_on_the_attack(mods, monkeypatch):
    """A scratch hero's build refuses `anim` steps and a lent attack's `release`,
    so the check names both before Build check does."""
    monkeypatch.setattr(HB, "_is_template", lambda spec: True)
    nyx = _block(mods)
    nyx["frame"]["abilities"]["power"]["steps"] = [{"anim": "anim:Chop"}]
    nyx["frame"]["abilities"]["attack"] = {"template": "Piper: Attack", "release": "State X"}
    nyx["frame"]["abilities"]["special"] = {"template": "Piper: Secondary", "nope": 1}
    got = "\n".join(HB.problems(nyx, mods / "m"))
    assert "frame.abilities.power.steps[0]: an anim step" in got
    assert "ability attack: release" in got
    assert "ability special: a template button takes" in got and "not nope" in got
    nyx["frame"]["abilities"]["power"]["steps"] = [{"wait": 0.2}]
    nyx["frame"]["abilities"]["attack"] = {"template": "Piper: Attack"}
    nyx["frame"]["abilities"]["special"] = {"template": "Piper: Secondary",
                                            "release": "State X", "cooldown": 4}
    assert HB.problems(nyx, mods / "m") == []
    assert "anim" not in HB.STEP_TYPES


def test_the_check_validates_resources_hit_gains_and_hooks(mods):
    nyx = _block(mods)
    nyx["frame"]["resources"] = {" Energy ": {"max": True}}
    nyx["frame"]["abilities"]["power"]["hits"][0]["gain"] = {"Rage": 2}
    nyx["frame"]["hooks"] = [{"when": "", "steps": []}]
    got = "\n".join(HB.problems(nyx, mods / "m"))
    assert "frame.resource" in got
    assert "no resource 'Rage'" in got
    assert "frame.hooks[0]" in got

    nyx["frame"]["resources"] = {"Energy": {"max": 30}}
    nyx["frame"]["abilities"]["power"]["hits"][0]["gain"] = {"Energy": 2}
    nyx["frame"]["abilities"]["attack"] = {"combo": [
        {"clip": "anim:Chop", "hits": [{"gain": {"Missing": 1}}]},
        {"clip": "anim:Chop", "hits": [{"gain": {"Energy": 1}}]},
    ]}
    nyx["frame"]["talents"] = [{"name": "Attack Surge", "actions": [
        {"on": "power", "hits": [{"at": 0.1, "gain": {"Ghost": 1}}]}]}]
    nyx["frame"]["ultimates"] = {"Ultimate Power 1": {"actions": [
        {"on": "power", "hits": [{"at": 0.1, "gain": {"Energy": 3}}]}]}}
    nyx["frame"]["hooks"] = [{"when": "State Power Ability", "steps": [{"anim": "anim:Chop"}]}]
    got = "\n".join(HB.problems(nyx, mods / "m"))
    assert "frame.abilities.attack.combo[1]: hits[1].gain: no resource 'Missing'" in got
    assert "frame.talents[0].actions[0]: hits[1].gain: no resource 'Ghost'" in got
    assert "frame.hooks[0].steps[0]: an anim step" in got
    assert "Energy" not in got

    nyx["frame"]["abilities"]["attack"]["combo"][0]["hits"][0]["gain"] = {"Energy": 1}
    nyx["frame"]["talents"][0]["actions"][0]["hits"][0]["gain"] = {"Energy": 1}
    nyx["frame"]["hooks"] = [{"when": "State Power Ability", "steps": [{"wait": 0.2}]}]
    assert HB.problems(nyx, mods / "m") == []


def test_a_hook_needs_one_state_or_event_and_checks_its_steps(mods):
    nyx = _block(mods)
    hook = {"event": "Burst", "steps": [{"heal": 10}]}
    nyx["frame"]["hooks"] = [hook]
    assert HB.problems(nyx, mods / "m") == []

    hook["when"] = "State Power Ability"
    assert any("frame.hooks[0]" in p for p in HB.problems(nyx, mods / "m"))
    del hook["when"], hook["event"]
    assert any("frame.hooks[0]" in p for p in HB.problems(nyx, mods / "m"))

    hook["event"] = "Burst"
    hook["steps"] = [{"anim": "anim:Chop"}]
    assert any("frame.hooks[0].steps[0]: an anim step" in p for p in HB.problems(nyx, mods / "m"))


def test_opening_and_saving_keeps_kit_steps_and_an_event_hook(mods):
    from rsmm.engine import hero_kit as HK

    text = MANIFEST.replace("[content.frame]", """[content.frame]
hooks = [{ event = "Burst", steps = [{ fire = "Bolt", auto_aim = true }] }]""")
    text = text.replace("[content.frame.abilities.power]", """[content.frame.abilities.power]
steps = [
  { zone = { radius = 5, damage = 25 }, forward = 4, clamp = true },
  { lob = { distance = 8, radius = 4, damage = 100 } },
  { beam = { range = 15, width = 1.5, damage = 25, duration = 1, tick = 0.2 }, forward = -1 },
  { target_attack = { range = 10, damage = 100, chain = 2, chain_delay = 0.15 } },
  { teleport = { target = "enemy", distance = 6 } },
  { move = { direction = "aim", speed = 9, duration = 0.3 } },
]""")
    (mods / "m" / "manifest.toml").write_text(text, encoding="utf-8")
    frame = _block(mods)["frame"]
    steps = frame["abilities"]["power"]["steps"]
    assert len(HK.timeline(steps)) == 6
    nyx = HB._heroes(_req(mods, mod="m"))["heroes"][0]
    assert nyx["frame"] == frame
    nyx["frame"]["abilities"]["power"]["cooldown"] = 8
    saved = HB._save(_req(mods, {"mod": "m", "block": "Nyx", "hero": nyx}))
    assert saved["problems"] == []
    again = HB._heroes(_req(mods, mod="m"))["heroes"][0]["frame"]
    assert again["abilities"]["power"]["steps"] == steps
    assert again["hooks"] == frame["hooks"]
    assert again["abilities"]["power"]["cooldown"] == 8


def test_the_check_parses_when_on_a_stat_bonus(mods):
    nyx = _block(mods)
    stat = {"stat": "Max health", "values": 0.1, "when": {"during": "power"}}
    nyx["frame"]["talents"] = [{"name": "Power Edge", "add_stats": [stat]}]
    assert HB.problems(nyx, mods / "m") == []
    stat["when"] = {"during": "JUMP"}
    got = "\n".join(HB.problems(nyx, mods / "m"))
    assert "frame.talents[0].add_stats[0]: when.during: unknown ability 'JUMP'" in got


@pytest.mark.parametrize("entry, why", [
    ({"stat": "Nope", "values": 1}, "[0]: no stat 'Nope'"),
    ({"stat": "Attack power", "values": [1, 2, 3]}, "[0]: values are 4, one per rarity"),
    # the charge stats are named by the game's own data
    pytest.param({"stat": "Ability_Charge_Dash", "values": 1},
                 ": 'Ability_Charge_Dash' does not grow", marks=needs_corpus),
    ({"stat": "More bleed damage", "values": 0.1}, ": 'More bleed damage' does not grow"),
    ({"stat": "Bleed duration", "values": -1}, ": 'Bleed duration' does not grow"),
    ({"stat": "Attack power", "values": 0.1, "seconds": 3}, "stays on; no seconds"),
])
def test_the_check_reads_a_quests_per_step(mods, entry, why):
    nyx = _block(mods)
    quest = {"count": "kill", "times": 5, "per_step": [entry]}
    nyx["frame"]["talents"] = [{"name": "Power Hunger", "quest": quest}]
    got = "\n".join(HB.problems(nyx, mods / "m"))
    assert "frame.talents[0].quest.per_step" in got and why in got
    quest["per_step"] = [{"stat": "Attack power", "values": [0.01, 0.02, 0.03, 0.04]}]
    assert HB.problems(nyx, mods / "m") == []


def test_every_quest_key_has_a_form():
    html = (Path(HB.__file__).parent / "pages" / HB.PAGE).read_text(encoding="utf-8")
    form = html.split("\n  quest: {", 1)[1].split("\n  quest_reward:", 1)[0]
    missing = {k for k in HB.schema()["keys"]["quest"] if f"{k}: " not in form}
    assert not missing
    assert 'per_step: { t: "stats" }' in form


def test_the_check_reads_quest_and_proc_talents(mods):
    """`quest` / `proc` (#627): the check names what the build would refuse,
    the schema offers both (test_the_schema_is_the_engines_own)."""
    nyx = _block(mods)
    nyx["frame"]["talents"] = [
        {"name": "Power Hunger", "quest": {"count": "kill", "by": "nope", "times": 5}},
        {"name": "Attack Echo", "proc": {"on": "hit", "cooldown": 3}},
        {"name": "Attack Late", "quest": {"count": "kill", "times": 5, "reward": {
            "add_stats": [{"stat": "Max health", "values": 0.1, "seconds": 3}]}}},
        {"name": "Attack Safe", "quest": {"count": "kill", "times": 5, "reward": {
            "add_stats": [{"stat": "Invulnerable", "values": 1}]}}}]
    got = "\n".join(HB.problems(nyx, mods / "m"))
    assert "frame.talents[0].quest.by is one of" in got
    assert "frame.talents[1].proc needs hits" in got
    assert "always on once the quest is done; no seconds" in got
    assert ("frame.talents[3].quest.reward.add_stats: Invulnerable is held only for a while"
            in got)
    nyx["frame"]["talents"] = [
        {"name": "Power Hunger", "quest": {"count": "kill", "by": ["power", "bleed"], "times": 5,
                                           "reward": {"add_stats": [{"stat": "Max health",
                                                                     "values": 0.1}]}}},
        {"name": "Attack Echo", "proc": {"on": "hit", "by": "attack", "cooldown": 3,
                                         "hits": [{"at": 0.1, "radius": 2}]}}]
    assert HB.problems(nyx, mods / "m") == []
