"""A shipped hero's numbers per button: its cooldown, damage multipliers and
radii, read off its main entity. The reference a hero written from data is
balanced against: ``rsmm numbers <Hero>`` for one, ``rsmm numbers`` for all.

A damage multiplier of 9 is ``damage = 900`` in a manifest (the SDK writes
``damage / 100``). A button often has several (per hit, per tick, a finisher
ratio): each is listed with the part it comes from. A cooldown the game
computes (an operation, a selector, a talent) is followed to its numbers with
the condition each holds under ("6 s with ..., 45 s"); when a link can't be
followed the part and the reason are given instead.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import cache

from . import entity_fields as EF

_GEN = ".entity.ot.EntitySettingsResource.gen"
#: Part-name words -> button, most specific first.
SLOTS = (("ultimate2", r"Ultimate (Power|Ability) 2"), ("ultimate", r"Ultimate (Power|Ability) 1"),
         ("attack", r"\bBasic\b"), ("power", r"\bPrimary\b"), ("special", r"\bSecondary\b"),
         ("defense", r"\bDefensive\b"), ("trait", r"\bTrait\b"))
_CONTROLLER = re.compile(r"(Basic Attack|Ability|Ultimate Power \d) Controller$")


@dataclass
class Numbers:
    cooldown: float | None = None
    cooldown_from: str = ""                       # the part that sets it, when computed
    #: A computed cooldown followed to numbers ("8 s, 6 s with Skill X"), or
    #: why it can't be (``cooldown_why``).
    cooldown_text: str = ""
    cooldown_why: str = ""
    damage: list[tuple[str, float]] = field(default_factory=list)   # (part, multiplier)
    radius: list[tuple[str, float]] = field(default_factory=list)   # (part, metres)


def slot_of(part: str) -> str | None:
    return next((s for s, rx in SLOTS if re.search(rx, part)), None)


def _f32(text: str) -> float | None:
    m = re.match(r"f32 (-?[\d.]+(?:e-?\d+)?)", text)
    return float(m.group(1)) if m else None


def _value(c) -> str:
    return {f.name: f.text for f in EF.fields(c)}.get("value", "")


def numbers(ef) -> dict[str, Numbers]:
    """``{slot: Numbers}`` of an ``EntityFile`` (a hero's main entity). Talent
    parts (``Skill ...``) and the other form's (``Alt ...``) are left out."""
    comps = ef.graph().components
    by_name = {c.name: c for c in comps}
    out: dict[str, Numbers] = {}
    for c in comps:
        if c.name.startswith(("Skill", "Alt ")):
            continue
        slot = slot_of(c.name)
        if not slot:
            continue
        n = out.setdefault(slot, Numbers())
        if _CONTROLLER.search(c.name):
            text = {f.name: f.text for f in EF.fields(c)}.get("value_4", "")
            link = re.search(r"<- \[(.+?)\] .*\\([^\\]+)$", text)
            if not link:
                n.cooldown = _f32(text)
            elif link.group(1) == "Value" and link.group(2) in by_name:
                n.cooldown = _f32(_value(by_name[link.group(2)]))
            else:
                n.cooldown_from = link.group(2)
                try:
                    n.cooldown_text = describe(_resolve(ef, link.group(0)[3:], by_name))
                except Unresolved as e:
                    n.cooldown_why = str(e)
        elif c.cls == "oCEntityCpntValueSettings" and re.search(
                r"Damage (Multiplier|Ratio)|Radius", c.name):
            v = _f32(_value(c))
            if v:
                (n.radius if "Radius" in c.name else n.damage).append((c.name, v))
    return out


# --- following a computed number ---------------------------------------------
#
# A cooldown the controller reads from another part: a value, a value
# operation, a selector (the first entry whose condition holds), a switch
# selector (one value per case) or a part of an entity the hero inherits.
# Operation ids: docs/_re/kinds/hero-resource.md ("Operation ids").

_OPS = {0x17AF9527: ("+", sum), 0x17AF9539: ("-", lambda v: v[0] - sum(v[1:])),
        0x17B29BE2: ("x", lambda v: _product(v)), 0x17B29BEC: ("/", lambda v: _divide(v)),
        0x17B29BEE: ("min", min), 0x17B29BEF: ("max", max)}
#: Three operands, min, max and a timer: every shipped ultimate 2 cooldown that
#: uses it reads "... Min Cooldown", "... Max Cooldown" and the ultimate's active
#: timer, so the cooldown lies between the two by how long the ultimate ran.
#: The exact curve is not read off the exe.
_BETWEEN = 0x17B29BF0
_MAX_DEPTH = 8


class Unresolved(ValueError):
    pass


def _product(v):
    out = 1.0
    for x in v:
        out *= x
    return out


def _divide(v):
    out = v[0]
    for x in v[1:]:
        if x == 0:
            raise Unresolved("a division by zero")
        out /= x
    return out


#: One way a number comes out: (low, high, condition); low == high for one
#: number, condition "" when it always holds.
Option = tuple[float, float, str]


def _label_name(label: str) -> tuple[str, str]:
    """``[Kind] Entity\\Group\\Name`` -> (entity, name)."""
    path = label.split("] ", 1)[-1].strip()
    return path.split("\\", 1)[0], path.rsplit("\\", 1)[-1]


@cache
def _entity_parts(stem: str) -> dict:
    """The parts of shipped entity ``stem`` (Hero_Romeo_Juliet_Common) by name."""
    from . import corpus
    from . import entity_graph as EG
    rel = next((r for r in corpus.rels("EntitySettings/", _GEN)
                if r.rsplit("/", 1)[-1] == stem + _GEN), None)
    raw = corpus.read(rel) if rel else None
    return {c.name: c for c in EG.parse(raw, stem).components} if raw else {}


def _pickers(toks, start: int, stop: int) -> list[tuple[str | None, float | None, int]]:
    """The value pickers among ``toks[start:stop]``: (referenced label, literal,
    the accessor the reference is read through)."""
    out, i = [], start
    while i < stop:
        t = toks[i]
        if t.kind == "object" and t.text == "oCEntityCpntValuePicker":
            ref, lit, acc, depth, j = None, None, 0, 0, i
            while j < stop:
                u = toks[j]
                depth += u.kind == "object"
                depth -= u.kind == "end"
                if u.kind == "ref" and depth == 1 and u.text != "(none)":
                    ref = u.text
                    nxt = toks[j + 1] if j + 1 < stop else None
                    if nxt is not None and nxt.kind == "bytes" and len(nxt.text) == 11:
                        acc = int.from_bytes(bytes.fromhex(nxt.text.replace(" ", "")), "little")
                elif u.kind == "value" and depth == 1:
                    lit = _num(u.text)
                if depth == 0:
                    break
                j += 1
            out.append((ref, lit, acc))
            i = j
        i += 1
    return out


def _num(text: str) -> float | None:
    m = re.match(r"(?:f32|int|bool) (\S+)", text)
    if not m:
        return None
    v = m.group(1)
    return {"True": 1.0, "False": 0.0}.get(v, None) if v in ("True", "False") else float(v)


def _resolve(ef, label: str, here: dict, depth: int = 0) -> list[Option]:
    """Every number the part ``label`` can give, with its condition."""
    if depth > _MAX_DEPTH:
        raise Unresolved("links run deeper than 8 parts")
    stem, name = _label_name(label)
    parts = here if name in here and stem == ef.name else _entity_parts(stem)
    c = parts.get(name)
    if c is None:
        raise Unresolved(f"{name} is not readable")
    from . import entity_graph as EG

    def follow(ref, lit, _acc=0) -> list[Option]:
        if ref is None:
            if lit is None:
                raise Unresolved(f"{name} holds no number")
            return [(lit, lit, "")]
        kind = ref.split("]", 1)[0].lstrip("[")
        if kind in ("State", "Timer"):
            raise Unresolved(f"{name} reads a {kind.lower()}")
        return _resolve(ef, ref, parts if parts is not here else here, depth + 1)

    toks = EG.tokens(c)
    cls = c.cls
    if cls == "oCEntityCpntValueSettings":
        (ref, lit, _a), *_ = _pickers(toks, 0, len(toks)) or [(None, None, 0)]
        return follow(ref, lit)
    if cls == "oCEntityCpntValueOperationsSettings":
        if sum(t.kind == "object" and t.text == "oCEntityCpntNodeSettings" for t in toks) > 1:
            raise Unresolved(f"{name} nests operations")
        head = next((t for t in toks if t.kind == "bytes" and len(t.text) >= 23), None)
        op = int.from_bytes(bytes.fromhex(head.text.replace(" ", "")[:8]), "little") if head \
            else None
        args = _pickers(toks, 0, len(toks))
        if op == _BETWEEN and len(args) == 3 and args[2][0] and "[Timer]" in args[2][0]:
            lo, hi = (_single(follow(*a), name) for a in args[:2])
            return [(min(lo, hi), max(lo, hi), f"by how long {_label_name(args[2][0])[1]} ran")]
        if op not in _OPS:
            raise Unresolved(f"{name} is an operation the tool does not read "
                             f"(0x{op or 0:08x})")
        vals = [_single(follow(*a), name) for a in args]
        v = _OPS[op][1](vals)
        return [(v, v, "")]
    if cls == "oCEntityCpntValueOperationSettings":
        # one operator between two operands; Snow Queen's defense cooldown is
        # (Min x timer) + (Max x timer), the min..max blend the operations
        # list's _BETWEEN gives the others. Operator 0 = add, 2 = multiply
        # (read off that blend, not the exe); others are refused.
        heads = [t for t in toks if t.kind == "bytes" and len(t.text) == 23]
        op = int(heads[-1].text[:2], 16) if heads else None
        args = _pickers(toks, 0, len(toks))
        if op == 2 and len(args) == 2 and args[1][0] and "[Timer]" in args[1][0]:
            v = _single(follow(*args[0]), name)
            return [(v, v, f"by how long {_label_name(args[1][0])[1]} ran")]
        if op not in (0, 2) or len(args) != 2:
            raise Unresolved(f"{name} is an operation the tool does not read")
        sides = [follow(*a) for a in args]
        timed = [o for side in sides for o in side if o[2].startswith("by how long")]
        if op == 0 and len(timed) == 2 and timed[0][2] == timed[1][2]:
            lo, hi = sorted((timed[0][0], timed[1][0]))
            return [(lo, hi, timed[0][2])]
        a_, b_ = (_single(sd, name) if not any(o[2] for o in sd) else None for sd in sides)
        if a_ is None or b_ is None:
            raise Unresolved(f"an operand of {name} varies")
        v = a_ + b_ if op == 0 else a_ * b_
        return [(v, v, "")]
    if cls == "oCEntityCpntValueSelectorSettings":
        out: list[Option] = []
        entries = [i for i, t in enumerate(toks)
                   if t.kind == "object" and t.text == "oCEntityCpntValueSelectorEntrySettings"]
        for k, i in enumerate(entries):
            stop = entries[k + 1] if k + 1 < len(entries) else len(toks)
            (cref, clit, cacc), (vref, vlit, _a), *_ = _pickers(toks, i + 1, stop)
            for lo, hi, cond in follow(vref, vlit):
                when = "" if cref is None and clit else (
                    _condition(cref, cacc) if cref else None)
                if when is None:                # a literal false: never taken
                    continue
                out.append((lo, hi, " and ".join(x for x in (when, cond) if x)))
            if cref is None and clit:           # always true: later entries never taken
                return out
        tail = _pickers(toks, entries[-1] if entries else 0, len(toks))
        if tail:
            out += [(lo, hi, f"otherwise{' ' + c if c else ''}".strip())
                    for lo, hi, c in follow(*tail[-1])]
        return out
    if cls == "oCEntityCpntValueSwitchSelectorSettings":
        # the number it switches on, then each case: its key, its value
        args = _pickers(toks, 0, len(toks))
        switch, cases = args[0], args[1:]
        on = _label_name(switch[0])[1] if switch[0] else "a number"
        by_value: dict[float, list[str]] = {}
        for key, val in zip(cases[::2], cases[1::2], strict=False):
            v = _single(follow(*val), name)
            by_value.setdefault(v, []).append(f"{key[1]:g}")
        return [(v, v, f"when {on} is {' or '.join(keys)}") for v, keys in by_value.items()]
    raise Unresolved(f"{name} is a {cls.removeprefix('oCEntityCpnt').removesuffix('Settings')}, "
                     "which the tool does not read")


def _condition(ref: str, accessor: int) -> str:
    """A selector entry's condition: a talent's rarity, or a part being on."""
    from .talent_values import TIER_KEYS
    kind = ref.split("]", 1)[0].lstrip("[")
    name = _label_name(ref)[1]
    if accessor in TIER_KEYS and kind == "Dt Skill Controller":
        return f"at {TIER_KEYS[accessor]}"
    if kind == "State":
        return f"while {name}"
    return f"with {name}"


def _single(options: list[Option], name: str) -> float:
    vals = {(lo, hi) for lo, hi, _c in options}
    if len(vals) != 1 or next(iter(vals))[0] != next(iter(vals))[1]:
        raise Unresolved(f"an operand of {name} varies")
    return next(iter(vals))[0]


def describe(options: list[Option]) -> str:
    """``8 s, 6 s with Skill X``; a range as ``40-90 s by how long ... ran``."""
    out = []
    for lo, hi, cond in options:
        v = f"{lo:g} s" if lo == hi else f"{lo:g}-{hi:g} s"
        out.append(f"{v} {cond}".strip())
    return ", ".join(dict.fromkeys(out))


@cache
def heroes() -> tuple[str, ...]:
    """Shipped heroes, by entity name (``Hero_Kintaro``): each hero folder's
    own file (``Heroes/Hero_X/Hero_X``), not its parts or companions."""
    from . import corpus
    out = []
    for r in corpus.rels("EntitySettings/Heroes/", _GEN):
        parts = r.split("/")
        if parts[-2] + _GEN == parts[-1] and parts[-2] != "Hero_Common":
            out.append(parts[-2])
    return tuple(sorted(out))


@cache
def hero_numbers(hero: str) -> dict[str, Numbers]:
    """``numbers`` of a shipped hero (``Kintaro``, ``Hero_Sun_Wukong``)."""
    from . import corpus
    from .entity_graph_edit import EntityFile

    def key(s: str) -> str:
        return s.lower().replace("_", "")
    want = key("Hero_" + hero.removeprefix("Hero_"))
    name = next((h for h in heroes() if key(h) == want), None)
    if name is None:
        return {}
    raw = corpus.read(f"EntitySettings/Heroes/{name}/{name}{_GEN}")
    return numbers(EntityFile(raw, name)) if raw else {}


@cache
def shipped_range(slot: str) -> tuple[tuple[float, float] | None, tuple[float, float] | None]:
    """(cooldown min..max, strongest-multiplier min..max) of ``slot`` across
    the shipped heroes: what a button of that slot is compared to."""
    cds, dmg = [], []
    for h in heroes():
        n = hero_numbers(h).get(slot)
        if n is None:
            continue
        if n.cooldown is not None and n.cooldown > 0:
            cds.append(n.cooldown)
        if n.damage:
            dmg.append(max(v for _p, v in n.damage))
    return ((min(cds), max(cds)) if cds else None, (min(dmg), max(dmg)) if dmg else None)
