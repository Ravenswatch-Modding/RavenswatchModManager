"""A resource of a hero written from scratch: a gauge with a maximum that its
hits fill (#542). Shaped on Carmilla's blood (docs/_re/kinds/hero-resource.md),
written fresh so nothing reads her talents:

- ``<R> Max``: the maximum (a plain value).
- ``<R> Current``: the amount, kept between gains (header ``SNAPSHOT``: worked
  out only when ``Event <R> Gain`` switches it on, as her Blood Current Store).
- ``<R> Gain Selector``: how much this gain gives, one entry per hit (the hit's
  impact event -> its amount), else 0.
- ``<R> Gain Sum`` = Current + Gain Selector, ``<R> Gain Store`` = min(Max, Sum).
- ``<R> Current Selector``: while ``Event <R> Gain`` is on, the Gain Store.
- ``Event <R> Gain``: one frame; switches on the selector, sum, store and
  current, in that order.
- ``<R> Ratio`` = Current / Max, what a gauge shows.

``add`` writes them once per resource; ``gain`` makes a hit's impact event (one
frame per enemy hit) give an amount.

The gauge on screen is the hero's own life bar (``life_bar``): a copy of
Carmilla's (her blood gauge) whose get-values read this hero's parts, spawned
through an override of Hero_Common's ``Life Bar Entity to spawn``
(``use_life_bar``).
"""

from __future__ import annotations

import math
import re
import struct
from dataclasses import dataclass

from . import entity_graph_edit as GE
from . import entity_parts as P
from . import talent_writer as TW

#: Value-operation node ids (docs/_re/kinds/hero-resource.md, "Operation ids").
_ADD, _DIVIDE, _MIN = 0x17AF9527, 0x17B29BEC, 0x17B29BEE
_NODE = "oCEntityCpntNodeSettings"
#: Worked out when switched on and kept, or read live (Carmilla's blood).
SNAPSHOT, LIVE = 0x10001, 0x101
MAX_LIMIT = 10000.0

LIFE_BAR_DONOR = "GameUis\\Common_Ui\\Life_Bar_Hero_Carmilla.entity.ot"
DEFAULT_LIFE_BAR = "GameUis\\Common_Ui\\Life_Bar_Hero_Common.entity.ot"
SPAWN_SLOT = "Life Bar Entity to spawn"
#: What the donor life bar reads from Carmilla -> the resource part it reads
#: instead (``{r}`` = the resource). Draining, forced show and the Blood
#: Reserve talent's extra length have no counterpart: they read a constant off
#: (false / 0), as hers are while unused.
GETTERS = {
    "Blood Current Store Get Value": "{r} Current",
    "Blood Max Operation Get Value": "{r} Max",
    "Blood Draining Get Value": "{r} Gauge Off",
    "Force Show Character Specific UI Get Value": "{r} Gauge Off",
    "Skill Passive Blood Reserve Extra Multiplier Get Value": "{r} Gauge Extra",
}


class ResourceError(ValueError):
    """The resource cannot be built this way; the message says why."""


@dataclass(frozen=True)
class ResourceSpec:
    """Parsed ``frame.resources.<Name>`` declaration."""

    maximum: float
    color: tuple[float, float, float, float] | None = None
    show_value: bool = False


_HEX_COLOR = re.compile(r"^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


def _parse_color(raw, res: str) -> tuple[float, float, float, float]:
    if isinstance(raw, str):
        m = _HEX_COLOR.match(raw.strip())
        if m is None:
            raise ResourceError(f"resources.{res}.color: #RRGGBB, #RRGGBBAA, or [r, g, b[, a]]")
        h = m.group(1)
        vals = [int(h[i:i + 2], 16) / 255.0 for i in range(0, len(h), 2)]
        return (vals[0], vals[1], vals[2], vals[3] if len(vals) == 4 else 1.0)
    if isinstance(raw, (list, tuple)) and len(raw) in (3, 4) and all(
            isinstance(v, (int, float)) and not isinstance(v, bool)
            and math.isfinite(v) and 0.0 <= float(v) <= 1.0 for v in raw):
        return (float(raw[0]), float(raw[1]), float(raw[2]),
                float(raw[3]) if len(raw) == 4 else 1.0)
    raise ResourceError(
        f"resources.{res}.color: #RRGGBB, #RRGGBBAA, or 3/4 floats in 0..1")


def group(res: str) -> str:
    return f"Resource {res}"


def event(res: str) -> str:
    return f"Event {res} Gain"


def _check_name(res: str) -> None:
    if not isinstance(res, str) or res != res.strip() or "  " in res \
            or not res.replace(" ", "").replace("_", "").isalnum():
        raise ResourceError(f"resource {res!r}: a name of letters, digits, spaces and _")


def parse(raw) -> dict[str, ResourceSpec]:
    """``frame.resources``: ``{name: {max, color?, show_value?}}`` -> ``{name: ResourceSpec}``."""
    if raw in (None, {}):
        return {}
    if not isinstance(raw, dict):
        raise ResourceError("resources is a table of { <Name> = { max = <number> } }")
    out: dict[str, ResourceSpec] = {}
    for name, spec in raw.items():
        _check_name(name)
        if not isinstance(spec, dict) or set(spec) - {"max", "color", "show_value"} \
                or "max" not in spec:
            raise ResourceError(f"resources.{name}: {{ max = <number>, color?, show_value? }}")
        raw_max = spec["max"]
        if not isinstance(raw_max, (int, float)) or isinstance(raw_max, bool) \
                or not math.isfinite(raw_max):
            raise ResourceError(f"resources.{name}.max = {raw_max!r}: a finite number above 0, "
                                f"at most {MAX_LIMIT:g}")
        m = float(raw_max)
        if not 0 < m <= MAX_LIMIT:
            raise ResourceError(f"resources.{name}.max = {m:g}: above 0, at most {MAX_LIMIT:g}")
        color = _parse_color(spec["color"], name) if spec.get("color") is not None else None
        show_value = spec.get("show_value", False)
        if not isinstance(show_value, bool):
            raise ResourceError(f"resources.{name}.show_value: true or false")
        out[name] = ResourceSpec(m, color=color, show_value=show_value)
    if len(out) > 1:
        # ponytail: the life bar has one character gauge slot; a second
        # resource needs a second gauge layout there.
        raise ResourceError("resources: one per hero for now (the life bar has one gauge)")
    return out


def _read(w: TW.TalentWriter, name: str) -> P.Num:
    """Read part ``name`` as a decimal operation operand."""
    c = w.ef.component(name)
    key = w.ef.F32_ACCESSOR.get(c.cls)
    if key is None:
        raise ResourceError(f"{name!r} is a {c.cls}; no known way to read it as a number")
    return w._read(TW.link_to(w.ef, name), key, P.Num.f32(0))


def _op(w: TW.TalentWriter, name: str, op: int, operands: list[P.Num], flags: int) -> None:
    node = w.obj(_NODE, struct.pack("<II", op, len(operands)) + b"".join(
        struct.pack("<Ii", 0, -1) + P.num_bytes(n, w.ci) for n in operands))
    w._add(TW._OPS, name, {"operations": node}, flags=flags, mode=0)


def add(ef: GE.EntityFile, res: str, maximum: float, *, seed: str) -> None:
    """Write resource ``res`` (empty, at most ``maximum``) into the hero ``ef``."""
    _check_name(res)
    if any(c.name == event(res) for c in ef.graph().components):
        raise ResourceError(f"resource {res!r} is already there")
    w = TW.TalentWriter(ef, f"{seed}:resource:{res}", group(res))
    w._add(TW._VALUE, f"{res} Max", {"value": P.Num.f32(maximum), "flag": 0},
           flags=LIVE, mode=0)
    # Its number reads the Current Selector, written below (which reads it).
    w._add(TW._VALUE, f"{res} Current", {"value": P.Num.f32(0), "flag": 0},
           flags=SNAPSHOT, mode=0)
    w._selector(f"{res} Gain Selector", [w._entry(w._bool(True), P.Num.f32(0))])
    ef.set_flags(f"{res} Gain Selector", SNAPSHOT)
    _op(w, f"{res} Gain Sum", _ADD,
        [_read(w, f"{res} Current"), _read(w, f"{res} Gain Selector")], SNAPSHOT)
    _op(w, f"{res} Gain Store", _MIN,
        [_read(w, f"{res} Max"), _read(w, f"{res} Gain Sum")], SNAPSHOT)
    ev = w.state(event(res), mode=0)
    # One entry and no "else", as Carmilla's: the Current is only worked out
    # while the gain event is on, so it never reads itself.
    w._selector(f"{res} Current Selector", [
        w._entry(w._read(ev, TW.STATE_ON, w._bool(False)), _read(w, f"{res} Gain Store"))])
    ef.source_value(f"{res} Current", 0, f"{res} Current Selector")
    for part in ("Gain Selector", "Gain Sum", "Gain Store", "Current"):
        ef.add_ref(event(res), "activates", f"{res} {part}")
    _op(w, f"{res} Ratio", _DIVIDE, [_read(w, f"{res} Current"), _read(w, f"{res} Max")], LIVE)
    # constants the life bar reads where Carmilla's reads her draining / talent
    w._add(TW._VALUE, f"{res} Gauge Off", {"value": w._bool(False), "flag": 0}, flags=LIVE)
    w._add(TW._VALUE, f"{res} Gauge Extra", {"value": P.Num.f32(0), "flag": 0}, flags=LIVE)


def life_bar_ref(scope: str) -> str:
    """Where hero ``scope``'s life bar goes (a folder the game ships)."""
    return f"GameUis\\Common_Ui\\Life_Bar_{scope}.entity.ot"


_DONOR_HERO = "Heroes\\Hero_Carmilla\\Hero_Carmilla.entity.ot"


def life_bar(read, scope: str, main_ref: str, main: bytes, res: str, *,
             color: tuple[float, float, float, float] | None = None,
             show_value: bool = False) -> bytes:
    """Hero ``scope``'s life bar: Carmilla's, renamed, every get-value of hers
    reading this hero (``main_ref``, its entity ``main``): its resource ``res``
    (``GETTERS``). Its GUIDs are its own."""
    from . import entity_graph as EG
    from . import entity_strings as ES
    from .prop_cook import restamp_entity_guids
    donor = read(LIFE_BAR_DONOR)
    if donor is None:
        raise ResourceError(f"{LIFE_BAR_DONOR} is not in the game files")
    old, new = "Life_Bar_Hero_Carmilla", f"Life_Bar_{scope}"
    # each get-value names the entity it reads (its `template`)
    raw, _n = ES.rewrite_strings(donor, lambda t: main_ref if t == _DONOR_HERO
                                 else t.replace(old, new))
    raw = restamp_entity_guids(raw, life_bar_ref(scope))
    ef = GE.EntityFile(raw, new)
    hero = {c.name: c for c in EG.parse(main, scope).components}
    for getter, part in GETTERS.items():
        target = hero.get(part.format(r=res))
        if target is None:
            raise ResourceError(f"the hero has no {part.format(r=res)!r} for its life bar")
        ef.set_external_ref(getter, "value", target.guid,
                            f"[Value] {scope}\\{target.group}\\{target.name}")
    if color is not None:
        ef.set_value("Blood Gauge Ui", "value_25", color)
    if show_value:
        ef.set_ref("Blood Label", "ref_3", "Character Specific Game Ui")
    left = [t for t in ES.list_strings(ef.to_bytes()) if "Hero_Carmilla" in t[2]]
    if left:
        raise ResourceError(f"the life bar still reads Carmilla: {left[0][2]}")
    return ef.to_bytes()


def use_life_bar(ef: GE.EntityFile, hero_common: GE.EntityFile, scope: str, *,
                 seed: str) -> None:
    """Make hero ``ef`` spawn its own life bar (``life_bar_ref``) instead of
    Hero_Common's, as Carmilla's hero file does: Hero_Common's spawn selector
    overridden, the default entry naming the hero's own (the peer entry kept)."""
    from .hero_frame import fill_slot
    fill_slot(ef, hero_common, SPAWN_SLOT, seed=seed)
    old, new = DEFAULT_LIFE_BAR.encode(), life_bar_ref(scope).encode()
    old = struct.pack("<I", len(old)) + old
    hits = [p for p in ef.objects if old in p]
    if len(hits) != 1:
        raise ResourceError(f"{len(hits)} spawn entries name {DEFAULT_LIFE_BAR}")
    p = hits[0]
    at = bytes(p).find(old)
    p[at:at + len(old)] = struct.pack("<I", len(new)) + new


def gain(ef: GE.EntityFile, res: str, impact: str, amount: float) -> None:
    """Each time state ``impact`` (a hit's one-frame impact event) runs, the
    hero gains ``amount`` of ``res``, up to its maximum."""
    if not any(c.name == event(res) for c in ef.graph().components):
        raise ResourceError(f"no resource {res!r}; declare it in frame.resources")
    w = TW.TalentWriter(ef, f"gain:{res}:{impact}", group(res))
    entry = w._entry(w._read(TW.link_to(ef, impact), TW.STATE_ON, w._bool(False)),
                     P.Num.f32(amount))
    _first_entry(ef, f"{res} Gain Selector", entry)
    ef.add_ref(impact, "activates", event(res))


def _first_entry(ef: GE.EntityFile, selector: str, entry: bytes) -> None:
    """Put ``entry`` first in ``selector``, ahead of its "else": the selector
    takes the first true one."""
    c, f, at = ef._field(selector, "entries")
    p = ef.objects[c.index - 1]
    count_at = at + f.offset
    p[count_at + 4:count_at + 4] = entry
    struct.pack_into("<I", p, count_at, struct.unpack_from("<I", p, count_at)[0] + 1)


# -- a button that costs gauge (#622) ------------------------------------------
#
# The shared hero controller reads each button's "Enable <X> Condition" tester
# as its enabled flag; Hero_Common's tester ANDs "Flag Disable All Abilities"
# with a per-button hook, "Child Enable <X> Condition" (a lone constant-true
# test), which heroes override (Carmilla's trait and second ultimate do). The
# hero's override gets one more test: ``<R> Current`` >= the cost. A button
# the controller finds disabled does not start and does not use its cooldown.
# The spend is read off Carmilla's loss path: an event, run when the button's
# state starts, takes max(Current - cost, 0) in two snapshot operations and
# the Current Selector reads it while that event is on.

_SUBTRACT, _MAX_OP = 0x17AF9539, 0x17B29BEF
#: oCEntityCpntFloatTestSettings' operator word. 2 (>) and 5 (<=) are the ones
#: item_effect.py's tests use. 4 reads as >= in the shipped tests (Carmilla's
#: Hit Points against her Life Tap cost, a hold timer against its minimum
#: hold time, 3 as < in Hit Points against a health threshold); that reading
#: is inferred from the parts' names, not proven in game.
_AT_LEAST = 4
#: Each button's hook in Hero_Common (the dash has none).
COST_HOOKS = {
    "attack": "Child Enable Basic Attack Condition",
    "power": "Child Enable Primary Ability Condition",
    "special": "Child Enable Secondary Ability Condition",
    "defense": "Child Enable Defensive Ability Condition",
    "trait": "Child Enable Trait Ability Condition",
    "ultimate": "Child Enable Ultimate Power 1 Condition",
    "ultimate2": "Child Enable Ultimate Power 2 Condition",
}
_COMBINER = "oCCombinerCpntTestSettings"
_FLOAT_TEST = "oCEntityCpntFloatTestSettings"


def parse_cost(raw, what: str) -> dict[str, float]:
    """A button's ``cost``: ``{ <Resource> = <amount> }`` -> ``{name: amount}``.
    The amount against the resource's maximum is checked where it is built."""
    if raw in (None, {}):
        return {}
    if not isinstance(raw, dict):
        raise ResourceError(f"{what}: cost is a table of {{ <Resource> = <amount above 0> }}")
    out: dict[str, float] = {}
    for res, v in raw.items():
        if not isinstance(res, str):
            raise ResourceError(f"{what}: cost.{res!r}: a resource name")
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) \
                or not 0 < v <= MAX_LIMIT:
            raise ResourceError(f"{what}: cost.{res} = {v!r}: a number above 0, "
                                f"at most the resource's max (never above {MAX_LIMIT:g})")
        out[res] = float(v)
    return out


def _at_least(w: TW.TalentWriter, res: str, amount: float) -> int:
    """A condition: ``<R> Current`` is at least ``amount`` (the layout of
    item_effect's float test, its constant side holding the amount)."""
    c = w.ef.component(f"{res} Current")
    key = w.ef.F32_ACCESSOR[c.cls]
    a = w.obj(P.VALUE_PICKER, b"\x01\x00" + P.link_bytes(TW.link_to(w.ef, c.name), w.ci)
              + struct.pack("<I", key)
              + w.obj(P.UNION, struct.pack("<II", P.F32, 0) + bytes(4)))
    b = w.obj(P.VALUE_PICKER, b"\x00" + w.obj(
        P.UNION, struct.pack("<II", P.F32, 0) + struct.pack("<f", amount)))
    return w.sub(_FLOAT_TEST, a + b + struct.pack("<I", _AT_LEAST))


def cost(ef: GE.EntityFile, hero_common: GE.EntityFile, slot: str, costs: dict[str, float],
         *, tag: str, state: str, seed: str) -> None:
    """Button ``slot`` (running ``state``, parts named after ``tag``) only starts
    while every resource in ``costs`` holds its amount, and spends them as it
    starts, down to 0 at the least."""
    from .hero_frame import fill_slot
    hook = COST_HOOKS.get(slot)
    if hook is None:
        raise ResourceError(f"the {slot} button has no enable hook to hold a cost")
    spend = f"Event {tag} Spend"
    tops = {}
    for res in sorted(costs):
        if not any(c.name == event(res) for c in ef.graph().components):
            raise ResourceError(f"no resource {res!r}; declare it in frame.resources")
        tops[res] = float(ef.get_value(f"{res} Max", "value"))
        if costs[res] > tops[res]:
            raise ResourceError(f"cost.{res} = {costs[res]:g}: more than the resource's max "
                                f"({tops[res]:g}), so it could never be paid")
    # The hook's copy first, then the tests straight after it in one run: the
    # ownership check pins a sub-object by its neighbours (ids are handed out in
    # serialization order, and the combiner lists them in that order), so a test
    # made earlier, or with parts between two tests, has a number 200 other
    # places spell (#512) and no owner it can be told from.
    fill_slot(ef, hero_common, hook, seed=f"{seed}:cost")
    tests = [_at_least(TW.TalentWriter(ef, f"{seed}:cost:{res}", group(res)), res, costs[res])
             for res in sorted(costs)]
    for res, amount in sorted(costs.items()):
        w = TW.TalentWriter(ef, f"{seed}:cost:{res}", group(res))
        if not any(c.name == spend for c in ef.graph().components):
            w.state(spend, mode=0)
            ef.add_ref(state, "activates", spend)
        diff, store = f"{tag} {res} Cost Difference", f"{tag} {res} Cost Store"
        _op(w, diff, _SUBTRACT, [_read(w, f"{res} Current"), P.Num.f32(amount)], SNAPSHOT)
        _op(w, store, _MAX_OP, [_read(w, diff), P.Num.f32(0)], SNAPSHOT)
        _first_entry(ef, f"{res} Current Selector", w._entry(
            w._read(TW.link_to(ef, spend), TW.STATE_ON, w._bool(False)), _read(w, store)))
        for part in (diff, store, f"{res} Current"):
            ef.add_ref(spend, "activates", part)
    c = ef.component(hook)
    p = ef.objects[c.index - 1]
    mark = P._B + struct.pack("<I", ef._class_index(_COMBINER))
    at = bytes(p).find(mark)
    if at < 0:
        raise ResourceError(f"{hook!r} has no test list to add the cost to")
    at += len(mark)
    n = struct.unpack_from("<I", p, at + 2)[0]
    p[at + 1] = 1                                  # every test, not any
    p[at + 6 + 4 * n:at + 6 + 4 * n] = struct.pack(f"<{len(tests)}I", *tests)
    struct.pack_into("<I", p, at + 2, n + len(tests))
