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
    #: Whether a state of the game or the hero already marks it. The others
    #: need a talent's owned state to run what does.
    standing: Callable[[Any], bool] = lambda _value: True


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


def _near_area(value) -> tuple[int, float]:
    if not isinstance(value, dict) or set(value) - {"enemies", "radius"} or "enemies" not in value:
        raise ConditionError("it is { enemies = <count>, radius = <metres> }")
    n, r = value["enemies"], value.get("radius", 5)
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 50:
        raise ConditionError(f"enemies is a count from 1 to 50, got {n!r}")
    if not isinstance(r, int | float) or isinstance(r, bool) or not 0 < r <= 30:
        raise ConditionError(f"radius is metres above 0 and up to 30, got {r!r}")
    return n, float(r)


#: An int test's operator (``item_effect``'s ``<=`` is 5; Snow Queen's
#: Chilled Crit tests ``>`` with 2).
_GREATER = 2


def _held_by_tests(ctx: Context, name: str, tests: list[int]) -> P.Link:
    """The new state ``name``, held on while every test sub-object passes, by a
    tester the talent's owned state runs."""
    w = ctx.writer
    held = w.state(f"State {name}", flags=TW.PERSISTENT)
    combiner = w.obj("oCCombinerCpntTestSettings",
                     struct.pack(f"<BBI{len(tests)}I", 0, 1, len(tests), *tests))
    w._add(TW._TESTER, f"{name} Tester", {
        "on_true": TW._NONE, "ref_2": TW._NONE, "on_false": TW._NONE, "ref_4": TW._NONE,
        "test": combiner, "ref_6": held, "ref_7": TW._NONE}, flags=0x1)
    w.ef.add_ref(ctx.owned, "while_active", f"{name} Tester")
    return held


def _near(ctx: Context, area: tuple[int, float]) -> P.Link:
    """The item ``no_allies_nearby`` search on the enemy layer Hero_Common's own
    "EnemyAround" barks search, and a test that it counts more than
    ``enemies - 1``."""
    from . import item_effect as IE
    enemies, radius = area
    w, detector = ctx.writer, f"{ctx.tag} Enemies Detector"
    IE.add_gpn_detector(w, detector, prefix=f"{ctx.tag} Enemies", tag="", radius=radius,
                        height=None, layer=IE.ENEMY_LAYER, mask=IE.ENEMY_MASK,
                        flags=(("Concealed", True),))
    count = P.Num(P.INT, bytes(4), source=w.link(detector, IE._DETECTOR), key=IE._DETECTOR_COUNT)
    test = w.sub("oCEntityCpntIntTestSettings", P.num_bytes(count, w.ci)
                 + P.num_bytes(P.Num.int(enemies - 1), w.ci) + struct.pack("<I", _GREATER))
    w.ef.add_ref(ctx.owned, "while_active", detector)
    return _held_by_tests(ctx, f"{ctx.tag} Enemies Near", [test])


def _health_side(value) -> tuple[str, float]:
    if not isinstance(value, dict) or len(value) != 1 or set(value) - {"below", "above"}:
        raise ConditionError("it is { below = <fraction> } or { above = <fraction> }")
    (side, r), = value.items()
    if not isinstance(r, int | float) or isinstance(r, bool) or not 0 < r < 1:
        raise ConditionError(f"{side} is a fraction of max health between 0 and 1, got {r!r}")
    return side, float(r)


#: Hit Points' health ratio (0..1), as Character_Common's "Below Half Life
#: First Time Tester" reads it.
_HP_RATIO = 0x0FDFE0E1
#: A float test's operators, as that tester uses them: ``>`` and ``<=``.
_F_GREATER, _F_AT_MOST = 2, 5


def _health(ctx: Context, limit: tuple[str, float]) -> P.Link:
    """The tests of Character_Common's "Below Half Life First Time Tester":
    the ratio is above 0 and at most ``below``, or above ``above``."""
    from .talent_add_stat import AddStatError, _common_state
    w, (side, ratio) = ctx.writer, limit
    try:
        hp = _common_state("Hit Points")
    except AddStatError as e:
        raise ConditionError(f"when.health: {e}") from e
    hp = P.Link(hp.guid, hp.path.replace("[State]", "[Hit Point]", 1))

    def test(op: int, value: float) -> int:
        a = w.obj(P.VALUE_PICKER, b"\x01\x00" + P.link_bytes(hp, w.ci)
                  + struct.pack("<I", _HP_RATIO)
                  + w.obj(P.UNION, struct.pack("<II", P.F32, 0) + bytes(4)))
        b = w.obj(P.VALUE_PICKER, b"\x00" + w.obj(
            P.UNION, struct.pack("<II", P.F32, 0) + struct.pack("<f", value)))
        return w.sub("oCEntityCpntFloatTestSettings", a + b + struct.pack("<I", op))

    tests = ([test(_F_GREATER, 0.0), test(_F_AT_MOST, ratio)] if side == "below"
             else [test(_F_GREATER, ratio)])
    return _held_by_tests(ctx, f"{ctx.tag} Health", tests)


def _state_name(value) -> str:
    if not isinstance(value, str) or not value:
        raise ConditionError(f"the name of a state of the hero, got {value!r}")
    return value


def _own_state(ctx: Context, name: str) -> P.Link:
    from .hero_ability import own_states
    valid = own_states(ctx.writer.ef)
    if name not in valid:
        raise ConditionError(f"when.state: {name!r} is not a state of this hero; one of "
                             f"{', '.join(valid)}")
    return TW.link_to(ctx.writer.ef, name)


REGISTRY = {
    "during": Condition(_button, lambda button: f" During {button}", _during),
    "stance": Condition(_stance_name, lambda name: f" In {name}", _stance),
    "status": Condition(_status_name, lambda status: f" While {status}", _status,
                        lambda status: status in STATUS_STATES),
    "health": Condition(_health_side, lambda h: f" Health {h[0].title()} {h[1]:g}", _health,
                        lambda _h: False),
    "near": Condition(_near_area, lambda a: f" Near {a[0]} In {a[1]:g}m", _near,
                      lambda _a: False),
    "state": Condition(_state_name, lambda name: f" On {name}", _own_state),
}


def _probability(value) -> float:
    if not isinstance(value, int | float) or isinstance(value, bool) or not 0 < value <= 1:
        raise ConditionError(f"a probability above 0 and up to 1 (0.25 = 25%), got {value!r}")
    return float(value)


def _count(value) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 99:
        raise ConditionError(f"a count from 1 to 99 (3 = every third time), got {value!r}")
    return value


#: Keys decided once each time an event fires, not held on by a state: they
#: work only where something fires (a talent's ``proc``).
EVENT_KEYS = {"every": _count, "chance": _probability}


def parse_event(raw) -> tuple[dict, dict]:
    """A ``when`` where an event fires: ``(its state conditions, its event
    keys)``, both normalised."""
    if not isinstance(raw, dict) or not raw:
        raise ConditionError("when must be a non-empty table with keys from "
                             f"{', '.join((*REGISTRY, *EVENT_KEYS))}")
    events = {}
    for key, normalise in EVENT_KEYS.items():
        if key in raw:
            try:
                events[key] = normalise(raw[key])
            except ConditionError as e:
                raise ConditionError(f"when.{key}: {e}") from e
    states = {k: v for k, v in raw.items() if k not in EVENT_KEYS}
    return parse(states) if states else {}, events


def parse(raw) -> dict:
    """Normalise in registry order so TOML key order cannot change names or GUIDs."""
    known = ", ".join(REGISTRY)
    if not isinstance(raw, dict) or not raw:
        raise ConditionError(f"when must be a non-empty table with keys from {known}")
    for key in raw:
        if key in EVENT_KEYS:
            raise ConditionError(f"when.{key} is decided once each time something fires, so it "
                                 "works on a proc, not here")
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


def parse_standing(raw) -> dict:
    """A ``when`` with no talent behind it: one condition a state already marks."""
    parsed = parse(raw)
    if len(parsed) != 1 or not all(REGISTRY[k].standing(v) for k, v in parsed.items()):
        raise ConditionError("when takes one condition here: during, stance, state, or a "
                             f"status from {', '.join(STATUS_STATES)}")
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
