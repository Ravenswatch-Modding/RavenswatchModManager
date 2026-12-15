"""Engine primitives for a summoned ally that follows and takes move orders.

Only the NPC, character and hero base classes supply links. The hero sends a
world position to its own spawns. Each ally owns its search, movement and timer.
"""

from __future__ import annotations

import math
import struct

from . import cooked
from . import entity_check as CK
from . import entity_parts as P
from . import talent_writer as TW
from .ally_summon import ALLY_TARGET_LAYER
from .entity_graph_edit import EntityEditError, EntityFile
from .item_effect import _gpn_tester, _locator, _locator_3d

_NPC = r"Enemies\NPC_Common\NPC_Common.entity.ot"
_CHARACTER = r"Character_Common\Character_Common.entity.ot"
_HERO = r"Heroes\Hero_Common\Hero_Common.entity.ot"
_NONE = P.Link()
_TRUE, _FALSE = P.Num(P.BOOL, b"\x01"), P.Num(P.BOOL, b"\x00")
_ZERO, _VEC = P.Num.f32(0), P.Num(3, bytes(12))
_WORLD_POSITION, _READ_VEC = 0x13324D47, 0x0FD2C967
_READ_OP, _READ_VEC_OP = 0x17AE7811, 0x17AE7814
_DIVIDE, _CLAMP, _LERP = 0x17B29BEC, 0x18ABA4AC, 0x17B29BF0
_ADD_VEC, _SUB_VEC, _SCALE_VEC = 0x17AF9545, 0x17B29E9F, 0x17B29EA6
_COLLECTORS = "oCEntityCollectorSelectorSettings"
_STATE = "oCEntityCpntStateSettings"
_NODE = "oCEntityCpntNodeSettings"
_EVENT = "REMOTE_CONTROL_DESTINATION"


def _base(ref: str) -> EntityFile:
    return EntityFile(CK._corpus_reader(ref), ref.rsplit("\\", 1)[1].split(".")[0])


def _read(link: P.Link, key: int = TW.READ_VALUE, fallback: P.Num = _ZERO) -> P.Num:
    return P.Num(fallback.type, fallback.value, source=link, key=key)


def _node(w, op, *args):
    """A calculation's operands are value pickers or owned child nodes."""
    body = struct.pack("<II", op, len(args))
    for arg in args:
        child, num = arg if isinstance(arg, tuple) else (-1, arg)
        body += struct.pack("<Ii", 0, child) + P.num_bytes(num, w.ci)
    return body


def _operation(w, name, op, *args, flags=0x101):
    return w.add("oCEntityCpntValueOperationsSettings", name, flags=flags,
                 values={"operations": w.obj(_NODE, _node(w, op, *args))})


def add_order(ef: EntityFile, event: str, spawners: list[str]) -> None:
    """Sample the cursor on press, or recall to the hero on a controller."""
    w = TW.TalentWriter(ef, f"{ef.name}:order", "Kit")
    mouse = P.Num(P.BOOL, b"\x00", key=0x17147B56, glob=True)
    cursor = P.Num(3, bytes(12), key=0x17147B58, glob=True)
    hero = TW.link_to(_base(_CHARACTER), "Entity Node")
    pos = w._selector("Kit Pet Command Pos", [
        w._entry(mouse, cursor),
        w._entry(_TRUE, _read(hero, _WORLD_POSITION, _VEC)),
    ], value_type=3, flags=TW.EVENT)
    targets = [w.sub("oCSpawnedEntityCollectorSettings", P.num_bytes(_TRUE, w.ci)
                     + P.link_bytes(TW.link_to(ef, spawner), w.ci)) for spawner in spawners]
    w.add("oCEntityCpntNamedEventSenderSettings", "Kit Pet Command Order", {
        "event": _EVENT, "broadcast": False, "targets": w.ids(_COLLECTORS, targets),
        "flag_1c0": False, "flag_1c1": False, "flag_120": True,
        "payload": _read(pos, _READ_VEC, _VEC), "flag_1c2": True}, flags=TW.EVENT, mode=0)
    for part in ("Kit Pet Command Pos", "Kit Pet Command Order"):
        ef.add_ref(event, "activates", part)


class _Ally(TW.TalentWriter):
    def __init__(self, ef: EntityFile):
        super().__init__(ef, f"{ef.name}:companion", "Kit")
        self.base = _base(_NPC)

    def npc(self, name: str) -> P.Link:
        return TW.link_to(self.base, name)

    def num(self, v: P.Num) -> bytes:
        return P.num_bytes(v, self.ci)

    def ref(self, link: P.Link) -> bytes:
        return P.link_bytes(link, self.ci)

    def boolean(self, value: P.Num) -> int:
        return self.sub("oCEntityCpntSimpleBoolTestSettings", self.num(value) + bytes(4))

    def test(self, name, *tests, on=_NONE, hold=_NONE, override=False):
        combiner = self.obj("oCCombinerCpntTestSettings", b"\x00\x01"
                            + struct.pack(f"<I{len(tests)}I", len(tests), *tests))
        return self.add("oCEntityCpntTesterSettings", name, {
            "on_true": on, "deactivate_on_false": _NONE, "on_false": _NONE,
            "deactivate_on_true": _NONE, "test": combiner, "while_true": hold,
            "while_false": _NONE}, flags=0x101 if override else TW.PERSISTENT,
            override=self.npc(name) if override else None)

    def select(self, name, value):
        self._selector(name, [self._entry(_TRUE, value)], value_type=value.type)
        base = self.npc(name)
        self.ef.set_override(name, base.guid, base.path)

    def owner(self) -> P.Link:
        empty = self.obj("oCResourceWeakRef", bytes(8))
        owner = self.sub("oCOwnerEntityCollectorSettings", self.num(_TRUE) + b"\x00"
                         + empty + b"\x00")
        name = "Following Entity Position Listener"
        self.add("EntityListenerEntityCpntSettings", name, flags=TW.PERSISTENT,
                 override=self.npc(name), body=self.ids(_COLLECTORS, [owner])
                 + empty + _locator(self) + self.ref(_NONE))
        return self.npc(name)

    def centre(self, owner, node):
        # Hero + 0.4 * (companion - hero), independently for each companion.
        hero = _read(owner, 0x16A2B3E8, _VEC)
        delta = self.sub(_NODE, _node(self, _SUB_VEC, _read(node, _WORLD_POSITION, _VEC), hero))
        offset = self.sub(_NODE, _node(self, _SCALE_VEC, (delta, _VEC), P.Num.f32(0.4)))
        return _operation(self, "Kit Search Centre", _ADD_VEC, hero, (offset, _VEC),
                          flags=TW.PERSISTENT)

    def search(self, centre, radius, *, fighting=False):
        """Require an enemy in the height band and a path to reach it."""
        around = self.sub("oCEntityGpnAroundPositionTraverserSettings",
                          self.num(_TRUE) + b"\x00" + _locator_3d(self, centre)
                          + bytes(4) + self.num(_ZERO) + self.num(radius))
        layer = ALLY_TARGET_LAYER
        mask = struct.pack("<11I", layer, 4, 2, 2, 1, 2, 4, 2, 2, 2, 2)
        exclude = ("Invincible", "Intangible")
        flags = b"".join(self.obj("oCGpnFilterCustomFlag", P._lstr(k) + b"\x00")
                         for k in exclude)
        height = (self.num(_read(self.npc("Fighting Target Max Height"), TW.READ_VALUE,
                                 P.Num.f32(1.5)))
                  + self.num(_read(self.npc("Fighting Target Min Height"), TW.READ_VALUE,
                                   P.Num.f32(-0.5))))
        common = self.obj("oCEntityGpnTraverserCommonSettings",
                          self.obj("oCGpnFilter", mask + struct.pack("<I", len(exclude)) + flags)
                          + self.num(_ZERO) + _locator(self) + b"\x00\x00\x01\x00\x00"
                          + self.num(_FALSE) + self.num(_TRUE) + height + self.num(_ZERO))
        tests = [
            _gpn_tester(self, "oCEntityGpnFlagMaskTesterSettings",
                        self.obj("oCGpnFilter", mask + bytes(4))),
            *(_gpn_tester(self, "oCEntityGpnFlagTesterSettings", P._lstr(k), invert=True)
              for k in exclude),
            _gpn_tester(self, "oCEntityGpnHeightTesterSettings", height),
            _gpn_tester(self, "oCEntityGpnSelfGpnTesterSettings", b"\x01\x00"),
            _gpn_tester(self, "oCEntityGpnPathFindTesterSettings",
                        self.ref(self.npc("Move Pathfinding Profile"))),
        ]
        combiner = self.obj("oCEntityGpnTesterCombinerSettings",
                            self.num(_TRUE) + self.num(_FALSE) + b"\x01"
                            + struct.pack(f"<I{len(tests)}I", len(tests), *tests))
        name = "Fighting Target Traverser" if fighting else "Kit Follow Traverser"
        return self.add("oCEntityCpntGpnTraverserSettings", name, flags=0x101,
                        override=self.npc(name) if fighting else None,
                        body=common + struct.pack("<III", layer, 1, around) + combiner)

    def scan(self, centre, leashed):
        radius = P.Num.f32(5)
        traverser = self.search(centre, radius)
        self.search(centre, _read(self.npc("Fighting Target Detection Radius Selector")),
                    fighting=True)
        score = self.sub("EntityDistanceGpnScoreComputerSettings",
                         self.num(P.Num.f32(5)) + self.num(_TRUE) + self.num(_ZERO)
                         + self.num(radius) + _locator_3d(self))
        attack = self.npc("State Fighting Attack")
        computer = self.add("oCEntityCpntGpnTargetComputerSettings", "Kit Follow Target Computer",
                            flags=TW.PERSISTENT, body=(
            _locator_3d(self) + self.ref(traverser)
            + self.ref(self.npc("State Fighting Target Computer Has Target"))
            + self.num(P.Num.int(1)) + self.num(_FALSE) + self.num(P.Num.int(0))
            + self.num(_ZERO) + struct.pack("<4I", 0, 1, score, 0)
            + self.num(_read(attack, TW.STATE_ON, _FALSE))
            + self.num(_read(attack, TW.STATE_OFF, _TRUE))
            + self.ref(_NONE) + self.num(P.Num.int(0))))
        # HasTarget, not the computer's activation bit.
        engage = self.test("Kit Follow To Fight Tester",
                           self.boolean(_read(computer, 0x0FA1B260, _FALSE)),
                           on=self.npc("Behaviour Fighting"))
        scan = self.state("Kit Follow Scan", while_active=[computer, engage],
                          flags=TW.PERSISTENT)
        # Only while_true releases its link when the tester stops.
        self.test("Kit Follow Scan Tester", self.boolean(_read(leashed, TW.STATE_OFF, _FALSE)),
                  hold=scan)

    def speed(self, character):
        run = self.reader("Kit Companion Base Speed", _HERO,
                          TW.link_to(_base(_HERO), "Default Run Speed"), flags=0x101)
        ratio = self.reader("Kit Owner Speed Ratio", _CHARACTER,
                            TW.link_to(character, "Move Speed Ratio Replicate Value"), flags=0x101)
        # Companions keep up when their owner gains speed.
        factor = self.sub(_NODE, _node(self, 0x17B29BEF, P.Num.f32(1), _read(ratio, 0x16ABF2EB)))
        default = _operation(self, "Kit Run Speed", 0x17B29BE2, _read(run, 0x16ABF2EB),
                             (factor, _ZERO))
        # Lerp from 3 to 15 m/s as path distance grows from 0 to 15 m.
        distance = _read(self.npc("Seek Target Pos Computer"), 0x1C5E1118)
        fraction = self.sub(_NODE, _node(self, _DIVIDE, distance, P.Num.f32(15)))
        clamped = self.sub(_NODE, _node(self, _CLAMP, (fraction, _ZERO), _ZERO, P.Num.f32(1)))
        follow = _operation(self, "Kit Follow Speed", _LERP, P.Num.f32(3), P.Num.f32(15),
                            (clamped, _ZERO))
        return self._selector("Kit Move Speed", [
            self._entry(_read(self.npc("Behaviour Following"), TW.STATE_ON, _FALSE),
                        _read(follow, _READ_OP)),
            self._entry(_TRUE, _read(default, _READ_OP))])

    def spread(self, listener, node):
        # One navigable point per recipient in a 1 m disk. The last locator
        # supplies the start position for the path distance read by the timer.
        destination = _read(listener, 0x192D03D0, _VEC)
        return self.add("oCEntityCpntSpreadPosSettings", "Kit Command Spread Pos",
                        flags=TW.EVENT, mode=0, body=(
            b"\x00" + self.num(P.Num.int(1)) + bytes(4) + _locator_3d(self, destination)
            + self.num(P.Num.f32(1)) + self.num(_ZERO)
            + self.num(P.Num.f32(math.tau, 1)) + self.num(P.Num.f32(0, 1))
            + struct.pack("<BIII", 0, 2, 1, 0) + self.num(P.Num.f32(1))
            + struct.pack("<BI", 1, 0) + _locator_3d(self) + self.num(P.Num.f32(1))
            + bytes(16) + self.num(_ZERO) * 2 + self.ref(_NONE)
            + self.ref(self.npc("Move Pathfinding Profile")) + bytes(6)
            + self.num(_ZERO) + b"\x01" + self.num(_read(node, _WORLD_POSITION, _VEC))))

    def command(self, node, speed, leashed, interrupt: list[P.Link] = ()):
        event = self.link("Kit Command Event", _STATE, self.group)
        self.add("oCEntityCpntNamedEventListenerSettings", "Kit Command Listener", {
            "event": _EVENT, "on_event": event, "on_event_deactivate": _NONE,
            "flag_190": True, "mode_191": 3}, mode=0, flags=TW.PERSISTENT)
        spread = self.spread(TW.link_to(self.ef, "Kit Command Listener"), node)
        pos = self.add("oCEntityCpntValueSettings", "Kit Command Pos",
                       {"value": _read(spread, 0x121C103D, _VEC), "flag": False}, flags=0x101)
        duration = _operation(self, "Kit Command Duration", _DIVIDE, _read(spread, 0x1EC0BECE),
                              _read(speed), flags=TW.EVENT)
        flag = self.state("Kit Command Flag", flags=TW.PERSISTENT)
        self.timer("Kit Command Timer", 3, flag)
        self.ef.set_ref("Kit Command Timer", "duration", "Kit Command Duration")
        timer = TW.link_to(self.ef, "Kit Command Timer")
        # An attack can hold the selector until its combo finishes. Give
        # the order its full travel time from entry into movement. A second
        # press during movement has no entry edge, so restart it explicitly.
        start = self.state("Kit Command Start", deactivates=[timer], activates=[timer])
        boost = self.add("oCEntityCpntValueSettings", "Kit Command Speed Bonus",
                         {"value": P.Num.f32(0.25, 2), "flag": False}, flags=0x101)
        modifier = self.modifier("Kit Command Speed Modifier", 0x044DADDE, boost)
        move = self.state("Kit Command Move", activates=[self.npc("Move State"), start],
                          while_active=[modifier], flags=TW.PERSISTENT)
        refresh = self.gate_on("Kit Command Refresh", on=move, then=start)
        self.state("Kit Command Event", deactivates=[leashed, *interrupt],
                   activates=[spread, duration, refresh, flag, self.npc("Behaviour Fighting")])
        self.test("Custom Move Condition", self.boolean(_read(move, TW.STATE_ON, _FALSE)),
                  override=True)
        for name in ("Custom Move Target Pos Selector", "Custom Move Look At Value Selector"):
            self.select(name, _read(pos, _READ_VEC, _VEC))
        self.ef.add_ref("Child Behaviour Default", "while_active", "Kit Command Listener")
        for part in ("Kit Command Flag", "Kit Command Timer"):
            self.ef.add_ref("State Fighting Leashed", "on_enter_deactivate", part)


def _nonreactive_branches(ef: EntityFile, selector: str, start: int = 1) -> list[P.Link]:
    """Target states of non-reactive selector branches from ``start`` onward."""
    from .entity_graph_edit import _B
    c, f, at = ef._field(selector, "bytes_1")
    p = bytes(ef.objects[c.index - 1])
    cnt = struct.unpack_from("<I", p, at + f.offset)[0]
    picker = _B + struct.pack("<I", [x.name for x in ef.cf.classes].index("oCEntityCpntPicker"))
    pos = at + f.offset + 4
    out: list[P.Link] = []
    for i in range(cnt):
        end = cooked._find_section_end(p, pos + 4)
        reactive = p[end - 5]
        if i >= start and not reactive:
            pk = p.find(picker, pos, end)
            if pk >= 0:
                guid = p[pk + 8:pk + 24]
                n = struct.unpack_from("<I", p, pk + 24)[0]
                path = p[pk + 28:pk + 28 + n].decode("utf-8", errors="replace")
                if any(guid):
                    out.append(P.Link(guid, path))
        pos = end
    return out


def build(model: bytes, m_stem: str, variant: bytes, v_stem: str, *, follow: bool,
          command: bool) -> tuple[bytes, bytes]:
    """Attach the ally logic to the existing NPC state machine."""
    parent = EntityFile(model, m_stem)
    w = _Ally(parent)
    w.test("Fighting Can Exit Condition", w.boolean(_TRUE if follow else _FALSE), override=True)
    if not follow:
        return parent.to_bytes(), variant

    character = _base(_CHARACTER)
    node = TW.link_to(character, "Entity Node")
    owner = w.owner()
    centre = w.centre(owner, node)
    leashed = w.state("Kit Follow Leashed Flag", flags=TW.PERSISTENT)
    w.scan(_read(centre, _READ_VEC_OP, _VEC), leashed)
    w.select("Fighting Current Leash Distance Selector", _read(owner, 0x16A2B3EA))
    distance = _read(w.npc("Fighting Current Leash Distance Selector"))
    maximum = _read(w.npc("Fighting Max Leash Distance"))
    past = w.sub("oCEntityCpntFloatTestSettings",
                 w.num(distance) + w.num(maximum) + struct.pack("<I", 2))
    w.test("Fighting Leashed Condition", past, override=True)
    w.test("Seek Target Move Condition",
           w.boolean(_read(w.npc("Seek Target Detected Selector"), 0x0FD2C966, _FALSE)),
           w.boolean(_read(w.npc("State Seek Target Can Reach"), TW.STATE_ON, _FALSE)),
           override=True)
    w.test("Move Locomotion Use Look At Condition",
           w.boolean(_read(TW.link_to(character, "Behaviour Cinematic"), TW.STATE_ON, _FALSE)),
           override=True)
    speed = w.speed(character)
    parent.set_ref("Move Locomotion Max Speed Operation", "a", "Kit Move Speed")
    # An exiting sibling switches off its while_active links after the next
    # behaviour starts. Only Default owns the listener across these transitions.
    for part in ("Following Entity Position Listener", "Kit Search Centre"):
        parent.add_ref("Child Behaviour Default", "while_active", part)
    parent.add_ref("Child Behaviour Following", "while_active", "Kit Follow Scan Tester")
    parent.add_ref("Child Behaviour Following", "on_exit_deactivate", "Kit Follow Scan")
    parent.add_ref("State Following Seek Target Idle", "on_enter_deactivate",
                   "Kit Follow Leashed Flag")
    parent.set_ref("State Fighting Leashed", "activates[0]", "Kit Follow Leashed Flag")
    if not command:
        return parent.to_bytes(), variant

    child = EntityFile(variant, v_stem)
    selector = "Bhv Fighting State Selector"
    target = child if any(c.name == selector for c in child.graph().components) else parent
    refs = target.component(selector).refs
    if not refs or not refs[0].path.endswith("\\State Fighting Leashed"):
        raise EntityEditError(f"{v_stem}: expected a leash branch first in {selector}")
    # Interrupt active non-reactive attack/turn states when a command arrives so
    # Bhv Fighting State Selector switches to Kit Command Move immediately,
    # without making the attacks reactive (which would self-cancel mid-swing).
    interrupt = _nonreactive_branches(target, selector, start=1)
    w.command(node, speed, leashed, interrupt=interrupt)
    # A reactive branch lets the leash interrupt a command and the timer
    # release it. Keep the enemy's own attacks and their completion rules.
    target.insert_selector_entry(selector, 1, "Kit Command Move", "Kit Command Flag",
                                 source=parent, reactive=True)
    return parent.to_bytes(), child.to_bytes()
