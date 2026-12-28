"""What a hero's button spawns tells the hero when it hits or kills.

A talent's ``quest`` / ``proc`` and a hook's ``on`` hear a damage record's own
event (``talent_quest.source_steps``), and that record must be in the hero's
file. A projectile's, a lob's or a placed hit area's record is in the spawned
entity, so the hero never heard it. Here the hero's copy of that entity sends
its owner a named event from the same record events (the sender a projectile's
``gain`` uses, played 2026-12-12), and ``source_steps`` listens for it. A
"first_hit" is told once by each entity spawned, at its first hit.

There is one event per button, so each button's shots are heard apart from the
others'. What a button's own steps fire is that button's. What a lent button
fires is told by the ability each damage record counts as, as the lent button's
own records are; one projectile serves three of Juliet's buttons, so a record
that reads its ability from a part is tested as it lands.

What a proc or a hook spawns belongs to no button and reports nothing, so it
can never set itself off again. Spawned characters (summons, pets, a hero's
bear) are not heard: their records include the damage they take.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass

from . import entity_components as EC
from . import entity_fields as EF
from . import entity_graph as EG
from . import entity_parts as P
from . import hero_frame as HF
from . import projectile_frame as PF
from . import talent_writer as TW
from .entity_graph_edit import EntityFile

#: A damage record's on_hit / on_kill (``talent_quest.EVENTS``).
EVENTS = {"hit": "ref_32", "kill": "ref_33"}
#: What a report hears when that is not its own name: a first hit is a hit that
#: a lasting state lets through once. The record's own on_first_hit (ref_41)
#: runs on every landing of a projectile (``PF.ONCE``).
_HEARS = {"first_hit": "hit"}
_DAMAGE = "oCDtEntityCpntDamageSettings"
#: The ability a record counts as (``hero_ability.DAMAGE_TYPE``).
_ABILITY = "value_35"
#: oCEntityCpntIntTestSettings' operator for "equals": Piper's projectile tests
#: its Power Level against 1, 2 and 3 with it to tell her three buttons apart.
_EQUALS = 0
#: The shared projectile's state for a hit on a character, which switches on the
#: empty one (``PF.IMPACT_HOOK``) shipped projectiles hang their own parts on.
_IMPACT = "Event On Impact Character"
#: Records that never hit an enemy character.
_NOT_ENEMIES = re.compile(r"\b(Props?|Self|Heroes)\b")

#: button -> event -> the named event.
Reports = dict[str, dict[str, str]]


class HitReportError(ValueError):
    pass


def event_name(hid: str, button: str, event: str) -> str:
    """The named event hero ``hid`` is sent (a projectile's ``gain`` event has
    no ``BUTTON`` part, so the two never share a name)."""
    return f"RSMM_{hid}_BUTTON_{button}_{event}".upper()


@dataclass
class _Record:
    """A damage record the entity ends up with. ``ability`` is the number it
    counts as, or the part it reads it from (and the reader's key)."""
    part: EG.Component
    ability: int | tuple[P.Link, int]


def _guid(c: EG.Component) -> bytes:
    """A part's identity: an override is the part it overrides."""
    return c.override.guid if c.override is not None else c.guid


def _chain(raw: bytes, name: str, read) -> list[EntityFile]:
    """The entity and every entity it inherits from, nearest first."""
    out, todo, seen = [EntityFile(raw, name)], list(EC.parents(raw)), set()
    while todo:
        ref = todo.pop(0)
        if ref in seen:
            continue
        seen.add(ref)
        r = read(ref)
        if r:
            out.append(EntityFile(r, ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")))
            todo += EC.parents(r)
    return out


def _ability(c: EG.Component, same: dict[bytes, bytes]) -> int | tuple[P.Link, int]:
    f = EF.named(c, _ABILITY)
    if f is None:
        return -1
    if "<-" not in f.text:
        return int(f.text.split()[-1])
    label = f.text.split("<-", 1)[1].strip()
    ref = next(r for r in c.refs if r.path == label)
    body = c.body[f.offset:f.offset + f.size]
    at = body.index(label.encode("latin-1")) + len(label) + 4      # past the link's end mark
    return (P.Link(same.get(ref.guid, ref.guid), label),
            struct.unpack_from("<I", body, at)[0])


def _records(chain: list[EntityFile]) -> list[_Record]:
    """The records that can hit an enemy, each once, from the nearest file that
    has or overrides it; none for a character."""
    if any(a.name == "Character_Common" for a in chain):
        return []
    same = {c.guid: _guid(c) for a in chain for c in a.graph().components}
    out, seen = [], set()
    for a in chain:
        for c in a.graph().components:
            if c.cls != _DAMAGE or _guid(c) in seen:
                continue
            seen.add(_guid(c))
            if not _NOT_ENEMIES.search(c.name):
                out.append(_Record(c, _ability(c, same)))
    return out


def buttons(raw: bytes, read, reports: Reports, button: str = "") -> set[str]:
    """Which of ``reports``' buttons the entity's hits can be told as: ``button``
    when its own steps fire it, else by the abilities its records count as."""
    from .hero_ability import DAMAGE_TYPE
    records = _records(_chain(raw, "entity", read))
    if button:
        return {button} & set(reports) if records else set()
    return {b for b in reports for r in records
            if not isinstance(r.ability, int) or r.ability == DAMAGE_TYPE[b]}


def _fires(c: EG.Component, field: str) -> str | None:
    f = EF.named(c, field)
    if f is None or "<-" not in f.text:
        return None
    return f.text.split("<-", 1)[1].strip().rsplit("\\", 1)[-1]


def _own(ef: EntityFile, chain: list[EntityFile], part: str) -> EG.Component | None:
    """``part`` as the entity's own: an inherited one is overridden, from the
    nearest file that has it. None when no file has."""
    if not any(c.name == part for c in ef.graph().components):
        src = next((a for a in chain[1:]
                    if any(c.name == part for c in a.graph().components)), None)
        if src is None:
            return None
        HF.fill_slot(ef, src, part, seed=f"{ef.name}:report")
    return ef.component(part)


def _tells_base(chain: list[EntityFile], c: EG.Component) -> bool:
    """Whether a projectile's record ``c`` switches on a state at either event.
    One that does not (the hit on neutral things it flies through) is no hit of
    the shot's."""
    told = {_fires(c, f) for f in EVENTS.values()}
    return any(x.name in told and x.cls.endswith("StateSettings")
               for a in chain for x in a.graph().components)


def _hook(ef: EntityFile, chain: list[EntityFile], read, c: EG.Component, event: str,
          projectile: bool) -> str | None:
    """The state of the entity's own that record ``c`` switches on at ``event``,
    or None for a projectile's record that tells its base nothing."""
    field = EVENTS[event]
    now = _fires(c, field)
    if projectile and now is None and not _tells_base(chain, c):
        return None
    if projectile and now == _IMPACT:
        now = PF.IMPACT_HOOK
    part = _own(ef, chain, now) if now else None
    if part is not None and part.cls.endswith("StateSettings"):
        return part.name
    if projectile and now is not None:
        return None
    # Nothing on the event yet, or a part that is no state (an effect, a
    # sound): a state of its own, which still switches that part on.
    if _own(ef, chain, c.name) is None:
        raise HitReportError(f"{ef.name}: no damage record {c.name!r}")
    # A projectile's records share one, as they share the base's. A record that
    # several buttons hear already has it.
    state = f"Event On {'Projectile' if projectile else c.name} {event.title()} Report"
    if not any(x.name == state for x in ef.graph().components):
        PF.empty_state(ef, read, state, seed=f"{ef.name}:report:{state}")
        if part is not None:
            ef.add_ref(state, "activates", part.name)
    ef.set_ref(c.name, field, state)
    return state


def write(raw: bytes, name: str, read, reports: Reports, *, by_ability: bool) -> bytes:
    """The entity's bytes, sending its owner ``reports[button][event]`` each
    time one of its records hits or kills a character (a first hit: once).
    ``by_ability``: only for the records that count as that button, else for
    all of them."""
    from .hero_ability import DAMAGE_TYPE
    from .talent_quest import event_title
    chain = _chain(raw, name, read)
    ef = chain[0]
    records = _records(chain)
    projectile = any(a.name == "Projectile_Model" for a in chain)
    w = TW.TalentWriter(ef, f"{name}:report", "Owner Notify")
    for button, events in sorted(reports.items()):
        n = DAMAGE_TYPE[button]
        for event, sent in sorted(events.items()):
            heard = _HEARS.get(event, event)
            links: list[tuple[str, int | tuple[P.Link, int]]] = []
            for r in records:
                if by_ability and isinstance(r.ability, int) and r.ability != n:
                    continue
                hook = _hook(ef, chain, read, r.part, heard, projectile)
                # records that share a state and an ability are one report
                test = r.ability if by_ability and not isinstance(r.ability, int) else n
                known = [t if isinstance(t, int) else t[0].guid for h, t in links if h == hook]
                if hook and (test if isinstance(test, int) else test[0].guid) not in known:
                    links.append((hook, test))
            if not links:
                raise HitReportError(
                    f"{name}: {button} listens for its {heard}s, but no damage record of it "
                    "switches on a state at a hit or a kill (ref_32, ref_33)")
            seed = f"{name}:report:{button}:{event}"
            sender = PF.owner_sender(ef, read, sent, seed=seed)
            if event == "first_hit":
                # past the ability test, so another button's hit does not use it up
                once = f"{button.title()} {event_title(event)} Report Once"
                PF.lasting_state(ef, read, once, seed=f"{seed}:once")
                ef.add_ref(once, "activates", sender)
                sender = once
            for k, (hook, test) in enumerate(links, 1):
                fires = sender
                if not isinstance(test, int):
                    fires = f"{button.title()} {event_title(event)} Report Tester {k}"
                    _ability_gate(w, fires, *test, n, then=sender)
                ef.add_ref(hook, "activates", fires)
    return ef.to_bytes()


def _ability_gate(w: TW.TalentWriter, name: str, source: P.Link, key: int, n: int, *,
                  then: str) -> None:
    """Switch ``then`` on only when the ability ``source`` holds is ``n``."""
    now = P.Num(P.INT, bytes(4), source=source, key=key)
    test = w.sub("oCEntityCpntIntTestSettings", P.num_bytes(now, w.ci)
                 + P.num_bytes(P.Num.int(n), w.ci) + struct.pack("<I", _EQUALS))
    none = P.Link()
    w._add("oCEntityCpntTesterSettings", name, {
        "on_true": TW.link_to(w.ef, then), "ref_2": none, "on_false": none, "ref_4": none,
        "test": w.obj("oCCombinerCpntTestSettings", b"\x00\x01" + struct.pack("<II", 1, test)),
        "ref_6": none, "ref_7": none}, flags=0x10001)
