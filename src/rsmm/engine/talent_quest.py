"""A frame hero talent's ``quest`` and ``proc`` keys (#627).

``quest = { count = "kill", by = "power", times = 20, reward = { add_stats = [...] } }``:
count something while the talent is owned; at ``times`` the quest is complete
and the reward's stats apply from then on. It is Red's quest, the shape Blood
Wolf rebuilt by hand for each of its quest talents (playtested there): Red's
counter (named events count it up), a complete state the counter switches on
when full, and a gate that counts only while the talent is owned and the quest
is not complete. Each count also fires Hero_Common's quest feedback.
``per_step = [ { stat, values, percent } ]`` is what every count gives, as Red's
own quests do: a modifier reading the counter times the card's number.

``proc = { on = "hit", by = "attack", cooldown = 3, when = { chance = 0.25 }, hits = [...] }``:
each time it happens while the talent is owned, at most once every
``cooldown`` seconds (Romeo's Love Shield gate, as ``add_stats``' ``cooldown``),
the hits land as a talent action's do. ``when`` takes the conditions a bonus
takes (``condition.REGISTRY``), tested first, and ``chance``, rolled next
(Aladdin's "Attack Spawns DS" roll: a one-frame state running a Basic Random),
so a failed roll does not start the cooldown.

What counts (``count`` / ``on``) is a damage record's own event, as the
shipped quests hear it: "hit" is its ``on_hit`` (each enemy a hit lands on),
"kill" its ``on_kill``, "first_hit" its ``on_first_hit`` (once per hit, however
many enemies it lands on). ``by`` names whose records: a button's (the records
the hero's buttons write, by the ability they count as), or ``bleed`` for the
Bleed damage over time (Character_Common's record, overridden in the hero's
own file, as Blood Wolf does). What a button spawns (a projectile, a lob, a
placed hit) has its record in its own file and tells the hero by a named event
(``engine/hit_report.py``); what a summon or a pet hits is not heard.

The parts are written into the hero's file in two places. ``talent_effects``
writes each talent's own machinery (``quest`` / ``proc_trigger`` here), ending
in a part the source fires. The source has to reach inherited parts, so it is
a list of edit steps (:func:`source_steps`) run with the frame's edits.
"""

from __future__ import annotations

import hashlib
import struct

from . import condition
from . import entity_fields as EF
from . import entity_graph as EG
from . import entity_parts as P
from . import talent_add_stat as TA
from . import talent_writer as TW
from .entity_graph_edit import EntityFile

QUEST_KEYS = frozenset({"count", "by", "times", "reward", "per_step"})
PROC_KEYS = frozenset({"on", "by", "cooldown", "when", "hits"})
REWARD_KEYS = frozenset({"add_stats"})
#: What a source hears: the damage record field it hooks.
EVENTS = {"hit": "ref_32", "kill": "ref_33",    # a damage record's on_hit / on_kill
          "first_hit": "ref_41"}                # and on_first_hit
_EVENT_WORDS = " | ".join(f'"{e}"' for e in EVENTS)
BUTTONS = ("attack", "power", "special", "defense", "trait", "ultimate", "dash")
BY = (*BUTTONS, "bleed")
#: The Bleed damage over time's record (Character_Common, "Debuff Bleed").
BLEED_RECORD = "Bleed Damage"
CHARACTER_COMMON = "Character_Common/Character_Common"

#: Red's quest parts the counter and its count-up event are copied from.
RED = "Heroes\\Hero_Red\\Hero_Red.entity.ot"
_RED_GROUP = "Skill Primary Wolf Quest"
_RED_COUNTER = "Skill Primary Wolf Quest Proc Counter"
_RED_INC = "PRIMARY_WOLF_QUEST_PROC_COUNTER_INC Event Sender"
#: A proc's ``every``: Piper's Ghost Notes counter (mode 0, bytes_1 = 1; a
#: quest's is mode 1). It fires its full state on reaching its max, holds
#: there, and the next count-up wraps it to 0 without counting: played
#: 2026-12-12, max 3 fired on the 3rd hit and then every 4th. So Piper tests
#: the counter first and sends the count-up twice when it is at its max (its
#: Notify At Max Tester); a second send from the full state itself did nothing
#: (played the same day: the sender was already on in that frame).
PIPER = "Heroes\\Hero_Piper\\Hero_Piper.entity.ot"
_PIPER_GROUP = "Skill Attack Ghost Notes"
_PIPER_COUNTER = "Skill Attack Ghost Notes Counter"
_PIPER_INC = "SKILL_ATTACK_GHOST_NOTES_COUNTER_INC Event Sender"
#: A counter's int reads: its count and its max (Piper's at-max test).
_COUNT, _COUNT_MAX = TW.READ_COUNT, 0x11ED9B6E
#: Hero_Common's quest feedback, which every shipped quest fires.
_ON_PROC, _ON_COMPLETE = "Event On Quest Proc", "Event On Quest Complete"


class QuestError(ValueError):
    pass


def event_title(event: str) -> str:
    """``event`` as part names spell it ("First Hit")."""
    return event.replace("_", " ").title()


def _by(spec: dict, where: str, event: str) -> list[str]:
    by = spec.get("by", list(BUTTONS))
    by = [by] if isinstance(by, str) else by
    if not isinstance(by, list) or not by or not all(b in BY for b in by):
        raise QuestError(f"{where}.by is one of {', '.join(BY)}, or a list of them")
    if event == "first_hit" and "bleed" in by:
        raise QuestError(f"{where}.by: first_hit counts a button's hits, and bleed is no "
                         "button; it takes hit or kill")
    return list(by)


def parse_source(spec: dict, where: str) -> tuple[str, list[str]]:
    """``(on, by)`` of a hook that hears hits or kills, checked."""
    if spec.get("on") not in EVENTS:
        raise QuestError(f"{where}.on is one of {', '.join(EVENTS)}")
    return spec["on"], _by(spec, where, spec["on"])


def _quest_stats(entries, where: str, always: str) -> list[dict]:
    """A quest's stat entries, checked. ``always`` says why none of them takes
    a condition or a time."""
    if not isinstance(entries or [], list):
        raise QuestError(f"{where} is a list of {{ stat, values, percent }}")
    for e in entries or []:
        if not isinstance(e, dict) or not e.get("stat"):
            raise QuestError(f"{where}: each is {{ stat, values, percent }}")
        if extra := set(e) - {"stat", "values", "percent"}:
            raise QuestError(f"{where}: {always}; no {', '.join(sorted(extra))}")
        if held := TA.held_state(e["stat"]):
            raise QuestError(f"{where}: {held} is held only for a while "
                             f"(during, after or on), and {always}")
    return list(entries or [])


def parse_quest(spec, where: str) -> dict:
    """``spec`` checked: ``{count, by, times, add_stats, per_step}``."""
    if not isinstance(spec, dict) or set(spec) - QUEST_KEYS:
        raise QuestError(f"{where} is {{ count = {_EVENT_WORDS}, by = <button | bleed>, "
                         "times = <n>, reward = { add_stats = [...] }, "
                         "per_step = [...] }")
    if spec.get("count") not in EVENTS:
        raise QuestError(f"{where}.count is one of {', '.join(EVENTS)}")
    times = spec.get("times")
    if not isinstance(times, int) or isinstance(times, bool) or not 1 <= times <= 9999:
        raise QuestError(f"{where}.times is a whole number from 1 to 9999")
    reward = spec.get("reward") or {}
    if not isinstance(reward, dict) or set(reward) - REWARD_KEYS:
        raise QuestError(f"{where}.reward is {{ add_stats = [...] }}")
    per_step = _quest_stats(spec.get("per_step"), f"{where}.per_step",
                            "what a count gives stays on")
    for e in per_step:
        if not TA.grows_by_step(e["stat"]):
            raise QuestError(f"{where}.per_step: {e['stat']!r} does not grow by the step; "
                             "give it as a reward")
    return {"count": spec["count"], "by": _by(spec, where, spec["count"]), "times": times,
            "add_stats": _quest_stats(reward.get("add_stats"), f"{where}.reward.add_stats",
                                      "a reward is always on once the quest is done"),
            "per_step": per_step}


def parse_proc(spec, where: str) -> dict:
    """``spec`` checked: ``{on, by, cooldown, when, chance, every, hits}``, ``when``
    its state conditions, ``chance`` and ``every`` out of it."""
    if not isinstance(spec, dict) or set(spec) - PROC_KEYS:
        raise QuestError(f"{where} is {{ on = {_EVENT_WORDS}, by = <button | bleed>, "
                         "cooldown = <seconds>, when = {...}, hits = [...] }")
    if spec.get("on") not in EVENTS:
        raise QuestError(f"{where}.on is one of {', '.join(EVENTS)}")
    cd = spec.get("cooldown", 0)
    if not isinstance(cd, int | float) or isinstance(cd, bool) or not 0 <= cd <= 600:
        raise QuestError(f"{where}.cooldown is seconds from 0 to 600")
    try:
        when, events = condition.parse_event(spec["when"]) if "when" in spec else ({}, {})
    except condition.ConditionError as e:
        raise QuestError(f"{where}: {e}") from e
    if not spec.get("hits"):
        raise QuestError(f"{where} needs hits = [...]")
    return {"on": spec["on"], "by": _by(spec, where, spec["on"]), "cooldown": float(cd),
            "when": when, "chance": events.get("chance", 1.0),
            "every": events.get("every", 1), "hits": spec["hits"]}


def counter_name(talent: str) -> str:
    return f"{talent} Quest Counter"


def complete_state(talent: str) -> str:
    return f"State {talent} Quest Complete"


def _event_names(scope: str, talent: str, kind: str = "Q",
                 length: int = 35) -> tuple[str, str]:
    """The counter's count-up / count-down event names: as long as the copied
    counter's (Red's quest counter: 35 characters, Piper's Ghost Notes: 36;
    the counter's bytes are rewritten in place, as Blood Wolf does) and unique
    to the hero, talent and ``kind`` (Q: a quest, E: a proc's ``every``)."""
    h = hashlib.sha1(f"{scope}\0{talent}".encode()).hexdigest()[:length - 11].upper()
    return f"RSMM_{kind}_{h}_INC", f"RSMM_{kind}_{h}_DEC"


def _lstr(s: str) -> bytes:
    return struct.pack("<I", len(s)) + s.encode("latin-1")


def _common(hero_common: EntityFile, name: str) -> P.Link:
    c = next((c for c in hero_common.graph().components if c.name == name), None)
    if c is None:
        raise QuestError(f"Hero_Common has no {name!r}")
    return P.Link(c.guid, f"[State] Hero_Common\\{c.group}\\{c.name}")


def add_complete_state(ef: EntityFile, hero_common: EntityFile, talent: str,
                       seed: str) -> str:
    """The quest's complete state, written before the reward's stats hang off it."""
    w = TW.TalentWriter(ef, f"{seed}:complete", f"Skill {talent}")
    w.state(complete_state(talent), activates=[_common(hero_common, _ON_COMPLETE)],
            flags=TW.PERSISTENT)
    return complete_state(talent)


def quest(ef: EntityFile, hero_common: EntityFile, *, talent: str, owned: str, times: int,
          scope: str, seed: str, read) -> str:
    """Red's quest on ``talent``: a counter of ``times`` the owned state holds,
    full -> the complete state (``add_complete_state``). Returns the gate a
    source fires: it counts one while the talent is owned and not complete."""
    red_raw = read(RED)
    if red_raw is None:
        raise QuestError("Hero_Red is not readable: the quest counter is copied from it")
    red = EntityFile(red_raw, "Hero_Red")
    counter, inc = counter_name(talent), f"{talent} Quest Inc Sender"
    ef.clone([f"{_RED_GROUP}\\{_RED_COUNTER}", f"{_RED_GROUP}\\{_RED_INC}"],
             rename={_RED_COUNTER: counter, _RED_INC: inc}, group={_RED_GROUP: f"Skill {talent}"},
             seed=f"{seed}:quest", source=red)
    up, down = _event_names(scope, talent)
    ef.set_value(counter, "bytes_6", (_lstr(up) + _lstr(down)).hex(" "))
    ef.set_ref(counter, "ref_3", complete_state(talent))    # on full
    ef.set_ref(counter, "value_5", None)          # its max: Red's reads a selector
    ef.set_value(counter, "value_5", times)
    ef.set_value(inc, "event", up)
    ctl = f"Skill Controller {talent}"
    ef.set_ref(ctl, "value_7", counter)           # the card's "n / times"
    ef.set_value(ctl, "value_8", times)
    ef.add_ref(owned, "while_active", counter)
    w = TW.TalentWriter(ef, f"{seed}:quest", f"Skill {talent}")
    proc = w.state(f"Event On {talent} Quest Proc",
                   activates=[TW.link_to(ef, inc), _common(hero_common, _ON_PROC)])
    gate = f"{talent} Quest Count Tester"
    w.gate(gate, on=TW.link_to(ef, owned), off=TW.link_to(ef, complete_state(talent)),
           then=proc)
    return gate


def trigger_name(talent: str, kind: str, spec: dict) -> str:
    """The part a ``quest`` / ``proc`` source fires (what ``quest`` and
    ``proc_trigger`` return), named before they run."""
    if kind == "quest":
        return f"{talent} Quest Count Tester"
    tag = f"Skill {talent} Proc"
    if spec.get("when"):
        return f"{tag} When Tester"
    if spec.get("every", 1) > 1:
        return f"{tag} Every Tester"
    if spec.get("chance", 1.0) < 1:
        return f"{tag} Chance Tester"
    return f"{tag} Cooldown Tester" if spec["cooldown"] > 0 else f"{tag} Tester"


def proc_trigger(ef: EntityFile, *, talent: str, owned: str, fires: str,
                 cooldown: float, seed: str, chance: float = 1.0,
                 when: dict | None = None, every: int = 1, scope: str = "",
                 read=None) -> str:
    """The part a proc's source fires: it fires state ``fires`` while the
    talent is owned and the conditions of ``when`` hold, at most once every
    ``cooldown`` seconds when one is given, only on every ``every``-th time when
    it is above 1, and only when a roll of ``chance`` passes when it is below 1.
    The order is conditions, count, roll, cooldown: a step that fails leaves
    the later ones as they are."""
    if when:
        then = proc_trigger(ef, talent=talent, owned=owned, fires=fires, cooldown=cooldown,
                            seed=seed, chance=chance, every=every, scope=scope, read=read)
        w = TW.TalentWriter(ef, f"{seed}:proc:when", f"Skill {talent}")
        tag = f"Skill {talent} Proc"
        ctx = condition.Context(ef.graph(), w, owned, tag + condition.label(when))
        try:
            holds = condition.build(when, ctx)
        except condition.ConditionError as e:
            raise QuestError(f"talent {talent!r}: proc: {e}") from e
        w.gate_on(f"{tag} When Tester", on=holds, then=TW.link_to(ef, then))
        return f"{tag} When Tester"
    from .talent_add_stat import _add_limiter
    w = TW.TalentWriter(ef, f"{seed}:proc", f"Skill {talent}")
    tag = f"Skill {talent} Proc"
    then = fires
    if cooldown > 0:
        then = _add_limiter(w, owned=owned, restart=TW.link_to(ef, fires),
                            seconds=cooldown, tag=tag)
    if every > 1:
        if chance < 1:
            then = _chance(w, ef, tag=tag, chance=chance, then=then)
        return _every(ef, w, talent=talent, owned=owned, tag=tag, every=every, then=then,
                      scope=scope, seed=seed, read=read)
    if chance < 1:
        # Aladdin's roll: the owned test fires a one-frame state, which runs
        # the random; a pass fires the cooldown gate (or the proc itself), so
        # a failed roll leaves the cooldown as it is.
        roll = _chance(w, ef, tag=tag, chance=chance, then=then)
        w.gate_on(f"{tag} Chance Tester", on=TW.link_to(ef, owned),
                  then=TW.link_to(ef, roll))
        return f"{tag} Chance Tester"
    if cooldown > 0:
        return then
    # only the owned test: each enemy a hit lands on fires it, however many
    # land in one frame; the proc's own hits count as no ability's, so they
    # never fire it again
    w.gate_on(f"{tag} Tester", on=TW.link_to(ef, owned), then=TW.link_to(ef, fires))
    return f"{tag} Tester"


def _chance(w: TW.TalentWriter, ef: EntityFile, *, tag: str, chance: float, then: str) -> str:
    """A one-frame state rolling ``chance``, firing ``then`` on a pass: its name."""
    roll = w.link(f"{tag} Chance Random", TW.RANDOM, w.group)
    w.state(f"Event {tag} Chance Roll", activates=[roll])
    w.random(f"{tag} Chance Random", chance, then=TW.link_to(ef, then))
    return f"Event {tag} Chance Roll"


def _every(ef: EntityFile, w: TW.TalentWriter, *, talent: str, owned: str, tag: str,
           every: int, then: str, scope: str, seed: str, read) -> str:
    """Piper's Ghost Notes count: the owned test fires a tester asking if the
    counter is at its max; at the max a one-frame state sends the count-up
    twice (the first wraps it to 0), else once. The counter, which the owned
    state holds, fires a one-frame state running ``then`` each time it reaches
    ``every``. Returns the owned test's name."""
    raw = read(PIPER) if read is not None else None
    if raw is None:
        raise QuestError("Hero_Piper is not readable: a proc's every counter is copied "
                         "from it")
    piper = EntityFile(raw, "Hero_Piper")
    counter, inc = f"{tag} Every Counter", f"{tag} Every Inc Sender"
    ef.clone([f"{_PIPER_GROUP}\\{_PIPER_COUNTER}", f"{_PIPER_GROUP}\\{_PIPER_INC}"],
             rename={_PIPER_COUNTER: counter, _PIPER_INC: inc},
             group={_PIPER_GROUP: f"Skill {talent}"}, seed=f"{seed}:every", source=piper)
    up, down = _event_names(scope, talent, "E", len(_PIPER_INC.split()[0]))
    ef.set_value(counter, "bytes_6", (_lstr(up) + _lstr(down)).hex(" "))
    w.state(f"Event {tag} Every", activates=[TW.link_to(ef, then)])
    ef.set_ref(counter, "ref_3", f"Event {tag} Every")      # each full count
    ef.set_ref(counter, "value_5", None)          # its max: Piper's reads a selector
    ef.set_value(counter, "value_5", every)
    ef.set_value(inc, "event", up)
    ef.add_ref(owned, "while_active", counter)
    send = TW.link_to(ef, inc)
    at_max = w.state(f"Event {tag} Every Count Max", activates=[send, send])
    below = w.state(f"Event {tag} Every Count", activates=[send])
    held = TW.link_to(ef, counter)
    test = w.sub("oCEntityCpntIntTestSettings",
                 P.num_bytes(P.Num(P.INT, bytes(4), source=held, key=_COUNT), w.ci)
                 + P.num_bytes(P.Num(P.INT, bytes(4), source=held, key=_COUNT_MAX), w.ci)
                 + struct.pack("<I", 0))                # ==
    combiner = w.obj("oCCombinerCpntTestSettings", b"\x00\x01" + struct.pack("<II", 1, test))
    tester = w._add(TW._TESTER, f"{tag} Every At Max Tester", {
        "on_true": at_max, "ref_2": TW._NONE, "on_false": below, "ref_4": TW._NONE,
        "test": combiner, "ref_6": TW._NONE, "ref_7": TW._NONE}, flags=0x10001)
    w.gate_on(f"{tag} Every Tester", on=TW.link_to(ef, owned), then=tester)
    return f"{tag} Every Tester"


def _records(graph: EG.EntityGraph, ef: EntityFile, by: list[str]) -> list[str]:
    """The hero's own damage records of buttons ``by`` (by the ability each
    counts as, its ``ability_type``)."""
    from .hero_ability import DAMAGE_TYPE
    want = {DAMAGE_TYPE[b] for b in by if b in DAMAGE_TYPE}
    out = []
    for c in graph.components:
        if c.cls != "oCDtEntityCpntDamageSettings" or c.override or c.name == BLEED_RECORD:
            continue
        try:
            kind = ef.get_value(c.name, "value_35")    # the ability it counts as
        except Exception:      # noqa: BLE001 - a record that reads its type elsewhere
            continue
        if kind in want:
            out.append(c.name)
    return out


def _slot(c: EG.Component, field: str) -> str | None:
    """The label of what a record's event slot points at now, or None."""
    f = next((x for x in EF.fields(c) if x.name == field), None)
    if f is None or "<-" not in f.text:
        return None
    return f.text.split("<-", 1)[1].strip()


def source_steps(main: bytes, scope: str,
                 sources: list[tuple[str, str, list[str], str]],
                 spawned: dict[str, dict[str, str]] | None = None) -> list[dict]:
    """Edit steps that make each source's ``fires`` (a part ``talent_effects``
    wrote) run each time a damage record of its ``by`` reports its event (one of
    ``EVENTS``). Sources are ``(label, event, by, fires)``. Each one gets an event
    state of its own; a record's slot switches on one state, which switches on
    every source that hears it: the state already in the slot when the hero
    has one there, else a new one per record. ``spawned`` (button -> event ->
    named event) are the buttons whose spawned entities report their hits."""
    ef = EntityFile(main, scope)
    graph = ef.graph()
    own = {c.name: c for c in graph.components}
    steps: list[dict] = []
    hub: dict[tuple[str, str], str] = {}        # (record, field) -> the state it fires
    overridden = BLEED_RECORD in own
    for label, event, by, fires in sources:
        field = EVENTS[event]
        mine = f"Event On {label} {event_title(event)}"
        steps += [{"event": mine}, {"add_link": f"{mine}.activates", "to": fires}]
        records = _records(graph, ef, by)
        if "bleed" in by:
            if not overridden:
                steps.append({"override": BLEED_RECORD, "from": CHARACTER_COMMON})
                overridden = True
            records.append(BLEED_RECORD)
        told = [spawned[b][event] for b in dict.fromkeys(by) if event in (spawned or {}).get(b, {})]
        for name in told:
            state = f"Event On {name}"
            if (name, event) not in hub:
                hub[(name, event)] = state
                steps += [{"event": state}, {"listen": name, "to": state}]
            steps.append({"add_link": f"{state}.activates", "to": mine})
        if not records and not told:
            raise QuestError(f"{label}: no damage record of {', '.join(by)} to hear")
        for r in records:
            if (r, field) not in hub:
                now = _slot(own[r], field) if r in own else None
                if now is None:
                    hub[(r, field)] = f"Event On {r} {event_title(event)}"
                    steps += [{"event": hub[(r, field)]},
                              {"link": f"{r}.{field}", "to": hub[(r, field)]}]
                else:
                    name = now.rsplit("\\", 1)[-1]
                    if not (name in own and own[name].cls.endswith("StateSettings")):
                        raise QuestError(f"{label}: {r}.{field} already switches on {now}, "
                                         "which is not a state of the hero's own")
                    hub[(r, field)] = name
            link = {"add_link": f"{hub[(r, field)]}.activates", "to": mine}
            if link not in steps:
                steps.append(link)
    return steps
