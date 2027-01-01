"""No step a hero written from scratch takes may copy its parts from a hero.

A step (``fire``, ``beam``, a hit's ``arc``, a talent's ``quest`` ...) is meant
to be written from field values, as ``rsmm.engine.talent_writer`` does. Some
still copy a shipped hero's parts. ``STEPS`` builds a small hero with each step
in turn, beside the donors that build is known to have. The list only shrinks:
a step that gains a donor fails, and so does one that loses a donor until its
entry says so.

A donor is any of these, beyond what the same hero has without the step:

* a hero's file the build reads (counted, since the rig and the level-up flash
  read some of the same files);
* a part copied out of a shared file that belongs to one hero, such as
  Character_Common's "Buff Merlin DMG Zone";
* a hero's art or sound that a built file names: an entity, or the mesh or the
  material cooked for a projectile of the mod's own;
* what an entity the step picks itself names in its own file, as ``lob``'s rock.

``template``, ``lend``, ``rig``, ``base``, an explicit ``from`` and the entity
a step is told to fire or summon name a hero on purpose, and are left alone.

The builds need the game's files, which CI does not have. The tests from
``REFERENCES`` down need none: they pin every hero the engine's source names,
and check that each step the builder takes is in ``STEPS``.
"""

from __future__ import annotations

import ast
import contextlib
import functools
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

import pytest
from test_hero_kind import _tiny_glb, _tiny_png

from rsmm.engine import ability_edit as AE
from rsmm.engine import corpus, corpus_cache, entity_check, status_fx
from rsmm.engine import enemy_pools as EP
from rsmm.engine import entity_components as ECM
from rsmm.engine import entity_fields as EF
from rsmm.engine import entity_graph_edit as GE
from rsmm.engine import fmod_bank as FB
from rsmm.engine import hero_ability as HA
from rsmm.engine import hero_kit as HK
from rsmm.engine import projectile_frame as PF
from rsmm.engine import talent_quest as TQ
from rsmm.engine import talent_status as TS
from rsmm.sdk.content import ContentDef
from rsmm.sdk.kinds import heros

SRC = Path(__file__).resolve().parents[1] / "src/rsmm"

#: The heroes, in every spelling the game's files and parts use, with the forms
#: and companions whose art leaves the hero out: Red's wolf, Beowulf's wyrm,
#: Aladdin's genie.
HEROES = ("Aladdin", "Genie", "Alice", "Beowulf", "Wyrm", "Carmilla", "Geppetto", "Juliet",
          "Juliette", "Kintaro", "kintaro", "Melusine", "Merlin", "Piper", "Red", "RED", "Scarlet",
          "WOLF", "Romeo", "R&J", "Snow_Queen", "Snow Queen", "SnowQueen", "SNOWQUEEN", "Queen",
          "Sun_Wukong", "Sun Wukong", "SunWukong", "Wukong")
_HERO = re.compile(rf"(?<![A-Za-z])(?:{'|'.join(HEROES)})(?![a-z])")
_ASSET = re.compile(rb"[ -~]+?\.(?i:fbx|png|tga|mat\.ot|vfx\.ot|entity\.ot)")
#: A sound event: its bank, four zero bytes, its id in the game's string bank.
_SOUND = re.compile(rb"DarkTales\.bankset\0{4}(.{16})", re.S)


def _game() -> bool:
    try:
        return corpus.cooking_dir() is not None and bool(heros.shipped_heroes())
    except Exception:  # noqa: BLE001 - no install reachable
        return False


needs_game = pytest.mark.skipif(not _game(), reason="no game install")


# --- what a build takes from a hero -------------------------------------------

#: Functions that open hero files and copy no part out of them: each learns a
#: fact of the engine's (which cache preloads what) or checks what was built.
#: Reads inside them are no donor's.
LOOKUPS = ((corpus_cache, "load_or_build"), (entity_check, "check"),
           (entity_check, "_inherited_entities"), (heros, "_borrow_closure"))


def _stem(path: str) -> str:
    return re.split(r"[\\/]", path)[-1].split(".")[0]


@contextlib.contextmanager
def _recorded():
    """Counts what is taken from heroes inside the block: each read of a file
    of theirs, and each copy of a part of theirs out of a shared file."""
    took: Counter[str] = Counter()
    origin: dict[bytes, str] = {}           # the bytes read -> their file
    quiet = 0
    real_read = corpus.read
    init, clone, copy = (GE.EntityFile.__init__, GE.EntityFile.clone,
                         GE.EntityFile._copy_subobject)

    def read(rel: str):
        data = real_read(rel)
        if data is not None:
            origin[data] = rel
            if not quiet and _HERO.search(rel):
                took[_stem(rel)] += 1
        return data

    def lookup(fn):
        @functools.wraps(fn)
        def run(*a, **kw):
            nonlocal quiet
            quiet += 1
            try:
                return fn(*a, **kw)
            finally:
                quiet -= 1
        return run

    def opened(self, raw, name=""):
        init(self, raw, name)
        rel = origin.get(bytes(raw), "")
        self.shared_file = "" if _HERO.search(rel) else _stem(rel)

    def cloned(self, names, **kw):
        src = kw.get("source") or self
        for name in names:
            if src.shared_file and _HERO.search(name):
                took[f"{src.shared_file}: {name}"] += 1
        return clone(self, names, **kw)

    def copied(self, donor, obj, refs, switch):
        if donor.shared_file:
            for c in donor.graph().components:
                if _HERO.search(c.name) and obj in donor.subtree({c.index - 1}):
                    took[f"{donor.shared_file}: {c.name}"] += 1
        return copy(self, donor, obj, refs, switch)

    with pytest.MonkeyPatch.context() as mp:
        for mod, name in LOOKUPS:
            mp.setattr(mod, name, lookup(getattr(mod, name)))
        mp.setattr(corpus, "read", read)
        mp.setattr(EP, "corpus_read", read)
        mp.setattr(GE.EntityFile, "__init__", opened)
        mp.setattr(GE.EntityFile, "clone", cloned)
        mp.setattr(GE.EntityFile, "_copy_subobject", copied)
        yield took


def _forget_reads() -> None:
    """Drop what the engine keeps between builds: a donor read once and kept
    would be missing from every later build."""
    for name, mod in list(sys.modules.items()):
        if name.startswith("rsmm.") and name != "rsmm.engine.asset_map" and mod is not None:
            for fn in list(vars(mod).values()):
                if callable(getattr(fn, "cache_clear", None)):
                    fn.cache_clear()


#: What the steps below are told to fire and summon. The enemy's own files name
#: a few heroes' effects, which are its choice and not the step's.
SHOT, WOLF = "Projectile_Model/Hero_Projectile_Model", "Enemies/Wolves/Standard_Wolf_Dire"


def _named_in(raw: bytes) -> set[str]:
    """The art, the entities and the sound events a cooked file names."""
    events = FB.strings()
    return {m.decode() for m in _ASSET.findall(raw)} | {
        events[g] for g in _SOUND.findall(raw) if g in events}


def _and_parents(ref: str):
    """The bytes of shipped entity ``ref`` and of all it inherits."""
    todo, seen = [ref], set()
    while todo:
        ref = todo.pop()
        raw = None if ref in seen else corpus.read(entity_check.entity_rel(ref))
        seen.add(ref)
        if raw is not None:
            yield raw
            todo += ECM.parents(raw)


@functools.cache
def _wolfs_own() -> frozenset[str]:
    return frozenset().union(*map(_named_in, _and_parents(f"{WOLF}.entity.ot")))


def _spawned(raw: bytes) -> set[str]:
    """The entities a cooked entity spawns. It can also name one it spawns
    nothing from, such as the hero it belongs to."""
    ef, out = GE.EntityFile(raw, "built"), set()
    for c in ef.graph().components:
        if c.cls == "oCEntityCpntEntitySpawnerSettings":
            f = EF.named(c, "template")
            out |= {m.decode() for m in _ASSET.findall(c.body[f.offset:f.offset + f.size])}
        elif c.cls == "oCEntitySelectorToSpawnEntityCpntSettings":
            out |= set(ef.spawn_entries(c.name))
    return {ref.replace("\\", "/") for ref in out if ref}


def _picked(built: list[bytes]) -> set[str]:
    """What the shipped entities that ``built`` spawns name in their own files,
    those the mod chose left out. One of them may spawn another."""
    chosen = {f"{SHOT}.entity.ot", f"{WOLF}.entity.ot"}
    # A shape in the life bar every summon wears (Life_Bar_Common): no hero's.
    red_in_colour = re.compile(r"\\Dot_Blurred_Square_Flash_Anim_01_Red\.png$")
    todo, seen, out = list(built), set(chosen), set()
    while todo:
        for ref in _spawned(todo.pop()) - seen:
            seen.add(ref)
            for raw in _and_parents(ref):
                out |= {what for what in _named_in(raw) if not red_in_colour.search(what)}
                todo.append(raw)
    return out


def _listed(what: str) -> str:
    """A thing taken, as ``STEPS`` lists it: a hero's effects and sounds by
    their folder, other art by its file name."""
    sound = re.match(r"event:/Heroes/([^/]+)/", what)
    if sound:
        return f"{sound[1]} sounds"
    folder = re.search(r"\\(Hero_[\w&]+_FX)\\", what)
    if folder:
        return f"{folder[1]} effects"
    return _stem(what) if what.endswith(".entity.ot") else what.rsplit("\\", 1)[-1]


#: Every build reads the rig's files, so the rig is a hero no step copies from.
#: One that starts to reads them once more than the plain hero does.
RIG = "Hero_Romeo"
_ART = "Characters\\Heroes\\Romeo\\"
CLIP = f"{_ART}Animations\\Romeo_Dash.fbx"


def taken(frame: dict) -> Counter[str]:
    """What building a hero with ``frame`` takes from heroes."""
    _forget_reads()
    with tempfile.TemporaryDirectory() as tmp, _recorded() as took:
        art = Path(tmp, "art")
        art.mkdir()
        (art / "bolt.glb").write_bytes(_tiny_glb())
        (art / "bolt.png").write_bytes(_tiny_png())
        files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
            "rig": RIG, "mesh": f"{_ART}Romeo_GEO.fbx",
            "material": f"{_ART}Textures\\M_Romeo.mat.ot", **frame}}), Path(tmp))
        # Every cooked file but the preload lists (.UsedRscCache.ot), which
        # repeat what these name and what the game's shared files name.
        built = [(f.name, f.read_bytes()) for f in files if f.name.endswith(".gen")]
    picked = _picked([raw for name, raw in built
                      if name.endswith(".EntitySettingsResource.gen")])
    named = set().union(picked, *(_named_in(raw) for _name, raw in built)) - _wolfs_own()
    took.update(what for what in named if _HERO.search(what)
                and not re.search(r"\\(?:[MT]_)?Solo_", what))       # art of its own
    return took


def donors(frame: dict) -> set[str]:
    """What ``frame`` takes beyond a hero with plain buttons, as listed."""
    return {_listed(what) for what in taken(frame) - _without()}


# --- the steps ------------------------------------------------------------------

def button(*steps: dict, slot: str = "power", **keys) -> dict:
    return {"abilities": {slot: {"clip": CLIP, **({"steps": list(steps)} if steps else {}),
                                 **keys}}}


def hits(*rows: dict) -> dict:
    return button(hits=[{"at": n / 10, **row} for n, row in enumerate(rows, 1)])


def bolt(**keys) -> dict:
    return {"projectiles": {"Bolt": {"model": "art/bolt.glb", **keys}},
            **button({"fire": "own:Bolt"})}


def talent(**keys) -> dict:
    return {**hits({}), "talents": [{"name": "Power Hunger", **keys}]}


def edit(**step) -> dict:
    return {**button({"fire": SHOT}), "edits": [step]}


RAGE = {"resources": {"Rage": {"max": 10}}}
_FX = "Settings\\FX\\Common_FX\\Bleed_Burst.vfx.ot"

#: Donors many steps share: the look and the impact every hit starts from; a
#: resource's gauge; the part enemies see a summon by; the mesh a projectile's
#: own model is cooked over.
HIT = {"Hero_Geppetto", "Hero_Red_FX effects"}
GAUGE = {"Life_Bar_Hero_Carmilla", "UIFX_Carmilla_Blood_Drain_01.mat.ot",
         "UI_FX_Carmilla_Blood_Drain_Mask.png"}
SEEN = {"Hero_SunWukong_Ultimate_1_AI_Clone"}
BOLT = {"Red_Dagger", "T_Red_Dagger_ALB.tga"}
PETS = {"Hero_Piper", "Hero_SunWukong"}
ZONE = {"Hero_Snow_Queen", "Hero_Snow_Queen_Ultimate_2", "Hero_Snow_Queen_FX effects",
        "SnowQueen sounds", "Snow_Queen_Ultimate_2_Zone_Fresnel.mat.ot",
        "Queen_Ultimate_2_Ground_Decal.mat.ot", "Queen_Ultimate_2_Border_Ground_Decal.mat.ot"}
LOB = {"Hero_Beowulf_Ultimate_2_Volcanic_Rock", "Beowulf_Volcanic_Rock.mat.ot",
       "Hero_Beowulf_FX effects", "Beowulf sounds", "Hero_Juliet"}
CHAIN = {"Hero_Kintaro", "Hero_Kintaro_Thrown_Axe", "Hero_SunWukong"}
MOVE = {"Hero_Geppetto", "Hero_Snow_Queen"}

#: step -> (the frame that takes it, its donors). An empty set is a step that
#: copies no hero; it stays here so that it cannot start to.
STEPS: dict[str, tuple[dict, set[str]]] = {
    # a button and its hits
    "button": (button(cooldown=1, duration=0.5, loop=True, charges=2, root_motion=1, moving=True,
                      intangible=0.5, screen="level_up", slow_motion={"scale": 0.2},
                      buffs=[{"stat": "Attack power", "value": 0.1, "seconds": 2}]), set()),
    "passive": (button(passive=True), set()),
    "strike": (button(hits=[{"at": 0.1}], strike={"clip": CLIP}), HIT),
    "combo": (button(slot="attack", combo=[{"clip": CLIP, "hit_at": 0.1,
                                            "hits": [{"radius": 2}]}] * 3), HIT),
    "indicator": (button(indicator={"radius": 3}),
                  {"Hero_Kintaro_FX", "Hero_Red", "Kintaro_Ulti_Line_Limit.mat.ot"}),
    "hold": (button(hold=True), {"Hero_Geppetto"}),
    "channel": (button(channel=0.2), {"Hero_Piper"}),
    "cost": ({**RAGE, **button(cost={"Rage": 1})}, GAUGE),
    "resources": (RAGE, GAUGE),
    "hits": (hits({"radius": 2, "damage": 50, "shake": "light", "outputs": ["kill"],
                   "screen": "level_up", "slow_motion": {"scale": 0.2}, "stagger": 1, "stun": 1,
                   "knockback": 1, "pushback_duration": 0.2, "full_force_distance": 1,
                   "zero_force_distance": 2, "pushback_direction_mix": 0.5},
                  {"while_values": {"when": {"during": "power"}, "damage": 200}}), HIT),
    "hits.pull_to": (hits({"pull_to": "hero", "pull_speed": 20, "pull_duration": 0.5,
                           "pull_acceleration": 100}), HIT),
    "hits.arc": (hits({"arc": 90}), HIT),
    "hits.impact": (hits({"impact": _FX}), HIT),
    "hits.fx": (hits({"fx": _FX}), {"Hero_Geppetto", "Hero_Red", "Hero_Red_FX"}),
    "hits.gain": ({**RAGE, **hits({"gain": {"Rage": 1}, "gain_on": "first_hit"})}, HIT | GAUGE),
    "hits.status": (hits({"status": "Bleed", "status_damage": 9}, {"bleed": 9},
                         {"status": "Poison", "status_damage": 9}, {"status": "Vulnerable"},
                         {"status": "Weak"}, {"status": "Rooted"}), HIT),
    "hits.status Chilled": (hits({"status": "Chilled"}), HIT | {"Hero_Juliet_Rose_Explosion"}),
    "hits.status Ignite": (hits({"status": "Ignite"}), HIT | {"Hero_Red"}),
    "hits.status Marked": (hits({"status": "Marked", "status_duration": 3}),
                           HIT | {"Hero_Juliet"}),
    "hits.status of a mod": (hits({"status": "m:Glow", "status_duration": 3, "status_amount": 1}),
                             HIT | {"Hero_Juliet"}),
    # the kit's steps
    "fire": (button({"wait": 0.2}, {"repeat": 2, "every": 0.1, "steps": [
        {"fire": SHOT, "angles": [-9, 9], "offsets": [-1, 1], "forward": 1, "speed": 10,
         "damage": 50, "lifetime": 1, "size": 2, "width": 2, "knockback": 2, "stagger": 1,
         "explode": 2, "burn": 2, "poison": 2, "curse": True, "vulnerable": True}]}), set()),
    "fire.root": (button({"fire": SHOT, "root": 2}), set()),
    "fire.select": ({**button({"fire": SHOT, "select": [
        {"when": "Skill Power Hunger", "entity": SHOT}]}),
        "talents": [{"name": "Power Hunger", "starter": True}]}, set()),
    "fire.spread": (button({"fire": SHOT, "spread": {"count": 3, "radius": 4}}),
                    {"Hero_Merlin_Starfall_Spawner"}),
    "fire.auto_aim": (button({"fire": SHOT, "auto_aim": True}), {"Hero_Snow_Queen"}),
    "hit": (button({"hit": {"radius": 3, "damage": 50, "delay": 0.1}, "forward": 2}),
            {"Hero_Kintaro_Special_Delayed_AOE", "Hero_Kintaro_FX effects", "Kintaro sounds"}),
    "zone": (button({"zone": {"radius": 3, "damage": 20}, "forward": 2}), ZONE),
    "zone.clamp": (button({"zone": {}, "forward": 4, "clamp": True}),
                   ZONE | {"Hero_Merlin"}),
    "lob": (button({"lob": {"distance": 6, "radius": 2, "damage": 50}}), LOB),
    "lob.min_distance": (button({"wait": 0.2}, {"lob": {
        "min_distance": 3, "max_distance": 10, "hold_time": 1}}, hold=True),
        LOB | {"Hero_Geppetto", "Hero_Red",
                     "RED_Skill_Distant_Blow_Target_Indicator.mat.ot"}),
    "beam": (button({"beam": {"range": 9, "width": 1, "damage": 20, "duration": 1, "tick": 0.2},
                     "forward": 1}),
             {"Hero_Merlin", "Hero_Snow_Queen", "Hero_Snow_Queen_FX effects"}),
    "target_attack": (button({"target_attack": {"range": 9, "damage": 50}}),
                      {"Hero_Kintaro"}),
    "target_attack.chain": (button({"target_attack": {
        "chain": 2, "chain_range": 5, "chain_delay": 0.1, "chain_damage": 50}}), CHAIN),
    "teleport": (button({"teleport": {"distance": 6}}),
                 {"Hero_Merlin", "Hero_SunWukong"}),
    "teleport.target enemy": (button({"teleport": {"target": "enemy"}}), CHAIN),
    "move": (button({"move": {"speed": 9, "duration": 0.3}}), MOVE),
    "move.direction aim": (button({"move": {"direction": "aim"}}), MOVE),
    "stance": ({"stances": {"names": ["Ice", "Fire"]}, **button({"stance": "next"})}, set()),
    "summon": (button({"summon": WOLF, "lifetime": 5}), SEEN),
    "summon.follow": (button({"summon": WOLF, "follow": True}), SEEN),
    "summon.burst": (button({"summon": WOLF, "burst": SHOT, "burst_on_hit": True}),
                     SEEN | {"Hero_Beowulf"}),
    "summon.attack": (button({"summon": WOLF, "attack": "Bite", "attack_area": 2,
                              "attack_speed": 2, "attack_debuffs": False, "attack_cooldown": 2,
                              "attack_reach": 2, "attack_range": 5, "attack_targets": 1}),
                      SEEN),
    # pets, projectiles, hooks, talents, edit steps
    "pets": ({**button(slot="trait"), "pets": {"entity": WOLF}}, PETS | {"Hero_Piper_Rat_Pet"}),
    "pets.count_talents": ({**button(slot="trait"), "talents": [{"name": "Trait More"}],
                            "pets": {"entity": WOLF, "count_talents": {"Skill Trait More": 1}}},
                           PETS | {"Hero_Piper_Rat_Pet", "Hero_Geppetto"}),
    "pets.base ally": ({**button(slot="trait"),
                        "pets": {"entity": WOLF, "base": "ally", "button": "trait"}}, PETS | SEEN),
    "projectile": (bolt(scale=1, lifetime=2, trail=_FX, impact=_FX, pierce=False, size=1, pitch=0,
                        splash=2, width=2), BOLT),
    "projectile.albedo": (bolt(albedo="art/bolt.png"), BOLT | {"M_Red_Dagger_Projectile"}),
    "projectile.mra and normal": (bolt(mra="art/bolt.png", normal="art/bolt.png"),
                                  BOLT | {"M_Red_Dagger_Projectile"}),
    "projectile.homing": (bolt(homing=True), BOLT | {"Hero_Carmilla_Bat_Projectile"}),
    "projectile.follow": (bolt(follow=True), BOLT | {"Hero_Merlin_FrostOrb"}),
    "projectile.return_after": (bolt(return_after=0.5), BOLT | {"Hero_Melusine_Wisp"}),
    "projectile.boomerang": (bolt(boomerang={"after": 0.5}), BOLT | {"Hero_Kintaro_Thrown_Axe"}),
    "projectile.gain": ({**RAGE, **bolt(gain={"Rage": 1}, gain_on="first_hit")},
                        BOLT | GAUGE | {"Hero_Geppetto_Dummy"}),
    "hooks.event": ({"hooks": [{"event": "TEST", "steps": [{"wait": 0.3}, {"fire": SHOT}]}]},
                    set()),
    "hooks.on": ({**button({"fire": SHOT}),
                  "hooks": [{"on": "hit", "by": "power", "steps": [{"fire": SHOT}]}]},
                 {"Hero_Geppetto_Dummy"}),
    "add_stats": (talent(add_stats=[{"stat": "Attack power", "values": 0.2, "when": {
        "near": {"enemies": 3, "radius": 5}}}]), HIT),
    "actions": (talent(actions=[{"on": "damage_taken", "hits": [{"at": 0.1}]}]), HIT),
    "quest": (talent(quest={"count": "kill", "by": "power", "times": 3, "reward": {
        "add_stats": [{"stat": "Max health", "values": 0.1}]}}), HIT | {"Hero_Red"}),
    "proc": (talent(proc={"on": "hit", "by": "power", "cooldown": 2, "when": {"chance": 0.5},
                          "hits": [{"at": 0.1}]}), HIT),
    "proc.every": (talent(proc={"on": "hit", "by": "power", "when": {"every": 3},
                                "hits": [{"at": 0.1}]}), HIT | {"Hero_Piper"}),
    "edits.targets": (edit(targets="Kit Pick", count=1, radius=3), {"Hero_Kintaro"}),
    "edits.add_status": ({**hits({}), "talents": [{"name": "Power Hunger", "starter": True}],
                          "edits": [{"add_status": "Power Ability Hit 1 Damage",
                                     "status": "Ignite", "switch": "Skill Power Hunger",
                                     "talent": "Power Hunger"}]}, HIT | {"Hero_Red"}),
    "edits.notify": (edit(notify="BANG", to="Kit Empty State"), {"Hero_Aladdin"}),
    "edits.notify_owner": (edit(notify_owner="BANG", to="Kit Empty State"),
                           {"Hero_Geppetto_Dummy"}),
}


@needs_game
def test_the_frame_itself_copies_only_the_level_up_flash():
    assert {d for d in map(_listed, taken({})) if "Rome" not in d} == {"Hero_Geppetto"}


@functools.cache
def _without() -> Counter[str]:
    """What a hero with plain buttons takes: the rig's art and the flash."""
    plain = {"clip": CLIP}
    return taken({"abilities": dict.fromkeys(("attack", "power", "trait"), plain)})


@needs_game
@pytest.mark.parametrize("step", STEPS)
def test_a_step_has_only_the_donors_listed(step):
    frame, listed = STEPS[step]
    found = donors(frame)
    assert not found - listed, f"{step} takes parts from a hero: write them instead"
    assert not listed - found, f"{step} lost a donor: take it off its entry in STEPS"


@needs_game
def test_a_status_with_effects_copies_only_merlins_buff():
    """``rsmm apply`` builds it, in Character_Common: a file no hero owns, so
    its name alone shows nothing."""
    with _recorded() as took:
        status_fx.patch(corpus.read(status_fx.DECODED), [("m", {
            "id": 0x7E57, "name": "Glow", "effects": [0x7E58, 0x7E59], "fx": _FX})])
    assert set(took) == {f"Character_Common: {part}" for part in (
        "Buff Merlin DMG Zone Modifier Listener", "State Buff Merlin DMG Zone Active",
        "Buff Merlin DMG Zone DMG Bonus Modifier", "Fx Buff Merlin DMG Zone")}


# --- with no game files (CI) ----------------------------------------------------

#: Every hero the source of the engine and the SDK names, by module: the files'
#: names, or the string itself where it is no path. This list only shrinks too.
#: A step that copies from a hero its module already names passes here; only
#: the builds above see that.
REFERENCES: dict[str, set[str]] = {
    "engine/ability_edit.py": {"Hero_Aladdin", "Hero_Geppetto_Dummy", "Kintaro"},
    "engine/attack_build.py": {
        "Hero_Piper_Projectile", "Hero_Red_Projectile_Spike", "M_Red_Dagger_Projectile", "Piper",
        "Piper_Note_Impact_Light_Night", "Piper_Skill_Ghost_Note_Trail",
        "Piper_Skill_Secondary_Static_Zone", "RED_Impact_01",
        "RED_Skill_Dash_Projectile_Trail_01", "Red_Dagger"},
    "engine/hero_ability.py": {
        "Geppetto_Impact_01", "Hero_Geppetto", "Hero_Kintaro_FX", "Hero_Piper", "Hero_Red",
        "Hero_Red_FX", "Kintaro_Ulti_Line_Limit", "RED_Bomb_Explosion_5m",
        "WOLF_Basic_Attack_Slash_01_R"},
    "engine/hero_frame.py": {
        "Hero_Geppetto", "Heroes_Level_Up_Geppetto", "RED_Human_GEO"},
    "engine/hero_kit.py": {
        "Beowulf", "Geppetto", "Hero_Beowulf_Ultimate_2_Volcanic_Rock", "Hero_Geppetto",
        "Hero_Juliet", "Hero_Juliet_Spawned_Attack_Base", "Hero_Kintaro",
        "Hero_Kintaro_Special_Delayed_AOE", "Hero_Kintaro_Thrown_Axe", "Hero_Merlin",
        "Hero_Merlin_Starfall_Spawner", "Hero_Piper_Rat_Pet", "Hero_Red", "Hero_Snow_Queen",
        "Hero_Snow_Queen_Ultimate_2", "Hero_SunWukong", "Hero_SunWukong_Ultimate_1_AI_Clone",
        "Juliet Damage", "Juliet Stagger", "Piper", "SunWukong"},
    "engine/hero_resource.py": {"Hero_Carmilla", "Life_Bar_Hero_Carmilla"},
    "engine/projectile_frame.py": {
        "Hero_Carmilla_Bat_Projectile", "Hero_Geppetto_Dummy", "Hero_Kintaro_Thrown_Axe",
        "Hero_Melusine_Wisp", "Hero_Merlin_FrostOrb"},
    "engine/status_fx.py": {
        "Buff Merlin DMG Zone DMG Bonus Modifier", "Buff Merlin DMG Zone Modifier Listener",
        "Fx Buff Merlin DMG Zone", "State Buff Merlin DMG Zone Active"},
    "engine/talent_quest.py": {
        "Hero_Piper", "Hero_Red", "PRIMARY_WOLF_QUEST_PROC_COUNTER_INC Event Sender"},
    "engine/talent_status.py": {
        "Hero_Juliet", "Hero_Juliet_Rose_Explosion", "Hero_Red",
        "Skill Romeo Power Chilled Modifier"},
    # These copy nothing: a class of the engine's, which button a shipped shot
    # is, who is paid DLC or a reserved id, the banner a hero's own replaces, a
    # help text.
    "engine/_engine_ids_gen.py": {"MerlinAbilitiesMetaBookPageUiControllerEntityCpntSettings"},
    "engine/talent_range.py": {
        "Hero_Juliet_Attack_Rose_AOE", "Hero_Juliet_Ricochet_Projectile_Spawner",
        "Hero_Juliet_Rose_Explosion", "Hero_Melusine_Power_Caster_Model", "Hero_Melusine_Wisp",
        "Hero_Piper_Projectile", "Hero_Snow_Queen_Projectile"},
    "sdk/kinds/heros.py": {"Alice", "HUD_Banner_RED", "Kintaro", "Merlin"},
    "sdk/manifest_spec.py": {"A shipped hero to clone, e.g. Piper. A paid DLC hero is refused."},
}


def _named(source: str) -> set[str]:
    """The heroes ``source``'s strings name, docstrings and errors left out."""
    tree = ast.parse(source)
    said = {id(n) for x in ast.walk(tree)
            if isinstance(x, ast.Raise)
            or (isinstance(x, ast.Expr) and isinstance(x.value, ast.Constant))
            for n in ast.walk(x)}
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str | bytes) and id(n) not in said:
            text = n.value if isinstance(n.value, str) else n.value.decode("latin-1")
            if _HERO.search(text):
                out.add(_stem(text) if re.search(r"[\\/]", text) else text)
    return out


def test_the_source_names_no_new_hero():
    found = {}
    for path in [*(SRC / "engine").rglob("*.py"), *(SRC / "sdk").rglob("*.py")]:
        if names := _named(path.read_text(encoding="utf-8")):
            found[path.relative_to(SRC).as_posix()] = names
    new = {m: sorted(names - REFERENCES.get(m, set())) for m, names in found.items()}
    gone = {m: sorted(names - found.get(m, set())) for m, names in REFERENCES.items()}
    assert not {m: n for m, n in new.items() if n}, "copy no part from a hero: write it instead"
    assert not {m: n for m, n in gone.items() if n}, "take these off REFERENCES"


@needs_game
def test_every_shipped_hero_is_looked_for():
    assert [h for h in heros.shipped_heroes() if not _HERO.fullmatch(h)] == []
    # Nor may a file of theirs go by a spelling HEROES lacks. "Red" is too short
    # to look for this way, and the achievements run their names together.
    squeezed = re.compile("|".join({re.sub("[_ &]", "", h).lower() for h in HEROES
                                    if len(h) > 4}))
    shared = re.compile(r"(?:^|/)(?:Achievements|Heroes/Hero_(?:Common|Pets))/")
    missed = [rel for rel in corpus.rels() if not _HERO.search(rel) and not shared.search(rel)
              and (re.search("(?:^|/)Heroes/[^/]+/", rel)
                   or squeezed.search(re.sub("[_ ]", "", rel).lower()))]
    assert missed == []


#: Keys no build above takes, and why.
NOT_BUILT = {
    "heal": "a frame hero has no health gain for it to copy, so it is refused",
    "anim": "refused on a frame hero, whose button has a clip",
    "ricochet": "only on Juliet's shot, which the mod names",
    "ricochet_damage": "only on Juliet's shot, which the mod names",
    "reads": "sets numbers of the shot the mod names",
    "look": "needs art of the mod's; its maps are cooked, not copied",
    "appear": "a clip of the enemy the mod names",
    "sound": "a sound event the mod names",
    "variant": "a playtest switch",
    "icon": "a picture the mod names", "icon_disabled": "a picture the mod names",
    "bank": "a text key", "name_key": "a text key", "desc_key": "a text key",
}


def _keys(value) -> set[str]:
    if isinstance(value, dict):
        return set(value).union(*map(_keys, value.values()))
    return set().union(*map(_keys, value)) if isinstance(value, list) else set()


def test_every_step_the_builder_takes_is_built():
    """A step or option added to the builder needs its entry in ``STEPS``."""
    known = set().union(*HK.STEP_KEYS.values(), HK.HIT_VALUES, HK.ZONE_VALUES, HK.LOB_KEYS,
                        HK.BEAM_KEYS, HK.TARGET_ATTACK_KEYS, HK.TELEPORT_KEYS, HK.MOVE_KEYS,
                        HA.ABILITY_KEYS, HA._HIT_KEYS, PF.FIELDS, TQ.QUEST_KEYS, TQ.PROC_KEYS)
    built = set().union(*(_keys(frame) for frame, _ in STEPS.values()))
    assert sorted(known - built - set(NOT_BUILT)) == [], "add these to STEPS"
    assert sorted(set(NOT_BUILT) & built | set(NOT_BUILT) - known) == [], "take off NOT_BUILT"
    statuses = {row.get("status") for frame, _ in STEPS.values()
                for ability in frame.get("abilities", {}).values()
                for row in ability.get("hits", [])}
    assert set(TS.DONORS) <= statuses
    # An edit step's own parts come from these; the rest copy what `from` names.
    assert {"targets", "notify", "notify_owner", "add_status"} <= built.intersection(AE._OPS)
