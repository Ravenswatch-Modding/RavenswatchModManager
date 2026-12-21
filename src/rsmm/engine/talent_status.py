"""Make an ability's hits put a status on enemies while a talent is owned:
"ATTACK applies Ignite".

A status on hit is a DEBUFF of the ability's damage record: each damage record
(``oCEntityCpntDamageSettings``) keeps a list of ``oCDtDamageDebuffSettings``
sub-objects (``bytes_36``: u32 count + ids, at the same place in all 209 hero
damage records), and each debuff holds an on/off switch and the status
modifier to put on whoever is hit. Melusine's Freezing Splash is this shape:
her POWER caster's damage has a Chill debuff whose switch reads, through a
get-value node, a value in her hero file that reads the talent's owned state.

Built here:

1. **Flag**, in the file holding the talent: a true/false value reading the
   talent's owned state (written, ``talent_writer``, in the shape of Freezing
   Splash's ``Skill Power Chill Available``).
2. **Reader**: when the damage is in another entity of the hero (a caster, a
   projectile), a get-value node reads the flag (written, as Melusine's caster's
   is), switched on first thing by the entity's start-up state.
3. **Debuff**: a copy of a shipped debuff of the chosen status, with its status
   modifier, appended to the damage's debuff list; its switch reads the flag
   (hero file: the owned state itself) or the reader.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import entity_graph as EG
from . import entity_graph_edit as GE
from . import entity_parts as P
from . import named_id
from . import talent_add_stat as TA
from . import talent_writer as TW


class StatusError(ValueError):
    """The status cannot be added this way; the message says why."""


@dataclass(frozen=True)
class Donor:
    rel: str                 # corpus path of the entity holding the debuff
    modifier: str            # the status modifier it puts on whoever is hit
    numbers: tuple = ()      # value nodes the modifier reads, copied with it
    #: The modifier's duration reads something outside it (a talent's rarity
    #: selector), so the copy needs a duration of its own: ``add_status``
    #: requires one and it replaces that read.
    own_duration: bool = False
    #: A status that deals damage over time from an amount (Bleed, Poison): the
    #: amount pools on the target and a Remote Damage Owner deals it. A hit of
    #: the hero's own file is the hero's, so the hero's owner deals it.
    #: ``dot_duration`` names the copied number the duration reads, if any;
    #: ``dot_seconds`` is the default when none is given.
    dot: bool = False
    dot_duration: str = ""
    dot_seconds: float = 0.0


_ENT = ".entity.ot.EntitySettingsResource.gen"

#: A shipped debuff for each status, named as the game's stat registry names the
#: status. Each was picked (survey 2026-10-09, every debuff in the game) so its
#: modifier reads nothing outside itself and the ``numbers`` copied with it: no
#: talent rarity, no state, no other entity. Most hero debuffs fail that (Carmilla's
#: Bleed amount is an operation over her own values).
#:
#: Marked is the one ``own_duration`` donor (docs/_re/kinds/stats.md, "Marked as
#: a status donor"): all three shipped Marked modifiers (Juliet, Carmilla, Red)
#: take their duration from their talent's rarity selector, and that is their
#: only outside read, so a copy works once it is given a duration of its own.
DONORS: dict[str, Donor] = {
    "Chilled": Donor(f"EntitySettings/Heroes/Hero_Juliet/Hero_Juliet_Rose_Explosion{_ENT}",
                     "Skill Romeo Power Chilled Modifier"),
    "Ignite": Donor(f"EntitySettings/Heroes/Hero_Red/Hero_Red{_ENT}",
                    "Skill Ultimate 1 Fire Ignite Modifier"),
    # Shatter's bleed has amount 0 and no end (duration -1): as a hit status
    # it needs `status_damage` to deal anything, and gets a 5 s duration.
    "Bleed": Donor(f"EntitySettings/Character_Common/Character_Common{_ENT}",
                   "Shatter Applies BLEED Modifier", ("Shatter Bleed Value",),
                   dot=True, dot_seconds=5.0),
    # Its amount reads the projectile's own damage ("Poison Value"), so it is
    # not copied: Poison always takes `status_damage`, which replaces that read.
    "Poison": Donor(f"EntitySettings/Projectile_Model/Projectile_Model{_ENT}",
                    "Poison Modifier", ("Poison Duration Value",),
                    dot=True, dot_duration="Poison Duration Value", dot_seconds=3.0),
    "Vulnerable": Donor(f"EntitySettings/Character_Common/Character_Common{_ENT}",
                        "Shatter Applies VULNERABLE Modifier",
                        ("Shatter Applies Vulnerable Duration",)),
    "Weak": Donor(f"EntitySettings/Enemies/Knights/Knights_Model{_ENT}",
                  "Attack Soul Drain Weak Modifier"),
    "Rooted": Donor(f"EntitySettings/Enemies/Treant/Projectile_Treant_Root{_ENT}",
                    "Root Trap Attack Root Modifier"),
    "Marked": Donor(f"EntitySettings/Heroes/Hero_Juliet/Hero_Juliet{_ENT}",
                    "Skill Ultimate 2 Marked Modifier", own_duration=True),
}
#: The statuses that need nothing but a switch: what the editors and a kit hit's
#: ``status`` offer. ``add_status`` takes every donor (Marked with a duration).
#: Poison is left out: it always needs a damage (`status_damage`).
STATUSES = tuple(k for k, d in DONORS.items() if not d.own_duration and k != "Poison")

_DEBUFFS = "bytes_36"


def debuff_of(raw: bytes, modifier: str) -> int:
    """The id of the debuff sub-object in ``raw`` that applies ``modifier``."""
    ef = GE.EntityFile(raw)
    m = ef.component(modifier)
    hits = [i for i, p in enumerate(ef.objects)
            if ef._class(i) == "oCDtDamageDebuffSettings" and m.guid in p]
    if not hits:
        raise StatusError(f"no debuff applies {modifier!r} here")
    return hits[0]


def add_flag(raw: bytes, *, talent: str, seed: str = "") -> tuple[bytes, str]:
    """Return the file holding ``talent`` with a true/false value that is on
    while the talent is owned (step 1), and that value's name."""
    graph = EG.parse(raw)
    ctl = next((c for c in graph.components if c.name == f"Skill Controller {talent}"), None)
    if ctl is None:
        raise StatusError(f"no talent {talent!r} here")
    state = TA.owned_state(graph, ctl, talent)
    name = f"Skill {talent} Owned"
    if any(c.name == name for c in graph.components):
        return raw, name                       # one flag serves every status of the talent
    ef = GE.EntityFile(raw)
    try:
        TW.TalentWriter(ef, f"{seed or talent}:owned", f"Skill {talent}").value_of(
            name, TW.link_to(ef, state.name), flag=True)
        return ef.to_bytes(), name
    except (GE.EntityEditError, P.PartError) as e:
        raise StatusError(f"talent {talent!r}: {e}") from e


def startup_state(graph: EG.EntityGraph, owner_resource: str, *, but: str = "") -> str | None:
    """The state of a spawned entity whose ``activates`` list switches on its
    readers of the hero (``owner_resource``), or None: where a new reader must be
    switched on too. ``but`` is a reader to leave out of the count."""
    from . import entity_fields as EF
    readers = {c.guid for c in graph.components if c.cls.endswith("GetValueSettings")
               and owner_resource in "".join(c.literals) and c.name != but}
    best, most = None, 0
    for c in graph.components:
        f = next((x for x in EF.fields(c) if x.name == "activates" and x.kind == "ref[]"), None)
        if f is None:
            continue
        k = sum(c.body[it.offset + 8:it.offset + 24] in readers for it in f.items)
        if k > most:
            best, most = c.name, k
    return best


def reader(raw: bytes, *, flag_guid: bytes, flag_label: str, owner_resource: str,
           name: str, seed: str = "", scope: str = "") -> bytes:
    """Return ``raw`` (another entity of the hero) with a node ``name`` reading
    the flag from the hero (step 2), switched on first by the entity's start-up
    state (the list that switches on its other readers of the hero). ``scope`` is
    the entity's own name, for one whose references do not tell it."""
    ef = GE.EntityFile(raw, scope)
    if any(c.name == name for c in ef.graph().components):
        return raw
    try:
        TW.TalentWriter(ef, f"{seed}:owned", "").reader(
            name, owner_resource, P.Link(flag_guid, flag_label))
        best = startup_state(ef.graph(), owner_resource, but=name)
        if best is None:
            raise StatusError("no start-up state here switches on readers of the hero")
        ef.insert_ref(best, "activates", 0, name)
        return ef.to_bytes()
    except (GE.EntityEditError, P.PartError) as e:
        raise StatusError(str(e)) from e


def custom_key(status: str) -> tuple[str, str] | None:
    """``(mod id, name)`` of a custom status key ``"<mod id>:<Name>"``, or None
    for a vanilla status name. An empty mod id or name is refused."""
    if ":" not in status:
        return None
    mod_id, _, name = status.partition(":")
    if not mod_id or not name:
        raise StatusError(f"custom status {status!r} must be '<mod id>:<Name>'")
    return mod_id, name


def _donor_key(status: str) -> str:
    """The ``DONORS`` entry ``status`` copies: itself, or Marked for a custom one."""
    return "Marked" if custom_key(status) else status


def add_status(ef: GE.EntityFile, donor: GE.EntityFile, donor_raw: bytes, *, damage: str,
               status: str, switch: str, talent: str, seed: str = "",
               duration: float | str | None = None,
               amount: float | str | None = None,
               dot_damage: float | None = None) -> None:
    """``ef``'s damage record ``damage`` also puts ``status`` on whoever it hits
    while ``switch`` (a state or true/false value of this file) is on (step 3),
    in place. ``duration`` (seconds, or a value part of ``ef``) is required for
    an ``own_duration`` donor (Marked) and refused for the others, whose
    duration is the donor's own. A custom status (``"<mod id>:<Name>"``) copies
    the Marked donor with its ``modifier_id`` set to the key's id; it needs a
    ``duration`` and takes an optional ``amount``, set the same way.

    A damage-over-time status (Bleed, Poison) takes ``dot_damage``: its damage
    in the units of a hit's ``damage`` (100 = one normal hit at the hero's
    level), as the hero's Level Damage times ``dot_damage / 100``, the way
    Merlin's DemonicBolt bleed reads it. It also takes a ``duration`` in seconds
    (default the donor's ``dot_seconds`` once ``dot_damage`` is given)."""
    custom = custom_key(status)
    key = _donor_key(status)
    if key not in DONORS:
        raise StatusError(f"unknown status {status!r}; one of {', '.join(DONORS)}")
    d = DONORS[key]
    label = custom[1] if custom else status
    if d.own_duration and duration in (None, ""):
        raise StatusError(f"{status} needs a duration (seconds, or a value part)")
    if not (d.own_duration or d.dot) and duration not in (None, ""):
        raise StatusError(f"{status} keeps its donor's duration; it takes none")
    if dot_damage is not None and not d.dot:
        raise StatusError(f"{status} deals no damage over time; only "
                          f"{', '.join(k for k, x in DONORS.items() if x.dot)} take a damage")
    if key == "Poison" and dot_damage is None:
        raise StatusError("Poison needs a damage (status_damage): its shipped amount "
                          "reads a projectile's own damage")
    if d.dot and dot_damage is None and duration not in (None, ""):
        raise StatusError(f"{status} takes a duration only with a damage (status_damage)")
    if d.dot and dot_damage is not None and duration in (None, ""):
        duration = d.dot_seconds
    if not custom and amount not in (None, ""):
        raise StatusError(f"{status} keeps its donor's amount; only a custom status takes one")
    c = ef.component(damage)
    if not c.cls.endswith("CpntDamageSettings"):
        raise StatusError(f"{damage!r} is not a damage record")
    obj = debuff_of(donor_raw, d.modifier)
    mod = f"Skill {talent} {label} On {damage}"
    if any(x.name == mod for x in ef.graph().components):
        raise StatusError(f"{damage!r} already applies {status} for {talent!r}")
    rename = {d.modifier: mod, **{n: f"{mod} {n}" for n in d.numbers}}
    groups = {donor.component(n).group: c.group for n in rename}
    try:
        ef.clone(list(rename), rename=rename, group=groups, source=donor,
                 seed=f"{seed}:{talent}:{status}:{damage}")
        ef.add_subobject(damage, _DEBUFFS, donor, obj,
                         refs={donor.component(d.modifier).guid: mod}, switch=switch)
        for field, v in (("duration", duration if (d.own_duration or d.dot) else None),
                         ("amount", amount if custom else None)):
            if v in (None, ""):
                continue
            if isinstance(v, str):
                ef.set_ref(mod, field, v)
            elif field == "duration" and d.dot_duration:
                # the copied modifier reads its duration from a copied number
                ef.set_value(f"{mod} {d.dot_duration}", "value", float(v))
            else:
                ef.set_value(mod, field, float(v))
        if dot_damage is not None:
            from .ability_edit import AbilityEditError, _scale_with_level
            try:
                _scale_with_level(ef, mod, float(dot_damage) / 100.0, f"{seed}:dot")
            except AbilityEditError as e:
                raise StatusError(f"{damage!r}: {e}") from e
        if custom:
            ef.set_value(mod, "modifier_id", named_id.of(status))
    except GE.EntityEditError as e:
        raise StatusError(f"{damage!r}: {e}") from e


def donor_of(status: str) -> tuple[GE.EntityFile, bytes]:
    """The shipped entity holding ``status``'s donor debuff (game install or mirror)."""
    from . import corpus
    key = _donor_key(status)
    if key not in DONORS:
        raise StatusError(f"unknown status {status!r}; one of {', '.join(DONORS)}")
    raw = corpus.read(DONORS[key].rel)
    if raw is None:
        raise StatusError(f"{status}'s donor {DONORS[key].rel} is not in the game files")
    return GE.EntityFile(raw), raw


def apply_status(raw: bytes, donor_raw: bytes, *, damage: str, status: str, switch: str,
                 talent: str, seed: str = "", scope: str = "",
                 duration: float | str | None = None,
                 amount: float | str | None = None,
                 dot_damage: float | None = None) -> bytes:
    """Return ``raw`` with damage record ``damage`` also putting ``status`` on
    whoever it hits while ``switch`` (a state or true/false value of this file)
    is on (step 3). ``status`` is a vanilla name or a custom ``"<mod id>:<Name>"``."""
    if _donor_key(status) not in DONORS:
        raise StatusError(f"unknown status {status!r}; one of {', '.join(STATUSES)}")
    ef = GE.EntityFile(raw, scope)
    add_status(ef, GE.EntityFile(donor_raw), donor_raw, damage=damage, status=status,
               switch=switch, talent=talent, seed=seed, duration=duration, amount=amount,
               dot_damage=dot_damage)
    return ef.to_bytes()


def damages(files: list[tuple[str, bytes]], hero: str) -> list[dict]:
    """``[{file, damage, ability, where}]``: the damage records of ``hero``'s
    abilities a status can be added to (the hero's own file, and entities that
    already read the hero), named by ability as ``talent_range.candidates``."""
    from .talent_range import _GROUP_ABILITY, reads_owner
    main = f"Hero_{hero}"
    owner = f"Heroes\\{main}\\{main}.entity.ot"
    out = []
    for stem, raw in files:
        if stem != main and not reads_owner(raw, owner):
            continue
        graph = EG.parse(raw)
        # A hit outside the hero's file is switched by a reader of the hero,
        # which only runs when the entity's start-up state switches it on
        # (Merlin's meteor reads the hero but switches no reader on).
        if stem != main and startup_state(graph, owner) is None:
            continue
        for c in graph.components:
            if not c.cls.endswith("CpntDamageSettings") or c.group.startswith("Skill"):
                continue
            ability = next((a for g, a in _GROUP_ABILITY if c.group.startswith(g)), None) \
                or next((a for g, a in _GROUP_ABILITY if c.name.startswith(g.split()[1] + " ")
                         or c.name.startswith(g)), None)
            out.append({"file": stem, "damage": c.name, "ability": ability,
                        "where": None if stem == main else stem.removeprefix(main + "_")})
    return out
