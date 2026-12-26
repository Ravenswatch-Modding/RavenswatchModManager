"""Conditions on one talent bonus. Each key supplies one active state."""

from __future__ import annotations

import struct
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from . import entity_graph as EG
from . import entity_parts as P
from . import talent_writer as TW


class ConditionError(ValueError):
    pass


@dataclass(frozen=True)
class Context:
    graph: EG.EntityGraph
    writer: TW.TalentWriter
    owned: str
    tag: str


@dataclass(frozen=True)
class Condition:
    normalise: Callable[[Any], Any]
    label: Callable[[Any], str]
    state: Callable[[Context, Any], P.Link]


def _button(value) -> str:
    from .talent_add_stat import ABILITIES
    if not isinstance(value, str) or value.upper() not in ABILITIES:
        raise ConditionError(f"unknown ability {value!r}; use one of {', '.join(ABILITIES)}")
    return value.upper()


def _during(ctx: Context, button: str) -> P.Link:
    from .talent_add_stat import AddStatError, ability_state
    try:
        state = ability_state(ctx.graph, button)
    except AddStatError as e:
        raise ConditionError(f"when.during: {e}") from e
    return TW.link_to(ctx.writer.ef, state.name)


def _stance_name(value) -> str:
    if not isinstance(value, str) or not value:
        raise ConditionError(f"a stance's name, got {value!r}")
    return value


def _stance(ctx: Context, name: str) -> P.Link:
    from . import hero_stance as HS
    try:
        return HS.link(ctx.writer.ef, name)
    except HS.StanceError as e:
        raise ConditionError(f"when.stance: {e}") from e


#: Status -> (shared entity, the state it holds on while the character carries
#: that status). Each is held by the shared entity's own Modifier Listener on
#: the status's stat key ("Bleed Modifier Listener" holds "State Bleeding"),
#: read off Character_Common and Hero_Common 2026-12-12. Haste, Poison and
#: Concealed have no such listener: the talent gets its own
#: (:data:`LISTENED_STATUSES`).
STATUS_STATES = {
    "Bleed": ("Character_Common", "State Bleeding"),
    "Chilled": ("Character_Common", "State Have Chilled Modifier"),
    "Ignite": ("Character_Common", "State Have Ignite Modifier"),
    "Marked": ("Character_Common", "State Marked"),
    "Regeneration": ("Character_Common", "State Has Regeneration Modifier"),
    "Resistant": ("Character_Common", "State Resistant"),
    "Rooted": ("Character_Common", "State Rooted"),
    "Shield": ("Character_Common", "State Shielded"),
    "Strength": ("Character_Common", "State Has Strength Modifier"),
    "Vulnerable": ("Character_Common", "State Vulnerable"),
    "Weak": ("Character_Common", "State Weak"),
    "Cursed": ("Hero_Common", "State Status Cursed"),
    "Disease": ("Hero_Common", "State Status Disease"),
}


#: Statuses no shared entity tracks with a state: the talent gets a Modifier
#: Listener of its own on the status's stat key, a copy of Character_Common's
#: "Chilled Modifier Listener", holding a new state (Piper's rat pet listens
#: for its own modifier this way).
LISTENED_STATUSES = ("Haste", "Poison", "Concealed")
_LISTENER_DONOR = "Chilled Modifier Listener"


def _status_name(value) -> str:
    known = (*STATUS_STATES, *LISTENED_STATUSES)
    want = value.strip().lower() if isinstance(value, str) else None
    hit = next((k for k in known if k.lower() == want), None)
    if hit is None:
        raise ConditionError(f"unknown status {value!r}; use one of {', '.join(known)}")
    return hit


def _listened_status(ctx: Context, status: str) -> P.Link:
    """A state held on while the hero carries ``status``, while the talent is
    owned: a copy of Character_Common's Chilled Modifier Listener on the
    status's stat key, run by the owned state."""
    from . import entity_graph_edit as GE
    from .item_modifier import resolve_stat
    from .talent_add_stat import character_common
    raw = character_common()
    if raw is None:
        raise ConditionError("when.status: Character_Common is not readable; the status "
                             "listener is copied from it")
    w, ef = ctx.writer, ctx.writer.ef
    cc = GE.EntityFile(raw, "Character_Common")
    donor = cc.component(_LISTENER_DONOR)
    name, held = f"{ctx.tag} Listener", f"State {ctx.tag} Carried"
    link = w.state(held, flags=TW.PERSISTENT)
    ef.clone([f"{donor.group}\\{donor.name}"], rename={donor.name: name},
             group={donor.group: w.group}, seed=f"{w.seed}:{name}", source=cc)
    ef.set_value(name, "bytes_3", struct.pack("<I", resolve_stat(status)).hex(" "))
    ef.set_ref(name, "ref_6", held)
    ef.add_ref(ctx.owned, "while_active", name)
    return link


def _status(ctx: Context, status: str) -> P.Link:
    from .talent_add_stat import AddStatError, _common_state
    if status in LISTENED_STATUSES:
        return _listened_status(ctx, status)
    base, name = STATUS_STATES[status]
    try:
        return _common_state(name, base)
    except AddStatError as e:
        raise ConditionError(f"when.status: {e}") from e


REGISTRY = {
    "during": Condition(_button, lambda button: f" During {button}", _during),
    "stance": Condition(_stance_name, lambda name: f" In {name}", _stance),
    "status": Condition(_status_name, lambda status: f" While {status}", _status),
}


def parse(raw) -> dict:
    """Normalise in registry order so TOML key order cannot change names or GUIDs."""
    known = ", ".join(REGISTRY)
    if not isinstance(raw, dict) or not raw:
        raise ConditionError(f"when must be a non-empty table with keys from {known}")
    for key in raw:
        if key not in REGISTRY:
            raise ConditionError(f"unknown when key {key!r}; use one of {known}")
    parsed = {}
    for key, condition in REGISTRY.items():
        if key in raw:
            try:
                parsed[key] = condition.normalise(raw[key])
            except ConditionError as e:
                raise ConditionError(f"when.{key}: {e}") from e
    return parsed


def label(parsed: dict) -> str:
    return "".join(REGISTRY[key].label(value) for key, value in parsed.items())


def build(parsed: dict, ctx: Context, window: P.Link | None = None) -> P.Link:
    """One state for all conditions, including the window if present."""
    states = [window] if window is not None else []
    states.extend(REGISTRY[key].state(ctx, value) for key, value in parsed.items())
    if len(states) == 1:
        return states[0]
    w = ctx.writer
    held = w.state(f"{ctx.tag} Condition", flags=TW.PERSISTENT)
    tester = f"{ctx.tag} Condition Tester"
    w.holder_all(tester, states, held)
    w.ef.add_ref(ctx.owned, "while_active", tester)
    return held
