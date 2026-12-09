"""A shipped hero's numbers per button: its cooldown, damage multipliers and
radii, read off its main entity. The reference a hero written from data is
balanced against: ``rsmm numbers <Hero>`` for one, ``rsmm numbers`` for all.

A damage multiplier of 9 is ``damage = 900`` in a manifest (the SDK writes
``damage / 100``). A button often has several (per hit, per tick, a finisher
ratio): each is listed with the part it comes from. A cooldown the game
computes (an operation, a talent) is named, not guessed.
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
        elif c.cls == "oCEntityCpntValueSettings" and re.search(
                r"Damage (Multiplier|Ratio)|Radius", c.name):
            v = _f32(_value(c))
            if v:
                (n.radius if "Radius" in c.name else n.damage).append((c.name, v))
    return out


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
