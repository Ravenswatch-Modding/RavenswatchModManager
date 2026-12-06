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
import struct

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


def group(res: str) -> str:
    return f"Resource {res}"


def event(res: str) -> str:
    return f"Event {res} Gain"


def _check_name(res: str) -> None:
    if not isinstance(res, str) or res != res.strip() or "  " in res \
            or not res.replace(" ", "").replace("_", "").isalnum():
        raise ResourceError(f"resource {res!r}: a name of letters, digits, spaces and _")


def parse(raw) -> dict[str, float]:
    """``frame.resources``: ``{name: {max}}`` -> ``{name: max}``."""
    if raw in (None, {}):
        return {}
    if not isinstance(raw, dict):
        raise ResourceError("resources is a table of { <Name> = { max = <number> } }")
    out = {}
    for name, spec in raw.items():
        _check_name(name)
        if not isinstance(spec, dict) or set(spec) - {"max"} or "max" not in spec:
            raise ResourceError(f"resources.{name}: {{ max = <number> }}")
        raw_max = spec["max"]
        if not isinstance(raw_max, (int, float)) or isinstance(raw_max, bool) \
                or not math.isfinite(raw_max):
            raise ResourceError(f"resources.{name}.max = {raw_max!r}: a finite number above 0, "
                                f"at most {MAX_LIMIT:g}")
        m = float(raw_max)
        if not 0 < m <= MAX_LIMIT:
            raise ResourceError(f"resources.{name}.max = {m:g}: above 0, at most {MAX_LIMIT:g}")
        out[name] = m
    if len(out) > 1:
        # ponytail: the life bar has one character gauge slot; a second
        # resource needs a second gauge layout there.
        raise ResourceError("resources: one per hero for now (the life bar has one gauge)")
    return out


def _read(w: TW.TalentWriter, name: str) -> P.Num:
    """A decimal read of part ``name``, with the accessor its class takes."""
    c = w.ef.component(name)
    key = w.ef.F32_ACCESSOR.get(c.cls)
    if key is None:
        raise ResourceError(f"{name!r} is a {c.cls}; no known way to read it as a number")
    return w._read(TW.link_to(w.ef, name), key, P.Num.f32(0))


def _op(w: TW.TalentWriter, name: str, op: int, operands: list[P.Num], flags: int) -> None:
    node = w.obj(_NODE, struct.pack("<II", op, len(operands)) + b"".join(
        struct.pack("<Ii", 0, -1) + P.num_bytes(n, w.ci) for n in operands))
    w._add(TW._OPS, name, {"operations": node}, flags=flags)


def add(ef: GE.EntityFile, res: str, maximum: float, *, seed: str) -> None:
    """Write resource ``res`` (empty, at most ``maximum``) into the hero ``ef``."""
    _check_name(res)
    if any(c.name == event(res) for c in ef.graph().components):
        raise ResourceError(f"resource {res!r} is already there")
    w = TW.TalentWriter(ef, f"{seed}:resource:{res}", group(res))
    w._add(TW._VALUE, f"{res} Max", {"value": P.Num.f32(maximum), "flag": 0}, flags=LIVE)
    # Its number reads the Current Selector, written below (which reads it).
    w._add(TW._VALUE, f"{res} Current", {"value": P.Num.f32(0), "flag": 0}, flags=SNAPSHOT)
    w._selector(f"{res} Gain Selector", [w._entry(w._bool(True), P.Num.f32(0))])
    ef.set_flags(f"{res} Gain Selector", SNAPSHOT)
    _op(w, f"{res} Gain Sum", _ADD,
        [_read(w, f"{res} Current"), _read(w, f"{res} Gain Selector")], SNAPSHOT)
    _op(w, f"{res} Gain Store", _MIN,
        [_read(w, f"{res} Max"), _read(w, f"{res} Gain Sum")], SNAPSHOT)
    ev = w.state(event(res))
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


def life_bar(read, scope: str, main_ref: str, main: bytes, res: str) -> bytes:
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
    c, f, at = ef._field(f"{res} Gain Selector", "entries")
    p = ef.objects[c.index - 1]
    count_at = at + f.offset
    # First, ahead of the "else 0" entry: the selector takes the first true one.
    p[count_at + 4:count_at + 4] = entry
    struct.pack_into("<I", p, count_at, struct.unpack_from("<I", p, count_at)[0] + 1)
    ef.add_ref(impact, "activates", event(res))
