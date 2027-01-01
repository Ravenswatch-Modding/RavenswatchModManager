"""Write the parts that find targets and hit them, from field values.

A search is three parts. A *traverser* collects what is inside its shapes and
passes its testers. A *target computer* scores those and keeps the best few. A
*target attack* deals a damage record to what the computer holds.

A hero with a part for the radius and one for the number of targets reads both
from there, so a talent can change them.
"""

from __future__ import annotations

import math
import struct

from . import entity_parts as P
from . import talent_writer as TW
from .item_effect import _gpn_tester, _locator, _locator_3d

_TRAVERSER = "oCEntityCpntGpnTraverserSettings"
_COMPUTER = "oCEntityCpntGpnTargetComputerSettings"
_ATTACK = "oCEntityCpntGpnTargetAttackSettings"
_ON, _OFF = P.Num(P.BOOL, b"\x01"), P.Num(P.BOOL, b"\x00")
#: The GPN layer every character is on (``SCHEMAS`` lists the others).
DEFAULT_LAYER = 0
#: A filter's two masks: four values each, 2 for "either". ``_ENEMIES`` is the
#: one the heroes' own searches keep enemies with.
_ANYONE, _ENEMIES = (2, 2, 2, 2), (2, 2, 1, 2)
#: Global values: how far above and below the hero a target may stand.
_MAX_HEIGHT, _MIN_HEIGHT = 0x1FC1A359, 0x9729DC82
#: Accessors: where a target computer's picked target stands, whether it holds
#: one, and a selector's vector.
TARGET_POSITION, HAS_TARGET, READ_VEC3 = 0x0FD286B0, 0x0FA1B260, 0x0FD2C967


def _filter(w: P.PartWriter, layer: int, first: tuple[int, ...]) -> bytes:
    return w.obj("oCGpnFilter", struct.pack("<II4II4II", layer, 4, *first, 4, *_ANYONE, 0))


def circle(w: P.PartWriter, radius: P.Num, *, at: bytes | None = None) -> int:
    """The shape of everything within ``radius`` metres of the entity, or of the
    3D locator ``at``."""
    return w.sub("oCEntityGpnAroundPositionTraverserSettings",
                 P.num_bytes(_ON, w.ci) + b"\x00" + (at or _locator_3d(w)) + bytes(4)
                 + P.num_bytes(P.Num.f32(0), w.ci) + P.num_bytes(radius, w.ci))


def enemies(w: TW.TalentWriter, name: str, shapes: list[int], *, characters: bool = True,
            flags: int = 0x101) -> P.Link:
    """A traverser of the enemy characters (or, without ``characters``, of every
    enemy thing) in any of ``shapes``, within the heroes' height band."""
    def num(n: P.Num) -> bytes:
        return P.num_bytes(n, w.ci)
    layer = DEFAULT_LAYER
    height = b"".join(num(P.Num(P.F32, bytes(4), key=key, glob=True))
                      for key in (_MAX_HEIGHT, _MIN_HEIGHT))
    tests = [_gpn_tester(w, "oCEntityGpnFlagMaskTesterSettings", _filter(w, layer, _ENEMIES)),
             _gpn_tester(w, "oCEntityGpnHeightTesterSettings", height),
             *([_gpn_tester(w, "oCEntityGpnFlagTesterSettings", P._lstr("Character"))]
               if characters else [])]
    return w.add(_TRAVERSER, name, {
        "common": w.obj("oCEntityGpnTraverserCommonSettings", b"".join((
            _filter(w, layer, _ANYONE), num(P.Num.f32(0)), _locator(w), b"\x00\x00\x01\x00\x00",
            num(_OFF), num(_OFF), num(P.Num.f32(1.5)), num(P.Num.f32(-0.5)), num(P.Num.f32(0))))),
        "layer": layer, "traversers": shapes,
        "testers": w.obj("oCEntityGpnTesterCombinerSettings",
                         num(_ON) + num(_OFF) + b"\x01"
                         + struct.pack(f"<I{len(tests)}I", len(tests), *tests))},
        flags=flags, group=w.group)


def computer(w: TW.TalentWriter, name: str, traverser: P.Link, count: P.Num, *,
             score: tuple[P.Num, P.Num], repeat: bool, origin: bytes | None = None,
             facing: float = 0) -> P.Link:
    """A target computer that keeps the best ``count`` of what ``traverser``
    finds (0: all of it), scored by distance from the entity. ``score``: the two
    distances the score runs between, in stored order. ``repeat``: when there
    are fewer, it may pick the same one again. ``origin``: a 3D locator to
    search from instead of the entity. ``facing``: how much more it counts to
    be straight ahead than to be near (0: not at all)."""
    by_distance = w.sub("EntityDistanceGpnScoreComputerSettings", b"".join((
        P.num_bytes(P.Num.f32(1), w.ci), P.num_bytes(_ON, w.ci),
        *(P.num_bytes(n, w.ci) for n in score), _locator_3d(w))))
    ahead = [w.sub("BestFacingEntityGpnScoreComputerSettings", b"".join((
        P.num_bytes(P.Num.f32(facing), w.ci), P.num_bytes(_ON, w.ci),
        P.num_bytes(P.Num.f32(0), w.ci), P.num_bytes(P.Num.f32(math.pi), w.ci),
        _locator_3d(w))))] if facing else []
    return w.add(_COMPUTER, name, {
        "origin": origin or _locator_3d(w), "traverser": traverser, "while_has_target": P.Link(),
        "max_targets": count, "repeat_targets": w._bool(repeat),
        "main_target_index": P.Num.int(0), "stickiness": P.Num.f32(0), "slot_states": [],
        "scores": [by_distance, *ahead], "main_target_mode": 0, "lock_targets": _OFF,
        "prune_while_locked": _ON, "on_each_target": P.Link(), "picked_index": P.Num.int(0)},
        flags=TW.PERSISTENT, group=w.group, mode=0)


def attack(w: TW.TalentWriter, name: str, targets: P.Link, damage: P.Link) -> P.Link:
    """A one-frame hit of ``damage`` on every target the computer ``targets`` holds."""
    return w.add(_ATTACK, name, {
        "target_computer": targets, "target_index": P.Num.int(-1), "damage": damage,
        "on_hit": P.Link()}, flags=TW.EVENT, group=w.group, mode=0)


def pick(w: TW.TalentWriter, names: dict[str, str], *, radius: float, count: int,
         repeat: bool) -> P.Link:
    """The parts that pick up to ``count`` enemies within ``radius`` metres (0:
    all of them). ``names`` holds their names by role: ``Radius``, ``Max
    Targets``, ``Traverser`` and ``Target Computer``. Returns the computer."""
    reach = w._add(TW._VALUE, names["Radius"], {"value": P.Num.f32(radius), "flag": 0},
                   flags=0x101)
    most = w._add(TW._VALUE, names["Max Targets"], {"value": P.Num.int(count), "flag": 0},
                  flags=0x101)
    metres = w._read(reach, TW.READ_VALUE, P.Num.f32(radius))
    return computer(w, names["Target Computer"],
                    enemies(w, names["Traverser"], [circle(w, metres)]),
                    w._read(most, TW.READ_INT, P.Num.int(count)),
                    score=(P.Num.f32(0), metres), repeat=repeat)
