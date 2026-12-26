"""A frame hero's stances: named modes, one on at a time (#678).

Wukong's stances are a state machine (``oCEntityCpntStateMachineSettings``,
"Stance State Machine"): a list of persistent states of which only one is on;
switching one on switches the others off. His "Child Event Initialize"
switches the machine on with a starting stance, and a stance switch is an
event that switches the next stance's state on.

``[content.frame.stances] names = ["Fire", "Ice"]`` writes:

- ``State Stance <Name>`` per stance, and the machine holding them;
- ``Event Stance To <Name>``: a one-frame event switching that stance on (a
  kit step ``{ stance = "<Name>" }`` fires it);
- ``Event Stance Next``: on to the next stance in ``names``, the last going
  back to the first (a kit step ``{ stance = "next" }``). Each stance has a
  tester switching from it to the next one, run in turn from one list; the
  first that passes also switches a lock on, which the others test, so one
  step moves one stance on. The list's last entry switches the lock off.

The first stance is on from the start (Hero_Common's "Child Event Initialize
Hero Common", as a passive button's state). A talent's ``add_stats`` entry
reads a stance's state with ``when = { stance = "<Name>" }`` (``condition``).
"""
from __future__ import annotations

import re

from . import entity_parts as P
from . import talent_writer as TW
from .entity_graph_edit import EntityFile

MACHINE = "oCEntityCpntStateMachineSettings"
GROUP = "Stances"
NEXT = "next"
INIT = "Child Event Initialize Hero Common"
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9 ]{0,23}")


class StanceError(ValueError):
    pass


def parse(raw) -> list[str]:
    """``frame.stances`` checked: its ``names``, in order (the first is on
    from the start)."""
    if raw is None:
        return []
    if not isinstance(raw, dict) or set(raw) != {"names"}:
        raise StanceError('stances is { names = ["<Name>", "<Name>", ...] }')
    names = raw["names"]
    if not isinstance(names, list) or not 2 <= len(names) <= 8:
        raise StanceError("stances.names is a list of 2 to 8 names")
    for n in names:
        if not isinstance(n, str) or not _NAME.fullmatch(n) or n.strip() != n:
            raise StanceError(f"stances.names: {n!r} is not a name (a letter, then letters, "
                              "digits and spaces, at most 24)")
        if n.lower() == NEXT:
            raise StanceError('stances.names: "next" is the step that moves to the next stance')
    if len({n.lower() for n in names}) != len(names):
        raise StanceError("stances.names: each name once")
    return list(names)


def state(name: str) -> str:
    """The state that is on while stance ``name`` is."""
    return f"State Stance {name}"


def switch(name: str) -> str:
    """The part a kit step ``{ stance = name }`` fires."""
    return "Event Stance Next" if name.lower() == NEXT else f"Event Stance To {name}"


def find(names: set[str], name: str) -> str:
    """The stance ``name`` (any case) as the hero declares it."""
    hit = next((n.removeprefix("State Stance ") for n in names
                if n.startswith("State Stance ") and n[13:].lower() == name.lower()), None)
    if hit is None:
        raise StanceError(f"no stance {name!r}: declare it in [content.frame.stances] names")
    return hit


def init_event(ef: EntityFile, hero_common: EntityFile, seed: str) -> str:
    """Hero_Common's init event, overridden in ``ef`` (once): what runs as the
    hero is set up."""
    from .entity_graph_edit import kind_label
    if not any(c.name == INIT for c in ef.graph().components):
        anc = hero_common.component(INIT)
        ef.clone([anc.path], rename={anc.name: anc.name}, seed=f"{seed}:init-hc",
                 source=hero_common)
        ef.set_override(anc.name, anc.guid, f"[{kind_label(anc.cls)}] Hero_Common\\{anc.path}")
    return INIT


def add(ef: EntityFile, hero_common: EntityFile, names: list[str], *, seed: str) -> None:
    """Write stances ``names`` into the hero ``ef`` (see the module)."""
    w = TW.TalentWriter(ef, f"{seed}:stances", GROUP)
    # Wukong's stance states: persistent, mode 2.
    states = [w.state(state(n), flags=TW.PERSISTENT, mode=2) for n in names]
    for n, st in zip(names, states, strict=True):
        w.state(switch(n), activates=[st])
    lock = w.state("State Stance Switching", flags=TW.PERSISTENT)
    testers = []
    for i, n in enumerate(names):
        to = names[(i + 1) % len(names)]
        step = w.state(f"Event Stance {n} To Next", activates=[TW.link_to(ef, switch(to)), lock])
        testers.append(w.gate(f"Stance {n} Next Tester", on=states[i], off=lock, then=step))
    done = w.state("Event Stance Next Done", deactivates=[lock])
    w.state(switch(NEXT), activates=[*testers, done])
    w._add(MACHINE, "Stance State Machine", {"flag_1": False, "states": states},
           flags=0x1, mode=0)
    init = init_event(ef, hero_common, seed)
    ef.add_ref(init, "activates", "Stance State Machine")
    ef.add_ref(init, "activates", state(names[0]))


def link(ef: EntityFile, name: str) -> P.Link:
    """A reference to stance ``name``'s state in ``ef``."""
    return TW.link_to(ef, state(find({c.name for c in ef.graph().components}, name)))
