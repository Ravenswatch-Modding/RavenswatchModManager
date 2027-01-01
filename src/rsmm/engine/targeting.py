"""Write the parts that find targets and hit them, from field values.

A search is three parts. A *traverser* collects what is inside its shapes and
passes its testers. A *target computer* scores those and keeps the best few. A
*target attack* deals a damage record to what the computer holds.

A *chain* searches again from the last enemy hit, until it has jumped as often
as asked or finds no one.

A hero with a part for the radius and one for the number of targets reads both
from there, so a talent can change them.
"""

from __future__ import annotations

import struct

from . import entity_parts as P
from . import talent_writer as TW
from .companion import _node, _operation
from .item_effect import ENEMY_LAYER, _gpn_tester, _locator, _locator_3d

_TRAVERSER = "oCEntityCpntGpnTraverserSettings"
_COMPUTER = "oCEntityCpntGpnTargetComputerSettings"
_ATTACK = "oCEntityCpntGpnTargetAttackSettings"
_COUNTER = "oCEntityCpntCounterSettings"
_CALL = "ExecutingMethodsEntityCpntSettings"
_NODE = "oCEntityCpntNodeSettings"
_ON, _OFF, _ZERO = P.Num(P.BOOL, b"\x01"), P.Num(P.BOOL, b"\x00"), P.Num.f32(0)
_NONE = P.Link()
#: The GPN layer every character is on (``SCHEMAS`` lists the others).
DEFAULT_LAYER = 0
#: A filter's two masks: four values each, 2 for "either". ``_ENEMIES`` is the
#: one the heroes' own searches keep enemies with.
_ANYONE, _ENEMIES = (2, 2, 2, 2), (2, 2, 1, 2)
#: Global values: how far above and below the hero a target may stand, and the
#: height above a stored position that a chain measures from.
_MAX_HEIGHT, _MIN_HEIGHT, _LIFT = 0x1FC1A359, 0x9729DC82, 0x16C65435
#: Accessors: a target computer's picked target (where it stands, its radius), a
#: counter's count, a tester's result, a selector's vector; and the counter's
#: method that adds one.
TARGET_POSITION, TARGET_RADIUS = 0x0FD286B0, 0x0FD286C4
_COUNT, _PASSES, _READ_VEC3, _ADD_ONE = 0x1163B1E9, 0x103B05AF, 0x0FD2C967, 0x1B131453
#: Operations: a vector's height, the larger, the smaller, a sum, a difference.
_Y, _HIGHEST, _LOWEST = 0x1B413AB9, 0x17B29BEF, 0x17B29BEE
_ADD, _SUBTRACT = 0x17AF9527, 0x17AF9539
#: The listener every character has on itself, and its reading of a position.
_SELF = P.Link(bytes.fromhex("b09114dd22afc34fbe84c623d984456c"),
               "[Entity Listener] Character_Common\\Base\\Self Entity Listener")
_LISTENED_POSITION = 0x16A2B3E8
#: An int test's operators: equal, and at least.
_EQUAL, _AT_LEAST = 0, 4


def _filter(w: P.PartWriter, layer: int, first: tuple[int, ...],
            lacks: tuple[str, ...] = ()) -> bytes:
    """``lacks``: flags a character must not have."""
    return w.obj("oCGpnFilter", struct.pack("<II4II4II", layer, 4, *first, 4, *_ANYONE, len(lacks))
                 + b"".join(w.obj("oCGpnFilterCustomFlag", P._lstr(f) + b"\x00") for f in lacks))


def circle(w: P.PartWriter, radius: P.Num, *, at: bytes | None = None, mode: int = 0) -> int:
    """The shape of everything within ``radius`` metres of the entity, or of the
    3D locator ``at``."""
    return w.sub("oCEntityGpnAroundPositionTraverserSettings",
                 P.num_bytes(_ON, w.ci) + b"\x00" + (at or _locator_3d(w))
                 + struct.pack("<I", mode)
                 + P.num_bytes(P.Num.f32(0), w.ci) + P.num_bytes(radius, w.ci))


def line(w: P.PartWriter, width: P.Num, length: P.Num, at: bytes) -> int:
    """The shape of everything on a line ``width`` metres wide that runs
    ``length`` metres ahead from the 3D locator ``at``."""
    return w.sub("oCEntityGpnInLineTraverserSettings",
                 P.num_bytes(_ON, w.ci) + b"\x00" + at + bytes(4)
                 + P.num_bytes(width, w.ci) + P.num_bytes(length, w.ci))


def enemies(w: TW.TalentWriter, name: str, shapes: list[int]) -> P.Link:
    """A traverser of the enemy characters in any of ``shapes``, within the
    heroes' height band."""
    return _traverser(w, name, shapes, [
        _enemy_test(w), _height_test(w, *(P.Num(P.F32, bytes(4), key=key, glob=True)
                                          for key in (_MAX_HEIGHT, _MIN_HEIGHT))),
        _gpn_tester(w, "oCEntityGpnFlagTesterSettings", P._lstr("Character"))], flags=0x101)


def enemies_between(w: TW.TalentWriter, name: str, shapes: list[int], *, top: P.Num,
                    bottom: P.Num) -> P.Link:
    """A traverser of whatever belongs to the enemy, a building too, in any of
    ``shapes`` and from ``bottom`` to ``top`` metres above the entity."""
    return _traverser(w, name, shapes, [
        _gpn_tester(w, "oCEntityGpnSelfGpnTesterSettings", b"\x01\x00"),
        _enemy_test(w), _height_test(w, top, bottom)], flags=TW.PERSISTENT)


def _enemy_test(w: TW.TalentWriter) -> int:
    return _gpn_tester(w, "oCEntityGpnFlagMaskTesterSettings",
                       _filter(w, DEFAULT_LAYER, _ENEMIES))


def _height_test(w: TW.TalentWriter, top: P.Num, bottom: P.Num) -> int:
    return _gpn_tester(w, "oCEntityGpnHeightTesterSettings",
                       P.num_bytes(top, w.ci) + P.num_bytes(bottom, w.ci))


def height_band(w: TW.TalentWriter, name: str, place: P.Num) -> tuple[P.Link, P.Link]:
    """How far above and below the entity a target may stand when the attack
    runs from it to ``place``: the heroes' own band, stretched by the height
    between the two. Returns the operations that give the top and the bottom."""
    def height(at: P.Num) -> tuple[int, P.Num]:
        return w.sub(_NODE, _node(w, _Y, at)), _ZERO

    me = P.Num(P.VEC3, bytes(12), source=_SELF, key=_LISTENED_POSITION)
    ops = []
    for end, furthest, key in (("Max", _HIGHEST, _MAX_HEIGHT), ("Min", _LOWEST, _MIN_HEIGHT)):
        edge = w.sub(_NODE, _node(w, furthest, height(me), height(place)))
        reach = w.sub(_NODE, _node(w, _SUBTRACT, (edge, _ZERO), height(me)))
        ops.append(_operation(w, f"{name} {end} Height", _ADD, (reach, _ZERO),
                              P.Num(P.F32, bytes(4), key=key, glob=True), flags=TW.PERSISTENT))
    return ops[0], ops[1]


def _traverser(w: TW.TalentWriter, name: str, shapes: list[int], tests: list[int], *,
               flags: int) -> P.Link:
    def num(n: P.Num) -> bytes:
        return P.num_bytes(n, w.ci)
    layer = DEFAULT_LAYER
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
             score: tuple[P.Num, P.Num], repeat: bool, score_from: bytes | None = None,
             while_has_target: P.Link = _NONE) -> P.Link:
    """A target computer that keeps the best ``count`` of what ``traverser``
    finds (0: all of it), scored by distance from the entity, or from the 3D
    locator ``score_from``. ``while_has_target`` is on while it holds one.
    ``score``: the two distances the score runs between, in stored order. ``repeat``: when there
    are fewer, it may pick the same one again."""
    by_distance = w.sub("EntityDistanceGpnScoreComputerSettings", b"".join((
        P.num_bytes(P.Num.f32(1), w.ci), P.num_bytes(_ON, w.ci),
        *(P.num_bytes(n, w.ci) for n in score), score_from or _locator_3d(w))))
    return w.add(_COMPUTER, name, {
        "origin": _locator_3d(w), "traverser": traverser,
        "while_has_target": while_has_target,
        "max_targets": count, "repeat_targets": w._bool(repeat),
        "main_target_index": P.Num.int(0), "stickiness": P.Num.f32(0), "slot_states": [],
        "scores": [by_distance], "main_target_mode": 0, "lock_targets": _OFF,
        "prune_while_locked": _ON, "on_each_target": _NONE, "picked_index": P.Num.int(0)},
        flags=TW.PERSISTENT, group=w.group, mode=0)


def attack(w: TW.TalentWriter, name: str, targets: P.Link, damage: P.Link) -> P.Link:
    """A one-frame hit of ``damage`` on every target the computer ``targets`` holds."""
    return w.add(_ATTACK, name, {
        "target_computer": targets, "target_index": P.Num.int(-1), "damage": damage,
        "on_hit": _NONE}, flags=TW.EVENT, group=w.group, mode=0)


def pick(w: TW.TalentWriter, names: dict[str, str], *, radius: float, count: int,
         repeat: bool, while_has_target: P.Link = _NONE) -> P.Link:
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
                    score=(P.Num.f32(0), metres), repeat=repeat,
                    while_has_target=while_has_target)


def _gate(w: TW.TalentWriter, name: str, test: int, *, then: P.Link = _NONE,
          otherwise: P.Link = _NONE, flags: int = TW.EVENT) -> P.Link:
    """A tester that switches ``then`` on when ``test`` passes, else ``otherwise``."""
    return w.add(TW._TESTER, name, {
        "on_true": then, "ref_2": _NONE, "on_false": otherwise, "ref_4": _NONE,
        "test": w.obj("oCCombinerCpntTestSettings", struct.pack("<HII", 0, 1, test)),
        "ref_6": _NONE, "ref_7": _NONE}, flags=flags, group=w.group)


def gate(w: TW.TalentWriter, name: str, state: P.Link, *, then: P.Link,
         otherwise: P.Link = _NONE) -> P.Link:
    """Switch ``then`` on if ``state`` is active now, else ``otherwise``."""
    return _gate(w, name, w.sub("oCEntityCpntSimpleBoolTestSettings", P.num_bytes(
        w._read(state, TW.STATE_ON, _OFF), w.ci) + bytes(4)), then=then, otherwise=otherwise)


def _count_test(w: TW.TalentWriter, counter: P.Link, operator: int, n: P.Num) -> int:
    return w.sub("oCEntityCpntIntTestSettings",
                 P.num_bytes(w._read(counter, _COUNT, P.Num.int(0)), w.ci)
                 + P.num_bytes(n, w.ci) + struct.pack("<I", operator))


def event(w: TW.TalentWriter, name: str, **lists: list[P.Link]) -> P.Link:
    """A one-frame state with these of its lists filled."""
    every = ("activates", "on_enter_deactivate", "on_spawn_activate", "no_spawn_activate",
             "on_exit_activate", "on_exit_deactivate", "while_active")
    return w.add(TW._STATE, name, {k: lists.get(k, []) for k in every}, flags=TW.EVENT,
                 group=w.group)


def _next_enemies(w: TW.TalentWriter, name: str, last: P.Num, last_radius: P.Num,
                  reach: P.Num) -> P.Link:
    """A traverser of the enemies within ``reach`` of ``last``, the place of the
    last enemy hit, but not that enemy. The second shape takes it out again: a
    circle of its own radius where it stood, in the mode (2) the thrown axe's
    own rebound search gives that shape."""
    def num(n: P.Num) -> bytes:
        return P.num_bytes(n, w.ci)
    layer = ENEMY_LAYER
    heights = [P.Num(P.F32, P.Num.f32(v).value, key=key, glob=True)
               for key, v in ((_MAX_HEIGHT, 1.5), (_MIN_HEIGHT, -0.5))]
    band = b"".join(map(num, heights))
    tests = [_gpn_tester(w, "oCEntityGpnFlagMaskTesterSettings", _filter(w, layer, _ENEMIES)),
             _gpn_tester(w, "oCEntityGpnHeightTesterSettings", band)]
    return w.add(_TRAVERSER, name, {
        "common": w.obj("oCEntityGpnTraverserCommonSettings", b"".join((
            _filter(w, layer, _ENEMIES, ("Intangible",)), num(P.Num.f32(0)), _locator(w),
            b"\x00\x00\x01\x00\x00", num(_OFF), num(_ON), band, num(P.Num.f32(0))))),
        "layer": layer,
        "traversers": [circle(w, reach, at=_locator_3d(w, last)),
                       circle(w, last_radius, at=_lifted(w, last), mode=2)],
        "testers": w.obj("oCEntityGpnTesterCombinerSettings",
                         num(_ON) + num(_OFF) + b"\x01" + struct.pack("<III", 2, *tests))},
        flags=TW.PERSISTENT, group=w.group)


def _lifted(w: P.PartWriter, position: P.Num) -> bytes:
    """A 3D locator ``_LIFT`` above ``position``."""
    zero = P.Num.f32(0)
    return w.locator(w.transform((zero, P.Num(P.F32, bytes(4), key=_LIFT, glob=True), zero)),
                     position=position)


def chain(w: TW.TalentWriter, prefix: str, *, radius: float, jumps: int, reach: float,
          delay: float, damage: P.Link, jump_damage: P.Link) -> P.Link:
    """Hit one enemy within ``radius`` metres of the hero with ``damage``, then
    jump ``jumps`` times, each ``delay`` seconds later, to one within ``reach``
    metres of the last, with ``jump_damage``. It ends early when no one is in
    reach. Returns the one-frame state that starts it, from the top if one is
    still running.

    ``Start`` searches around the hero and ``First Hit`` strikes. That stores
    where the enemy stood, counts one and searches again from there. ``Chain
    Timer`` waits, and ``Chain Hit`` strikes the one found, if it is still
    there. Then ``Step`` searches from that one, or ``End`` stops."""
    def name(part: str) -> str:
        return f"{prefix} {part}"

    def to(part: str, cls: str) -> P.Link:
        return w.link(name(part), cls, w.group)

    search = {p: name(p) for p in ("Radius", "Max Targets", "Traverser")}
    has_first, has_next = to("Has First", TW._STATE), to("Has Next", TW._STATE)
    counter, next_computer = to("Counter", _COUNTER), to("Next Computer", _COMPUTER)
    pos, size = to("Pos Store", TW._SELECTOR), to("Radius Store", TW._SELECTOR)
    far, most = to("Chain Range", TW._VALUE), to("Chain Limit", TW._VALUE)
    first_hit, chain_hit = to("First Hit", TW._STATE), to("Chain Hit", TW._STATE)
    step, end = to("Step", TW._STATE), to("End", TW._STATE)
    nothing = P.Num.f32(0)

    first = pick(w, {**search, "Target Computer": name("Computer")}, radius=radius, count=1,
                 repeat=False, while_has_target=has_first)
    strike = attack(w, name("Attack"), first, damage)

    method = w.obj("EntityCpntMethodPicker", P.link_bytes(_NONE, w.ci) + b"\xff" * 4)
    w.add(_COUNTER, name("Counter"), {
        "wrap": False, "start": P.Num.int(0), "on_full": _NONE, "on_zero": _NONE,
        "max": P.Num.int(jumps + 1), "increment_event": "RSMM_CHAIN_INC",
        "decrement_event": "RSMM_CHAIN_DEC", "on_full_method": method,
        "on_zero_method": method, "on_change_method": method, "set_event": "RSMM_CHAIN_SET"},
        flags=TW.PERSISTENT, group=w.group)
    w.state(name("Has First"), flags=TW.PERSISTENT)
    w.state(name("Has Next"), flags=TW.PERSISTENT)
    is_first = _gate(w, name("First Cond"), _count_test(w, counter, _EQUAL, P.Num.int(0)),
                     flags=0x101)
    count = w.add(_CALL, name("Inc"), {"methods": struct.pack("<I", 1) + w.obj(
        "EntityCpntMethodPicker", P.link_bytes(counter, w.ci) + struct.pack("<I", _ADD_ONE))},
        flags=TW.EVENT, group=w.group)

    last = w._read(pos, _READ_VEC3, P.Num(P.VEC3, bytes(12)))
    metres = w._read(far, TW.READ_VALUE, nothing)
    traverser = to("Next Traverser", _TRAVERSER)
    computer(w, name("Next Computer"), traverser, P.Num.int(1), score=(metres, nothing),
             repeat=False, score_from=_lifted(w, last), while_has_target=has_next)
    for part, key, zero in (("Pos Store", TARGET_POSITION, P.Num(P.VEC3, bytes(12))),
                            ("Radius Store", TARGET_RADIUS, nothing)):
        w._selector(name(part), [
            w._entry(w._read(is_first, _PASSES, _OFF), w._read(first, key, zero)),
            w._entry(_ON, w._read(next_computer, key, zero))],
            value_type=zero.type, flags=TW.EVENT)
    _next_enemies(w, name("Next Traverser"), last,
                  w._read(size, TW.READ_VALUE, P.Num.f32(0.5)), metres)
    active = w.state(name("Active"), while_active=[counter], flags=TW.PERSISTENT)
    again = attack(w, name("Next Attack"), next_computer, jump_damage)
    for part, value in (("Chain Range", P.Num.f32(reach)), ("Chain Limit", P.Num.int(jumps + 1))):
        w._add(TW._VALUE, name(part), {"value": value, "flag": 0}, flags=0x101)

    count_gate = _gate(w, name("Count Gate"), _count_test(
        w, counter, _AT_LEAST, w._read(most, TW.READ_INT, P.Num.int(0))),
        then=end, otherwise=step, flags=TW.PERSISTENT)
    timer = to("Chain Timer", TW._TIMER)
    first_gate = gate(w, name("First Gate"), has_first, then=first_hit, otherwise=end)
    next_gate = gate(w, name("Next Gate"), has_next, then=timer, otherwise=end)
    gate(w, name("Hit Gate"), has_next, then=chain_hit, otherwise=end)
    w.timer(name("Chain Timer"), delay, _NONE)
    w.ef.set_ref(name("Chain Timer"), "on_end", name("Hit Gate"))

    everything = [active, first, next_computer, has_first, has_next, timer]
    search_on = [far, traverser, next_computer, next_gate]
    start = event(w, name("Start"), on_enter_deactivate=everything, activates=[
        active, to("Radius", TW._VALUE), to("Max Targets", TW._VALUE),
        to("Traverser", _TRAVERSER), first, first_gate])
    event(w, name("First Hit"), activates=[strike, pos, size],
           on_exit_deactivate=[first, has_first], on_exit_activate=[count, *search_on])
    event(w, name("Chain Hit"), activates=[again, pos, size],
           on_exit_deactivate=[next_computer, has_next],
           on_exit_activate=[count, most, count_gate])
    event(w, name("Step"), activates=search_on)
    event(w, name("End"), on_enter_deactivate=everything)
    return start
