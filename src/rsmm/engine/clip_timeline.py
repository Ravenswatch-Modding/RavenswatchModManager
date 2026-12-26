"""What happens when in a shipped hero's moves: each animation part's clip,
its length and the moments on its timeline (``oCCinematic``): when the hit
goes live, ``COMBO_LINK`` (the next press chains from here), ``ABILITY_EXIT``
(the hero may move again), and its sounds, effects and look-ats.

A button written from data needs these numbers (``at``, ``hit_at``,
``link_at``, ``exit_at``, ``duration``); without them they were guessed as
fractions of the clip. ``rsmm timings <Hero>`` prints them.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field
from functools import cache

from . import entity_parts as P

_TAG = re.compile(rb"[A-Z]{3,}(?:_[A-Z]+)+")
_GEN = ".entity.ot.EntitySettingsResource.gen"


@dataclass
class Moment:
    at: float
    what: str            # the part it switches on (its name), or a tag (ABILITY_EXIT)


@dataclass
class Timeline:
    part: str            # the animation part, e.g. "Dismounted Basic Attack Anim Step 1"
    clip: str            # the clip it plays, as the build takes it
    length: float        # seconds
    moments: list[Moment] = field(default_factory=list)

    def first(self, pred) -> float | None:
        return next((m.at for m in self.moments if pred(m.what)), None)

    @property
    def active_at(self) -> float | None:
        """When its hit goes live: the first ``Event/State ... Active`` (or Hit)
        past the first frames. One switched on at 0 s is a window the whole
        move runs in (Kintaro's defense), not its impact."""
        return next((m.at for m in self.moments if m.at >= 0.05
                     and re.match(r"(Event|State) ", m.what)
                     and re.search(r"\b(Active|Activate|Hit)\b", m.what)), None)

    @property
    def link_at(self) -> float | None:
        return self.first(lambda w: w == "COMBO_LINK")

    @property
    def exit_at(self) -> float | None:
        return self.first(lambda w: w == "ABILITY_EXIT")


def _label(bloc: bytes, picker_cls: int | None) -> str:
    if picker_cls is not None:
        at = bloc.find(P._B + struct.pack("<I", picker_cls))
        if at >= 0:
            try:
                n = struct.unpack_from("<I", bloc, at + 24)[0]
                path = bloc[at + 28:at + 28 + n].decode("latin-1")
                if path:
                    return path.rsplit("\\", 1)[-1]
            except struct.error:
                pass
    tag = _TAG.search(bloc)
    return tag.group().decode() if tag else "?"


def timelines(ef) -> list[Timeline]:
    """Every animation part of ``ef`` (an ``EntityFile``) with a timeline."""
    names = [c.name for c in ef.cf.classes]
    if "oCCinematic" not in names:
        return []
    head = P._B + struct.pack("<I", names.index("oCCinematic"))
    picker = names.index("oCEntityCpntPicker") if "oCEntityCpntPicker" in names else None
    out = []
    for c in ef.graph().components:
        p = bytes(ef.objects[c.index - 1])
        pos = p.find(head)
        if pos < 0:
            continue
        try:
            count = struct.unpack_from("<I", p, pos + 8)[0]
            if not 0 <= count < 256:
                continue
            ids = struct.unpack_from(f"<{count}I", p, pos + 12)
            length = struct.unpack_from("<f", p, pos + 12 + 4 * count)[0]
        except struct.error:
            continue
        clip = re.search(rb"[\w\\ .-]+\.fbx", p)
        moments = []
        for i in ids:
            if i >= len(ef.objects):
                continue
            b = bytes(ef.objects[i])
            moments.append(Moment(round(struct.unpack_from("<f", b, 4)[0], 3), _label(b, picker)))
        moments.sort(key=lambda m: m.at)
        out.append(Timeline(c.name, clip.group().decode("latin-1") if clip else "",
                            round(length, 3), moments))
    return out


def hero_timelines(hero: str) -> list[Timeline]:
    """``timelines`` of a shipped hero's main entity (``Kintaro`` or ``Hero_Kintaro``)."""
    from . import corpus
    from .entity_graph_edit import EntityFile
    name = "Hero_" + hero.removeprefix("Hero_")

    def key(s: str) -> str:              # the rig Hero_Sun_Wukong is Hero_SunWukong
        return s.lower().replace("_", "")
    want = key(name + _GEN)
    rel = next((r for r in corpus.rels("EntitySettings/Heroes/", _GEN)
                if key(r.rsplit("/", 1)[-1]) == want), None)
    raw = corpus.read(rel) if rel else None
    return timelines(EntityFile(raw, name)) if raw else []


@cache
def by_clip(hero: str) -> dict[str, Timeline]:
    """A shipped hero's timelines by clip file name (``Kintaro_BasicAttack01``),
    the first part that plays it."""
    out: dict[str, Timeline] = {}
    for t in hero_timelines(hero):
        if t.clip:
            out.setdefault(t.clip.rsplit("\\", 1)[-1].removesuffix(".fbx"), t)
    return out
