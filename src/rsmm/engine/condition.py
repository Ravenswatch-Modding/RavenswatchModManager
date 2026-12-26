"""Conditions on one talent bonus. Each key supplies one active state."""

from __future__ import annotations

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


REGISTRY = {
    "during": Condition(_button, lambda button: f" During {button}", _during),
    "stance": Condition(_stance_name, lambda name: f" In {name}", _stance),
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
