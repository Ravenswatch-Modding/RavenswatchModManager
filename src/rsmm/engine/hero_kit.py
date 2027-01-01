"""A custom hero's ``kit``: building blocks the hero builder writes, expanded
into ``engine/ability_edit.py`` steps at build time.

The kit is declarative, so a mod stays data and a friend can write it by hand::

    [content.kit]
    form    = { lock = "alt" }         # a two-form hero (Scarlet) stays in its alt form
    dash    = "none"                   # any slot can be "none"
    power   = { fire = "Enemies/Tentacle_Nightmares/Projectile_Tentacle_Nightmare_Laser_Shot" }
    special = { fire = "...", when = "Event Wolf Secondary Ability Active" }

Each block finds what it needs in the base's own entity by pattern rather than
from a per-hero table, so it works on any base that has the parts, and refuses
with the reason on one that does not:

* ``form = { lock = "alt" }``: a two-form hero stays in its alt form (PROVEN in
  game 2026-10-29 on Scarlet: a wolf in the run, preview fixed by the in-run
  gate). Its init fires the transformation, only outside the select screen
  (Hero_Common's own "not in preview" check), and both ways back are cut: the
  passive (night) transform and the trait button. ``lock = "base"`` cuts the
  same two without the init transform (unplaytested). The parts come from
  :data:`ALT_FORMS`, the table of bases that switch forms; ``"wolf"`` and
  ``"human"`` are the old spellings of ``alt`` and ``base`` and still work.
* ``<slot> = "none"``: every link in the hero's files to that slot's ability
  controller (``Dash Controller Selector``, ``Alt Primary Ability Controller``,
  ...) is removed. A base whose abilities are switched on only in Hero_Common
  has none to cut.
* ``<slot> = { fire = <entity> }``: a copy of the hero's own projectile spawner
  (its aim parts are the hero's, so they stay bound) aimed at ``entity`` (any
  shipped entity: an enemy projectile, another hero's) and fired when the
  slot's ability goes off: the slot group's ``Event ... Active`` state (the
  alt form's variant under ``lock = "alt"``), or ``when``. Whether an ENEMY
  projectile fired this way hurts enemies is unproven.
* ``talents = [{ when = <state>, steps = [...] }, ...]``: timelines hung on any
  state, free of the slots (a talent's own event, e.g. ``Event Skill Trait
  Battlecry Active``, fires only once the talent is owned), so a hero can
  rebuild its buttons and its talents at once. ``when`` is required.
"""

from __future__ import annotations

import functools
import math
import re
import struct
from dataclasses import dataclass, field

from . import ability_edit as AE
from . import entity_fields as EF
from . import entity_graph as EG
from . import entity_parts as P

#: Kit slot -> the group word the engine uses, and the controller's name.
SLOTS = {
    "attack": ("Basic", "Basic Attack"),
    "power": ("Primary", "Primary Ability"),
    "special": ("Secondary", "Secondary Ability"),
    "defense": ("Defensive", "Defensive Ability"),
    "ultimate": ("Ultimate 1", "Ultimate Power"),
    "ultimate2": ("Ultimate 2", "Ultimate Power"),
    "trait": ("Trait", "Trait Ability"),
    "dash": ("Dash", "Dash"),
}
_KEYS = {"form", "pets", "talents", *SLOTS}


@dataclass(frozen=True)
class AltForm:
    """The parts a base switches forms with, by name: what ``form = { lock }``
    reads and cuts. ``words`` are the group words of the alt form's own
    ability groups (``Ability Wolf Primary``), tried before the base form's."""
    init: str              # start-up state that fires the transformation
    passive: str           # the passive (night) transform's tester
    transform: str         # the event that transforms
    alt_enabled: str       # on while the alt form's abilities are
    trait: str             # the trait button's controller (the way back)
    words: tuple[str, ...]


#: Bases that switch forms, by stem. A base is matched by having every part,
#: so a hero written from scratch on one of these rigs matches too.
ALT_FORMS: dict[str, AltForm] = {
    "Hero_Red": AltForm("Child Event Initialize", "Passive Transform Tester",
                        "Event Trait Ability Transform", "State Alt Form Abilities Enabled",
                        "Trait Ability Controller", ("Wolf", "Alt")),
}
LOCKS = ("alt", "base")
#: The first spellings, one mod's words: still read.
_OLD_FORMS = {"wolf": "alt", "human": "base"}


def form_lock(form) -> str | None:
    """``"alt"``, ``"base"`` or None (no lock) from a kit's ``form``."""
    if form is None:
        return None
    if isinstance(form, str) and form in _OLD_FORMS:
        return _OLD_FORMS[form]
    if isinstance(form, dict) and set(form) == {"lock"} and form["lock"] in LOCKS:
        return str(form["lock"])
    raise KitError(f"kit form = {form!r}: {{ lock = \"alt\" }} or {{ lock = \"base\" }}")


def _alt_form(names: set[str]) -> AltForm:
    """The table entry whose parts this base has."""
    for af in ALT_FORMS.values():
        if {af.init, af.passive, af.transform, af.alt_enabled} <= names:
            return af
    raise KitError("kit form: this base does not switch forms (a base listed in "
                   f"hero_kit.ALT_FORMS: {', '.join(ALT_FORMS)})")
_PREVIEW_GATE = "Activate Hero Controller Tester"     # Hero_Common: on only in a run


class KitError(ValueError):
    pass


@dataclass
class Copy:
    """A projectile of the hero's own: ``source`` copied to ``ref``, each of its
    reads of its owner hero (``reads``: get-value part -> value part in this
    hero) pointed at this hero instead. Built by :func:`build_copy` once the
    hero's own entity exists. A summoned ally (``engine/ally_summon.py``) comes
    ready made: ``data`` is its bytes, identities included."""
    source: str
    ref: str
    reads: dict[str, str]
    data: bytes | None = None
    base: str | None = None
    #: A summon's own end (lifetime, burst), so two blocks summoning the same
    #: enemy differently get a copy each.
    end: tuple = ()
    #: A shipped entity spawned as it is (Piper's rat as a pet): nothing is
    #: written, its preload is borrowed.
    shipped: bool = False
    #: A summon's look of its own (``{model, albedo, mra, normal, transform}``):
    #: the hero kind cooks it onto the enemy's body mesh and material and points
    #: only this copy at them (``heros.py``).
    look: dict | None = None
    #: Projectile_Model debuff flag slots overridden as active (STARTS_ACTIVE)
    #: on this projectile copy, because Damage debuffs read STATE_ON, not value.
    flags: tuple[str, ...] = ()
    #: The ability its damage counts as (``hero_ability.DAMAGE_TYPE``), written
    #: into each damage record of the copy: a `hit` step's AOE counts as the
    #: button or the talent action's ability, not as Kintaro's SPECIAL.
    damage_type: int | None = None
    #: The named events this copy sends its hero when it hits / kills, button
    #: -> event -> name (``engine/hit_report.py``), and whether each record
    #: tells the button it counts as (what a lent button spawns).
    reports: dict[str, dict[str, str]] = field(default_factory=dict)
    by_ability: bool = False
    #: The hero's spawners that spawn this copy (`lent_reads` points them at it).
    spawners: list[str] = field(default_factory=list)

    @property
    def burst(self) -> str | None:
        """Resource spawned by the summon itself, outside the hero's ability graph."""
        return self.end[1] if self.end else None


@dataclass
class _Ctx:
    hid: str
    folder: str
    copies: list[Copy] = field(default_factory=list)
    #: The buttons whose spawned hits the hero listens for: button -> event ->
    #: the named event (``engine/hit_report.py``), and those that spawn any.
    reports: dict[str, dict[str, str]] = field(default_factory=dict)
    reporting: set[str] = field(default_factory=set)


#: Entities of the hero's own the kit may fire (``own``: ref -> bytes), read
#: before the game's files: a projectile the mod builds is in neither.
_OWN: dict[str, bytes] = {}


def _read(ref: str):
    from . import entity_check as CK
    return _OWN.get(ref) or CK._corpus_reader(ref)


# Only the frame builder can supply this key. Manifest keys are strings.
_CHANNEL_STATE = object()


def expand(kit: dict, main: bytes, name: str, *, hid: str = "Kit",
           copies: list[Copy] | None = None,
           own: dict[str, bytes] | None = None, folder: str | None = None,
           reports: dict[str, dict[str, str]] | None = None,
           reporting: set[str] | None = None) -> list[dict]:
    """``kit`` as ability steps on ``main`` (the base's gameplay entity).
    Projectile copies it needs are appended to ``copies``; ``own`` are
    entities of the hero's own it may fire. ``folder`` (under ``Heroes``)
    is where its copies are written, by default ``name``'s: it must be a
    folder the game ships, or apply cannot place a new file there (it has no
    sibling to take the encoded path from, and skips it). ``reports`` (button ->
    event -> named event) are the buttons whose spawned hits tell the hero; the
    ones that spawn something that can are added to ``reporting``."""
    _OWN.clear()
    _OWN.update(own or {})
    try:
        return _expand(kit, main, name, hid=hid, copies=copies, folder=folder,
                       reports=reports, reporting=reporting)
    finally:
        _OWN.clear()


def _expand(kit: dict, main: bytes, name: str, *, hid: str,
            copies: list[Copy] | None, folder: str | None = None,
            reports: dict[str, dict[str, str]] | None = None,
            reporting: set[str] | None = None) -> list[dict]:
    ctx = _Ctx(hid, folder or name, copies if copies is not None else [],
               reports or {}, reporting if reporting is not None else set())
    if not isinstance(kit, dict):
        raise KitError("kit is a table")
    unknown = set(kit) - _KEYS
    if unknown:
        raise KitError(f"kit has no {', '.join(sorted(unknown))}; "
                       f"it takes form, pets, talents, {', '.join(SLOTS)}")
    g = EG.parse(main, name)
    names = {c.name for c in g.components}
    steps: list[dict] = []
    lock = form_lock(kit.get("form"))
    alt: tuple[str, ...] = ()
    if lock is not None:
        af = _alt_form(names)
        steps += _form(lock, af)
        alt = af.words if lock == "alt" else ()
    for slot in SLOTS:
        if slot not in kit:
            continue
        v = kit[slot]
        if v == "none":
            steps += _remove(slot, g)
        elif isinstance(v, dict) and set(v) <= {"fire", "when"} and v.get("fire"):
            steps += _fire(slot, v, g, alt, ctx)
        elif isinstance(v, dict) and set(v) <= {"steps", "when", "replace"}:
            steps += _moves(slot, v, g, alt, ctx)
        else:
            raise KitError(f"kit {slot} = {v!r}: \"none\", or "
                           "{ fire = <entity> }, or { steps = [...], replace = true }")
    # Talent hooks: a timeline per block on a state the block names (a talent's
    # own event fires only once the talent is owned), free of the slots so a
    # hero can change both its buttons and its talents.
    hooks = kit.get("talents")
    if hooks is not None:
        if not isinstance(hooks, list) or not all(isinstance(h, dict) for h in hooks):
            raise KitError("kit talents is a list of { when = <state>, steps = [...] }")
        for n, h in enumerate(hooks, 1):
            if not h.get("when") or set(h) - {"steps", "when", "counts_as", _CHANNEL_STATE}:
                raise KitError(f"kit talents[{n}]: {{ when = <state>, steps = [...] }} "
                               "(when is required; replace is for slots only)")
            steps += _moves(f"talent {n}", h, g, alt, ctx)
    # After the slots: a talent-gated pets block holds off what they built.
    if kit.get("pets") is not None:
        steps += _pets(kit["pets"], g, alt, ctx, steps)
    return steps


def _form(lock: str, af: AltForm) -> list[dict]:
    """Cut both ways out of the current form; for ``alt``, transform at
    start-up too, in a run only."""
    steps: list[dict] = [
        {"remove_link": f"{af.init}.activates", "to": af.passive},
        {"link": f"{af.passive}.on_true", "to": ""},
        {"remove_link": f"{af.alt_enabled}.activates", "to": af.trait},
    ]
    if lock == "alt":
        gate = f"{af.words[0]} Lock In Run Tester"
        steps[1:1] = [
            {"clone": [_PREVIEW_GATE], "from": "Hero_Common", "rename": {_PREVIEW_GATE: gate}},
            {"link": f"{gate}.on_true", "to": af.transform},
            {"add_link": f"{af.init}.activates", "to": gate},
        ]
    return steps


def _remove(slot: str, g: EG.EntityGraph) -> list[dict]:
    word = re.escape(SLOTS[slot][1])
    want = re.compile(rf"^(Alt )?{word}( Power)?( Controller| Controller \d| Controller Selector)$")
    steps = []
    for c in g.components:
        for f in EF.fields(c):
            if f.kind != "ref[]":
                continue
            for it in f.items:
                last = it.text.rstrip().rsplit("\\", 1)[-1].removesuffix('""')
                if want.match(last):
                    steps.append({"remove_link": f"{c.name}.{f.name}", "to": last})
    if not steps:
        raise KitError(f"kit {slot} = \"none\": this base switches its {slot} on outside "
                       "its own files (Hero_Common), so there is no link to cut")
    return steps


def _is_empty_event(c) -> bool:
    """A state that links nothing, is a part of its own (not an override: a
    clone keeps the mark and would REPLACE the ancestor's part) and is a
    one-frame EVENT. The kit copies it as a trigger (a moment of a timeline, a
    pet order's end, the pet spawn): switched on, it fires its links and goes
    off by itself. A persistent copy stays on after the first time, and
    switching on a state already on does nothing: Blood Wolf's special ended
    once and then never again, locking every button (playtest 2026-11-13)."""
    return (c.cls == "oCEntityCpntStateSettings" and not c.refs and c.override is None
            and c.is_event)


def _empty_event(g: EG.EntityGraph):
    """The first part of ``g`` that ``_is_empty_event``, or None."""
    return next((c for c in g.components if _is_empty_event(c)), None)


def _trigger_step(empty, name: str) -> dict:
    """The step that makes the trigger ``name``: a copy of ``empty`` (an empty
    event of the file's own), or a new empty event when the file has none
    (some shipped bases, a hero written from scratch before its first)."""
    if empty is None:
        return {"event": name}
    return {"clone": [empty.name], "rename": {empty.name: name}}


def _trigger(slot: str, spec: dict, g: EG.EntityGraph, alt: tuple[str, ...]) -> str:
    """The state that goes off when ``slot``'s ability is used."""
    states = {c.name for c in g.components if c.cls == "oCEntityCpntStateSettings"}
    when = spec.get("when")
    if when is None:
        word = SLOTS[slot][0]
        groups = [f"Ability {w} {word}" for w in alt]
        groups.append(f"Ability {word}")
        for grp in groups:
            # Best first: the event that fires as the ability goes off, a state
            # that is on while it is active, then the slot's main state (every
            # slot has one; its `activates` fire as the ability starts). What
            # reacts to a hit or a kill, or only looks or steers, never starts it.
            cands = [c.name for c in g.components if c.group == grp
                     and c.cls == "oCEntityCpntStateSettings"
                     and not re.search(r"\bOn\b|Fx|Destroy|Control|Camera|Loop|Move|Killed|"
                                       r"Impact|Flag", c.name)]
            ranked = ([n for n in cands if re.match(r"^Event .*(Active|Activate|Shoot)$", n)]
                      + [n for n in cands if re.match(r"^State .*Active$", n)]
                      + sorted((n for n in cands if n.startswith("State ")), key=len))
            if ranked:
                when = ranked[0]
                break
    if when is None:
        raise KitError(f"kit {slot}: found no 'Event ... Active' state for it; "
                       "name the state to fire on with when = \"...\"")
    if when not in states:
        raise KitError(f"kit {slot}: when = {when!r} is not a state of this hero")
    return str(when)


def _fire(slot: str, spec: dict, g: EG.EntityGraph, alt: tuple[str, ...],
          ctx: _Ctx) -> list[dict]:
    """The simple form: ``{ fire = <entity> }`` is a one-step timeline."""
    return _moves(slot, {"when": spec.get("when"), "steps": [{"fire": spec["fire"]}]}, g,
                  alt, ctx)


# ---- a built ability: a timeline of blocks --------------------------------------
#
#   power = { replace = true, steps = [
#       { anim = "Characters\\Heroes\\RED\\Animations\\...\\RED_Wolf_Howl.fbx" },
#       { fire = "Enemies/.../Laser_Shot", angles = [-20, 0, 20] },
#       { wait = 0.3 },
#       { repeat = 3, every = 0.2, steps = [ { fire = "..." } ] },
#   ] }
#
# Built from parts the base already has, found by kind rather than by name:
# its projectile spawner and the 3D node it aims through (one copy per angle,
# the node's yaw set: through its Y-angle value where it has one, the way Piper
# fans her notes, PROVEN 2026-09-26; else its inline yaw, UNPROVEN), a plain
# number (for angles and delays), a timer and an empty state (one pair per
# moment after the first, as attack_build's beats). `replace` cuts the slot's
# own hits and spawns from its trigger, keeping its animation and flow.

#: Every projectile inherits Projectile_Model, whose generic numbers a spawner
#: value sets per shot (Scarlet's dash daggers set Damage Multiplier Default
#: this way). Option -> (its value, min, max, scale to the game's unit).
PROJ_MODEL = "Projectile_Model\\Projectile_Model.entity.ot"
PROJ_VALUES = {
    "damage": ("Damage Multiplier Default", 0.0, 5000.0, 0.01),     # % of a hit
    "lifetime": ("Lifetime Duration", 0.05, 30.0, 1.0),
    "size": ("Spawner Scale Value", 0.1, 10.0, 1.0),
    "width": ("Projectile Attack Width", 0.1, 20.0, 1.0),         # m path-hit sweep width
    "knockback": ("Pushback Value", -50.0, 50.0, 1.0),               # < 0 pulls, as a hit's
    "stagger": ("Stagger Multiplier Default", 0.0, 100.0, 1.0),
    "explode": ("Splash Radius Value", 0.5, 30.0, 1.0),              # + Splash Value 1
}
#: ``forward``: metres ahead of the hero a shot starts / a hit area lands: the
#: aim node's inline local offset Z (literal 5; literal 3 is the side offset X
#: the kit's ``offsets`` already set, and the node's direction is +Z).
_FORWARD = 5

#: Status effects: option -> (flag value, duration value or None).
PROJ_STATUS = {
    "burn": ("Applies Ignite Debuff Flag", "Ignite Duration Value"),
    "poison": ("Applies Poison Debuff Flag", "Poison Duration Value"),
    "root": ("Applies Root Debuff Flag", "Root Duration Value"),
    "curse": ("Applies Curse Debuff Flag", None),
    "vulnerable": ("Applies Hero Is Vulnerable Debuff Flag", None),
}

#: Ricochet: Juliet's projectiles (all inheriting this base) bounce to the next
#: enemy as many times as a spawner value says (her Skill Defense Ricochet
#: talent sets it; nothing reads the owner), each bounce at its own damage.
RICOCHET_BASE = "Heroes\\Hero_Juliet\\Hero_Juliet_Spawned_Attack_Base.entity.ot"
RICOCHET_COUNT = "Skill Defense Ricochet Number"
RICOCHET_DAMAGE = "Skill Defense Ricochet Damage Multiplier"
#: A whole-number spawner value to copy when the base has none (Scarlet):
#: Juliet's, every link of which is re-pointed, so nothing stays hers.
INT_SV_DONOR = ("Juliet", "Common Ability Modifier Type Spawner Value")

#: A summon's attack, untuned: (area, speed, debuffs, cooldown, reach, range,
#: targets); see _tune_attack.
_NO_TUNING = (None, None, True, None, None, None, None, True, None)

STEP_KEYS = {"fire": {"fire", "angles", "offsets", "speed", "ricochet", "ricochet_damage", "reads",
                      "forward", "auto_aim", "spread", "select", *PROJ_VALUES, *PROJ_STATUS},
             "wait": {"wait"}, "repeat": {"repeat", "every", "steps"},
             "anim": {"anim"}, "hit": {"hit", "forward"}, "zone": {"zone", "forward", "clamp"},
             "lob": {"lob"}, "beam": {"beam", "forward"}, "target_attack": {"target_attack"},
             "heal": {"heal"}, "teleport": {"teleport"}, "move": {"move"}, "stance": {"stance"},
             "summon": {"summon", "lifetime", "burst", "burst_on_hit", "appear", "attack",
                        "attack_area", "attack_speed", "attack_debuffs", "attack_cooldown",
                        "attack_reach", "attack_range", "attack_targets", "look", "follow"}}

#: A hit area is a shipped hero AOE spawned at that moment, its numbers set per
#: spawn by spawner values (how Kintaro's bear spawns this very entity: Damage
#: Multiplier + Radius + From Bear). Self-contained: zone attack, damage,
#: effects, its own delay and despawn.
HIT_ENTITY = "Heroes\\Hero_Kintaro\\Hero_Kintaro_Special_Delayed_AOE.entity.ot"
HIT_VALUES = {"radius": ("Skill Special Delayed AOE Radius", 3.5, 0.5, 30.0, 1.0),
              "damage": ("Skill Special Delayed AOE Damage Multiplier", 100.0, 0.0, 5000.0, 0.01),
              "delay": ("Skill Special Delayed AOE Delay Duration", 0.0, 0.0, 10.0, 1.0)}
#: A lasting zone is Snow Queen's self-contained Ultimate 2 entity spawned at the
#: cast point (with optional ``forward`` offset); it stays put when the caster
#: moves, ticks damage credited to the caster, and despawns cleanly.
ZONE_ENTITY = "Heroes\\Hero_Snow_Queen\\Hero_Snow_Queen_Ultimate_2.entity.ot"
ZONE_VALUES = {"radius": ("Radius", 5.0, 0.5, 30.0, 1.0),
               "damage": ("Damage Multiplier", 25.0, 0.0, 5000.0, 0.01)}
#: A ballistic lob (Row 20 #674): Beowulf's volcanic rock on
#: Projectile_Lobbed_Model launched by Juliet's ballistic computer toward a
#: distance-offset target node ahead of the hero.
LOB_ENTITY = "Heroes\\Hero_Beowulf\\Hero_Beowulf_Ultimate_2_Volcanic_Rock.entity.ot"
LOB_BASE = "Projectile_Model\\Projectile_Lobbed_Model.entity.ot"
LOB_DONOR_FROM = "Heroes/Hero_Juliet/Hero_Juliet"
LOB_VALUES = {
    "radius": ("Explosion Radius", 4.0, 0.5, 30.0, 1.0),
    "damage": ("Explosion Damage Multiplier Value", 100.0, 0.0, 5000.0, 0.01),
}
LOB_KEYS = {"distance", "min_distance", "max_distance", "hold_time", "radius", "damage"}
_LOB_PITCH = -math.pi / 4  # 45 deg upward launch arc
#: Hold-to-aim placement (Row 7 #674): Red's lerp operation (0x17B29BF0) reads
#: timer progress (0x0FD2825A) to interpolate lob distance from min to max.
HOLD_LERP_FROM = "Heroes/Hero_Red/Hero_Red"
HOLD_LERP_PART = "Skill Scondary Can Hold Dist Operation"
HOLD_INDICATOR_PART = "Secondary Ability Can Hold Indicator Decal"
#: Two entries: a linked number while a condition holds, else a plain number.
HOLD_SELECTOR_PART = "Secondary Ability Impulse Velocity Selector"
#: Raycast beam (Row 26 #674): Merlin's wall and ground raycasts paired
#: with Snow Queen's beam effect, End Pos Op / Dir Op / Ending Position /
#: InLineTraverser (hit distance 0x1B5E390A) and Hero_Common's ZoneAttack.
BEAM_DONOR_FROM = "Heroes/Hero_Merlin/Hero_Merlin"
BEAM_SQ_FROM = "Heroes/Hero_Snow_Queen/Hero_Snow_Queen"
BEAM_VALUES = {
    "range": (15.0, 1.0, 50.0),
    "width": (1.5, 0.2, 10.0),
    "damage": (25.0, 0.0, 5000.0),
    "duration": (1.0, 0.05, 30.0),
    "tick": (0.2, 0.05, 5.0),
}
BEAM_KEYS = set(BEAM_VALUES)
#: Single-target attack (Row 18 #674): Kintaro's quest-lightning target
#: computer, traverser, and target attack paired with Hero_Common's clean
#: damage record.
TARGET_ATTACK_FROM = "Heroes/Hero_Kintaro/Hero_Kintaro"
TARGET_ATTACK_DONOR = "Skill Attack Quest Lightning "
TARGET_ATTACK_PARTS = ("Target Attack", "Target Computer", "Traverser",
                       "Radius", "Max Targets")
TARGET_ATTACK_DAMAGE_FROM = "Hero_Common"
TARGET_ATTACK_DAMAGE_PART = "Critical Health Explosion Damage"
TARGET_ATTACK_RANGES: dict[str, tuple[float, float, float]] = {
    "range": (10.0, 0.5, 30.0),
    "damage": (100.0, 0.0, 5000.0),
    "chain_range": (10.0, 0.5, 30.0),
    "chain_delay": (0.15, 0.0, 5.0),
    "chain_damage": (100.0, 0.0, 5000.0),
}
TARGET_ATTACK_KEYS = {"chain", *TARGET_ATTACK_RANGES}
#: Chain targeting (Row 19 #674): Kintaro's thrown axe holds First/Next
#: Target Computer, Last Hit Target Position/Radius Stores, Counter, and Testers;
#: Sun Wukong's Primary Ability supplies the target-centered Next Target
#: Traverser shape so chain_range is measured from the previous hit target.
TARGET_CHAIN_FROM = "Heroes/Hero_Kintaro/Hero_Kintaro_Thrown_Axe"
TARGET_CHAIN_WUKONG_FROM = "Heroes/Hero_SunWukong/Hero_SunWukong"

_HERO_MOVE_DONOR = "Heroes/Hero_Geppetto/Hero_Geppetto"
_TELEPORT_DONOR = "Heroes/Hero_SunWukong/Hero_SunWukong"
_TELEPORT_RAYCAST_DONOR = "Heroes/Hero_Merlin/Hero_Merlin"
TELEPORT_KEYS = {"target", "distance"}
MOVE_KEYS = {"speed", "duration", "direction"}
#: `direction = "aim"`: the top-down LookAt that Hero_Common's dash uses for
#: "Dash at cursor"; its target reads Hero_Common's Hero Controller.
_MOVE_AIM_DONOR = "Dash Ability Initial Look At To Cursor"
_MOVEMENT_STEPS = {"teleport", "move"}

_HITS = {"oCEntityCpntGpnTargetAttackSettings", "oCEntityCpntZoneAttackSettings",
         "oCEntityCpntEntitySpawnerSettings", "oCEntityCpntContinuousAttackSettings",
         "oCEntityAttackEntityCpntSettings"}
_YAW = 8                                   # node obj_4: literal 8 is the Y angle
#: Auto-aim (Row 30 #674): Snow Queen's attack auto-aim searches within 10 m,
#: computes the signed Y angle between hero facing and target, and falls back
#: to 0 when no valid target is found.
AUTO_AIM_FROM = "Heroes/Hero_Snow_Queen/Hero_Snow_Queen"
AUTO_AIM_PARTS = (
    ("State Attack Auto Aim", "State"),
    ("Attack Auto Aim Traverser", "Traverser"),
    ("Attack Auto Aim Target Computer", "Target"),
    ("Auto Aim Y Angle Operation", "Angle"),
    ("Auto Aim And Target Valid Condition", "Valid"),
    ("Character Mesh Y Angle Selector", "Selector"),
)
#: Spawn selector (Row 31 #674): a spawner linked to one spawns its first entry
#: whose condition holds.
_SPAWN_SELECTOR = "oCEntitySelectorToSpawnEntityCpntSettings"
_SPAWN_ENTRY = "oCEntitySelectorToSpawnEntrySettings"


def timeline(steps, t: float = 0.0) -> list[tuple[float, dict]]:
    """``steps`` unrolled to ``(seconds after the trigger, block)``."""
    if not isinstance(steps, list) or not all(isinstance(x, dict) for x in steps):
        raise KitError("steps is a list of blocks")
    out = []
    for n, st in enumerate(steps, 1):
        kind = next((k for k in STEP_KEYS if k in st), None)
        if kind is None or set(st) - STEP_KEYS[kind]:
            raise KitError(f"step {n} {st!r}: one of fire, hit, zone, lob, beam, target_attack, "
                           "heal, summon, wait, repeat, anim, teleport, move, stance "
                           "(with its own keys only)")
        if kind == "wait":
            w = st["wait"]
            if isinstance(w, bool) or not isinstance(w, (int, float)) or not 0 <= w <= 30:
                raise KitError(f"step {n}: wait is 0..30 seconds")
            t += float(w)
        elif kind == "repeat":
            times, every = st["repeat"], st.get("every", 0.2)
            if isinstance(times, bool) or not isinstance(times, int) or not 1 <= times <= 20:
                raise KitError(f"step {n}: repeat is 1..20 times")
            if isinstance(every, bool) or not isinstance(every, (int, float)) or every < 0:
                raise KitError(f"step {n}: every is the seconds between repeats")
            for i in range(times):
                out += timeline(st.get("steps") or [], t + i * float(every))
            t += times * float(every)
        else:
            if kind == "fire":
                for k, (_, lo, hi, _) in PROJ_VALUES.items():
                    v = st.get(k)
                    if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))
                                          or not lo <= v <= hi):
                        raise KitError(f"step {n}: {k} is {lo:g}..{hi:g}")
                for k in PROJ_STATUS:
                    v = st.get(k)
                    if v is not None and not (v is True or (not isinstance(v, bool)
                                                            and isinstance(v, (int, float))
                                                            and 0 < v <= 60)):
                        raise KitError(f"step {n}: {k} is true or its seconds (0..60)")
                for k, hi in (("ricochet", 20), ("ricochet_damage", 5000)):
                    v = st.get(k)
                    if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))
                                          or not 0 <= v <= hi or (k == "ricochet" and v != int(v))):
                        raise KitError(f"step {n}: {k} is 0..{hi}"
                                       + (" (whole bounces)" if k == "ricochet" else " (%)"))
                sp = st.get("speed")
                if sp is not None and (isinstance(sp, bool) or not isinstance(sp, (int, float))
                                       or not 0 <= sp <= 200):
                    raise KitError(f"step {n}: speed is 0..200")
                aa = st.get("auto_aim")
                if aa is not None and not isinstance(aa, bool):
                    raise KitError(f"step {n}: auto_aim is true or false")
                if aa and any(a != 0 for a in (st.get("angles") or [])):
                    raise KitError(f"step {n}: auto_aim cannot be combined with angles")
                sel = st.get("select")
                if sel is not None:
                    if not isinstance(sel, list) or not sel or not all(
                            isinstance(e, dict) for e in sel):
                        raise KitError(
                            f"step {n}: select is a non-empty list of "
                            "{ when = <state/condition>, entity = <entity> }"
                        )
                    for k, entry in enumerate(sel, 1):
                        if (set(entry) != {"when", "entity"}
                                or not isinstance(entry["when"], str)
                                or not entry["when"].strip()
                                or not isinstance(entry["entity"], str)
                                or not entry["entity"].strip()):
                            raise KitError(
                                f"step {n}: select[{k}] is "
                                "{ when = <state/condition>, entity = <entity> }"
                            )
                spread = st.get("spread")
                if "spread" in st:
                    if not isinstance(spread, dict) or set(spread) - {"count", "radius"}:
                        raise KitError(f"step {n}: spread is {{ count, radius }}")
                    count, radius = spread.get("count", 3), spread.get("radius", 4.0)
                    if type(count) is not int or not 1 <= count <= 6:
                        raise KitError(f"step {n}: spread count is 1..6 (whole projectiles)")
                    if type(radius) not in (int, float) or not 0.5 <= radius <= 30:
                        raise KitError(f"step {n}: spread radius is 0.5..30 metres")
                    if any(st.get(key) for key in ("angles", "offsets", "forward", "auto_aim")):
                        raise KitError(f"step {n}: spread owns placement and aim")
            fw = st.get("forward")
            if fw is not None and (isinstance(fw, bool) or not isinstance(fw, (int, float))
                                   or not -30 <= fw <= 30):
                raise KitError(f"step {n}: forward is -30..30 metres")
            if kind == "stance" and (not isinstance(st["stance"], str) or not st["stance"]):
                raise KitError(f"step {n}: stance is a stance's name, or \"next\"")
            if kind == "heal":
                v = st["heal"]
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v <= 10000:
                    raise KitError(f"step {n}: heal is an amount above 0")
            if kind in ("hit", "zone"):
                table = HIT_VALUES if kind == "hit" else ZONE_VALUES
                h = st[kind]
                if not isinstance(h, dict) or set(h) - set(table):
                    raise KitError(f"step {n}: {kind} is {{ {', '.join(table)} }}")
                for k, (_, _, lo, hi, _) in table.items():
                    v = h.get(k)
                    if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))
                                          or not lo <= v <= hi):
                        raise KitError(f"step {n}: {kind} {k} is one number, {lo:g}..{hi:g}")
            if kind == "lob":
                h = st["lob"]
                if not isinstance(h, dict) or set(h) - LOB_KEYS:
                    raise KitError(f"step {n}: lob is {{ {', '.join(sorted(LOB_KEYS))} }}")
                for dk in ("distance", "min_distance", "max_distance"):
                    dv = h.get(dk)
                    if dv is not None and (isinstance(dv, bool)
                                           or not isinstance(dv, (int, float))
                                           or not 1.0 <= dv <= 30.0):
                        raise KitError(f"step {n}: lob {dk} is 1..30")
                ht = h.get("hold_time")
                if ht is not None and (isinstance(ht, bool) or not isinstance(ht, (int, float))
                                       or not 0.1 <= ht <= 10.0):
                    raise KitError(f"step {n}: lob hold_time is 0.1..10")
                has_min, has_max = "min_distance" in h, "max_distance" in h
                if has_min != has_max:
                    raise KitError(f"step {n}: lob min_distance and max_distance go together")
                if has_min:
                    if "distance" in h:
                        raise KitError(f"step {n}: lob cannot combine distance with "
                                       "min_distance/max_distance")
                    if float(h["max_distance"]) <= float(h["min_distance"]):
                        raise KitError(f"step {n}: lob max_distance must exceed min_distance")
                elif "hold_time" in h:
                    raise KitError(f"step {n}: lob hold_time needs min_distance and max_distance")
                for k, (_, _, lo, hi, _) in LOB_VALUES.items():
                    v = h.get(k)
                    if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))
                                          or not lo <= v <= hi):
                        raise KitError(f"step {n}: lob {k} is {lo:g}..{hi:g}")
            if kind == "zone" and "clamp" in st:
                if not isinstance(st["clamp"], bool):
                    raise KitError(f"step {n}: zone clamp is true or false")
                if st["clamp"] and not st.get("forward", 0) > 0:
                    raise KitError(f"step {n}: zone clamp needs a positive forward distance")
            if kind == "beam":
                h = st["beam"]
                if not isinstance(h, dict) or set(h) - BEAM_KEYS:
                    raise KitError(f"step {n}: beam is {{ {', '.join(sorted(BEAM_KEYS))} }}")
                for k, (_, lo, hi) in BEAM_VALUES.items():
                    v = h.get(k)
                    if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))
                                          or not lo <= v <= hi):
                        raise KitError(f"step {n}: beam {k} is {lo:g}..{hi:g}")
            if kind == "target_attack":
                h = st["target_attack"]
                if not isinstance(h, dict) or set(h) - TARGET_ATTACK_KEYS:
                    raise KitError(
                        f"step {n}: target_attack is {{ {', '.join(sorted(TARGET_ATTACK_KEYS))} }}")
                ch = h.get("chain")
                if ch is not None and (isinstance(ch, bool) or not isinstance(ch, (int, float))
                                       or not 0 <= ch <= 20 or ch != int(ch)):
                    raise KitError(f"step {n}: target_attack chain is 0..20 (whole jumps)")
                if not ch and any(k in h for k in ("chain_range", "chain_delay", "chain_damage")):
                    raise KitError(
                        f"step {n}: target_attack chain_range/chain_delay/chain_damage need "
                        "chain >= 1")
                for k, (_, lo, hi) in TARGET_ATTACK_RANGES.items():
                    v = h.get(k)
                    if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))
                                          or not lo <= v <= hi):
                        raise KitError(f"step {n}: target_attack {k} is {lo:g}..{hi:g}")
            if kind in _MOVEMENT_STEPS:
                spec = st[kind]
                keys = TELEPORT_KEYS if kind == "teleport" else MOVE_KEYS
                if not isinstance(spec, dict) or set(spec) - keys:
                    raise KitError(f"step {n}: {kind} accepts {', '.join(sorted(keys))}")
                if kind == "teleport" and spec.get("target", "forward") not in ("forward", "enemy"):
                    raise KitError(f"step {n}: teleport target is forward or enemy")
                if kind == "move" and spec.get("direction", "facing") not in ("facing", "aim"):
                    raise KitError(f"step {n}: move direction is facing or aim")
                ranges = (("distance", 0.5, 30.0),) if kind == "teleport" else (
                    ("speed", 0.5, 30.0), ("duration", 0.05, 10.0))
                for key, lo, hi in ranges:
                    if key not in spec:
                        continue
                    value = spec[key]
                    if (isinstance(value, bool) or not isinstance(value, (int, float))
                            or not lo <= value <= hi):
                        raise KitError(f"step {n}: {kind} {key} is {lo:g}..{hi:g}")
            out.append((round(t, 4), st))
    return out


def _timer_donor(g: EG.EntityGraph) -> str | None:
    return next((c.name for c in g.components if c.cls == "oCEntityCpntTimerSettings"
                 and c.override is None), None)


def _clone_timer(donor: str | None, name: str) -> dict:
    if donor is not None:
        return {"clone": [donor], "rename": {donor: name}}
    # A frame can have no timers. Each caller replaces the life timer's on_end.
    source, timer = _LIFE_TIMER
    return {"clone": [timer], "from": source, "rename": {timer: name}}


def _moves(slot: str, spec: dict, g: EG.EntityGraph, alt: tuple[str, ...],
           ctx: _Ctx) -> list[dict]:
    trigger = _trigger(slot, spec, g, alt)
    plan = timeline(spec.get("steps") or [])
    if not any("fire" in b or "hit" in b or "zone" in b or "lob" in b or "beam" in b
               or "target_attack" in b or "heal" in b or "summon" in b or "stance" in b
               or _MOVEMENT_STEPS.intersection(b) for _, b in plan):
        return _replace(trigger, g) if spec.get("replace") else []
    by = {c.guid: c for c in g.components}

    def pick(test, what: str) -> EG.Component:
        c = next((c for c in g.components if test(c)), None)
        if c is None:
            raise KitError(f"kit {slot}: this base has no {what} to build from")
        return c

    def node_of(c):
        return next((by[r.guid] for r in c.refs if r.guid in by
                     and by[r.guid].cls == "oCEntityCpnt3dNodeSettings"), None)

    aimed = [c for c in g.components
             if c.cls == "oCEntityCpntEntitySpawnerSettings" and node_of(c)]
    needs_spawner = any("fire" in b or "hit" in b or "zone" in b or "lob" in b or "beam" in b
                        or "summon" in b for _, b in plan)
    if not aimed and needs_spawner:
        raise KitError(f"kit {slot}: this base has no spawner aiming through a 3D node "
                       "to build from (Carmilla and Sun Wukong have none)")
    spawner = (next((c for c in aimed if c.name == "Kit Projectile Spawner"), None)
               or next((c for c in aimed if any("Projectile" in x for x in c.literals)),
                       aimed[0] if aimed else None))
    node = node_of(spawner) if spawner else None
    # Donors are parts of their own, never overrides (a clone keeps the
    # override mark and would REPLACE the base's part; see `empty` below).
    number = pick(lambda c: c.cls == "oCEntityCpntValueSettings" and c.override is None
                  and any(f.name == "value" and f.text.startswith("f32")
                          for f in EF.fields(c)), "plain number")
    timer = _timer_donor(g)
    channel = spec.get(_CHANNEL_STATE)

    def stop_on_release(*parts: str) -> None:
        if channel:
            steps.extend({"add_link": f"{channel}.on_exit_deactivate", "to": p} for p in parts)

    # A donor must be a part of its own, never an override: a clone keeps
    # the override mark, so every copy of Scarlet's "Event Initialize Starting
    # Modifiers" (an override of Character_Common's) replaced that one part
    # instead of being added, and the live hero had none of them (probe,
    # 2026-11-03: Kit Pet Spawn / Start / Order End all missing).
    empty = _empty_event(g)          # None: the steps write a new one
    # Slot numbers as `link Part.obj_4[n]` counts them: EVERY link slot,
    # empty ones too. Counting only the filled ones pointed a shot's yaw at
    # Piper's X offset (her node's first two slots are empty: release
    # direction is 2, X offset 3, Y offset 4, Y angle 5).
    aim = _obj_ref_slots(node, "obj_4") if node else []
    yaw_ref = next((i for i, r in enumerate(aim) if "Y Angle" in r), None)
    x_ref = next((i for i, r in enumerate(aim) if "X Offset" in r), None)
    # Links the shipped node already holds into its OWN entity that lead to no
    # part at all: Merlin's aim reads "Potency Rune Node Angle Value", defined
    # nowhere in the game. The game ignores it; the build check refuses it on
    # a copy, which made every Fire and Hit block on Merlin fail to save.
    own = {c.name for c in g.components}
    dangling = [(f.name, i) for f in (EF.fields(node) if node else []) if f.kind == "obj"
                for i, slot in enumerate(_obj_ref_slots(node, f.name))
                for r in [re.sub(r"^\[[^\]]+\] ", "", slot)]
                if r and r != "(none)" and r.startswith(g.name + "\\")
                and r.rstrip().rstrip('"').rsplit("\\", 1)[-1] not in own]

    def clear_dangling(nd: str) -> None:
        # Inside a number slot a link cannot just go: point it at a plain 0,
        # what the game read through the missing part.
        for fld, i in dangling:
            steps.append({"link": f"{nd}.{fld}[{i}]",
                          "to": num(f"{nd.removeprefix(tag + ' ')} {fld} {i} Zero", 0.0)})
    n_values = sum(len(f.items) for f in EF.fields(spawner) if f.name == "spawner_values") \
        if spawner else 0
    sv_donor = next((c for c in g.components if c.cls == "oCEntityCpntSpawnerValueSettings"
                     and c.override is None
                     and any(f.name == "value" and f.text.startswith("f32")
                             for f in EF.fields(c))), None)
    int_donor = next((c for c in g.components if c.cls == "oCEntityCpntSpawnerValueSettings"
                      and any(f.name == "value" and f.text.startswith("int")
                              for f in EF.fields(c))), None)

    tag = f"Kit {slot.title()}"
    if spec.get("replace") and slot == "trait":
        # Scarlet's trait state plays her transform; cutting its hits alone
        # (_replace) left that in. Taken whole, ended by a timer, unlocked
        # from her talent; the timeline below is all it does.
        steps: list[dict] = _take_button(trigger, slot, g, tag="Kit Trait",
                                         no_cooldown=False)
    else:
        steps = _replace(trigger, g) if spec.get("replace") else []
    made = 0

    def num(label: str, value: float) -> str:
        part = f"{tag} {label}"
        steps.extend([{"clone": [number.name], "rename": {number.name: part}},
                      {"set": f"{part}.value", "value": value}])
        return part

    def setv(sp: str, ent: str, label: str, target: str, value: float,
             whole: bool = False) -> None:
        """A spawner value: ``sp``'s spawn gets ``value`` in its ``target``
        (``whole``: a whole-number target, set by a whole-number copy)."""
        sv = f"{sp} {label}"
        if whole:
            donor = int_donor.name if int_donor else INT_SV_DONOR[1]
            clone = {"clone": [donor], "rename": {donor: sv}}
            if int_donor is None:
                clone["from"] = INT_SV_DONOR[0]
            steps.extend([clone,
                          {"link": f"{sv}.spawner", "to": sp},
                          {"retarget": f"{sv}.target_value", "node": f"{ent}|{target}"},
                          {"set": f"{sv}.value", "value": int(value)},
                          {"set": f"{sv}.template[1]", "value": ent}])
            if has_values:
                steps.append({"add_link": f"{sp}.spawner_values", "to": sv})
            return
        if sv_donor is None:
            raise KitError(f"kit {slot}: this base has no spawner value to copy")
        steps.extend([{"clone": [sv_donor.name], "rename": {sv_donor.name: sv}},
                      {"link": f"{sv}.spawner", "to": sp},
                      {"retarget": f"{sv}.target_value", "node": f"{ent}|{target}"},
                      {"set": f"{sv}.value", "value": float(value)},
                      {"set": f"{sv}.template[1]", "value": ent}])
        if has_values:
            steps.append({"add_link": f"{sp}.spawner_values", "to": sv})

    has_values = bool(spawner) and any(f.name == "spawner_values" for f in EF.fields(spawner))
    moments: dict[float, str] = {0.0: trigger}
    for t, block in plan:
        if not ("fire" in block or "hit" in block or "zone" in block or "lob" in block
                or "beam" in block or "target_attack" in block or "heal" in block
                or "summon" in block or "stance" in block or _MOVEMENT_STEPS.intersection(block)):
            continue
        if t not in moments:
            k = len(moments)
            st, tm = f"{tag} Moment {k}", f"{tag} Moment {k} Timer"
            steps += [_trigger_step(empty, st),
                      _clone_timer(timer, tm),
                      # `set` works whether the copied timer's duration is a
                      # number or a link (the link becomes this number).
                      {"set": f"{tm}.duration", "value": t},
                      {"set": f"{tm}.count", "value": 1},
                      {"link": f"{tm}.on_tick", "to": st},
                      {"link": f"{tm}.on_end", "to": ""},
                      {"link": f"{tm}.state", "to": ""},
                      {"add_link": f"{trigger}.activates", "to": tm}]
            stop_on_release(tm)
            moments[t] = st
        if "teleport" in block:
            made += 1
            teleport = block["teleport"]
            distance = (num(f"Teleport {made} Distance", float(teleport.get("distance", 8.0)))
                        if teleport.get("target", "forward") == "forward" else "")
            steps.extend(_teleport_steps(f"{tag} Teleport {made}", moments[t], teleport, distance,
                                         empty))
            continue
        if "move" in block:
            made += 1
            move = block["move"]
            prefix = f"{tag} Move {made}"
            steps.extend(_hero_move_steps(prefix, moments[t],
                                         float(move.get("speed", 9.0)),
                                         float(move.get("duration", 0.3)), timer, empty,
                                         aim=move.get("direction") == "aim"))
            stop_on_release(f"{prefix} State", f"{prefix} Timer")
            continue
        if "stance" in block:
            # The hero's stance switch (hero_stance): an event it already has.
            from . import hero_stance as HS
            names = {c.name for c in g.components}
            if HS.switch(HS.NEXT) not in names:
                raise KitError(f"kit {slot}: stance = {block['stance']!r}, but the hero has no "
                               "stances (declare them in [content.frame.stances] names)")
            want = block["stance"]
            try:
                to = HS.switch(want if want.lower() == HS.NEXT else HS.find(names, want))
            except HS.StanceError as e:
                raise KitError(f"kit {slot}: {e}") from e
            steps.append({"add_link": f"{moments[t]}.activates", "to": to})
            continue
        if "heal" in block:
            # A copy of one of the hero's own health gains (resource 2: health;
            # 3 reads as a share of max health), its amount set.
            gains = [c for c in g.components if c.cls == "oCDtEntityCpntResourceGainSettings"
                     and any(f.name == "bytes_1" and f.text[:2] in ("02", "03")
                             for f in EF.fields(c))]
            if not gains:
                raise KitError(f"kit {slot}: this base has no heal to copy (the Snow Queen "
                               "heals no one)")
            donor = sorted(gains, key=lambda c: next(f.text for f in EF.fields(c)
                                                     if f.name == "bytes_1"))[0]
            made += 1
            hp = f"{tag} Heal {made}"
            steps += [{"clone": [donor.name], "rename": {donor.name: hp}},
                      {"set": f"{hp}.value_2", "value": float(block["heal"])},
                      {"add_link": f"{moments[t]}.activates", "to": hp}]
            continue
        if "hit" in block or "zone" in block:
            area_kind = "hit" if "hit" in block else "zone"
            entity, values_table = ((HIT_ENTITY, HIT_VALUES) if area_kind == "hit"
                                    else (ZONE_ENTITY, ZONE_VALUES))
            if sv_donor is None:
                raise KitError(f"kit {slot}: this base has no spawner value to copy for a "
                               f"{area_kind}")
            made += 1
            sp, nd = f"{tag} {area_kind.title()} {made}", f"{tag} {area_kind.title()} {made} Aim"
            _count_as(ctx, sp, spec.get("counts_as") or (slot if slot in SLOTS else ""),
                      entity, area_kind.title())
            steps += [{"clone": [spawner.name, node.name],
                       "rename": {spawner.name: sp, node.name: nd}},
                      {"set": f"{sp}.template[1]", "value": entity}]
            clear_dangling(nd)
            if block.get("clamp"):
                distance = num(f"Zone {made} Range", float(block["forward"]))
                wall, ground = f"{sp} Wall Raycast", f"{sp} Ground Raycast"
                socket = f"{sp} Ground Socket"
                wall_donor = "Secondary Primary Ability Wall Raycast"
                ground_donor = "Secondary Primary Ability Ground Raycast"
                socket_donor = "Secondary Primary Ability End Socket"
                # A spawner reads its position from a 3d node, never from a
                # raycast: Merlin's End Socket takes the ground hit in
                # obj_4[1] (its obj_4[3] is his beam height, cleared here).
                steps += [
                    {"clone": [wall_donor, ground_donor, socket_donor],
                     "from": BEAM_DONOR_FROM,
                     "rename": {wall_donor: wall, ground_donor: ground,
                                socket_donor: socket}},
                    {"set": f"{nd}.obj_4[{_FORWARD}]", "value": 0.0},
                    {"link": f"{wall}.obj_2[0]", "to": nd},
                    {"link": f"{wall}.obj_3[0]", "to": nd},
                    {"link": f"{wall}.obj_3[2]", "to": distance},
                    {"link": f"{socket}.obj_4[1]", "to": ground},
                    {"link": f"{socket}.obj_4[3]", "to": ""},
                    {"link": f"{sp}.position[0]", "to": socket},
                ]
                steps.extend({"add_link": f"{moments[t]}.activates", "to": part}
                             for part in (nd, wall, ground, socket))
            elif block.get("forward"):
                steps.append({"set": f"{nd}.obj_4[{_FORWARD}]", "value": float(block["forward"])})
            steps += [{"remove_link": f"{sp}.spawner_values[0]"}] * n_values
            for key, (target, default, _, _, scale) in values_table.items():
                setv(sp, entity, key.title(), target,
                     float(block[area_kind].get(key, default)) * scale)
            steps.append({"add_link": f"{moments[t]}.activates", "to": sp})
            continue
        if "lob" in block:
            if sv_donor is None:
                raise KitError(f"kit {slot}: this base has no spawner value to copy for a lob")
            from .hero_ability import DAMAGE_TYPE
            made += 1
            lob = block["lob"]
            fp = f"{tag} Lob {made} Firing Pos"
            tp = f"{tag} Lob {made} Target Pos"
            bc = f"{tag} Lob {made} Ballistic"
            sp = f"{tag} Lob {made} Spawner"
            steps += [
                {"clone": ["Skill Ultimate 2 Dash AOE Firing Pos",
                           "Skill Ultimate 2 Dash AOE Ballistic Computer",
                           "Skill Ultimate 2 Dash AOE Flask Spawner"],
                 "from": LOB_DONOR_FROM,
                 "rename": {"Skill Ultimate 2 Dash AOE Firing Pos": fp,
                            "Skill Ultimate 2 Dash AOE Ballistic Computer": bc,
                            "Skill Ultimate 2 Dash AOE Flask Spawner": sp}},
                {"clone": ["Ultimate Power 2 Target Position"],
                 "from": LOB_DONOR_FROM,
                 "rename": {"Ultimate Power 2 Target Position": tp}},
                {"set": f"{fp}.obj_4[7]", "value": _LOB_PITCH},
                {"link": f"{bc}.value_6", "to": tp},
                {"set": f"{sp}.template[1]", "value": _reporting(
                    ctx, LOB_ENTITY, LOB_ENTITY,
                    spec.get("counts_as") or (slot if slot in SLOTS else ""))},
                {"remove_link": f"{sp}.spawner_values[0]"},
            ]
            for key, (target, default, _, _, scale) in LOB_VALUES.items():
                setv(sp, LOB_BASE, key.title(), target, float(lob.get(key, default)) * scale)
            ability = spec.get("counts_as") or (slot if slot in SLOTS else "")
            if ability in DAMAGE_TYPE:
                setv(sp, LOB_BASE, "Type", "Modifier Type", DAMAGE_TYPE[ability], whole=True)
            if "min_distance" in lob:
                dist_op = f"{tag} Lob {made} Dist Op"
                hold_tm = f"{tag} Lob {made} Hold Timer"
                ind = f"{tag} Lob {made} Indicator"
                mn = num(f"Lob {made} Min Dist", float(lob["min_distance"]))
                mx = num(f"Lob {made} Max Dist", float(lob["max_distance"]))
                steps += [
                    {"clone": [HOLD_LERP_PART, HOLD_INDICATOR_PART], "from": HOLD_LERP_FROM,
                     "rename": {HOLD_LERP_PART: dist_op, HOLD_INDICATOR_PART: ind}},
                    _clone_timer(timer, hold_tm),
                    {"set": f"{hold_tm}.duration", "value": float(lob.get("hold_time", 1.0))},
                    {"set": f"{hold_tm}.count", "value": 1},
                    {"link": f"{hold_tm}.on_tick", "to": ""},
                    {"link": f"{hold_tm}.on_end", "to": ""},
                    {"link": f"{hold_tm}.state", "to": ""},
                    {"link": f"{dist_op}.operations[0]", "to": mn},
                    {"link": f"{dist_op}.operations[1]", "to": mx},
                    {"link": f"{dist_op}.operations[2]", "to": hold_tm},
                    # A timer still running from the last press starts over.
                    {"add_link": f"{trigger}.on_enter_deactivate", "to": hold_tm},
                ]
                dist = [dist_op]
                if moments[t] != trigger:
                    # The hold timer reads as finished until the wait is over,
                    # so a tap threw at max_distance (playtest 2026-12-17):
                    # min_distance stands until aiming starts.
                    aim, pick_dist = f"{tag} Lob {made} Aiming", f"{tag} Lob {made} Aim Dist"
                    wait_tm = f"{moments[t]} Timer"
                    steps += [
                        {"state": aim},
                        {"clone": [HOLD_SELECTOR_PART], "from": HOLD_LERP_FROM,
                         "rename": {HOLD_SELECTOR_PART: pick_dist}},
                        {"link": f"{pick_dist}.entries[0][0]", "to": aim},
                        {"link": f"{pick_dist}.entries[0][1]", "to": dist_op},
                        {"set": f"{pick_dist}.entries[1][1]", "value": float(lob["min_distance"])},
                        {"add_link": f"{trigger}.on_enter_deactivate", "to": aim},
                        {"add_link": f"{trigger}.on_enter_deactivate", "to": wait_tm},
                        {"add_link": f"{trigger}.on_exit_deactivate", "to": wait_tm},
                        {"add_link": f"{moments[t]}.activates", "to": aim},
                    ]
                    dist.append(pick_dist)
                steps += [{"link": f, "to": dist[-1]} for f in (
                    f"{ind}.obj_3[0]", f"{ind}.obj_4[2]", f"{tp}.obj_4[2]")]
                for p in (mn, mx, hold_tm, *dist, fp):
                    start = moments[t] if p == hold_tm else trigger
                    steps.append({"add_link": f"{start}.activates", "to": p})
                steps.append({"add_link": f"{trigger}.while_active", "to": ind})
                for p in (*dist, tp, bc, sp):
                    steps.append({"add_link": f"{trigger}.on_exit_activate", "to": p})
            else:
                dist = num(f"Lob {made} Distance", float(lob.get("distance", 8.0)))
                steps.append({"link": f"{tp}.obj_4[2]", "to": dist})
                trig_comp = next((c for c in g.components if c.name == trigger), None)
                trig_slot = ("while_active" if trig_comp is not None and not trig_comp.is_event
                             else "activates")
                steps.append({"add_link": f"{trigger}.{trig_slot}", "to": dist})
                for p in (fp, tp, bc, sp):
                    steps.append({"add_link": f"{moments[t]}.activates", "to": p})
            continue
        if "beam" in block:
            from .hero_ability import DAMAGE_TYPE
            made += 1
            beam = block["beam"]
            start_nd = f"{tag} Beam {made} Start"
            range_val = num(f"Beam {made} Range", float(beam.get("range", 15.0)))
            wall_rc = f"{tag} Beam {made} Wall Raycast"
            end_rc = f"{tag} Beam {made} End Raycast"
            beam_fx = f"{tag} Beam {made} Fx"
            end_pos_op = f"{tag} Beam {made} End Pos Op"
            height_val = f"{tag} Beam {made} Height"
            dir_op = f"{tag} Beam {made} Dir Op"
            end_nd = f"{tag} Beam {made} End"
            beam_trav = f"{tag} Beam {made} Traverser"
            max_h = f"{tag} Beam {made} Max Height"
            min_h = f"{tag} Beam {made} Min Height"
            beam_atk = f"{tag} Beam {made} Attack"
            beam_dmg = f"{tag} Beam {made} Damage"
            beam_state = f"{tag} Beam {made} State"
            beam_tm = f"{tag} Beam {made} Timer"
            beam_end = f"{tag} Beam {made} End Event"
            steps += [
                {"clone": [node.name], "rename": {node.name: start_nd}},
            ]
            clear_dangling(start_nd)
            if block.get("forward"):
                steps.append({"set": f"{start_nd}.obj_4[{_FORWARD}]",
                              "value": float(block["forward"])})
            steps += [
                {"clone": ["Secondary Primary Ability Wall Raycast",
                           "Secondary Primary Ability Ground Raycast",
                           "Secondary Primary Ability Beam Height Max Detection Operation",
                           "Secondary Primary Ability Beam Height Min Detection Operation"],
                 "from": BEAM_DONOR_FROM,
                 "rename": {"Secondary Primary Ability Wall Raycast": wall_rc,
                            "Secondary Primary Ability Ground Raycast": end_rc,
                            "Secondary Primary Ability Beam Height Max Detection Operation": max_h,
                            "Secondary Primary Ability Beam Height Min Detection Operation": min_h
                            }},
                {"link": f"{wall_rc}.obj_2[0]", "to": start_nd},
                {"link": f"{wall_rc}.obj_3[0]", "to": start_nd},
                {"link": f"{wall_rc}.obj_3[2]", "to": range_val},
                {"clone": ["Ability Ultimate 1 Beam Fx",
                           "Skill Ultimate 1 Ice Beam End Pos Operation",
                           "Skill Ultimate 1 Ice Beam Visual Height Value",
                           "Skill Ultimate 1 Ice Beam Dir Operation",
                           "Skill Ultimate 1 Ice Beam Ending Position",
                           "Skill Ultimate 1 Ice Beam Traverser"],
                 "from": BEAM_SQ_FROM,
                 "rename": {"Ability Ultimate 1 Beam Fx": beam_fx,
                            "Skill Ultimate 1 Ice Beam End Pos Operation": end_pos_op,
                            "Skill Ultimate 1 Ice Beam Visual Height Value": height_val,
                            "Skill Ultimate 1 Ice Beam Dir Operation": dir_op,
                            "Skill Ultimate 1 Ice Beam Ending Position": end_nd,
                            "Skill Ultimate 1 Ice Beam Traverser": beam_trav}},
                {"set": f"{height_val}.value", "value": 1.0},
                {"link": f"{end_pos_op}.operations[0]", "to": end_rc},
                {"link": f"{dir_op}.operations[0]", "to": start_nd},
                {"link": f"{dir_op}.operations[1]", "to": end_pos_op},
                {"link": f"{end_nd}.obj_2[0]", "to": ""},
                {"link": f"{end_nd}.obj_4[1]", "to": end_pos_op},
                {"link": f"{end_nd}.obj_4[3]", "to": dir_op},
                {"swap_ref": beam_trav, "from": BEAM_SQ_FROM, "node": "Character Mesh",
                 "to": start_nd},
                {"swap_ref": beam_trav, "from": BEAM_SQ_FROM,
                 "node": "Skill Ultimate 1 Ice Beam Wall Detection Raycast", "to": wall_rc},
                {"swap_ref": beam_trav, "from": BEAM_SQ_FROM,
                 "node": "Skill Ultimate 1 Ice Beam Max Height Operation", "to": max_h},
                {"swap_ref": beam_trav, "from": BEAM_SQ_FROM,
                 "node": "Skill Ultimate 1 Ice Beam Min Height Operation", "to": min_h},
                {"inline_width": beam_trav, "value": float(beam.get("width", 1.5))},
                {"swap_ref": beam_fx, "from": BEAM_SQ_FROM,
                 "node": "Ability Ultimate 1 Beam Starting Position Entity 3d Node",
                 "to": start_nd},
                {"swap_ref": beam_fx, "from": BEAM_SQ_FROM,
                 "node": "Ability Ultimate 1 Target Position Value", "to": end_pos_op},
                {"swap_ref": beam_fx, "from": BEAM_SQ_FROM,
                 "node": "Ability Ultimate 1 Beam Orientation Operation", "to": dir_op},
                {"clone": ["Critical Health Explosion Attack",
                           "Critical Health Explosion Damage"],
                 "from": "Hero_Common",
                 "rename": {"Critical Health Explosion Attack": beam_atk,
                            "Critical Health Explosion Damage": beam_dmg}},
                {"swap_ref": beam_atk, "from": "Hero_Common",
                 "node": "Critical Health Explosion Traverser", "to": beam_trav},
                {"set": f"{beam_atk}.hit_once", "value": False},
                {"set": f"{beam_atk}.hit_interval", "value": float(beam.get("tick", 0.2))},
                {"set": f"{beam_dmg}.value_28", "value": float(beam.get("damage", 25.0)) * 0.01},
            ]
            ability = spec.get("counts_as") or (slot if slot in SLOTS else "")
            if ability in DAMAGE_TYPE:
                steps.append({"set": f"{beam_dmg}.value_35", "value": DAMAGE_TYPE[ability]})
            steps += [
                {"state": beam_state},
                _trigger_step(empty, beam_end),
                {"add_link": f"{beam_end}.on_enter_deactivate", "to": beam_state},
                _clone_timer(timer, beam_tm),
                {"set": f"{beam_tm}.duration", "value": float(beam.get("duration", 1.0))},
                {"set": f"{beam_tm}.count", "value": 1},
                {"link": f"{beam_tm}.on_tick", "to": ""},
                {"link": f"{beam_tm}.on_end", "to": beam_end},
                {"link": f"{beam_tm}.state", "to": ""},
            ]
            for p in (start_nd, range_val, height_val, wall_rc, end_rc, max_h, min_h,
                      end_pos_op, dir_op, end_nd, beam_trav, beam_atk, beam_fx):
                steps.append({"add_link": f"{beam_state}.while_active", "to": p})
            steps += [
                {"add_link": f"{moments[t]}.activates", "to": beam_state},
                {"add_link": f"{moments[t]}.activates", "to": beam_tm},
            ]
            stop_on_release(beam_state, beam_tm)
            continue
        if "target_attack" in block:
            made += 1
            ability = spec.get("counts_as") or (slot if slot in SLOTS else "")
            steps += _target_attack_steps(block["target_attack"], f"{tag} Target {made}",
                                          moments[t], ability, empty=empty,
                                          timer_name=timer)
            continue
        if "summon" in block:
            # An enemy as an ally, spawned where a shot would be (one, ahead).
            follow = block.get("follow", False)
            if not isinstance(follow, bool):
                raise KitError(f"kit {slot}: summon follow is true or false")
            ent = shot = _summon_for(block["summon"], ctx, slot,
                                     lifetime=block.get("lifetime"), burst=block.get("burst"),
                                     on_hit=bool(block.get("burst_on_hit")),
                                     appear=block.get("appear"), attack=block.get("attack"),
                                     tuning=_attack_tuning_of(block, slot),
                                     look=block.get("look"), follow=follow)
            angles, offsets = [0], []
        else:
            ent = _entity_ref(block["fire"])
            status_flags = (tuple(PROJ_STATUS[k][0] for k in ("burn", "poison", "root", "curse")
                                  if block.get(k))
                            if _is_projectile(ent) else ())
            shot = _copy_for(ent, block.get("reads") or {}, steps, ctx, slot,
                             status_flags=status_flags)
            button = spec.get("counts_as") or (slot if slot in SLOTS else "")
            shot = _reporting(ctx, ent, shot, button)
            select_name: str | None = None
            if block.get("select"):
                from .entity_graph_edit import EntityFile
                by_name = {c.name: c for c in g.components}
                cases: list[tuple[str, str]] = []
                for entry in block["select"]:
                    cond_name = entry["when"]
                    cond_comp = by_name.get(cond_name)
                    if cond_comp is None or cond_comp.cls not in EntityFile.BOOL_ACCESSOR:
                        raise KitError(
                            f"kit {slot}: select when = {cond_name!r} must be a state, "
                            "tester, or bool value on this hero"
                        )
                    ent_i = _entity_ref(entry["entity"])
                    if (any(block.get(k) is not None for k in (*PROJ_VALUES, *PROJ_STATUS))
                            and not _is_projectile(ent_i)):
                        raise KitError(
                            f"kit {slot}: {entry['entity']} is not a projectile "
                            "(Projectile_Model); damage, lifetime and effects need one"
                        )
                    flags_i = (tuple(PROJ_STATUS[k][0] for k in ("burn", "poison", "root", "curse")
                                     if block.get(k))
                               if _is_projectile(ent_i) else ())
                    shot_i = _copy_for(ent_i, {}, steps, ctx, slot, status_flags=flags_i)
                    if shot_i == ent_i and owned_by_hero(_read(ent_i)):
                        k = len(ctx.copies) + 1
                        shot_i = f"Heroes\\{ctx.folder}\\Hero_{ctx.hid}_Kit{k}.entity.ot"
                        ctx.copies.append(Copy(ent_i, shot_i, {}, flags=flags_i))
                    shot_i = _reporting(ctx, ent_i, shot_i, button)
                    cases.append((cond_name, shot_i))
                select_name = f"{tag} Select {made + 1}"
                steps += [
                    {AE.WRITE: functools.partial(_write_spawn_selector, name=select_name)},
                    {"set_spawn_entry": select_name, "index": 0, "value": shot},
                ]
                for cond_name, shot_i in reversed(cases):
                    steps.append({"add_spawn_entry": select_name, "value": shot_i,
                                  "condition": cond_name, "prepend": True})
            angles = block.get("angles") or [0]
            offsets = block.get("offsets") or []
        for what, xs in (("angles", angles), ("offsets", offsets)):
            if not isinstance(xs, list) or not all(
                    isinstance(a, (int, float)) and not isinstance(a, bool) for a in xs):
                raise KitError(f"kit {slot}: {what} is a list of numbers, e.g. [-20, 0, 20]")
        if offsets and angles == [0]:
            angles = [0] * len(offsets)          # parallel: one straight shot per offset
        if offsets and len(offsets) != len(angles):
            raise KitError(f"kit {slot}: give one offset per direction")
        if "summon" in block:
            select_name = None
        for n_shot, deg in enumerate(angles):
            made += 1
            sp, nd = f"{tag} Shot {made}", f"{tag} Shot {made} Aim"
            steps += [{"clone": [spawner.name, node.name],
                       "rename": {spawner.name: sp, node.name: nd}},
                      {"set": f"{sp}.template[1]", "value": shot}]
            if select_name is not None:
                steps.append({"link": f"{sp}.selector", "to": select_name})
            clear_dangling(nd)
            if block.get("forward"):
                steps.append({"set": f"{nd}.obj_4[{_FORWARD}]", "value": float(block["forward"])})
            steps += [{"remove_link": f"{sp}.spawner_values[0]"}] * n_values
            if block.get("auto_aim"):
                if yaw_ref is None:
                    raise KitError(f"kit {slot}: auto_aim needs an aim node with a Y-angle value")
                rename = {src: f"{tag} Auto Aim {made} {sfx}" for src, sfx in AUTO_AIM_PARTS}
                aa_state = rename["State Attack Auto Aim"]
                aa_valid = rename["Auto Aim And Target Valid Condition"]
                aa_sel = rename["Character Mesh Y Angle Selector"]
                trig_comp = next((c for c in g.components if c.name == trigger), None)
                trig_slot = ("while_active" if trig_comp is not None and not trig_comp.is_event
                             else "activates")
                steps += [
                    {"clone": [src for src, _ in AUTO_AIM_PARTS], "from": AUTO_AIM_FROM,
                     "rename": rename},
                    {"add_link": f"{aa_state}.while_active", "to": aa_valid},
                    {"add_link": f"{aa_state}.while_active", "to": aa_sel},
                    {"add_link": f"{trigger}.{trig_slot}", "to": aa_state},
                    {"link": f"{nd}.obj_4[{yaw_ref}]", "to": aa_sel},
                ]
            elif deg:
                rad = math.radians(float(deg))
                if yaw_ref is not None:
                    yaw = num(f"Shot {made} Yaw", rad)
                    steps.append({"link": f"{nd}.obj_4[{yaw_ref}]", "to": yaw})
                else:
                    steps.append({"set": f"{nd}.obj_4[{_YAW}]", "value": rad})
            if offsets and offsets[n_shot]:
                # Side offset (metres): the node's inline X (literal 3), or its
                # X-offset value where it has one (Piper's fan).
                if x_ref is not None:
                    xo = num(f"Shot {made} Side", float(offsets[n_shot]))
                    steps.append({"link": f"{nd}.obj_4[{x_ref}]", "to": xo})
                else:
                    steps.append({"set": f"{nd}.obj_4[3]", "value": float(offsets[n_shot])})
            if block.get("speed") is not None:
                steps.append({"set": f"{sp}.launch_speed", "value": float(block["speed"])})
            if _is_projectile(ent):
                for key, (target, _, _, scale) in PROJ_VALUES.items():
                    if block.get(key) is not None:
                        setv(sp, PROJ_MODEL, key.title(), target, float(block[key]) * scale)
                if block.get("explode") is not None:
                    setv(sp, PROJ_MODEL, "Explodes", "Splash Value", 1.0)
                    # The area the splash hits (and its effect's scale) is
                    # "Splash Radius": the Splash Attack Traverser's shape reads
                    # it through Splash Radius Selector. "Splash Radius Value"
                    # (PROJ_VALUES) is only the splash damage's knockback
                    # radius, so `explode` alone hit the base's 3 m whatever
                    # radius it was given.
                    setv(sp, PROJ_MODEL, "Explode Area", "Splash Radius",
                         float(block["explode"]))
                for key, (flag, dur) in PROJ_STATUS.items():
                    v = block.get(key)
                    if v:
                        if key not in ("burn", "poison", "root", "curse"):
                            setv(sp, PROJ_MODEL, key.title(), flag, 1.0)
                        if dur and v is not True:
                            setv(sp, PROJ_MODEL, f"{key.title()} Time", dur, float(v))
                        if key == "root":
                            setv(sp, PROJ_MODEL, "Root Id", "Root ID Value", 2, whole=True)
                if _inherits(ent, b"Hero_Juliet_Spawned_Attack_Base"):
                    if block.get("damage") is not None:
                        setv(sp, RICOCHET_BASE, "Juliet Damage", "Damage Multiplier",
                             float(block["damage"]) * 0.01)
                    if block.get("stagger") is not None:
                        setv(sp, RICOCHET_BASE, "Juliet Stagger", "Stagger Multiplier",
                             float(block["stagger"]))
                if block.get("ricochet"):
                    if not _inherits(ent, b"Hero_Juliet_Spawned_Attack_Base"):
                        raise KitError(f"kit {slot}: ricochet needs one of Juliet's projectiles "
                                       f"(they bounce); {block['fire']} is not one")
                    setv(sp, RICOCHET_BASE, "Ricochet", RICOCHET_COUNT, block["ricochet"],
                         whole=True)
                    setv(sp, RICOCHET_BASE, "Ricochet Damage", RICOCHET_DAMAGE,
                         float(block.get("ricochet_damage", 100)) * 0.01)
            elif "fire" in block and any(block.get(k) is not None
                                         for k in (*PROJ_VALUES, *PROJ_STATUS)):
                # (A summon's own lifetime is its end, not a projectile's.)
                raise KitError(f"kit {slot}: {block['fire']} is not a projectile "
                               "(Projectile_Model); damage, lifetime and effects need one")
            if "spread" in block:
                steps.extend(_enemy_spread(sp, moments[t], block["spread"], empty))
            else:
                steps.append({"add_link": f"{moments[t]}.activates", "to": sp})
    return steps


def _write_spawn_selector(w, name: str) -> None:
    """A spawn selector of one entry, which always holds and spawns nothing
    until ``set_spawn_entry`` names its entity. An entry is its condition, its
    weight in a random pick (1) and the entity."""
    entry = w.sub(_SPAWN_ENTRY, P.num_bytes(P.Num(P.BOOL, b"\x01"), w.ci)
                  + P.num_bytes(P.Num.f32(1), w.ci)
                  + w.obj("oCResourceWeakRef", bytes(8)))
    w.add(_SPAWN_SELECTOR, name, {"random?": False, "ref_2": P.Link(), "entries": [entry]},
          flags=0x101, group=w.group)


def _enemy_spread(spawner: str, moment: str, spread: dict, empty) -> list[dict]:
    """Copy the target/fallback loop from the shipped Starfall spawner."""
    donor = "Heroes/Hero_Merlin/Hero_Merlin_Starfall_Spawner"
    names = ("Counter", "Starfall Delay Timer", "Event Spawn Starfall", "State No Target Found",
             "State Target Found", "Has Target Tester", "Counter Inc Method",
             "Counter Max Operation", "Target Count Selector", "Target Computer",
             "No Target Spread Pos", "Not Enough Target Spread Pos", "Target Pos Selector",
             "Radius Value", "Traverser", "No Target Spread Pos Rot Random",
             "Spawn Delay", "Spawn Delay Bias")
    parts = {name: f"{spawner} Spread {name}" for name in names}
    count, radius = parts["Target Count Selector"], parts["Radius Value"]
    computer, selector = parts["Target Computer"], parts["Target Pos Selector"]
    spawn = parts["Event Spawn Starfall"]
    start = f"{spawner} Start Spread"
    out = [
        {"clone": list(parts), "from": donor, "rename": parts},
        _trigger_step(empty, start),
        {"set": f"{count}.value_2", "value": 0},
        {"set": f"{count}.obj_4[1]", "value": int(spread.get("count", 3))},
        {"set": f"{radius}.value", "value": float(spread.get("radius", 4.0))},
        {"link": f"{computer}.ref_12", "to": ""},
        {"swap_ref": spawn, "from": donor, "node": "Starfall Spawner", "to": spawner},
        {"link": f"{spawner}.position[0]", "to": ""},
        {"read": f"{spawner}.position[0]", "to": selector, "accessor": 0x0FD2C967},
    ]
    out.extend({"add_link": f"{start}.on_enter_deactivate", "to": parts[n]}
               for n in ("State Target Found", "State No Target Found", "Counter",
                         "Starfall Delay Timer", "No Target Spread Pos", "Target Computer"))
    out.extend({"add_link": f"{start}.activates", "to": parts[n]}
               for n in ("Spawn Delay", "Spawn Delay Bias", "Radius Value", "Target Count Selector",
                         "Traverser", "Target Computer", "Target Pos Selector",
                         "Has Target Tester"))
    out.append({"add_link": f"{moment}.activates", "to": start})
    return out


def _target_attack_steps(spec: dict, prefix: str, moment: str, ability: str, *,
                         empty=None, timer_name: str | None = None) -> list[dict]:
    """Emit ability steps for ``target_attack`` (Row 18 single target, plus
    Row 19 target-to-target chain when ``chain >= 1``)."""
    from .hero_ability import DAMAGE_TYPE
    short = {"Target Attack": "Attack", "Target Computer": "Computer"}
    rename = {f"{TARGET_ATTACK_DONOR}{p}": f"{prefix} {short.get(p, p)}"
              for p in TARGET_ATTACK_PARTS}
    ta = f"{prefix} Attack"
    tc = f"{prefix} Computer"
    trv = f"{prefix} Traverser"
    rad = f"{prefix} Radius"
    mx = f"{prefix} Max Targets"
    dmg = f"{prefix} Damage"
    out: list[dict] = [
        {"clone": [f"{TARGET_ATTACK_DONOR}{p}" for p in TARGET_ATTACK_PARTS],
         "from": TARGET_ATTACK_FROM, "rename": rename},
        {"clone": [TARGET_ATTACK_DAMAGE_PART], "from": TARGET_ATTACK_DAMAGE_FROM,
         "rename": {TARGET_ATTACK_DAMAGE_PART: dmg}},
        {"set": f"{rad}.value",
         "value": float(spec.get("range", TARGET_ATTACK_RANGES["range"][0]))},
        {"set": f"{mx}.value", "value": 1},
        {"set": f"{tc}.value_6", "value": False},
        # Kintaro's quest lightning reads a delay random from an external entity.
        {"link": f"{tc}.ref_12", "to": ""},
        {"link": f"{ta}.ref_4", "to": dmg},
        {"set": f"{dmg}.value_28",
         "value": float(spec.get("damage", TARGET_ATTACK_RANGES["damage"][0])) * 0.01},
    ]
    if ability in DAMAGE_TYPE:
        out.append({"set": f"{dmg}.value_35", "value": DAMAGE_TYPE[ability]})
    chain = int(spec.get("chain") or 0)
    if not chain:
        for p in (rad, mx, trv, tc, ta):
            out.append({"add_link": f"{moment}.activates", "to": p})
        out.append({"add_link": f"{moment}.on_exit_deactivate", "to": tc})
        return out

    # Row 19 (#674): First Target Computer -> Event First Hit -> Next Target
    # Computer (centered on Last Hit Target Position Store, excluding last hit)
    # -> Chain Timer -> Event Chain Hit, stopping when Count Gate hits chain + 1
    # or Has Next stays off.
    first_range = float(spec.get("range", TARGET_ATTACK_RANGES["range"][0]))
    chain_range = float(spec.get("chain_range", first_range))
    chain_delay = float(spec.get("chain_delay", TARGET_ATTACK_RANGES["chain_delay"][0]))
    chain_dmg_pct = float(spec.get("chain_damage",
                                   spec.get("damage", TARGET_ATTACK_RANGES["damage"][0])))

    has_first = f"{prefix} Has First"
    has_next = f"{prefix} Has Next"
    active_st = f"{prefix} Active"
    next_tc = f"{prefix} Next Computer"
    next_trv = f"{prefix} Next Traverser"
    next_ta = f"{prefix} Next Attack"
    next_dmg = f"{prefix} Next Damage"
    chain_rad = f"{prefix} Chain Range"
    chain_lim = f"{prefix} Chain Limit"
    counter = f"{prefix} Counter"
    inc = f"{prefix} Inc"
    first_cond = f"{prefix} First Cond"
    pos_store = f"{prefix} Pos Store"
    rad_store = f"{prefix} Radius Store"
    chain_tm = f"{prefix} Chain Timer"
    first_gate = f"{prefix} First Gate"
    next_gate = f"{prefix} Next Gate"
    hit_gate = f"{prefix} Hit Gate"
    count_gate = f"{prefix} Count Gate"
    ev_start = f"{prefix} Start"
    ev_first_hit = f"{prefix} First Hit"
    ev_chain_hit = f"{prefix} Chain Hit"
    ev_step = f"{prefix} Step"
    ev_end = f"{prefix} End"

    axe_rename = {
        "Flag Has First Target": has_first,
        "Flag Has Next Target": has_next,
        "Next Target Computer": next_tc,
        "Next Target Traverser": next_trv,
        "Rebound Counter": counter,
        "Rebound Counter Increment Method": inc,
        "First Target Condition": first_cond,
        "Last Hit Target Position Store": pos_store,
        "Last Hit Target Radius Store": rad_store,
    }
    out += [
        {"clone": list(axe_rename), "from": TARGET_CHAIN_FROM, "rename": axe_rename},
        {"clone": ["Flag Has First Target"], "from": TARGET_CHAIN_FROM,
         "rename": {"Flag Has First Target": active_st}},
        {"remove_link": f"{has_first}.while_active[0]"},
        {"remove_link": f"{has_next}.while_active[0]"},
        {"remove_link": f"{active_st}.while_active[0]"},
        {"add_link": f"{active_st}.while_active", "to": counter},
        {"clone": [f"{TARGET_ATTACK_DONOR}Target Attack"], "from": TARGET_ATTACK_FROM,
         "rename": {f"{TARGET_ATTACK_DONOR}Target Attack": next_ta}},
        {"clone": [TARGET_ATTACK_DAMAGE_PART], "from": TARGET_ATTACK_DAMAGE_FROM,
         "rename": {TARGET_ATTACK_DAMAGE_PART: next_dmg}},
        {"clone": [f"{TARGET_ATTACK_DONOR}Radius"], "from": TARGET_ATTACK_FROM,
         "rename": {f"{TARGET_ATTACK_DONOR}Radius": chain_rad}},
        {"clone": [f"{TARGET_ATTACK_DONOR}Count"], "from": TARGET_ATTACK_FROM,
         "rename": {f"{TARGET_ATTACK_DONOR}Count": chain_lim}},
        {"clone": [f"{TARGET_ATTACK_DONOR}Complete Tester"], "from": TARGET_ATTACK_FROM,
         "rename": {f"{TARGET_ATTACK_DONOR}Complete Tester": count_gate}},
        {"clone": ["Ellipse Or Target Tester"], "from": TARGET_CHAIN_FROM,
         "rename": {"Ellipse Or Target Tester": first_gate}},
        {"clone": ["Ellipse Or Target Tester"], "from": TARGET_CHAIN_FROM,
         "rename": {"Ellipse Or Target Tester": next_gate}},
        {"clone": ["Ellipse Or Target Tester"], "from": TARGET_CHAIN_FROM,
         "rename": {"Ellipse Or Target Tester": hit_gate}},
        _clone_timer(timer_name, chain_tm),
        _trigger_step(empty, ev_start),
        _trigger_step(empty, ev_first_hit),
        _trigger_step(empty, ev_chain_hit),
        _trigger_step(empty, ev_step),
        _trigger_step(empty, ev_end),
        # Configure values & damage
        {"set": f"{chain_rad}.value", "value": chain_range},
        {"set": f"{chain_lim}.value", "value": chain + 1},
        {"set": f"{counter}.value_2", "value": 0},
        {"set": f"{counter}.value_5", "value": chain + 1},
        {"link": f"{counter}.ref_3", "to": ""},
        {"set": f"{next_dmg}.value_28", "value": chain_dmg_pct * 0.01},
        {"link": f"{next_ta}.ref_2", "to": next_tc},
        {"link": f"{next_ta}.ref_4", "to": next_dmg},
        {"link": f"{tc}.ref_4", "to": has_first},
        {"set": f"{next_tc}.value_10", "value": False},
        {"set": f"{next_tc}.value_11", "value": True},
        # Re-point Next Traverser's inclusion circle onto Last Hit Target
        # Position Store + Chain Range, and drop Thrown Axe's Owner/MaxDist.
        {"replace_subobject": f"{next_trv}.bytes_3[0]",
         "from": TARGET_CHAIN_WUKONG_FROM,
         "donor": "Primary Ability Next Target Traverser.bytes_3[0]",
         "replace_ref": {"Primary Ability Reference Position Store": pos_store,
                         "Primary Ability Max Target Distance": chain_rad}},
        {"swap_ref": next_tc, "from": TARGET_CHAIN_FROM,
         "node": "Max Distance Operation", "to": chain_rad},
        {"swap_ref": pos_store, "from": TARGET_CHAIN_FROM,
         "node": "First Target Computer", "to": tc},
        {"swap_ref": rad_store, "from": TARGET_CHAIN_FROM,
         "node": "First Target Computer", "to": tc},
        # Timer & gates
        {"set": f"{chain_tm}.duration", "value": chain_delay},
        {"set": f"{chain_tm}.count", "value": 1},
        {"link": f"{chain_tm}.on_tick", "to": ""},
        {"link": f"{chain_tm}.on_end", "to": hit_gate},
        {"link": f"{chain_tm}.state", "to": ""},
        {"swap_ref": first_gate, "from": TARGET_CHAIN_FROM,
         "node": "Flag Has First Target", "to": has_first},
        {"link": f"{first_gate}.on_true", "to": ev_first_hit},
        {"link": f"{first_gate}.on_false", "to": ev_end},
        {"swap_ref": next_gate, "from": TARGET_CHAIN_FROM,
         "node": "Flag Has First Target", "to": has_next},
        {"link": f"{next_gate}.on_true", "to": chain_tm},
        {"link": f"{next_gate}.on_false", "to": ev_end},
        {"swap_ref": hit_gate, "from": TARGET_CHAIN_FROM,
         "node": "Flag Has First Target", "to": has_next},
        {"link": f"{hit_gate}.on_true", "to": ev_chain_hit},
        {"link": f"{hit_gate}.on_false", "to": ev_end},
        {"swap_ref": count_gate, "from": TARGET_ATTACK_FROM,
         "node": f"{TARGET_ATTACK_DONOR}Proc Operation", "to": counter},
        {"swap_ref": count_gate, "from": TARGET_ATTACK_FROM,
         "node": f"{TARGET_ATTACK_DONOR}Count", "to": chain_lim},
        {"link": f"{count_gate}.while_true", "to": ""},
        {"link": f"{count_gate}.on_true", "to": ev_end},
        {"link": f"{count_gate}.on_false", "to": ev_step},
    ]
    if ability in DAMAGE_TYPE:
        out.append({"set": f"{next_dmg}.value_35", "value": DAMAGE_TYPE[ability]})

    cleanup = (active_st, tc, next_tc, has_first, has_next, chain_tm)
    for p in cleanup:
        out.append({"add_link": f"{ev_start}.on_enter_deactivate", "to": p})
        out.append({"add_link": f"{ev_end}.on_enter_deactivate", "to": p})
    for p in (active_st, rad, mx, trv, tc, first_gate):
        out.append({"add_link": f"{ev_start}.activates", "to": p})
    for p in (ta, pos_store, rad_store):
        out.append({"add_link": f"{ev_first_hit}.activates", "to": p})
    for p in (tc, has_first):
        out.append({"add_link": f"{ev_first_hit}.on_exit_deactivate", "to": p})
    for p in (inc, chain_rad, next_trv, next_tc, next_gate):
        out.append({"add_link": f"{ev_first_hit}.on_exit_activate", "to": p})
    for p in (next_ta, pos_store, rad_store):
        out.append({"add_link": f"{ev_chain_hit}.activates", "to": p})
    for p in (next_tc, has_next):
        out.append({"add_link": f"{ev_chain_hit}.on_exit_deactivate", "to": p})
    for p in (inc, chain_lim, count_gate):
        out.append({"add_link": f"{ev_chain_hit}.on_exit_activate", "to": p})
    for p in (chain_rad, next_trv, next_tc, next_gate):
        out.append({"add_link": f"{ev_step}.activates", "to": p})
    out.append({"add_link": f"{moment}.activates", "to": ev_start})
    return out


def _teleport_steps(prefix: str, moment: str, spec: dict, distance: str,
                    empty: EG.Component) -> list[dict]:
    teleport = prefix
    ground = f"{prefix} Ground"
    profile = f"{prefix} Profile"
    tp_donor = "Primary Ability Teleport To Target Destination"
    profile_donor = "Ability Primary Pathfinding Profile"
    out = [
        {"clone": [tp_donor, profile_donor], "from": _TELEPORT_DONOR,
         "rename": {tp_donor: teleport, profile_donor: profile}},
        {"link": f"{teleport}.ref_5", "to": profile},
    ]
    if spec.get("target", "forward") == "forward":
        start, wall = f"{prefix} Origin", f"{prefix} Wall"
        wall_donor = "Secondary Primary Ability Wall Raycast"
        ground_donor = "Defense Defense Ability Ground Raycast"
        out += [
            {"clone": ["Flock Teleportation 3d Node"], "from": "Hero_Common",
             "rename": {"Flock Teleportation 3d Node": start}},
            {"clone": [wall_donor, ground_donor], "from": _TELEPORT_RAYCAST_DONOR,
             "rename": {wall_donor: wall, ground_donor: ground}},
            {"link": f"{wall}.obj_2[0]", "to": start},
            {"link": f"{wall}.obj_3[0]", "to": start},
            {"link": f"{wall}.obj_3[2]", "to": distance},
            {"set": f"{wall}.obj_2[4]", "value": 0.5},
            {"set": f"{wall}.obj_3[4]", "value": 0.5},
            {"link": f"{ground}.obj_2[1]", "to": wall},
            {"link": f"{ground}.obj_3[1]", "to": wall},
            {"link": f"{teleport}.obj_2[1]", "to": ground},
        ]
        out.extend({"add_link": f"{moment}.activates", "to": n}
                   for n in (start, wall, ground, teleport))
        return out

    # Played 2026-12-14: a search built from Sun Wukong's unused teleport
    # parts, Piper's destination and Snow Queen's passive condition never
    # fired. This uses the parts the chained target_attack proved in game:
    # Kintaro's target computer sets Flag Has First Target, Thrown Axe's
    # Ellipse Or Target Tester reads that flag, and its Last Hit Target
    # Position Store feeds Sun Wukong's destination raycast, which reads a
    # value selector in his own kit too.
    short = {"Target Computer": "Computer", "Max Targets": "Max Targets"}
    parts = ("Target Computer", "Traverser", "Radius", "Max Targets")
    tc, trv = f"{prefix} Computer", f"{prefix} Traverser"
    rad, mx = f"{prefix} Radius", f"{prefix} Max Targets"
    has_first, pos = f"{prefix} Has First", f"{prefix} Pos Store"
    gate, start, go = f"{prefix} Gate", f"{prefix} Start", f"{prefix} Go"
    axe = {"Flag Has First Target": has_first,
           "Flag Has Next Target": f"{prefix} Has Next",
           "Next Target Computer": f"{prefix} Next Computer",
           "Next Target Traverser": f"{prefix} Next Traverser",
           "Rebound Counter": f"{prefix} Counter",
           "Rebound Counter Increment Method": f"{prefix} Inc",
           "First Target Condition": f"{prefix} First Cond",
           "Last Hit Target Position Store": pos,
           "Last Hit Target Radius Store": f"{prefix} Radius Store"}
    ground_donor = "Primary Ability Teleport Destination Raycast"
    out += [
        {"clone": [f"{TARGET_ATTACK_DONOR}{p}" for p in parts], "from": TARGET_ATTACK_FROM,
         "rename": {f"{TARGET_ATTACK_DONOR}{p}": f"{prefix} {short.get(p, p)}"
                    for p in parts}},
        {"set": f"{rad}.value", "value": float(spec.get("distance", 8.0))},
        {"set": f"{mx}.value", "value": 1},
        {"set": f"{tc}.value_6", "value": False},
        {"link": f"{tc}.ref_12", "to": ""},
        {"clone": list(axe), "from": TARGET_CHAIN_FROM, "rename": axe},
        {"remove_link": f"{has_first}.while_active[0]"},
        {"remove_link": f"{prefix} Has Next.while_active[0]"},
        {"link": f"{prefix} Counter.ref_3", "to": ""},
        {"link": f"{tc}.ref_4", "to": has_first},
        {"swap_ref": pos, "from": TARGET_CHAIN_FROM, "node": "First Target Computer",
         "to": tc},
        {"swap_ref": f"{prefix} Radius Store", "from": TARGET_CHAIN_FROM,
         "node": "First Target Computer", "to": tc},
        {"clone": ["Ellipse Or Target Tester"], "from": TARGET_CHAIN_FROM,
         "rename": {"Ellipse Or Target Tester": gate}},
        {"swap_ref": gate, "from": TARGET_CHAIN_FROM, "node": "Flag Has First Target",
         "to": has_first},
        _trigger_step(empty, start),
        _trigger_step(empty, go),
        {"link": f"{gate}.on_true", "to": go},
        {"link": f"{gate}.on_false", "to": ""},
        {"clone": [ground_donor], "from": _TELEPORT_DONOR,
         "rename": {ground_donor: ground}},
        {"link": f"{ground}.obj_2[1]", "to": pos},
        {"link": f"{ground}.obj_3[1]", "to": pos},
        {"link": f"{teleport}.obj_2[1]", "to": ground},
    ]
    for p in (tc, has_first):
        out.append({"add_link": f"{start}.on_enter_deactivate", "to": p})
        out.append({"add_link": f"{go}.on_exit_deactivate", "to": p})
    out.extend({"add_link": f"{start}.activates", "to": p} for p in (rad, mx, trv, tc, gate))
    out.extend({"add_link": f"{go}.activates", "to": p} for p in (pos, ground, teleport))
    out.append({"add_link": f"{moment}.activates", "to": start})
    return out


def _hero_move_steps(prefix: str, moment: str, speed: float, duration: float,
                     timer_donor: str | None, empty: EG.Component, aim: bool = False) -> list[dict]:
    move, speed_op, speed_value = f"{prefix} Move", f"{prefix} Speed Op", f"{prefix} Speed"
    state, timer, end = f"{prefix} State", f"{prefix} Timer", f"{prefix} End"
    look = f"{prefix} Look At Aim"
    names = {"Skill Dash Deals Damage Move": move,
             "Skill Dash Deals Damage Move Speed Operation": speed_op,
             "Skill Dash Deals Damage Move Speed": speed_value}
    # BasicMove runs along the hero's facing. With aim, a LookAt active
    # beside it turns the hero to the cursor (or stick) first, since an
    # earlier step such as an enemy teleport may have turned it elsewhere.
    turn = ([{"clone": [_MOVE_AIM_DONOR], "from": "Hero_Common",
              "rename": {_MOVE_AIM_DONOR: look}},
             {"add_link": f"{state}.while_active", "to": look}] if aim else [])
    return [
        {"clone": list(names), "from": _HERO_MOVE_DONOR, "rename": names},
        {"set": f"{speed_value}.value", "value": speed},
        {"clone": ["State Attack Auto Aim"], "from": AUTO_AIM_FROM,
         "rename": {"State Attack Auto Aim": state}},
        {"remove_link": f"{state}.while_active[0]"},
        {"remove_link": f"{state}.while_active[0]"},
        {"remove_link": f"{state}.while_active[0]"},
        *turn,
        {"add_link": f"{state}.while_active", "to": move},
        _trigger_step(empty, end),
        {"add_link": f"{end}.on_enter_deactivate", "to": state},
        _clone_timer(timer_donor, timer),
        {"set": f"{timer}.duration", "value": duration},
        {"set": f"{timer}.count", "value": 1},
        {"link": f"{timer}.on_tick", "to": ""},
        {"link": f"{timer}.on_end", "to": end},
        {"link": f"{timer}.state", "to": ""},
        {"add_link": f"{moment}.activates", "to": state},
        {"add_link": f"{moment}.activates", "to": timer},
    ]


def _is_projectile(ent: str) -> bool:
    """Whether ``ent`` inherits Projectile_Model (its generic numbers apply)."""
    return _inherits(ent, b"Projectile_Model\\")


def _is_pet(ent: str) -> bool:
    """Whether ``ent`` already is a pet: Hero_Pet_Model in its parent chain."""
    from . import ally_summon as AS
    from . import entity_check as CK
    from . import entity_components as EC
    todo, seen = [ent], set()
    while todo:
        ref = todo.pop()
        raw = CK._corpus_reader(ref)
        if ref in seen or not raw:
            continue
        seen.add(ref)
        parents = EC.parents(raw)
        if AS.PET_MODEL in parents:
            return True
        todo += parents
    return False


def _inherits(ent: str, needle: bytes) -> bool:
    raw = _read(ent)
    return bool(raw) and needle in raw


def _obj_ref_slots(c: EG.Component, fld: str) -> list[str]:
    """Every link slot of an object field, empty ones (``"(none)"``) included,
    in the order ``link Part.fld[n]`` numbers them."""
    f = EF.named(c, fld)
    if f is None:
        return []
    sub = EG.Component(0, c.cls, "", "", b"", None,
                       body=c.body[f.offset:f.offset + f.size], classes=c.classes)
    return [t.text for t in EG.tokens(sub) if t.kind == "ref"]


def _obj_refs(c: EG.Component, fld: str) -> list[str]:
    """The names an object field's links point at, in order."""
    f = EF.named(c, fld)
    return re.findall(r"<- \[[^\]]+\] ([^<']+?)(?=\s+<-|\s+'|$)", f.text) if f else []


def _replace(trigger: str, g: EG.EntityGraph) -> list[dict]:
    """Cut what the slot's trigger hits and spawns, so only the timeline does."""
    by = {c.guid: c for c in g.components}
    t = next(c for c in g.components if c.name == trigger)
    out = []
    for f in EF.fields(t):
        if f.kind != "ref[]":
            continue
        for it in f.items:
            last = it.text.rstrip().rsplit("\\", 1)[-1].removesuffix('""')
            hit = next((c for c in by.values() if c.name == last), None)
            if hit is not None and hit.cls in _HITS:
                out.append({"remove_link": f"{trigger}.{f.name}", "to": last})
    return out


def _entity_ref(path) -> str:
    if str(path).startswith("own:"):
        # "own:<Id>" names an entity of the hero's own, resolved by the hero
        # kind before the kit runs; one that arrives here was missed, and
        # turning it into "<Id>.entity.ot" spawned nothing, silently.
        raise KitError(f"{path!r}: an own: entity that was never resolved to its "
                       "file (the hero kind resolves own: refs it knows about)")
    ent = str(path).replace("/", "\\").strip("\\").removeprefix("EntitySettings\\")
    return ent if ent.endswith(".entity.ot") else ent.removesuffix(".entity") + ".entity.ot"


def anim_swaps(kit: dict, main: bytes, name: str) -> dict[str, str]:
    """``{slot's clip: new clip}`` for every ``anim`` block: the hero kind's
    ``references`` swap, in this hero's own files only. A clip of the same
    hero keeps the skeleton (another hero's bones would not move it)."""
    g = EG.parse(main, name)
    lock = form_lock(kit.get("form"))
    alt = _alt_form({c.name for c in g.components}).words if lock == "alt" else ()
    clips = set(hero_clips(main))
    out: dict[str, str] = {}
    for slot in SLOTS:
        v = kit.get(slot)
        if not isinstance(v, dict):
            continue
        new = [b["anim"] for _, b in timeline(v.get("steps") or []) if "anim" in b]
        if not new:
            continue
        if new[-1] not in clips:
            raise KitError(f"kit {slot}: anim {new[-1]!r} is not one of this hero's clips")
        word = SLOTS[slot][0]
        groups = [f"Ability {w} {word}" for w in alt] + [f"Ability {word}"]
        # A slot fired from a named state plays that state's group's clip (a
        # hero locked in its alt form names its alt state).
        when = next((c.group for c in g.components if c.name == v.get("when")
                     and c.cls == "oCEntityCpntStateSettings"), None)
        if when:
            groups.insert(0, when)
        old = next((m.group(0).decode() for grp in groups for c in g.components
                    if c.group == grp and c.cls == "oCEntityCpntAnimaticSettings"
                    for m in [re.search(rb"Characters\\[^\x00\"]+?\.fbx", c.body)] if m), None)
        if old is None:
            raise KitError(f"kit {slot}: found no animation on this slot to swap")
        out[old] = new[-1]
    return out


def hero_clips(main: bytes) -> list[str]:
    """Every animation clip the hero's gameplay entity plays."""
    return sorted({m.decode() for m in re.findall(
        rb"Characters\\[^\x00\"]*?\\Animations\\[^\x00\"]+?\.fbx", main)})


# ---- projectiles of the hero's own ---------------------------------------------
#
# Some projectiles take their behaviour from the hero that fired them: Kintaro's
# axe reads its rebounds, timeout and reach from Kintaro, the Snow Queen's shard
# whether seeking (each hit refreshing its lifetime) is on. Fired by anyone else
# those reads find nothing. So such a projectile is fired as a COPY whose reads
# point at numbers in this hero (the same owner + template + value read the
# original does, aimed at this hero), each the original hero's own number
# unless the block's `reads` says otherwise.

#: Value parts to copy for a read's number, by type (none links anywhere).
_READ_DONORS = {"f32": "Lifetime Duration", "int": "Ignite Value",
                "bool": "Can Destroy Projectile Through"}


def read_label(getvalue: str) -> str:
    """``Owner Max Rebound Get Value`` -> ``Max Rebound``."""
    return re.sub(r"^Owner |\s*Get Value$", "", getvalue).strip()


def owner_reads(ent: str) -> list[dict]:
    """What projectile ``ent`` reads from its owner hero: ``{part, label, hero,
    type, default}`` per read, the default being that hero's own number."""
    from . import entity_check as CK
    raw = _read(ent)
    if raw is None:
        return []
    out = []
    for c in EG.parse(raw).components:
        if c.cls != "oCEntityCpntGetValueSettings":
            continue
        hero = next((x for x in c.literals
                     if x.startswith("Heroes\\") and x.endswith(".entity.ot")), None)
        if hero is None or not c.refs:
            continue
        src = CK._corpus_reader(hero)
        target = next((x for x in EG.parse(src).components if x.guid == c.refs[-1].guid),
                      None) if src else None
        kind, default = "f32", 0.0
        if target is not None:
            v = next((f.text for f in EF.fields(target) if f.name == "value"), "")
            m = re.match(r"^(f32|int|bool) (\S+)", v)
            if m:
                kind = m[1]
                default = (m[2] == "True") if kind == "bool" else (
                    int(m[2]) if kind == "int" else float(m[2]))
        out.append({"part": c.name, "label": read_label(c.name), "hero": hero,
                    "type": kind, "default": default, "own": target is not None})
    return out


def _pet_copy(ent: str, ctx: _Ctx) -> tuple[str, list[dict]]:
    """A shipped pet as the hero's own (``Hero_<id>_Pet<k>``). Piper's rat reads
    13 values of its owner, most of them Piper's own parts (max attacks, damage
    multiplier, alive pets); spawned by another hero those reads found nothing
    and no rat ever appeared. Each read of a part only that hero has reads a
    copy here holding her number; a read of a part every hero has (Hero_Common's
    AP Trait, Character_Common's AP) keeps its link, read from this hero."""
    from . import ally_summon as AS
    from . import entity_check as CK
    from . import entity_components as EC
    raw = CK._corpus_reader(ent)
    if raw is None or EC.parents(raw) != [AS.PET_MODEL]:
        raise KitError(f"kit pets: {ent} must inherit Hero_Pet_Model directly (copy the "
                       "pet itself, not a later version of it)")
    for c in ctx.copies:
        if c.source == ent and c.ref.endswith("_Pet.entity.ot"):
            return c.ref, []
    ref = f"Heroes\\{ctx.folder}\\Hero_{ctx.hid}_Pet.entity.ot"
    steps: list[dict] = []
    parts: dict[str, str | None] = {}
    for r in owner_reads(ent):
        if not r["own"]:
            parts[r["part"]] = None
            continue
        if r["label"] == "Attack Seed Position":
            # Where an attack order sends them: Piper stores her aim there on
            # the trait; here the hero's own position, stored again on every
            # order (_pets). A fixed copy would send them to the world origin.
            parts[r["part"]] = "Kit Pet Centre"
            continue
        part = f"Kit Pet Read {r['label']}"
        donor = _READ_DONORS[r["type"]]
        v = r["default"]
        v = bool(v) if r["type"] == "bool" else int(v) if r["type"] == "int" else v
        steps += [{"clone": [donor], "from": "Projectile_Model/Projectile_Model",
                   "rename": {donor: part}},
                  {"set": f"{part}.value", "value": v}]
        parts[r["part"]] = part
    ctx.copies.append(Copy(ent, ref, parts))
    return ref, steps


def _copy_for(ent: str, overrides: dict, steps: list[dict], ctx: _Ctx, slot: str, *,
              status_flags: tuple[str, ...] = ()) -> str:
    """The ref to fire for ``ent``: itself, or a copy of the hero's own when it
    reads its owner (its numbers added to ``steps`` as value parts) or activates
    ``Projectile_Model`` debuff flag slots."""
    reads = owner_reads(ent)
    if not reads and overrides:
        raise KitError(f"kit {slot}: {ent} reads nothing from its hero; drop `reads`")
    if not reads and not status_flags:
        return ent
    labels = {r["label"]: r for r in reads}
    bad = set(overrides) - set(labels)
    if bad:
        raise KitError(f"kit {slot}: {ent} reads {', '.join(labels)} from its hero, "
                       f"not {', '.join(sorted(bad))}")
    k = len(ctx.copies) + 1
    ref = f"Heroes\\{ctx.folder}\\Hero_{ctx.hid}_Kit{k}.entity.ot"
    parts = {}
    for r in reads:
        if not r.get("own", True) and r["label"] not in overrides:
            # A part every hero has (Character_Common's AP and Level Damage,
            # Hero_Common's AP Trait): read live from this hero, not frozen at
            # the donor's inline 0 (a copied Geppetto dummy hit for nothing).
            parts[r["part"]] = None
            continue
        part = f"Kit Copy {k} {r['label']}"
        donor = _READ_DONORS[r["type"]]
        v = overrides.get(r["label"], r["default"])
        if r["type"] == "bool":
            v = bool(v)
        elif r["type"] == "int":
            v = int(v)
        steps.extend([{"clone": [donor], "from": "Projectile_Model/Projectile_Model",
                       "rename": {donor: part}},
                      {"set": f"{part}.value", "value": v}])
        parts[r["part"]] = part
    ctx.copies.append(Copy(ent, ref, parts, flags=status_flags))
    return ref


#: How `pets` spawn: Sun Wukong's clone spawn (his ultimate's monkeys), whose
#: spread pos picks spots around the hero and runs the spawner per spot, a
#: plain value its count. (Piper's own spawner picks rat or rat king through a
#: selector and has no template to point at another creature.)
_WUKONG_SPAWN = {"Skill Ultimate 1 Special Monkey Spawner": "Kit Pet Spawner",
                 "Skill Ultimate 1 Special Monkey Spread Pos": "Kit Pet Spread Pos",
                 "Skill Ultimate 1 Special Monkey Pathfinding Profile":
                     "Kit Pet Pathfinding Profile",
                 "Special Monkey Random": "Kit Pet Random",
                 "Skill Ultimate 1 Special Monkey Nb": "Kit Pet Count",
                 # The spread's centre: the hero's own position (Character_Common's
                 # Self Entity Listener, which every hero inherits).
                 "Ultimate Ability 1 Direction Store": "Kit Pet Centre"}
_PIPER_ORDERS = {"PET_MASTER_ATTACK_MOVE_ORDER Event Sender": "Kit Pet Attack Order",
                 "PET_MASTER_RECALL_ORDER Event Sender": "Kit Pet Recall Order"}
#: The trait controller's switches a base reads from a condition, as plain
#: values: Scarlet's "Is Trait Ability Active Condition" (true only with her
#: talent "Skill Trait Active") feeds these three; their inline values are the
#: unlocked ones. Piper's whole set was tried first and froze every input after
#: one press: her trait is an aimed command (playtest 2026-11-03).
_TRAIT_UNLOCK = {"value_11": True, "value_12": False, "value_16": False}
_PIPER_HUD = {"HUD Trait Rats Amount": "Kit Pet HUD",
              "HUD Trait Rats Amount Frame": "Kit Pet HUD Frame",
              "HUD Trait Rats Amount Label": "Kit Pet HUD Alive Label",
              "HUD Trait Rats Amount Label_1": "Kit Pet HUD Max Label",
              "Alive Pets Entity Listener": "Kit Pet Alive Listener",
              # The listener's COUNT as a whole number, read live (a label linked
              # to the listener itself reads its position). Not her "Teleporting
              # Pets Count Store": a snapshot she fills only while they teleport,
              # so a label on it stayed at 0.
              "Trait Ability Alive Pets Operation": "Kit Pet Alive Count"}


_PET_KEYS = {"entity", "count", "button", "talent", "when", "counter", "appear",
             "spawn", "burst", "aggro", "lifetime", "burst_on_hit", "attack",
             "hold", "keep_ability", "attack_area", "attack_speed", "attack_debuffs",
             "attack_cooldown", "attack_reach", "attack_range", "attack_targets",
             "attack_combo", "attack_damage",
             "count_talents", "count_card", "look", "name", "upgrade", "base", "follow"}
#: `base`: "pet" follows the hero (Piper's rats); "ally" is a free summon
#: on Ally_Model that rises out of the ground (Sun Wukong's clone).
_PET_BASES = {"pet": "Heroes\\Hero_Pets\\Hero_Pet_Model.entity.ot",
              "ally": "Enemies\\NPC_Common\\Ally_Model.entity.ot"}


def _command_spawners(spec: dict) -> list[str]:
    """Only following allies take cursor commands. A talent can switch bases."""
    ally = spec.get("base") == "ally"
    if (spec.get("spawn", "start") != "start"
            or spec.get("button", "none" if ally else "trait") == "none"):
        return []
    targets = []
    if ally and spec.get("follow", True):
        targets.append("Kit Pet Spawner")
    upgrade = spec.get("upgrade")
    if (upgrade and upgrade.get("base", spec.get("base")) == "ally"
            and upgrade.get("follow", spec.get("follow", True))):
        targets.append("Kit Pet Spawner Upgrade")
    return targets


def _pets(spec, g: EG.EntityGraph, alt: tuple[str, ...], ctx: _Ctx,
          earlier: list[dict] = ()) -> list[dict]:
    """``pets = { entity = <enemy>, count = 1, button = "trait" }``: pets that
    follow the hero, Piper's way. The enemy is copied onto Hero_Pet_Model
    (follows its master, obeys PET_MASTER_* orders) with its attacks turned on
    enemies; ``count`` of them spawn around the hero when it starts (the select
    screen too, as Piper's rats). ``button``'s ability is replaced by the
    attack order, with no cooldown; leaving combat recalls them (Piper's
    recall: the order is held off while the hero fights).

    With ``talent = "<talent state>"`` it all waits for that talent: picking it
    spawns them, and while it is held the button sends the order on top of its
    own ability, with what the kit's slot block built for that button (a
    summon, a shot) switched off. ``when`` names the button's state, as in a
    slot block (a hero locked in another form)."""
    from . import ally_summon as AS
    if not isinstance(spec, dict) or not spec.get("entity"):
        raise KitError('kit pets = { entity = "<enemy>", count = 1, button = "trait" }')
    unknown = set(spec) - _PET_KEYS
    if unknown:
        raise KitError(f"kit pets has no {', '.join(sorted(unknown))}")
    count = spec.get("count", 1)
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 4:
        raise KitError("kit pets count is 1..4 (each one is a creature in co-op)")
    # "start": at the start of a run (Piper's); "button": one per press of the
    # button, with its own cooldown (a bomber wolf, playtest 2026-11-04).
    spawn = spec.get("spawn", "start")
    if spawn not in ("start", "button"):
        raise KitError(f"kit pets spawn = {spawn!r}: \"start\" or \"button\"")
    is_ally = spec.get("base", "pet") == "ally"
    default_button = "none" if (is_ally and spawn == "start") else "trait"
    button = spec.get("button", default_button)
    if button != "none" and button not in SLOTS:
        raise KitError(f"kit pets button = {button!r}: one of {', '.join(SLOTS)}")
    if button == "none" and (not is_ally or spawn != "start"):
        raise KitError('kit pets button = "none" needs base = "ally" and spawn = "start"')
    counter = spec.get("counter", "none" if (button == "none" or is_ally) else button)
    if counter != "none" and counter not in SLOTS:
        raise KitError(f"kit pets counter = {counter!r}: \"none\" or one of {', '.join(SLOTS)}")
    follow = spec.get("follow", is_ally)
    if not isinstance(follow, bool):
        raise KitError("kit pets follow is true or false")
    if is_ally and not follow and button != "none" and spawn == "start":
        raise KitError("kit pets: a move command needs follow = true")
    upgrade = spec.get("upgrade")
    if upgrade is not None:
        if not isinstance(upgrade, dict):
            raise KitError("kit pets upgrade = { ... } is a table of upgraded pet properties")
        if not spec.get("talent"):
            raise KitError("kit pets: upgrade needs a talent to switch on "
                           "(e.g. talent = \"Skill Secondary Can Hold\")")
        bad = set(upgrade) - (_PET_KEYS - {"count", "button", "talent", "when", "counter",
                                           "spawn", "hold", "keep_ability", "count_talents",
                                           "count_card", "upgrade"})
        if bad:
            raise KitError(f"kit pets upgrade has no {', '.join(sorted(bad))}")
    if spawn == "button" and spec.get("talent") and not upgrade:
        raise KitError("kit pets: spawn = \"button\" and a talent do not mix")
    for b in (spec.get("base", "pet"), (upgrade or {}).get("base", "pet")):
        if b not in _PET_BASES:
            raise KitError(f"kit pets base = {b!r}: \"pet\" or \"ally\"")
    commands = _command_spawners(spec)
    src = _entity_ref(spec["entity"])
    if _is_pet(src):
        # Already a pet (Piper's rat): her logic as shipped, in a copy of the
        # hero's own whose reads of Piper read this hero (see _pet_copy).
        if spec.get("base") == "ally":
            raise KitError("kit pets base = \"ally\": only an enemy copy can use Ally_Model")
        if spec.get("appear"):
            raise KitError("kit pets appear: only an enemy copy has a spawn clip to swap")
        if upgrade:
            raise KitError("kit pets upgrade: only an enemy copy can be upgraded")
        pet, pre = _pet_copy(src, ctx)
        pet_up = None
    else:
        pre = []
        # A bomber pet: it bursts when it dies, on its first bite too
        # (`burst_on_hit`, Pam's suicide wolves), or when `lifetime` runs out.
        pet = _summon_for(spec["entity"], ctx, "pets", base=_PET_BASES[spec.get("base", "pet")],
                          appear=spec.get("appear"), burst=spec.get("burst"),
                          lifetime=spec.get("lifetime"),
                          on_hit=bool(spec.get("burst_on_hit")), attack=spec.get("attack"),
                          tuning=_attack_tuning_of(spec, "pets"), look=spec.get("look"),
                          name=spec.get("name"), follow=is_ally and follow,
                          command="Kit Pet Spawner" in commands)
        if upgrade:
            base_spec = (
                {k: v for k, v in spec.items() if not k.startswith("attack_")}
                if upgrade.get("attack") and upgrade.get("attack") != spec.get("attack")
                else spec
            )
            up_spec = {**base_spec, **upgrade}
            up_ally = up_spec.get("base", "pet") == "ally"
            up_follow = up_spec.get("follow", up_ally)
            if not isinstance(up_follow, bool):
                raise KitError("kit pets upgrade follow is true or false")
            pet_up = _summon_for(up_spec["entity"], ctx, "pets",
                                 base=_PET_BASES[up_spec.get("base", "pet")],
                                 appear=up_spec.get("appear"), burst=up_spec.get("burst"),
                                 lifetime=up_spec.get("lifetime"),
                                 on_hit=bool(up_spec.get("burst_on_hit")),
                                 attack=up_spec.get("attack"),
                                 tuning=_attack_tuning_of(up_spec, "pets"),
                                 look=dict(up_spec["look"]) if up_spec.get("look") else None,
                                 name=up_spec.get("name"),
                                 follow=up_ally and up_follow,
                                 command="Kit Pet Spawner Upgrade" in commands)
        else:
            pet_up = None

    steps: list[dict] = [
        *pre,
        {"clone": list(_WUKONG_SPAWN), "from": "SunWukong", "rename": dict(_WUKONG_SPAWN)},
        {"set": "Kit Pet Spawner.template[1]", "value": pet},
        {"set": "Kit Pet Count.value", "value": count}]
    if upgrade and pet_up:
        steps += [
            {"clone": ["Kit Pet Spawner", "Kit Pet Spread Pos"],
             "rename": {"Kit Pet Spawner": "Kit Pet Spawner Upgrade",
                        "Kit Pet Spread Pos": "Kit Pet Spread Pos Upgrade"}},
            {"set": "Kit Pet Spawner Upgrade.template[1]", "value": pet_up},
            {"clone": ["Teleport Out From Deathdoor Or Regular Tester"], "from": "Hero_Common",
             "rename": {"Teleport Out From Deathdoor Or Regular Tester": "Kit Pet Upgrade Tester"}},
            {"link": "Kit Pet Upgrade Tester.test", "to": str(spec["talent"])},
            {"link": "Kit Pet Upgrade Tester.on_true", "to": "Kit Pet Spread Pos Upgrade"},
            {"link": "Kit Pet Upgrade Tester.on_false", "to": "Kit Pet Spread Pos"},
        ]
    steps += _pet_count_talents(spec, g)
    if upgrade and pet_up:
        steps.append({"link": "Kit Pet Spread Pos Upgrade.value_2", "to": "Kit Pet Count Total"})
    talent = spec.get("talent")
    states = {c.name for c in g.components if c.cls == "oCEntityCpntStateSettings"}
    if talent is not None and talent not in states:
        raise KitError(f"kit pets talent = {talent!r} is not a state of this hero "
                       "(a talent's state is its skill controller's, e.g. "
                       "\"Skill Secondary Ignite\")")
    # At the start of a run, or once the talent is picked: the spread pos
    # spawns them. Not in the select screen: the preview copy runs Initialize
    # too, and an enemy body there (no preview behaviour, as Piper's rats
    # have) fell through the floor. Hero_Common's "in a run" tester gates it,
    # as it gates the alt-form lock.
    trigger = _trigger(button, {"when": spec.get("when")}, g, alt) if button != "none" else None
    start = trigger if spawn == "button" else talent
    if start is None:
        start = "Kit Pet Spawn"
        empty = _empty_event(g)
        # In a run only (Hero_Common's tester, as the wolf lock uses: it fires
        # at Initialize, outside the select screen's preview), then a timer:
        # at Initialize the hero does not stand in the world yet. A tester
        # tests once, when it is switched on; Piper's "Behaviour Default" gate
        # was still false then and never passed, so nothing ever reached the
        # spawner (probe + Ghidra, 2026-11-03: activation queues the spawner,
        # FUN_14072e460, and SpawnOne was never called for it).
        timer = _timer_donor(g)
        steps += [_trigger_step(empty, start),
                  {"clone": ["Activate Hero Controller Tester"], "from": "Hero_Common",
                   "rename": {"Activate Hero Controller Tester": "Kit Pet In Run Tester"}},
                  _clone_timer(timer, "Kit Pet Start Timer"),
                  {"set": "Kit Pet Start Timer.duration", "value": 3.0},
                  {"link": "Kit Pet Start Timer.on_tick", "to": ""},
                  {"link": "Kit Pet Start Timer.on_end", "to": start},
                  {"link": "Kit Pet Start Timer.state", "to": ""},
                  # A tester's on_true is a state: one that starts the timer.
                  _trigger_step(empty, "Kit Pet Start"),
                  {"add_link": "Kit Pet Start.activates", "to": "Kit Pet Start Timer"},
                  {"link": "Kit Pet In Run Tester.on_true", "to": "Kit Pet Start"}]
        comp_names = {c.name for c in g.components}
        if "Child Event Initialize" in comp_names:
            init_event = "Child Event Initialize"
        else:
            init_event = "Child Event Initialize Hero Common"
            if init_event not in comp_names:
                steps.append({"override": init_event, "from": "Hero_Common"})
        steps.append({"add_link": f"{init_event}.activates", "to": "Kit Pet In Run Tester"})
    spawn_target = "Kit Pet Upgrade Tester" if (upgrade and pet_up) else "Kit Pet Spread Pos"
    steps += [{"add_link": f"{start}.activates", "to": "Kit Pet Centre"},
              {"add_link": f"{start}.activates", "to": "Kit Pet Random"},
              {"add_link": f"{start}.activates", "to": spawn_target}]
    # (The spread runs the spawner once per spot itself; switching the spawner
    # on as well spawned a second pet, playtest 2026-11-03.)

    if commands:
        steps += [{"event": "Kit Pet Command"},
                  {"add_link": f"{trigger}.activates", "to": "Kit Pet Command"}]
    spawners = [] if is_ally else ["Kit Pet Spawner"]
    if upgrade and pet_up and not up_ally:
        spawners.append("Kit Pet Spawner Upgrade")
    if spawners and trigger is not None:
        steps += [{"clone": list(_PIPER_ORDERS), "from": "Piper", "rename": dict(_PIPER_ORDERS)},
                  # Piper's orders go to what HER two pet spawners spawned (each
                  # sender's targets = Spawned Entity Collectors naming them); left
                  # so, every press reached nobody (corpus, 2026-11-03).
                  {"retarget_targets": "Kit Pet Attack Order.targets", "to": spawners},
                  {"retarget_targets": "Kit Pet Recall Order.targets", "to": spawners},
                  # Where the order sends them (a copied pet reads it): stored first.
                  {"add_link": f"{trigger}.activates", "to": "Kit Pet Centre"},
                  {"add_link": f"{trigger}.activates", "to": "Kit Pet Attack Order"}]
        if talent is not None and not upgrade:
            # The button keeps its ability (and its own end); what the slot block
            # added to it (Pam's summon) runs only until the talent is picked:
            # each press restarts a tester of the talent's state (off, then on: a
            # tester tests when switched on), and only its false side runs them.
            # Without the talent the order goes to no pet, which does nothing.
            # (This once sat in the talent's On Exit Activate list, then named
            # disables_while_active?, which never ran while the talent was owned.)
            built = [s["to"] for s in earlier if s.get("add_link") == f"{trigger}.activates"]
            gate, press = "Kit Pet Summon Gate", "Kit Pet Summon Press"
            steps += [{"clone": ["Teleport Out From Deathdoor Or Regular Tester"],
                       "from": "Hero_Common",
                       "rename": {"Teleport Out From Deathdoor Or Regular Tester": gate}},
                      {"link": f"{gate}.test", "to": str(talent)},
                      {"link": f"{gate}.on_true", "to": ""},
                      _trigger_step(_empty_event(g), press),
                      {"link": f"{gate}.on_false", "to": press},
                      {"add_link": f"{trigger}.on_enter_deactivate", "to": gate},
                      {"add_link": f"{trigger}.activates", "to": gate}]
            for b in built:
                steps += [{"remove_link": f"{trigger}.activates", "to": b},
                          {"add_link": f"{press}.activates", "to": b}]
        elif spec.get("keep_ability"):
            # Caller keeps the button's authored ability (clip, end timer, moving
            # split) instead of stripping it for a bare Kit Pet Order Timer.
            pass
        else:
            # `hold`: how long the button's state lasts (what it holds while
            # active runs that long: a howl's upper/lower body split).
            hold = spec.get("hold", 0.2)
            if isinstance(hold, bool) or not isinstance(hold, (int, float)) or hold <= 0:
                raise KitError(f"kit pets hold is seconds, got {hold!r}")
            steps += _take_button(trigger, button, g, earlier, no_cooldown=spawn != "button",
                                  hold=float(hold))
        combat, recall = _recall(g)
        steps += recall
        if spec.get("aggro"):
            # Into the fight on its own: entering combat (the hero's "is in
            # combat", whose hold is also what lets Piper's recall wait for a
            # fight's end) sends the attack order around the hero, as a press of
            # the button does. The pet's own wider detection (_summon_end) does
            # the rest, as Piper's rats engage while following.
            steps += [{"add_link": f"{combat}.activates", "to": "Kit Pet Centre"},
                      {"add_link": f"{combat}.activates", "to": "Kit Pet Attack Order"}]
            # And again every 1.5 s while the fight lasts: one order at its start
            # left a pet spawned later, or done with its target, following and
            # never fighting again (playtest 2026-11-04).
            timer = _timer_donor(g)
            empty = _empty_event(g)
            steps += [_trigger_step(empty, "Kit Pet Aggro"),
                      {"add_link": "Kit Pet Aggro.activates", "to": "Kit Pet Centre"},
                      {"add_link": "Kit Pet Aggro.activates", "to": "Kit Pet Attack Order"},
                      _clone_timer(timer, "Kit Pet Aggro Timer"),
                      {"set": "Kit Pet Aggro Timer.duration", "value": 1.5},
                      {"set": "Kit Pet Aggro Timer.count", "value": 100000},
                      {"link": "Kit Pet Aggro Timer.on_tick", "to": "Kit Pet Aggro"},
                      {"link": "Kit Pet Aggro Timer.on_end", "to": ""},
                      {"link": "Kit Pet Aggro Timer.state", "to": ""},
                      {"add_link": f"{combat}.while_active", "to": "Kit Pet Aggro Timer"}]
    elif button != "none":
        if not spec.get("keep_ability"):
            hold = spec.get("hold", 0.2)
            if isinstance(hold, bool) or not isinstance(hold, (int, float)) or hold <= 0:
                raise KitError(f"kit pets hold is seconds, got {hold!r}")
            steps += _take_button(trigger, button, g, earlier,
                                  no_cooldown=spawn != "button", hold=float(hold))
    if counter != "none":
        steps += _counter(g, start)
        # Count again on every order too (one may have died since).
        if trigger is not None:
            steps.append({"add_link": f"{trigger}.activates", "to": "Kit Pet Recount"})
        # Over that button's icon (Piper's sits on her trait).
        word = SLOTS[counter][0].removesuffix(" 1").removesuffix(" 2")
        steps.append({"set": "Kit Pet HUD.obj_6[0]", "value": f"{word}_Layout_Top"})
    return steps


def finish_orders(main: bytes, scope: str, kit: dict) -> bytes:
    """Write the sender once both the regular and upgraded spawners exist."""
    from . import companion
    from .entity_graph_edit import EntityFile
    spawners = _command_spawners(kit.get("pets") or {})
    if not spawners:
        return main
    ef = EntityFile(main, scope)
    companion.add_order(ef, "Kit Pet Command", spawners)
    return ef.to_bytes()


def _take_button(trigger: str, button: str, g: EG.EntityGraph,
                 earlier: list[dict] = (), *, tag: str = "Kit Pet Order",
                 no_cooldown: bool = True, hold: float = 0.2) -> list[dict]:
    """The button's own ability out, for what the kit puts on it (the pet
    order, or a slot block's timeline on the trait). Each link goes by name,
    past any a slot block already cut (``earlier``): by index, the extra
    removals took the order with them. ``no_cooldown``: the pet order's, as
    Piper's; a summon keeps the base's (Scarlet's charge-based trait at 0
    never came back after one press, playtest 2026-11-03)."""
    steps: list[dict] = []
    t = next(c for c in g.components if c.name == trigger)
    for f in EF.fields(t):
        if f.kind == "ref[]":
            gone = {s.get("to") for s in earlier
                    if s.get("remove_link") == f"{trigger}.{f.name}"}
            for it in f.items:
                name = it.text.rstrip().rsplit("\\", 1)[-1].removesuffix('""')
                if name not in gone:
                    steps.append({"remove_link": f"{trigger}.{f.name}", "to": name})
    # The cleared lists held what ENDED the state (Scarlet: the transform clip,
    # whose end event deactivates it; Piper: her trait clip). A state that never
    # ends keeps its ability in use, so the button stayed locked after the
    # first press. A short timer ends it instead.
    timer = _timer_donor(g)
    empty = _empty_event(g)
    end, tm = f"{tag} End", f"{tag} Timer"
    steps += [_trigger_step(empty, end),
              {"add_link": f"{end}.on_enter_deactivate", "to": trigger},
              _clone_timer(timer, tm),
              {"set": f"{tm}.duration", "value": hold},
              {"link": f"{tm}.on_tick", "to": ""},
              {"link": f"{tm}.on_end", "to": end},
              {"link": f"{tm}.state", "to": ""},
              {"add_link": f"{trigger}.activates", "to": tm}]
    ctrl = next((c for c in g.components if c.cls == "oCDtEntityCpntAbilityControllerSettings"
                 and any(r.path.rstrip().endswith("\\" + trigger) for r in c.refs)), None)
    if ctrl is not None:
        if no_cooldown:
            steps.append({"set": f"{ctrl.name}.value_4", "value": 0.0})
        if button == "trait":
            # Usable without a talent. Scarlet's reads "Is Trait Ability Active
            # Condition" into three of these: true only while her talent "Skill
            # Trait Active" is held (manual transforming is a talent of hers),
            # so without it the trait stayed locked (corpus, 2026-11-03).
            switches = _TRAIT_UNLOCK.copy()
            if no_cooldown:
                # Orders have no recharge timer (value_16). Spending the
                # last charge would leave Trait unusable after one press.
                switches["value_11"] = False
            for fld, v in switches.items():
                steps.append({"set": f"{ctrl.name}.{fld}", "value": v})
    return steps


def _recall(g: EG.EntityGraph) -> tuple[str, list[dict]]:
    """The hero's "in combat" state and the steps that recall the pets once a
    fight ends."""
    steps: list[dict] = []
    # Recall once a fight ends: Piper's "is in combat" holds the order off.
    # Heroes override it already (Scarlet and Piper as "Child State Is In
    # Combat"); a hero that does not gets its own override.
    combat = next((c.name for c in g.components if c.override is not None
                   and c.override.path.rstrip().endswith("\\Child State Can Fight")), None)
    if combat is None:
        combat = "Child State Can Fight"
        steps.append({"override": combat, "from": "Character_Common/Character_Common"})
    steps.append({"add_link": f"{combat}.on_exit_activate", "to": "Kit Pet Recall Order"})
    return combat, steps


#: A count a talent raises, the game's way: Geppetto's "Max Controllable
#: Dummies" selector (4 while his Extra Charge talent is held, else 3) and
#: Piper's "More Controllable Pets" count (her talent's amount + the default;
#: operation 0 = add).
_TALENT_COUNT = ("Geppetto", "Trait Ability Max Controllable Dummies Selector")
_COUNT_ADD = ("Piper", "Skill Trait More Controllable Pets Count Operation")


def _pet_count_talents(spec: dict, g: EG.EntityGraph) -> list[dict]:
    """``count_talents = { "<talent state>" = n }``: while a talent's state is
    held, each press calls ``n`` more pets (they stack). ``count_card =
    "<String Format>"``: that card's ``{0}`` shows the count as it stands.

    "Kit Pet Count Total" is what the spread and the HUD read: the base count
    alone, or a chain of adds, one per talent, of a selector giving ``n``
    while its talent is held and 0 otherwise."""
    talents = spec.get("count_talents") or {}
    if not isinstance(talents, dict):
        raise KitError('kit pets count_talents = { "<talent state>" = <pets it adds> }')
    states = {c.name for c in g.components if c.cls == "oCEntityCpntStateSettings"}
    steps: list[dict] = []
    total = "Kit Pet Count"
    sel_src, sel = _TALENT_COUNT
    add_src, add = _COUNT_ADD
    for k, (state, n) in enumerate(talents.items(), 1):
        if state not in states:
            raise KitError(f"kit pets count_talents: the hero has no state {state!r}")
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 4:
            raise KitError(f"kit pets count_talents: {state!r} adds 1..4 pets, got {n!r}")
        s_k, o_k = f"Kit Pet Talent Count {k}", f"Kit Pet Count Add {k}"
        steps += [{"clone": [sel], "from": sel_src, "rename": {sel: s_k}},
                  {"link": f"{s_k}.entries[0][0]", "to": state},
                  {"set": f"{s_k}.entries[0][1]", "value": n},
                  {"set": f"{s_k}.entries[1][1]", "value": 0},
                  {"clone": [add], "from": add_src, "rename": {add: o_k}},
                  {"link": f"{o_k}.a", "to": s_k},
                  {"link": f"{o_k}.b", "to": total}]
        total = o_k
    # One name for whatever the count is now (a talent-less total is the base).
    steps += [{"clone": ["Kit Pet Count"], "rename": {"Kit Pet Count": "Kit Pet Zero Count"}},
              {"set": "Kit Pet Zero Count.value", "value": 0},
              {"clone": [add], "from": add_src, "rename": {add: "Kit Pet Count Total"}},
              {"link": "Kit Pet Count Total.a", "to": total},
              {"link": "Kit Pet Count Total.b", "to": "Kit Pet Zero Count"},
              {"link": "Kit Pet Spread Pos.value_2", "to": "Kit Pet Count Total"}]
    card = spec.get("count_card")
    if card is not None:
        part, _, slot = str(card).partition("[")
        n = int(slot.rstrip("]")) if slot else 0
        fmt = next((c for c in g.components if c.name == part), None)
        if fmt is None or fmt.cls != "oCEntityCpntStringFormatValueSettings":
            raise KitError(f"kit pets count_card: {part!r} is not one of the hero's String "
                           "Formats (a card's text and its {N} numbers)")
        steps.append({"link": f"{part}.obj_4[{n}]", "to": "Kit Pet Count Total"})
    return steps


def _counter(g: EG.EntityGraph, start: str) -> list[dict]:
    steps: list[dict] = []
    # The counter over the trait icon, Piper's "alive / max": her HUD panel,
    # frame and two labels, the alive one reading a copy of her pet listener
    # (an inline filter, no link into her own parts), the max one the count.
    steps += [{"clone": list(_PIPER_HUD), "from": "Piper", "rename": dict(_PIPER_HUD)},
              {"link": "Kit Pet HUD Alive Label.value_23", "to": "Kit Pet Alive Count"},
              {"link": "Kit Pet HUD Max Label.value_23", "to": "Kit Pet Count Total"},
              {"add_link": f"{start}.activates", "to": "Kit Pet Alive Listener"}]
    # The listener counts when it is switched on, and the pets come a few
    # frames after the spawn starts: Piper switches hers off and on again
    # after every spawn. So does this, 0.5 s after the start.
    timer = _timer_donor(g)
    empty = _empty_event(g)
    steps += [_trigger_step(empty, "Kit Pet Recount"),
              {"add_link": "Kit Pet Recount.on_enter_deactivate", "to": "Kit Pet Alive Listener"},
              {"add_link": "Kit Pet Recount.activates", "to": "Kit Pet Alive Listener"},
              _clone_timer(timer, "Kit Pet Recount Timer"),
              {"set": "Kit Pet Recount Timer.duration", "value": 0.5},
              {"link": "Kit Pet Recount Timer.on_tick", "to": ""},
              {"link": "Kit Pet Recount Timer.on_end", "to": "Kit Pet Recount"},
              {"link": "Kit Pet Recount Timer.state", "to": ""},
              {"add_link": f"{start}.activates", "to": "Kit Pet Recount Timer"}]
    return steps


def _summon_for(enemy, ctx: _Ctx, slot: str, base: str | None = None, *,
                lifetime=None, burst=None, on_hit: bool = False, appear=None,
                attack=None, tuning: tuple = _NO_TUNING, look=None,
                name: str | None = None, follow: bool = False, command: bool = False) -> str:
    """The ref to spawn for ``summon = <enemy>``: an ally copy of it in the
    hero's folder (its model layer and the variant, see ally_summon.build).
    One copy per enemy and end, however many blocks summon it.

    ``lifetime`` (seconds): it dies on its own then, as Sun Wukong's clone.
    ``burst`` (an entity): spawned where it dies, however it dies (killed or
    run out), e.g. the hero's bleed bomb. ``on_hit``: its first attack ends it
    there (a suicide wolf: it bursts on the enemy, not where its time ran out).
    ``appear`` (one of the enemy's clips): played as it appears instead of its
    own spawn clip (a wolf's climbs out of the ground). It must END: its end is
    what finishes the spawn (Character_Common's appearance clip ends the
    state), so a looping clip would keep it there."""
    from . import ally_summon as AS
    if lifetime is not None and (isinstance(lifetime, bool)
                                 or not isinstance(lifetime, (int, float)) or lifetime <= 0):
        raise KitError(f"kit {slot}: lifetime is a number of seconds, got {lifetime!r}")
    if burst is not None and not (isinstance(burst, str) and burst):
        raise KitError(f"kit {slot}: burst is an entity path, got {burst!r}")
    src = _entity_ref(enemy)
    if on_hit and not burst:
        raise KitError(f"kit {slot}: burst_on_hit needs a burst to spawn")
    if tuning != _NO_TUNING and not attack:
        raise KitError(f"kit {slot}: attack_area/reach/speed/debuffs/cooldown tune the attack "
                       "named by `attack`; name one")
    if look is not None:
        if not isinstance(look, dict) or not look.get("model") and not any(
                look.get(k) for k in ("albedo", "mra", "normal")):
            raise KitError(f"kit {slot}: look = {{ model = \"x.glb\", albedo = \"x.png\" }}")
        unknown = set(look) - {"model", "albedo", "mra", "normal", "transform"}
        if unknown:
            raise KitError(f"kit {slot}: look has no {', '.join(sorted(unknown))}")
    looks = tuple(sorted((k, repr(v)) for k, v in (look or {}).items()))
    end = (lifetime, _entity_ref(burst) if burst else None, on_hit,
           appear, attack, tuning, looks, name, follow, command)
    for c in ctx.copies:
        if (c.data is not None and c.source == src and c.base == (base or None)
                and c.end == end):
            return c.ref
    if name:
        # a file name: no path characters, and one copy per name
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,47}", name):
            raise KitError(f"kit {slot}: name is letters, digits and _, got {name!r}")
        stem = f"Heroes\\{ctx.folder}\\Hero_{ctx.hid}_{name}"
        if any(c.ref == stem + ".entity.ot" for c in ctx.copies):
            raise KitError(f"kit {slot}: two different summons are both named {name!r}")
    else:
        k = len({c.ref.removesuffix(".entity.ot").removesuffix("_Model")
                 for c in ctx.copies}) + 1
        stem = f"Heroes\\{ctx.folder}\\Hero_{ctx.hid}_Summon{k}"
    variant_ref, model_ref = stem + ".entity.ot", stem + "_Model.entity.ot"
    try:
        out = AS.build(src, model_ref, variant_ref, f"{ctx.hid}:summon:{src}:{end}",
                       base=base or AS.ALLY_MODEL)
    except AS.SummonError as e:
        raise KitError(f"kit {slot}: summon {enemy}: {e}") from None
    out = _summon_end(out, model_ref, variant_ref, lifetime, end[1], slot,
                      pet=base == AS.PET_MODEL, on_hit=on_hit, follow=follow, command=command)
    if appear:
        out = _appear(out, model_ref, str(appear), slot)
    if attack:
        out = _attack(out, model_ref, variant_ref, str(attack), slot)
        out = _tune_attack(out, model_ref, str(attack), tuning, slot)
        if tuning[5] is not None:
            out = _attack_range(out, model_ref, variant_ref, tuning[5], slot)
    from . import entity_components as EC
    model_src = next(p for p in EC.parents(AS._read(src)) if p != AS.ENEMY_MODEL)
    reads = {"Kit Owner Seed Position": "Kit Pet Centre"} if base == AS.PET_MODEL else {}
    ctx.copies.append(Copy(model_src, model_ref, reads, out[model_ref], base, end, look=look))
    ctx.copies.append(Copy(src, variant_ref, {}, out[variant_ref], base, end, look=look))
    return variant_ref


def _pet_speed(out: dict[str, bytes], model_ref: str, variant_ref: str) -> list[dict]:
    """A pet keeps up with its master: Hero_Pet_Model's "Move Locomotion
    Speed" reads the owner's run speed. An enemy's own override of that part
    (a dire wolf's fixed 4 and 4.6, lower in the chain) replaced it, so the
    copy trailed behind; each such override reads the owner again instead."""
    from . import ally_summon as AS
    from . import entity_check as CK
    pet_model = AS.PET_MODEL.replace("\\", "/").removesuffix(".entity.ot")
    pet = EG.parse(CK._corpus_reader(AS.PET_MODEL)).components
    speed = next(c.override.guid for c in pet if c.name == "Move Locomotion Speed")
    read = "Owner Move Locomotion Max Speed Get Value"
    steps: list[dict] = []
    for k, ref in enumerate((model_ref, variant_ref)):
        stem = ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
        for c in EG.parse(out[ref]).components:
            if c.override is not None and c.override.guid == speed:
                mine = f"Kit Owner Run Speed {k + 1}"
                steps += [{"clone": [read], "from": pet_model, "rename": {read: mine},
                           "entity": stem},
                          {"link": f"{c.name}.value", "to": mine, "entity": stem}]
    # Steering as Piper's rats: re-path every 0.1 s (NPC_Common: 0.5) and turn
    # at 10 pi rad/s (a wolf: 4 pi), or it swings wide and trails its master.
    # A wolf's night run speed (a fixed 6) reads the owner's too.
    m_stem = model_ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
    names = {c.name for c in EG.parse(out[model_ref]).components}
    npc = "Enemies/NPC_Common/NPC_Common"
    for part, value in (("Move Steering Path Update Period", 0.1),
                        ("Move Locomotion Look At Max Rotation Speed Value", 31.4159)):
        if part not in names:
            steps.append({"override": part, "from": npc, "entity": m_stem})
        steps.append({"set": f"{part}.value", "value": value, "entity": m_stem})
    # A wolf's night and strafe speeds (fixed 6 and 2: it circles its target
    # at a walk) read the owner's too, or it trailed behind (playtest).
    for k, extra in enumerate(("Move Night Locomotion Max Speed",
                               "Move Strafe Locomotion Max Speed")):
        if extra in names:
            mine = f"Kit Owner Run Speed Extra {k + 1}"
            steps += [{"clone": [read], "from": pet_model, "rename": {read: mine},
                       "entity": m_stem},
                      {"link": f"{extra}.value", "to": mine, "entity": m_stem}]
    return steps


def _attack(out: dict[str, bytes], model_ref: str, variant_ref: str, attack: str,
            slot: str) -> dict[str, bytes]:
    """The enemy fights with its ``attack`` (``"Bite"``): the variant's fighting
    selector picks its attack by an entry (a state and its condition, the
    dire wolf's "Attack Double Slash", its claw); that entry now names
    "State Attack <attack>" and "Attack <attack> Condition" of the model."""
    from .entity_graph_edit import EntityFile, kind_label
    model = EG.parse(out[model_ref])
    by = {c.name: c for c in model.components}
    m_stem = model_ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
    state, cond = by.get(f"State Attack {attack}"), by.get(f"Attack {attack} Condition")
    if state is None or cond is None:
        have = sorted(c.name[len("State Attack "):] for c in model.components
                      if c.name.startswith("State Attack "))
        raise KitError(f"kit {slot}: attack {attack!r}: this enemy's attacks are "
                       f"{', '.join(have)}")
    v_stem = variant_ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
    ef = EntityFile(out[variant_ref], v_stem)
    sel = next((c for c in ef.graph().components if c.name == "Bhv Fighting State Selector"),
               None)
    if sel is None:
        raise KitError(f"kit {slot}: attack: this enemy has no fighting selector of its own")
    old = next((r for r in sel.refs if r.path.rstrip().startswith("[State]")
                and "\\State Attack " in r.path), None)
    if old is None:
        raise KitError(f"kit {slot}: attack: its fighting selector names no attack")
    old_name = old.path.rstrip().rstrip('"').rsplit("State Attack ", 1)[-1]
    old_cond = next((r for r in sel.refs
                     if r.path.rstrip().rstrip('"').endswith(f"Attack {old_name} Condition")), None)
    for o, new in ((old, state), (old_cond, cond)):
        if o is None or o.guid == new.guid:
            continue
        label = (f"[{kind_label(new.cls)}] {m_stem}\\" + (f"{new.group}\\" if new.group else "")
                 + new.name)
        ef.retarget_external(sel.name, o.guid, new.guid, label)
    return {**out, variant_ref: ef.to_bytes()}


def _attack_tuning_of(block: dict, slot: str) -> tuple:
    """``(area, speed, debuffs, cooldown, reach)`` of a summon block:
    ``attack_area`` (x the width of its hit cone), ``attack_reach`` (x the
    radius its hit shape reads), ``attack_speed`` (x its clips' play speed),
    ``attack_debuffs = false`` (its hit applies none of its statuses),
    ``attack_cooldown`` (seconds before it tries that attack again)."""
    out = []
    for key, hi in (("attack_area", 10.0), ("attack_speed", 5.0)):
        v = block.get(key)
        if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))
                              or not 0 < v <= hi):
            raise KitError(f"kit {slot}: {key} is a multiplier above 0, up to {hi:g}; got {v!r}")
        out.append(None if v is None else float(v))
    d = block.get("attack_debuffs", True)
    if not isinstance(d, bool):
        raise KitError(f"kit {slot}: attack_debuffs is true or false, got {d!r}")
    cd = block.get("attack_cooldown")
    if cd is not None and (isinstance(cd, bool) or not isinstance(cd, (int, float))
                           or not 0 <= cd <= 60):
        raise KitError(f"kit {slot}: attack_cooldown is seconds 0 to 60; got {cd!r}")
    reach = block.get("attack_reach")
    if reach is not None and (isinstance(reach, bool) or not isinstance(reach, (int, float))
                              or not 0 < reach <= 10):
        raise KitError(f"kit {slot}: attack_reach is a multiplier above 0, up to 10; got {reach!r}")
    rng = block.get("attack_range")
    if rng is not None and (isinstance(rng, bool) or not isinstance(rng, (int, float))
                            or not 0.5 <= rng <= 20):
        raise KitError(f"kit {slot}: attack_range is metres, 0.5 to 20; got {rng!r}")
    tg = block.get("attack_targets")
    if tg is not None and (isinstance(tg, bool) or not isinstance(tg, int) or not 0 <= tg <= 20):
        raise KitError(f"kit {slot}: attack_targets is how many it hits, 0 = all; got {tg!r}")
    combo = block.get("attack_combo", True)
    if not isinstance(combo, bool):
        raise KitError(f"kit {slot}: attack_combo is true or false, got {combo!r}")
    dmg = block.get("attack_damage")
    if dmg is not None and (isinstance(dmg, bool) or not isinstance(dmg, (int, float))
                            or not 0 < dmg <= 10000):
        raise KitError(f"kit {slot}: attack_damage is level-1 damage above 0; got {dmg!r}")
    return (*out, d, None if cd is None else float(cd), None if reach is None else float(reach),
            None if rng is None else float(rng), tg, combo, None if dmg is None else float(dmg))


def _cone_angle(p: bytearray, names: list[str]) -> int:
    """Offset of the f32 cone angle (full width, radians) in an in-cone
    traverser's payload: its LAST number slot, a literal (the wolf's Bite:
    0.5236, pi/6; shipped literals run 0.44 .. 2 pi). Fails
    closed (-1) on anything else."""
    from .entity_graph_edit import _B
    vp = _B + struct.pack("<I", names.index("oCEntityCpntValuePicker"))
    un = _B + struct.pack("<I", names.index("oCEntityValueUnion"))
    a = p.rfind(vp)
    u = p.find(un, a) if a >= 0 else -1
    if a < 0 or u < 0 or p[a + 8] != 0 or struct.unpack_from("<I", p, u + 8)[0] != 0:
        return -1
    v = struct.unpack_from("<f", p, u + 16)[0]
    return u + 16 if 0 < v <= 2 * math.pi else -1


def _tune_attack(out: dict[str, bytes], model_ref: str, attack: str, tuning: tuple,
                 slot: str) -> dict[str, bytes]:
    """Enemy attacks are timed against heroes standing still; on our side the
    target moves (Pam, 2026-11-05). On the copy's "Attack <attack>" group:

    * area: the attack's HIT shape (Gpn Target Attack -> its computer -> its
      traverser) covers ``area`` x the ground. A cone grows its ANGLE (its full
      width in radians, the Bite's pi/6 = 30 deg; shipped cones run up to 2 pi),
      capped at 2 pi. Any other shape grows its "...Radius" values by
      sqrt(area).
    * reach: those "...Radius" values times ``reach`` (a cone's too). The
      Bite's cone starts 2.5 m BEHIND the wolf, so its 4.6 m ends ~2 m ahead:
      enough for a hero it lunged at, short of a big enemy. x2 made it land
      (Pam's playtest); x4 reached behind the target; only widening the cone
      (reach x1) landed nothing at all.
    Neither moves the distance the enemy decides to attack from (NPC_Common's
    Fighting Seek Attack Distances).
    * speed: each animatic's play speed (value_9, the field a hero's
      Basic Attack Speed drives; its timeline's events scale with it).
    * debuffs off: each of the attack's damage debuffs gets its "is it on"
      slot (its first number) as a literal false. Removing the entry instead
      would orphan its sub-object; the list keeps its shape.
    * cooldown: "Attack <attack> Cooldown" lasts that long (every entry of the
      selector it reads), and the wait between ANY two attacks is no longer.
      A bite at something that cannot be hit yet (a treant rising from the
      ground) lands nothing; it tries again soon instead (Pam)."""
    area, speed, debuffs, cooldown, reach, _range, targets, combo, damage = tuning
    if tuning == _NO_TUNING:
        return out
    from .entity_graph_edit import EntityEditError, EntityFile
    m_stem = model_ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
    ef = EntityFile(out[model_ref], m_stem)
    group = f"Attack {attack}"
    comps = [c for c in ef.graph().components if c.group == group]
    # Stripped: shipped names can end in a space ("... Best One Computer ").
    by = {c.name.strip(): c for c in ef.graph().components}
    names = [x.name for x in ef.cf.classes]

    def ref_name(c, fld: str) -> str | None:
        f = EF.named(c, fld)
        t = (f.text if f else "").split(" <- ")[-1].strip() if f and "<-" in f.text else ""
        return t.rsplit("\\", 1)[-1].strip() if t else None

    if area is not None or reach is not None:
        # Radius name -> factor: a cone's grows by reach only (its angle takes
        # the area); any other shape's by reach x sqrt(area).
        grow: dict[str, float] = {}
        cones = 0
        for ta in (c for c in comps if c.cls == "oCEntityCpntGpnTargetAttackSettings"):
            comp = by.get(ref_name(ta, "ref_2") or "")
            trav = by.get(ref_name(comp, "ref_3") or "") if comp else None
            if trav is None:
                continue
            for x in ef.subtree({trav.index - 1}):
                cone = ef._class(x) == "oCEntityGpnInConeTraverserSettings"
                if cone and area is not None:
                    at = _cone_angle(ef.objects[x], names)
                    if at < 0:
                        raise KitError(f"kit {slot}: attack_area: {attack}'s cone has no "
                                       "literal angle to widen")
                    v = struct.unpack_from("<f", ef.objects[x], at)[0]
                    struct.pack_into("<f", ef.objects[x], at, min(v * area, 2 * math.pi))
                    cones += 1
                factor = (reach or 1.0) * (1.0 if cone else math.sqrt(area or 1.0))
                for m in re.finditer(rb'\[Value\] [^"\x00]*?\\([^\\"\x00]+)""', ef.objects[x]):
                    n = m.group(1).decode().strip()
                    if "Radius" in n and n in by and factor != 1.0:
                        grow[n] = factor
        if (not cones and not grow) or (reach not in (None, 1.0) and not grow):
            raise KitError(f"kit {slot}: attack_area/reach: {attack}'s hit shape has no "
                           "angle or radius to grow")
        for n, factor in sorted(grow.items()):
            v = next(f for f in EF.fields(by[n]) if f.name == "value")
            if "<-" in v.text:
                raise KitError(f"kit {slot}: attack_area/reach: {n} is read from elsewhere")
            ef.set_value(by[n].name, "value", float(v.text.split()[-1]) * factor)
    if targets is not None:
        # How many one hit takes: its target computer's value_5. The Bite's
        # "Best One" computer has 1 (scored by distance); every shipped area
        # hit (Juliet's cone damage, Merlin's standing-stone AoE) has 0 = all
        # in the shape. With 1, a wider cone let the score pick another enemy
        # than the one the wolf lunged at (Pam: width 2.0 hit less than 1.2).
        n_comp = 0
        for ta in (c for c in comps if c.cls == "oCEntityCpntGpnTargetAttackSettings"):
            comp = by.get(ref_name(ta, "ref_2") or "")
            if comp is None or comp.cls != "oCEntityCpntGpnTargetComputerSettings":
                continue
            ef.set_value(comp.name, "value_5", targets)
            n_comp += 1
        if not n_comp:
            raise KitError(f"kit {slot}: attack_targets: {attack} picks its targets with no "
                           "target computer of its own")

    def _set_selector(sel, val: float, *, clamp: bool = False,
                      seen: set[str] | None = None) -> None:
        seen = seen or set()
        if sel.name in seen:
            return
        seen.add(sel.name)
        entries = next(f for f in EF.fields(sel) if f.name == "entries")
        for i, item in enumerate(entries.items):
            v = val
            if clamp:
                # `bool <cond>  f32 <n>  [<- link]`: lower n, never raise it
                t = item.text.split()
                if len(t) < 4 or t[2] != "f32":
                    raise KitError(f"kit {slot}: {sel.name} entry {i} is not a number "
                                   f"of seconds ({item.text!r})")
                v = min(float(t[3]), val)
            ef.set_value(sel.name, f"entries[{i}][1]", v)
        for r in sel.refs:                      # an entry read from another selector
            sub = by.get(r.path.rsplit("\\", 1)[-1].strip())
            if sub is not None and sub.cls == "oCEntityCpntValueSelectorSettings":
                _set_selector(sub, val, clamp=clamp, seen=seen)

    if cooldown is not None:
        tm = by.get(f"Attack {attack} Cooldown")
        if tm is None or tm.cls != "oCEntityCpntTimerSettings":
            raise KitError(f"kit {slot}: attack_cooldown: {attack} has no cooldown timer")
        d = next(f for f in EF.fields(tm) if f.name == "duration")
        sel = by.get(ref_name(tm, "duration") or "") if "<-" in d.text else None
        if sel is not None and sel.cls == "oCEntityCpntValueSelectorSettings":
            _set_selector(sel, cooldown)
        elif "<-" in d.text:
            raise KitError(f"kit {slot}: attack_cooldown: its timer reads {d.text!r}")
        ef.set_value(tm.name, "duration", cooldown)
        for c in ef.graph().components:
            if c.cls == "oCEntityCpntTimerSettings" and c.group == "Bhv Fighting" \
                    and c.name.endswith("All Attack Cooldown"):
                cd_f = next(f for f in EF.fields(c) if f.name == "duration")
                all_sel = by.get(ref_name(c, "duration") or "") if "<-" in cd_f.text else None
                if all_sel is not None and all_sel.cls == "oCEntityCpntValueSelectorSettings":
                    _set_selector(all_sel, cooldown, clamp=True)
                now = float(cd_f.text.split()[1])
                ef.set_value(c.name, "duration", min(now, cooldown))
        if cooldown == 0:
            start_tm = by.get("Fighting Start Attack Cooldown")
            if start_tm is not None and start_tm.cls == "oCEntityCpntTimerSettings":
                ef.set_value(start_tm.name, "duration", 0.0)
    if not combo:
        n_combo = 0
        for c in comps:
            if c.cls == "oCEntityCpntTesterSettings" and c.name.endswith("Combo Link Tester"):
                ef.set_ref(c.name, "on_true", None)
                n_combo += 1
        if not n_combo:
            raise KitError(f"kit {slot}: attack_combo: {attack} has no combo link tester")
    if damage is not None:
        mult = damage / 10.0
        n_dmg = 0
        for c in comps:
            if c.cls != "oCDtEntityCpntDamageSettings":
                continue
            v28 = next((x for x in EF.fields(c) if x.name == "value_28"), None)
            if v28 is not None and "<-" in v28.text:
                dsel = by.get(ref_name(c, "value_28") or "")
                if dsel is not None and dsel.cls == "oCEntityCpntValueSelectorSettings":
                    _set_selector(dsel, mult)
            ef.set_value(c.name, "value_28", mult)
            n_dmg += 1
        if not n_dmg:
            raise KitError(f"kit {slot}: attack_damage: {attack} has no damage component")
    if speed is not None:
        anims = 0
        for c in comps:
            if c.cls != "oCEntityCpntAnimaticSettings":
                continue
            f = next((x for x in EF.fields(c) if x.name == "value_9"), None)
            if f is None or "<-" in f.text:
                continue
            ef.set_value(c.name, "value_9", float(f.text.split()[-1]) * speed)
            anims += 1
        if not anims:
            raise KitError(f"kit {slot}: attack_speed: {attack} has no clip of its own")
    if not debuffs:
        n_off = 0
        for c in comps:
            if c.cls != "oCDtEntityCpntDamageSettings":
                continue
            f = next((x for x in EF.fields(c) if x.name == "bytes_36"), None)
            if f is None:
                continue
            for k in range(struct.unpack_from("<I", c.body, f.offset)[0]):
                try:
                    ef.switch_off_subobject(c.name, "bytes_36", k)
                except EntityEditError as e:
                    raise KitError(f"kit {slot}: attack_debuffs: {e}") from None
                n_off += 1
        if not n_off:
            raise KitError(f"kit {slot}: attack_debuffs: {attack} applies no debuff")
    return {**out, model_ref: ef.to_bytes()}


def _attack_range(out: dict[str, bytes], model_ref: str, variant_ref: str, rng: float,
                  slot: str) -> dict[str, bytes]:
    """How close the summon gets before it attacks: NPC_Common's "Fighting Seek
    Max Attack Distance" (it attacks from within it) and "... Best ..." (where it
    tries to stand), on whichever file of the copy sets them (a dire wolf's
    variant: 4.5 and 3). An enemy commits from 4.5 m against a hero standing
    still; a moving enemy left the bite's cone during its wind-up, so the bite
    looked short (Pam's playtest 2026-11-05). This is not the bite's reach
    (``attack_reach``): it is where the summon decides to start it."""
    from .entity_graph_edit import EntityFile
    names = ("Fighting Seek Max Attack Distance", "Fighting Seek Best Attack Distance")
    done: set[str] = set()
    new = dict(out)
    for ref in (variant_ref, model_ref):
        stem = ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
        ef = EntityFile(new[ref], stem)
        have = {c.name for c in ef.graph().components}
        for n in names:
            if n in have and n not in done:
                v = rng if "Max" in n else rng * 2 / 3
                ef.set_value(n, "value", v)
                done.add(n)
        new[ref] = ef.to_bytes()
    if "Fighting Seek Max Attack Distance" not in done:
        raise KitError(f"kit {slot}: attack_range: the summon sets no attack distance of its own")
    return new


#: The wind-up glow every enemy attack plays (the wolf's Bite, Double Slash and
#: Giant Leap all do): a warning to the HERO it is aimed at. On a summon's
#: side it only warns the player about their own ally (Pam, 2026-11-05).
_WARNING_VFX = b"Settings\\FX\\Common_FX\\Unstoppable_Glow.vfx.ot"


def _no_warnings(model: bytes, m_stem: str) -> list[dict]:
    """Steps that silence every warning-glow Fx of a summon copy: the
    animatic timeline blocs that start one start an inert timer instead (no
    shipped bloc points at nothing, so a blank one is not risked), and state
    lists drop it."""
    from .entity_graph_edit import _B, EntityEditError, EntityFile
    ef = EntityFile(model, m_stem)
    g = ef.graph()
    warn = {}
    for c in g.components:
        if c.cls != "oCEntityCpntFxSettings":
            continue
        f = next((x for x in EF.fields(c) if x.name == "bytes_1"), None)
        if f is None:
            continue
        cnt = struct.unpack_from("<I", c.body, f.offset)[0]
        ids = struct.unpack_from(f"<{cnt}I", c.body, f.offset + 4)
        if any(_WARNING_VFX in ef.objects[i] for i in ids):
            warn[c.guid] = c.name
    if not warn:
        return []
    picker = _B + struct.pack("<I", [x.name for x in ef.cf.classes].index("oCEntityCpntPicker"))
    blocs: list[dict] = []
    for c in g.components:
        if c.cls != "oCEntityCpntAnimaticSettings":
            continue
        i = 0
        while True:
            try:
                _c, sub = ef._cinebloc(c.name, i)
            except EntityEditError:
                break
            p = ef.objects[sub]
            at = p.find(picker)
            if at >= 0 and bytes(p[at + 8:at + 24]) in warn:
                blocs.append({"link": f"{c.name}.cinebloc[{i}]", "to": "Kit No Warning"})
            i += 1
    lists = [{"remove_link": f"{c.name}.{f.name}", "to": warn[r.guid]}
             for c in g.components for f in EF.fields(c) if f.kind == "ref[]"
             for r in c.refs if r.guid in warn and warn[r.guid] in f.text]
    if not blocs:
        return lists
    src, timer = _LIFE_TIMER
    return [{"clone": [timer], "from": src, "rename": {timer: "Kit No Warning"}},
            {"set": "Kit No Warning.duration", "value": 0.05},
            {"link": "Kit No Warning.on_end", "to": ""},
            {"link": "Kit No Warning.on_tick", "to": ""},
            {"link": "Kit No Warning.state", "to": ""},
            *blocs, *lists]


def _appear(out: dict[str, bytes], model_ref: str, clip: str, slot: str) -> dict[str, bytes]:
    """The copy's "Spawning Default Appearance Anim" playing ``clip``."""
    from . import entity_strings as ES
    model = out[model_ref]
    anim = next((c for c in EG.parse(model).components
                 if c.name == "Spawning Default Appearance Anim"), None)
    if anim is None:
        raise KitError(f"kit {slot}: appear: this enemy has no spawn clip of its own")
    old = re.search(rb"Characters\\[^\x00\"]+?\.fbx", anim.body)
    have = set(re.findall(rb"Characters\\[^\x00\"]+?\.fbx", model))
    want = clip.replace("/", "\\").encode()
    if want not in have:
        raise KitError(f"kit {slot}: appear {clip!r} is not one of this enemy's clips")
    if re.search(rb"_Loop\.fbx$", want):
        raise KitError(f"kit {slot}: appear {clip!r} loops; its end finishes the spawn")
    blob = ES.replace_strings(model, {old.group(0).decode(): want.decode()},
                              require_all=False)
    return {**out, model_ref: blob}


#: Where a summon's burst spawns: Beowulf's shockwave spawner drops its entity
#: where he stands, unattached (no position source).
_BURST_SPAWNER = ("Beowulf", "Primary Ability Effect Spawner")
#: How Sun Wukong's clone ends its life: a timer that sends it into dying.
_LIFE_TIMER = ("Heroes/Hero_SunWukong/Hero_SunWukong_Ultimate_1_AI_Clone", "Life Timer")


def _summon_end(out: dict[str, bytes], model_ref: str, variant_ref: str, lifetime,
                burst: str | None, slot: str, pet: bool = False,
                on_hit: bool = False, follow: bool = False,
                command: bool = False) -> dict[str, bytes]:
    """The summon's own end, built on its model copy: Character_Common's
    "Child Behaviour Dying" (entered however it dies) spawns ``burst`` where it
    stands; a life timer sends it into "Behaviour Dying" after ``lifetime`` s.
    Neither Ally_Model nor NPC_Common overrides the two states they use.

    A ``pet`` is also tagged as Piper's rats are ("Alive Additional Flags
    Value" = Rat_Pet): the alive count over the button (a copy of her pet
    listener) collects exactly that tag. A Piper in the same game counts
    them too."""
    from . import ability_edit as AE
    from . import ally_summon as AS
    from . import entity_check as CK
    common = "Character_Common/Character_Common"
    m_stem = model_ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
    v_stem = variant_ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
    steps: list[dict] = []
    if burst:
        donor_hero, donor = _BURST_SPAWNER
        raw = CK._corpus_reader(f"Heroes\\Hero_{donor_hero}\\Hero_{donor_hero}.entity.ot")
        d = next(c for c in EG.parse(raw).components if c.name == donor)
        n_values = sum(len(f.items) for f in EF.fields(d) if f.name == "spawner_values")
        steps += [{"clone": [donor], "from": donor_hero, "rename": {donor: "Kit Burst Spawner"}},
                  {"set": "Kit Burst Spawner.template[1]", "value": burst}]
        steps += [{"remove_link": "Kit Burst Spawner.spawner_values[0]"}] * n_values
        steps += [{"override": "Child Behaviour Dying", "from": common},
                  {"add_link": "Child Behaviour Dying.activates", "to": "Kit Burst Spawner"}]
    if lifetime is not None:
        src, timer = _LIFE_TIMER
        steps += [{"clone": [timer], "from": src, "rename": {timer: "Kit Life Timer"}},
                  {"set": "Kit Life Timer.duration", "value": float(lifetime)},
                  # Inherited, so named by its entity (as the clone's own timer
                  # chain ends: Death Tester -> Character_Common's state).
                  {"retarget": "Kit Life Timer.on_end",
                   "node": "Character_Common\\Character_Common.entity.ot|Behaviour Dying"},
                  {"override": "Child Event Initialize", "from": common},
                  {"add_link": "Child Event Initialize.activates", "to": "Kit Life Timer"}]
    if on_hit:
        # Each attack's impact moment (not a howl) starts a near-zero timer
        # into dying, as the life timer does; dying spawns the burst there.
        src, timer = _LIFE_TIMER
        hits = [c.name for c in EG.parse(out[model_ref]).components
                if c.cls == "oCEntityCpntStateSettings" and "Howl" not in c.name
                and re.match(r"^Event Attack .*Impact$", c.name)]
        if not hits:
            raise KitError(f"kit {slot}: burst_on_hit: this enemy has no 'Event Attack "
                           "... Impact' state to burst on")
        steps += [{"clone": [timer], "from": src, "rename": {timer: "Kit Burst Timer"}},
                  {"set": "Kit Burst Timer.duration", "value": 0.05},
                  {"retarget": "Kit Burst Timer.on_end",
                   "node": "Character_Common\\Character_Common.entity.ot|Behaviour Dying"}]
        steps += [{"add_link": f"{h}.activates", "to": "Kit Burst Timer"} for h in hits]
    if burst:
        # One burst per life. Dying is what spawns it, and a timer that fires
        # again sends the summon into dying again: an impact landing after
        # the burst timer already ended (the bite holds and bites on, and
        # with attack_targets = 0 one bite impacts several enemies), or the
        # life timer running out in the same moment. That burst twice, ~1% of
        # the time (Pam, 2026-11-05). Dying STOPS both timers as it starts.
        # Not `disables_while_active`: that holds a part off only while the
        # state runs and switches it back on when dying ends, and the timers
        # came back on, fired, and the wolf burst over and over (playtest
        # 2026-11-05).
        ender = [t for t, on in (("Kit Burst Timer", on_hit), ("Kit Life Timer",
                                                                lifetime is not None)) if on]
        steps += [{"add_link": "Child Behaviour Dying.on_enter_deactivate", "to": t} for t in ender]
    # NPC_Common's wandering search looks for heroes (the hero layer), and
    # neither Ally_Model nor a pet base overrides it: a summon that went to
    # wander after spawning never found an enemy. Its own copy, flipped below.
    wander = "Wandering Target Traverser"
    if all(c.name != wander for c in EG.parse(out[model_ref]).components):
        steps.append({"override": wander, "from": "Enemies/NPC_Common/NPC_Common"})
    # NPC_Common warns before a spawn (2.5 s of summoning circle, the body
    # below ground), unless the base says not to: Hero_Pet_Model and Sun
    # Wukong's clone do; Ally_Model does not, so a summon lost 2.5 s of its
    # life before it could move.
    if not pet or burst:
        # Enemies target what stands on the hero layer. The wolf registers on
        # none of its own (Wolves_Model and Ally_Model have no GPN part), so no
        # enemy attacked it and it never died to burst (playtest 2026-11-03).
        # Sun Wukong's clone registers there with its own "GPN Hero". Its
        # "Targetable" flag is what enemies' target searches require
        # (NPC_Common's Fighting/Wandering Target Traversers test that flag
        # by name; no side bit). It reads the clone's own "Is Targetable
        # Condition", which _target_while_alive re-points after the steps.
        steps.append({"clone": ["GPN Hero"], "from": _LIFE_TIMER[0],
                      "rename": {"GPN Hero": "Kit GPN Hero"}})
        # And switched on as the clone does: while NPC_Common's "Child NPC
        # State GPN Active" holds (a copy nothing switched on registered
        # nowhere: enemies still ignored the wolf, playtest 2026-11-04).
        # A pet's chain to that state is cut: Hero_Pet_Model replaces
        # Character_Common's "State GPN Active" with one holding only soft
        # collision and detection (pets are meant to be invisible to enemies),
        # so NPC_Common's child states never run and the hook did nothing
        # (playtest 2026-11-04). A bomber pet gets Character_Common's own
        # state back, lower in the chain than the pet base's, so it wins.
        # Geppetto's dummy (an ally enemies attack and damage) is this exact
        # setup, with no side flag changed.
        if pet:
            steps.append({"override": "State GPN Active",
                          "from": "Character_Common/Character_Common"})
        gpn = "Child NPC State GPN Active"
        if all(c.name != gpn for c in EG.parse(out[model_ref]).components):
            steps.append({"override": gpn, "from": "Enemies/NPC_Common/NPC_Common"})
        steps.append({"add_link": f"{gpn}.while_active", "to": "Kit GPN Hero"})
    if not pet:
        warn = "Spawning Use Warning"
        if all(c.name != warn for c in EG.parse(out[model_ref]).components):
            steps.append({"override": warn, "from": "Enemies/NPC_Common/NPC_Common"})
        steps.append({"set": f"{warn}.value", "value": False})
    # An enemy rises out of the ground for 1.5 s (NPC_Common's appearance);
    # a summon appears as Sun Wukong's clone does, at once.
    appear = "Spawning Appearance Duration"
    if all(c.name != appear for c in EG.parse(out[model_ref]).components):
        steps.append({"override": appear, "from": "Enemies/NPC_Common/NPC_Common"})
    steps.append({"set": f"{appear}.value", "value": 0.1})
    if pet:
        # It notices enemies around its master on its own: Piper's rat looks
        # 20-30 m out while following, the pet base only 10.
        radius = "Fighting Target Detection Radius"
        if all(c.name != radius for c in EG.parse(out[model_ref]).components):
            steps.append({"override": radius, "from": "Enemies/NPC_Common/NPC_Common"})
        steps.append({"set": f"{radius}.value", "value": 20.0})
        # Where an attack order sends it: Hero_Pet_Model's "Attack Move Seed
        # Position" is empty (the world origin), so after the first order the
        # wolf walked off to nowhere and never fought again (playtest
        # 2026-11-03). Piper's rat reads her aim store into it; this one reads
        # the hero's "Kit Pet Centre" (its position, stored on every order),
        # aimed at the hero when the files are written (Copy.reads).
        seed, gv = "Attack Move Seed Position", "Kit Owner Seed Position"
        if all(c.name != seed for c in EG.parse(out[model_ref]).components):
            steps.append({"override": seed, "from": "Heroes/Hero_Pets/Hero_Pet_Model"})
        steps += [{"clone": ["Attack Seed Position Get Value"],
                   "from": "Heroes/Hero_Piper/Hero_Piper_Rat_Pet",
                   "rename": {"Attack Seed Position Get Value": gv}},
                  {"link": f"{seed}.value", "to": gv}]
        flag = "Alive Additional Flags Value"
        if all(c.name != flag for c in EG.parse(out[model_ref]).components):
            steps.append({"override": flag, "from": common})
        steps.append({"set": f"{flag}.value", "value": "Rat_Pet"})
    # An enemy waits between attacks so a pack does not swarm the hero (a
    # wolf: 3 s between any two, 1 s before the first); on our side that
    # left it standing by its target doing nothing.
    for c in EG.parse(out[model_ref]).components:
        if c.cls == "oCEntityCpntTimerSettings" and c.group == "Bhv Fighting" \
                and c.name.endswith("Attack Cooldown"):
            wait = 0.25 if "Start" in c.name else 1.0
            steps.append({"set": f"{c.name}.duration", "value": wait})
    # No enemy wind-up glow on our side (every summon, every attack).
    steps += _no_warnings(out[model_ref], m_stem)
    steps = [{**st, "entity": m_stem} for st in steps]
    if pet:
        steps += _pet_speed(out, model_ref, variant_ref)
    else:
        steps += _ally_steps(out, model_ref, follow)
    files = {m_stem: out[model_ref], v_stem: out[variant_ref]}

    def read(ref: str):
        return out.get(ref) or CK._corpus_reader(ref)
    try:
        res = AE.apply(files, steps, main=v_stem, seed=f"{v_stem}:end", read=read)
    except AE.AbilityEditError as e:
        raise KitError(f"kit {slot}: summon end: {e}") from None
    model, variant = res.files[m_stem], res.files[v_stem]
    if any(c.name == "Kit GPN Hero" for c in EG.parse(model).components):
        model = _target_while_alive(model, m_stem, slot)
    if not pet:
        from . import companion
        try:
            model, variant = companion.build(model, m_stem, variant, v_stem,
                                             follow=follow, command=command)
        except ValueError as e:
            raise KitError(f"kit {slot}: ally: {e}") from e
    # The override and its sub-objects (its flag mask tester): every section
    # up to the next part.
    starts = sorted(c.index for c in EG.parse(model).components)
    k = next(c.index for c in EG.parse(model).components if c.name == wander)
    nxt = next((i for i in starts if i > k), None)
    model, _n = AS.flip_side(model, only=set(range(k, nxt if nxt is not None else 1 << 30)))
    return {model_ref: model, variant_ref: variant}


def _ally_steps(out: dict[str, bytes], model_ref: str, follow: bool) -> list[dict]:
    """Override the NPC's inherited transitions before adding companion parts."""
    stem = model_ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
    names = {c.name for c in EG.parse(out[model_ref]).components}
    npc = "Enemies/NPC_Common/NPC_Common"
    npc_ref = "Enemies\\NPC_Common\\NPC_Common.entity.ot"
    steps: list[dict] = []

    def inherit(part: str) -> None:
        if part not in names:
            steps.append({"override": part, "from": npc})
            names.add(part)

    inherit("Spawning End Next Behaviour Tester")
    inherit("State Fighting Leashed")
    behaviour = "Following" if follow else "Fighting"
    steps.append({"retarget": "Spawning End Next Behaviour Tester.on_false",
                  "node": f"{npc_ref}|Event Behaviour Default {behaviour}"})
    if follow:
        for part in ("Child Behaviour Default", "Child Behaviour Following",
                     "State Following Seek Target Idle", "Move Locomotion Max Speed Operation",
                     "Fighting Start Attack Cooldown", "Fighting Exit Tester"):
            inherit(part)
        for part, value in (
            ("Following Seek Min Distance", 0.0),
            ("Following Seek Best Distance", 3.5),
            ("Following Seek Max Distance", 5.0),
            ("Following Target Detection Radius", 10000.0),
            ("Fighting Target Detection Radius", 8.0),
            ("Fighting Exit Delay", 0.0),
            ("Fighting Exit Delay Bias", 0.25),
            ("Fighting Max Leash Distance", 15.0),
            ("Move Default Turning Speed Value", 20.0),
            ("Move Locomotion Look At Max Rotation Speed Value", 25.1327),
            ("Move Move To Static Steering", -0.5),
        ):
            inherit(part)
            steps.append({"set": f"{part}.value", "value": value})
        for key in ("duration", "random_deviation"):
            steps.append({"set": f"Fighting Start Attack Cooldown.{key}", "value": 0.0})
        for side in ("on_true", "on_false"):
            steps.append({"retarget": f"Fighting Exit Tester.{side}",
                          "node": f"{npc_ref}|Behaviour Following"})
        steps += [{"remove_link": "State Fighting Leashed.activates[0]"},
                  {"retarget": "State Fighting Leashed.activates[1]",
                   "node": f"{npc_ref}|Behaviour Following"}]
    else:
        steps.append({"retarget": "State Fighting Leashed.activates[2]",
                      "node": f"{npc_ref}|Behaviour Fighting"})
    return [{**step, "entity": stem} for step in steps]


#: What a summon's "Targetable" flag reads: Character_Common's own (inherited
#: by every character), the condition Geppetto's dummy (an ally enemies DO
#: attack) registers as its "Is Alive" flag.
_ALIVE = ("Character_Common\\Character_Common.entity.ot", "Is Alive Condition")


def _target_while_alive(model: bytes, m_stem: str, slot: str) -> bytes:
    """The summon's "Kit GPN Hero" "Targetable" flag reads "Is Alive
    Condition" instead of Sun Wukong's clone's "Is Targetable Condition".

    Enemies' target searches (NPC_Common's Fighting / Wandering Target
    Traversers) query the hero layer and require the "Targetable" flag; they
    test no side bit. The clone's condition is a HERO's: not concealed AND in
    Behaviour Default / Hit Stunned / Staggered. An NPC never enters Behaviour
    Default (it lives in Following / Fighting), so the flag was false all its
    life and no enemy aggroed the wolf or hit it (playtest 2026-11-05). Copied
    alone, the read also named a part the copy does not have."""
    from . import entity_check as CK
    from .entity_graph_edit import _B, _E, EntityFile, _lstr
    path, part = _ALIVE
    alive = next(c for c in EG.parse(CK._corpus_reader(path)).components if c.name == part)
    clone_raw = CK._corpus_reader(_LIFE_TIMER[0].replace("/", "\\") + ".entity.ot")
    clone = next(c for c in EG.parse(clone_raw).components if c.name == "Is Targetable Condition")
    ef = EntityFile(model, m_stem)
    gpn = ef.component("Kit GPN Hero")
    head = _B + struct.pack("<I", [x.name for x in ef.cf.classes].index("oCEntityCpntPicker"))
    label = f"[Cpnt Value Tester] Character_Common\\{alive.group}\\{part}"
    new = head + alive.guid + _lstr(label) + _E
    moved = 0
    for x in ef.subtree({gpn.index - 1}):
        p = ef.objects[x]
        i = p.find(head + clone.guid)
        if i < 0:
            continue
        end = i + 28 + struct.unpack_from("<I", p, i + 24)[0] + 4
        p[i:end] = new
        moved += 1
    if moved != 1:
        raise KitError(f"kit {slot}: summon: its GPN's Targetable flag read {moved} conditions, "
                       "expected Sun Wukong's clone's one")
    return ef.to_bytes()


def _count_as(ctx: _Ctx, spawner: str, ability: str, entity: str, kind: str) -> None:
    """Make ``spawner``'s spawned ``entity`` count as ``ability``'s damage (a
    button, or a talent action's ``on``): the hero's own copy of ``entity`` for
    that ability (:class:`Copy` ``damage_type``), which `lent_reads` points the
    spawner at. Another ``ability`` (a game event) leaves the entity's own."""
    from .hero_ability import DAMAGE_TYPE
    t = DAMAGE_TYPE.get(ability)
    if t is None:
        return
    k = next((k for k in ctx.copies if k.source == entity and k.damage_type == t), None)
    if k is None:
        word = re.sub(r"\W+", "_", ability.title())
        k = Copy(entity, f"Heroes\\{ctx.folder}\\Hero_{ctx.hid}_{kind}_{word}.entity.ot", {},
                 damage_type=t)
        ctx.copies.append(k)
    k.spawners.append(spawner)
    _reporting(ctx, entity, k.ref, ability)


def _reporting(ctx: _Ctx, ent: str, shot: str, button: str) -> str:
    """The ref to spawn so ``ent``'s hits and kills tell the hero they are
    ``button``'s: ``shot`` (its copy, or ``ent`` itself) when nothing listens for
    that button or ``ent`` deals no damage, else a copy that reports."""
    from . import hit_report as HI
    button = "ultimate" if button == "ultimate2" else button
    raw = _read(ent) if button in ctx.reports else None
    if raw is None or not HI.buttons(raw, _read, ctx.reports, button):
        return shot
    ctx.reporting.add(button)
    reports = {button: ctx.reports[button]}
    k = next((k for k in ctx.copies if k.ref == shot), None)
    if k is None:
        k = next((k for k in ctx.copies if k.source == ent and k.reports == reports
                  and not k.reads and not k.flags and k.damage_type is None), None)
    if k is None:
        k = Copy(ent, f"Heroes\\{ctx.folder}\\Hero_{ctx.hid}_Kit{len(ctx.copies) + 1}.entity.ot",
                 {})
        ctx.copies.append(k)
    k.reports = reports
    return k.ref


def _count_hit_as(ctx: _Ctx, spawner: str, ability: str) -> None:
    """Make ``spawner``'s hit count as ``ability``'s damage."""
    _count_as(ctx, spawner, ability, HIT_ENTITY, "Hit")


def reader(copies: list[Copy]):
    """The corpus reader, answering a copy's ref with its source (what the
    ability check and spawner values need to know of it)."""
    from . import entity_check as CK
    src = {c.ref: c.source for c in copies}
    return lambda ref: CK._corpus_reader(src.get(ref, ref))


def lent_reads(main: bytes, scope: str, *, hid: str, folder: str, copies: list[Copy],
               read, seed: str = "", reports: dict[str, dict[str, str]] | None = None,
               reporting: set[str] | None = None) -> bytes:
    """``main`` (a hero written from scratch) with each lent spawner whose
    shipped entity reads its donor's own button parts pointed at a copy of the
    hero's own (``copies``), whose reads name the parts the lend copied
    (ability_template._with_read_targets). Melusine's wave sizes its hit from
    her width and lengths: spawned by another hero those reads found nothing,
    and the wave hit no one (play test 2026-12-04). Reads of the donor's
    talents are left to find nothing, as for a hero without those talents.
    ``reports`` (``engine/hit_report.py``): every entity a lent spawner can
    spawn that has hits to tell gets a copy that tells them; the buttons told
    are added to ``reporting``."""
    from . import ability_template as AT
    from . import hit_report as HI
    from .entity_graph_edit import EntityFile
    ef = EntityFile(main, scope)
    comps = ef.graph().components
    have = {c.name for c in comps}
    by_guid = {c.guid: c.name for c in comps}

    def told(ent: str) -> dict[str, dict[str, str]]:
        """What ``ent``, spawned by a lent button, has to tell the hero."""
        raw = read(ent) if reports else None
        found = HI.buttons(raw, read, reports) if raw else set()
        if reporting is not None:
            reporting.update(found)
        return {b: reports[b] for b in sorted(found)}

    # (spawner, entity, its place in the spawner's selector, what it tells)
    spawns: list[tuple[EG.Component, str | None, tuple[str, int] | None, dict]] = []
    selectors: set[str] = set()
    for c in comps:
        ent = AT.spawned_entity(c) if c.cls == AT._SPAWNER else None
        kit = any(c.name in k.spawners or k.ref == ent for k in copies)
        spawns.append((c, ent, None, told(ent) if ent and not kit else {}))
        pick = EF.named(c, "selector") if ent and reports and not kit else None
        sel = pick.text.rsplit("\\", 1)[-1] if pick and "<-" in pick.text else None
        if sel in have and sel not in selectors and \
                ef.component(sel).cls == "oCEntitySelectorToSpawnEntityCpntSettings":
            selectors.add(sel)
            spawns += [(c, e, (sel, i), tell) for i, e in enumerate(ef.spawn_entries(sel))
                       if e and (tell := told(e))]
    for c, ent, entry, tell in spawns:
        def place(ref: str, c=c, entry=entry) -> None:
            if entry is None:
                ef.set_value(c.name, "template[1]", ref)
            else:
                ef.set_spawn_entry(entry[0], entry[1], ref)

        rds = owner_reads(ent) if ent else []
        common = "Heroes\\Hero_Common\\Hero_Common.entity.ot"
        heroes = {r["hero"] for r in rds if r["own"] and r["hero"] != common}
        explicit = next((k.ref for k in copies if k.source == ent and c.name in k.spawners), None)
        reads: dict[str, str | None] = {}
        if ent and explicit is None and len(heroes) == 1:
            reads = _lent_read_parts(ent, c.name, next(iter(heroes)), read, have, by_guid, seed,
                                     strict=entry is None)
        if ent and (explicit is not None or (not reads and tell)
                    or (not heroes and owned_by_hero(read(ent)))):
            # Its damage takes its owner's base damage from an owner of one
            # hero type only (Kintaro's delayed AOE: Hero_Kintaro), or a
            # spawner explicitly registered a typed copy (e.g. a `zone` step).
            # Spawned without repointing it either found no owner or kept the
            # donor's damage type: a copy of the hero's own, its collector on
            # this hero (build_copy).
            ref = explicit
            # else only a plain copy: a projectile's (flags), a summon's (data)
            # or a typed hit's copy of the same entity is not this one
            ref = ref or next((k.ref for k in copies if k.source == ent and not k.reads
                               and k.damage_type is None and not k.flags and k.reports == tell
                               and k.data is None), None)
            if ref is None:
                ref = f"Heroes\\{folder}\\Hero_{hid}_Lent{len(copies) + 1}.entity.ot"
                copies.append(Copy(ent, ref, {}, reports=tell, by_ability=bool(tell)))
            place(ref)
            # Only this spawner and its own values (a value's first link is
            # its spawner): they share a group with every other hit's values,
            # and a talent action's hit took POWER's radius and damage into
            # its copy, so POWER's hit spawned without them and dealt nothing
            # (play test 2026-12-12).
            own = {c.name} | {v.name for v in ef.graph().components
                              if v.cls == "oCEntityCpntSpawnerValueSettings"
                              and ((v.refs and v.refs[0].guid == c.guid)
                                   # or the spawner lists it (Romeo's stun)
                                   or any(r.guid == v.guid for r in c.refs))}
            _repoint_into_copy(ef, ent, ref, read, only=own)
            continue
        if not reads:
            continue
        # a part every hero has: the same link, read from this hero (_pet_copy)
        for r in rds:
            if not r["own"] or r["hero"] == common:
                reads.setdefault(r["part"], None)
        # spawners of one entity (Piper's basic attack has five) share a copy
        ref = next((k.ref for k in copies if k.source == ent and k.reads == reads
                    and k.reports == tell), None)
        if ref is None:
            ref = f"Heroes\\{folder}\\Hero_{hid}_Lent{len(copies) + 1}.entity.ot"
            copies.append(Copy(ent, ref, reads, reports=tell, by_ability=bool(tell)))
        place(ref)
        _repoint_into_copy(ef, ent, ref, read, c.group)
    return ef.to_bytes()


def _lent_read_parts(ent: str, spawner: str, dref: str, read, have: set[str],
                     by_guid: dict[bytes, str], seed: str, *, strict: bool) -> dict[str, str]:
    """``ent``'s reads of its donor hero ``dref`` (get-value part -> the lent
    copy of the part it reads). A read whose part the lend left behind is an
    error when ``strict``, else left to find nothing."""
    from . import ability_template as AT
    from .entity_graph_edit import EntityFile, _mint
    dstem = dref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
    raw = read(dref)
    if raw is None:
        return {}
    donor = dstem.removeprefix("Hero_")
    reads: dict[str, str] = {}
    for gv, t in AT.owner_read_targets(read, ent, EntityFile(raw, dstem)):
        if not AT.lendable(t):
            continue
        # Prefer the minted GUID from lend(); fall back to matching donor
        # disambiguation suffixes ("... (<Donor>)" or "... (<Donor> k)")
        # when called without a seed.
        name = by_guid.get(_mint(f"{seed}:template:{donor}", t.guid)) if seed else None
        if name is None:
            pat = re.compile(rf"^{re.escape(t.name)} \({re.escape(donor)}(?: (\d+))?\)$")
            suffixed = sorted(
                (int(m.group(1)) if m.group(1) is not None else 1, n)
                for n in have
                if (m := pat.match(n)) and (m.group(1) is None or int(m.group(1)) >= 2)
            )
            name = suffixed[-1][1] if suffixed else (t.name if t.name in have else None)
        if name is None:
            if not strict:
                continue
            raise KitError(f"{spawner} spawns {ent}, which reads {dstem}'s {t.name!r}; "
                           "the lend did not copy it")
        reads[gv] = name
    return reads


def _repoint_into_copy(ef, ent: str, ref: str, read, group: str = "",
                       only: set[str] | None = None) -> None:
    """Links of ``ef`` into shipped entity ``ent`` (a lent spawner value's
    target: Piper's zone duration and radius) re-pointed at ``ref``, its copy,
    whose GUIDs the hero kind restamps from ``ref`` (prop_cook). Only parts in
    ``group`` (the lent spawner's, or a subgroup), or only the parts named in
    ``only``, move: another lend's links into ``ent`` stay for its own copy."""
    from . import ability_template as AT
    from . import hero_cook as H
    from . import prop_cook as PC
    from .entity_graph_edit import _E, _lstr
    raw = read(ent)
    if raw is None:
        return
    theirs = {c.guid for c in EG.parse(raw).components}
    rel = H.entity_rel(ref)
    old = ent.rsplit("\\", 1)[-1].removesuffix(".entity.ot") + "\\"
    new = ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot") + "\\"
    head = AT._picker_head(ef)

    def mine(c) -> bool:
        if only is not None:
            return c.name in only
        return c.group == group or c.group.startswith(group + "/")
    # a spawner value names the entity its target is in, too
    for c in list(ef.graph().components):
        if c.cls == "oCEntityCpntSpawnerValueSettings" and ent in c.literals and mine(c):
            ef.set_value(c.name, "template[1]", ref)
    # An edit moves later spans in its own object, so scan again after each.
    while True:
        kids = AT._children(ef)
        pk = next((pk for c in ef.graph().components if mine(c)
                   for pk in AT.deep_picks(ef, c, kids) if pk.guid in theirs), None)
        if pk is None:
            return
        ef.objects[pk.obj][pk.a:pk.b] = (head + PC.derive_guid(f"{rel}#{pk.guid.hex()}")
                                         + _lstr(pk.path.replace(old, new)) + _E)


def build_copy(copy: Copy, main: bytes, main_ref: str) -> bytes:
    """``copy``'s bytes: its source with each owner read aimed at this hero
    (``main``, its final gameplay entity at ``main_ref``)."""
    from . import entity_check as CK
    from .entity_graph_edit import EntityFile
    raw = copy.data if copy.data is not None else CK._corpus_reader(copy.source)
    if raw is None:
        raise KitError(f"{copy.source} is not in the game files")
    stem = copy.ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
    ef = EntityFile(raw, stem)
    hero = {c.name: c for c in EG.parse(main).components}
    main_stem = main_ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
    for gv, part in copy.reads.items():
        if part is None:
            # A part every hero has (Hero_Common's, Character_Common's): the
            # same link, read from this hero.
            ef.set_value(gv, "template[1]", main_ref)
            continue
        v = hero.get(part)
        if v is None:
            raise KitError(f"the hero has no {part!r} for {stem} to read")
        ef.set_value(gv, "template[1]", main_ref)
        label = f"[Value] {main_stem}\\" + (f"{v.group}\\" if v.group else "") + v.name
        point(ef, gv, "value", v.guid, label)
    _collect_owner(ef, main_ref)
    if copy.damage_type is not None:
        for c in ef.graph().components:
            if c.cls == "oCDtEntityCpntDamageSettings" and c.override is None:
                ef.set_value(c.name, "value_35", copy.damage_type)
    if copy.flags:
        from . import hero_frame as HF
        pm_raw = CK._corpus_reader(PROJ_MODEL)
        if pm_raw is None:
            raise KitError(f"{PROJ_MODEL} is not in the game files")
        pm = EntityFile(pm_raw, "Projectile_Model")
        have = {c.name for c in ef.graph().components}
        for flag_name in copy.flags:
            if flag_name not in have:
                HF.fill_slot(ef, pm, flag_name, seed=f"{stem}:{flag_name}")
                have.add(flag_name)
            HF.set_starts_active(ef, flag_name, True)
    if copy.reports:
        from . import hit_report as HI
        try:
            return HI.write(ef.to_bytes(), stem, CK._corpus_reader, copy.reports,
                            by_ability=copy.by_ability)
        except HI.HitReportError as e:
            raise KitError(str(e)) from e
    return ef.to_bytes()


_COLLECTOR = "oCOwnerEntityCollectorSettings"
#: A hero's own gameplay entity, as an owner collector names it.
_HERO_REF = re.compile(rb"Heroes\\(Hero_\w+)\\\1\.entity\.ot")


def _hero_ref(o) -> re.Match | None:
    """The one hero type an owner collector object names; Hero_Common takes
    any hero, so it is left as it is (as lent_reads leaves its reads)."""
    return next((m for m in _HERO_REF.finditer(bytes(o)) if m.group(1) != b"Hero_Common"),
                None)


def owned_by_hero(raw: bytes | None) -> bool:
    """Whether an owner collector of ``raw`` (an entity) takes only an owner
    of one hero type."""
    if not raw:
        return False
    from .entity_graph_edit import EntityFile
    ef = EntityFile(raw)
    names = [c.name for c in ef.cf.classes]
    if _COLLECTOR not in names:
        return False
    k = names.index(_COLLECTOR)
    return any(struct.unpack_from("<I", o, 0)[0] == k and _hero_ref(o)
               for o in ef.objects)


def _collect_owner(ef, main_ref: str) -> None:
    """Each owner collector of ``ef`` that takes one hero type takes this
    hero (``main_ref``) instead."""
    from .entity_graph_edit import _lstr
    names = [c.name for c in ef.cf.classes]
    if _COLLECTOR not in names:
        return
    k = names.index(_COLLECTOR)
    for i, o in enumerate(ef.objects):
        if struct.unpack_from("<I", o, 0)[0] != k:
            continue
        m = _hero_ref(o)
        if m:
            old = _lstr(m.group(0).decode("ascii"))
            at = bytes(o).index(old)
            ef.objects[i][at:at + len(old)] = _lstr(main_ref)


def point(ef, part: str, fld: str, guid: bytes, label: str) -> None:
    """Write ``part.fld``'s link as ``guid``/``label`` whatever it held (empty,
    or another kind): a spawner value's target, a get-value's value."""
    from .entity_graph_edit import _B, _E, _lstr
    c, f, _ = ef._field(part, fld)
    a, b = ef._picker_span(c, f)
    picker = [x.name for x in ef.cf.classes].index("oCEntityCpntPicker")
    new = _B + struct.pack("<I", picker) + guid + _lstr(label) + _E
    ef._splice(c, len(ef.objects[c.index - 1]) - len(c.body) + a,
               len(ef.objects[c.index - 1]) - len(c.body) + b, new)
