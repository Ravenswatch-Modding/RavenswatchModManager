"""Write a talent's parts from field values instead of copying them.

The talent builder (``add_stat``, ``scale``, ``on_hit``) used to copy each part
out of another hero: Beowulf's self modifier, timer and restart event, Aladdin's
"state active -> number, else 0" selector, Romeo's Love Shield gate, Melusine's
owned flag, factor value and caster reader, Carmilla's multiply. A talent mod
then depended on six heroes' files staying as they were, and on each copied
part bringing nothing of its hero along. Every part is now written here
(``entity_parts``), with the layout and header values those copies had, so a
talent's edit reads only the files it edits. The parts are the ones proven in
game through the copies (``tests/test_talent_writer.py`` compares them).

Read off the shipped parts 2026-10-23:

* a rarity selector is one entry per tier, ``[controller's <tier> bool ->
  number]`` for Legendary, Epic and Rare, then ``[True -> Common number]``; the
  controller's tier accessors are ``talent_values.TIER_KEYS``;
* a "when" selector is ``[state active -> number], [True -> else]``;
* a self modifier targets an ``oCSelfEntityCollectorSettings`` (bool true);
* a gate test is a combiner of two ``oCEntityCpntSimpleBoolTestSettings``,
  each a bool picker reading a state (``0x0fd2832a`` on, ``0x0fd2833c`` off);
* a reader of the hero is a get-value over an owner collector, the hero's
  entity as template, and the value it reads.
"""

from __future__ import annotations

import struct

from . import entity_graph_edit as GE
from . import entity_parts as P
from . import talent_values as TV

_STATE = "oCEntityCpntStateSettings"
_NAMED_LISTENER = "oCEntityCpntNamedEventListenerSettings"
_VALUE = "oCEntityCpntValueSettings"
_SELECTOR = "oCEntityCpntValueSelectorSettings"
_ENTRY = "oCEntityCpntValueSelectorEntrySettings"
_MOD = "oCEntityCpntModifierSettings"
_TIMER = "oCEntityCpntTimerSettings"
_TESTER = "oCEntityCpntTesterSettings"
_GET = "oCEntityCpntGetValueSettings"
_OPS = "oCEntityCpntValueOperationsSettings"
_COLLECTORS = "oCEntityCollectorSelectorSettings"
RANDOM = "oCEntityCpntBasicRandomSettings"

#: Accessors a value picker reads another part through.
STATE_ON, STATE_OFF = 0x0FD2832A, 0x0FD2833C
READ_VALUE, READ_INT = 0x0FD2C964, 0x0FD2C965
#: A counter's count (an int) and a value operation's result, as Red's quests
#: read theirs: the operation multiplies the count, the modifier takes the result.
READ_COUNT, READ_RESULT = 0x1163B1E9, 0x17AE7811
#: The controller's tier bools, in the order shipped selectors test them.
_TIER_ORDER = ("Legendary", "Epic", "Rare")
_TIER_KEY = {name: key for key, name in TV.TIER_KEYS.items()}
_ADD = 0x17AF9527
_MULTIPLY = 0x17B29BE2
#: The unit modifier amounts are marked with (``entity_parts.Num.unit``).
_RATIO = 2
_NONE = P.Link()

#: The Timer class version whose Serialize writes the trailing picker.
_TIMER_TAIL_AT = (1, 9)


def link_to(ef: GE.EntityFile, name: str) -> P.Link:
    """A reference to the existing component ``name`` of ``ef``, as the game
    writes one (``EntityFile._picker``)."""
    return P._link(ef._picker(name), 0)[0]


#: A state part's header flags. ``EVENT`` (bit 0x10000) is a one-frame pulse
#: the engine switches off in the frame it starts; ``PERSISTENT`` stays on until
#: something switches it off. Writing an ability's state as an event made every
#: button of a hero written from scratch end in the frame it started: no clip,
#: no hit, no summon (playtests 2026-11-08 .. 11-13; Jack and Blood Wolf).
EVENT, PERSISTENT = 0x10001, 0x1


class TalentWriter(P.PartWriter):
    """Writes parts into a hero's entity, all in one group (``Skill <T>``)."""

    def __init__(self, ef: GE.EntityFile, seed: str, group: str):
        super().__init__(ef, seed)
        self.group = group

    def _add(self, cls: str, name: str, values: dict, *, flags: int, mode: int = 1,
             group: str | None = None) -> P.Link:
        return self.add(cls, name, {"mode": mode, **values}, flags=flags,
                        group=self.group if group is None else group)

    def _read(self, source: P.Link, key: int, fallback: P.Num) -> P.Num:
        return P.Num(fallback.type, fallback.value, fallback.unit, source=source, key=key)

    def _bool(self, v: bool) -> P.Num:
        return P.Num(P.BOOL, bytes([int(v)]))

    def _entry(self, cond: P.Num, value: P.Num) -> bytes:
        return self.obj(_ENTRY, P.num_bytes(cond, self.ci) + P.num_bytes(value, self.ci))

    def _selector(self, name: str, entries: list[bytes], *, value_type: int = 0,
                  flags: int = 0x101) -> P.Link:
        # Written as a body: the selector's own first field is also called
        # `mode`, so its field values cannot sit in one table with the prefix's.
        body = (struct.pack("<II", value_type, len(entries)) + b"".join(entries)
                + b"\x00\x00" + P.num_bytes(self._bool(False), self.ci))
        return self.add(_SELECTOR, name, flags=flags, group=self.group, body=body)

    # -- numbers --

    def rarity(self, name: str, controller: P.Link, amounts: dict[str, float], *,
               whole: bool = False) -> P.Link:
        """A number per rarity of the card ``controller`` draws."""
        num = (lambda v: P.Num.int(int(round(v)))) if whole else P.Num.f32
        entries = [self._entry(self._read(controller, _TIER_KEY[t], self._bool(False)),
                               num(amounts[t])) for t in _TIER_ORDER]
        entries.append(self._entry(self._bool(True), num(amounts["Common"])))
        return self._selector(name, entries, value_type=1 if whole else 0)

    def when(self, name: str, state: P.Link, then: P.Link, otherwise: float = 0.0) -> P.Link:
        """``then`` while ``state`` is active, else ``otherwise``."""
        return self._selector(name, [
            self._entry(self._read(state, STATE_ON, self._bool(False)),
                        self._read(then, READ_VALUE, P.Num.f32(0))),
            self._entry(self._bool(True), P.Num.f32(otherwise))])

    def when_all(self, name: str, owned: P.Link, cond: P.Link, then: P.Link,
                 otherwise: float = 0.0) -> P.Link:
        """``then`` while both ``owned`` and ``cond`` are active, else ``otherwise``."""
        return self._selector(name, [
            self._entry(self._read(owned, STATE_OFF, self._bool(False)), P.Num.f32(otherwise)),
            self._entry(self._read(cond, STATE_ON, self._bool(False)),
                        self._read(then, READ_VALUE, P.Num.f32(0))),
            self._entry(self._bool(True), P.Num.f32(otherwise))])

    def value_of(self, name: str, source: P.Link, *, flag: bool = False,
                 whole: bool = False) -> P.Link:
        """A Value holding ``source``: its number, or (``flag``) whether that
        state is active."""
        if flag:
            num = self._read(source, STATE_ON, self._bool(False))
        elif whole:
            num = self._read(source, READ_INT, P.Num.int(0))
        else:
            num = self._read(source, READ_VALUE, P.Num.f32(0))
        return self._add(_VALUE, name, {"value": num, "flag": 0}, flags=0x101)

    def multiply(self, name: str, a: P.Link, a_key: int, b: P.Link, b_key: int, *,
                 group: str, a_num: P.Num | None = None) -> P.Link:
        """``a`` x ``b``, as a value operation. ``a_num``: ``a``'s slot type
        when it is not a decimal (an int value, such as the XP level)."""
        def operand(link: P.Link, key: int, base: P.Num | None = None) -> bytes:
            return struct.pack("<Ii", 0, -1) + P.num_bytes(
                self._read(link, key, base or P.Num.f32(0)), self.ci)
        node = self.obj("oCEntityCpntNodeSettings", struct.pack("<II", _MULTIPLY, 2)
                        + operand(a, a_key, a_num) + operand(b, b_key))
        return self._add(_OPS, name, {"operations": node}, flags=0x101, group=group)

    def sum_op(self, name: str, base: float, terms: list[tuple[P.Link, int]] = (), *,
               group: str) -> P.Link:
        """``base + sum(terms)``, as a value operation."""
        ops = [struct.pack("<Ii", 0, -1) + P.num_bytes(P.Num.f32(base), self.ci)]
        for link, key in terms:
            ops.append(struct.pack("<Ii", 0, -1) + P.num_bytes(
                self._read(link, key, P.Num.f32(0)), self.ci))
        node = self.obj("oCEntityCpntNodeSettings",
                        struct.pack("<II", _ADD, len(ops)) + b"".join(ops))
        return self._add(_OPS, name, {"operations": node}, flags=0x101, group=group)

    # -- behaviour --

    def modifier(self, name: str, stat_key: int, amount: P.Link,
                 read_key: int = READ_VALUE) -> P.Link:
        """A permanent modifier of the hero's own ``stat_key`` by ``amount``
        (``read_key``: ``READ_RESULT`` when that is a value operation)."""
        me = self.sub("oCSelfEntityCollectorSettings", P.num_bytes(self._bool(True), self.ci))
        return self._add(_MOD, name, {
            "modifier_id": stat_key, "duration": P.Num.f32(0),
            "amount": self._read(amount, read_key, P.Num.f32(0, _RATIO)),
            "targets": self.ids(_COLLECTORS, [me]), "value_4": P.Num.f32(1),
            "sources?": self.ids(_COLLECTORS, []), "id": P.Num.int(0), "flag": 1},
            flags=0x1, mode=0)

    def state(self, name: str, *, activates=(), deactivates=(), while_active=(),
              flags: int = 0x10001, mode: int = 1) -> P.Link:
        """A state part. The default ``flags`` (header bit ``EVENT``) make it a
        one-frame EVENT, on for the frame it is switched on: right for a
        trigger ("Event ..." states, 1370 of 1373 shipped). A state that must
        STAY on (an ability running, a talent owned) takes ``flags=PERSISTENT``,
        as 1049 of 1049 shipped "State ..." states do."""
        return self._add(_STATE, name, {
            "activates": list(activates), "on_enter_deactivate": list(deactivates),
            "on_spawn_activate": [], "no_spawn_activate": [], "on_exit_activate": [],
            "on_exit_deactivate": [],
            "while_active": list(while_active)}, flags=flags, mode=mode)

    def named_listener(self, name: str, event: str, fires: P.Link, *,
                       flags: int = 0x101) -> P.Link:
        """A listener that switches ``fires`` on each time named event ``event``
        reaches this entity (the shape of Hero_Common's ``ENEMY_DEAD_AROUND``
        listener). Whether the event reaches a hero depends on who sends it:
        a sender with no targets and no broadcast reaches no one."""
        return self._add(_NAMED_LISTENER, name, {
            "event": event, "on_event": fires, "on_event_deactivate": _NONE,
            "flag_190": False, "mode_191": 0}, flags=flags)

    def timer(self, name: str, seconds: float, ends: P.Link) -> P.Link:
        """A timer of ``seconds`` that switches ``ends`` off when it runs out."""
        c = self.ef.cf.classes[self.ci(_TIMER)]
        new = (c.version_major, c.version_minor) >= _TIMER_TAIL_AT
        tail = {"on_tick_deactivate": _NONE} if new else {}
        return self._add(_TIMER, name, {
            "random_deviation": P.Num.f32(0), "count": P.Num.int(1), "on_tick": _NONE,
            "on_end": _NONE,
            "state": ends, "paused?": self._bool(False), "duration": P.Num.f32(seconds),
            "flag": 0, **tail}, flags=0x1)

    def random(self, name: str, chance: float, *, then: P.Link,
               otherwise: P.Link = _NONE) -> P.Link:
        """A roll: switches ``then`` on with probability ``chance`` (0..1), else
        ``otherwise``. One-frame, as 51 of the 56 shipped Basic Randoms
        (Aladdin's "Skill Attack Spawns DS Random" among them); a state
        switching it on runs it."""
        return self._add(RANDOM, name, {
            "on_true": then, "on_false": otherwise, "chance": P.Num.f32(chance)},
            flags=0x10001)

    def _state_tests(self, states: list[tuple[P.Link, int]]) -> bytes:
        tests = [self.sub("oCEntityCpntSimpleBoolTestSettings", P.num_bytes(
            self._read(state, key, self._bool(False)), self.ci) + struct.pack("<I", 0))
            for state, key in states]
        return self.obj("oCCombinerCpntTestSettings", b"\x00\x01"
                        + struct.pack(f"<I{len(tests)}I", len(tests), *tests))

    def gate(self, name: str, *, on: P.Link, off: P.Link, then: P.Link) -> P.Link:
        """Switch ``then`` on, only while ``on`` is active and ``off`` is not."""
        combiner = self._state_tests([(on, STATE_ON), (off, STATE_OFF)])
        return self._add(_TESTER, name, {
            "on_true": then, "ref_2": _NONE, "on_false": _NONE, "ref_4": _NONE,
            "test": combiner, "ref_6": _NONE, "ref_7": _NONE}, flags=0x10001)

    def gate_off(self, name: str, *, off: P.Link, then: P.Link) -> P.Link:
        """Switch ``then`` on, only while ``off`` is not active: ``gate`` with
        that one test."""
        combiner = self._state_tests([(off, STATE_OFF)])
        return self._add(_TESTER, name, {
            "on_true": then, "ref_2": _NONE, "on_false": _NONE, "ref_4": _NONE,
            "test": combiner, "ref_6": _NONE, "ref_7": _NONE}, flags=0x10001)

    def gate_on(self, name: str, *, on: P.Link, then: P.Link) -> P.Link:
        """Switch ``then`` on, only while ``on`` is active: ``gate`` with one test."""
        combiner = self._state_tests([(on, STATE_ON)])
        return self._add(_TESTER, name, {
            "on_true": then, "ref_2": _NONE, "on_false": _NONE, "ref_4": _NONE,
            "test": combiner, "ref_6": _NONE, "ref_7": _NONE}, flags=0x10001)

    def holder(self, name: str, when: P.Link, holds: P.Link) -> P.Link:
        """A tester holding ``holds`` on while state ``when`` is active (its
        ``ref_6``: the items' timed bonus holds its modifier this way, Knight
        Boss holds State Invincible). It tests only while a state running it
        is on, so held by a talent's owned state it never applies unowned."""
        return self.holder_all(name, [when], holds)

    def holder_all(self, name: str, states: list[P.Link], holds: P.Link) -> P.Link:
        """Hold ``holds`` on only while every state is active."""
        combiner = self._state_tests([(state, STATE_ON) for state in states])
        return self._add(_TESTER, name, {
            "on_true": _NONE, "ref_2": _NONE, "on_false": _NONE, "ref_4": _NONE,
            "test": combiner, "ref_6": holds, "ref_7": _NONE}, flags=0x1)

    def reader(self, name: str, owner_resource: str, value: P.Link, *,
               owners: tuple[int, ...] = (0,), walk_owners: bool = False,
               flags: int = 0x1) -> P.Link:
        """In an entity the hero spawns: ``value`` read from the hero
        (``owner_resource``, ``Heroes\\Hero_X\\Hero_X.entity.ot``).
        With ``walk_owners=True``, each collector filters by ``owner_resource``
        so 2-hop spawns (summons, child bombs) walk up the owner chain."""
        on = self.obj(P.VALUE_PICKER, b"\x00" + self.obj(
            P.UNION, struct.pack("<II", P.BOOL, 0) + b"\x01"))
        ref_payload = (P._lstr("EntitySettings") + P._lstr(owner_resource)
                       if walk_owners else bytes(8))
        flag = b"\x01" if walk_owners else b"\x00"
        collectors = [self.sub("oCOwnerEntityCollectorSettings",
                               on + flag + self.obj("oCResourceWeakRef", ref_payload)
                               + bytes([last])) for last in owners]
        template = self.obj("oCResourceWeakRef", P._lstr("EntitySettings")
                            + P._lstr(owner_resource))
        method = self.obj("EntityCpntMethodPicker", P.link_bytes(_NONE, self.ci) + b"\xff" * 4)
        return self._add(_GET, name, {"source": self.ids(_COLLECTORS, collectors),
                                      "template": template, "value": value,
                                      "method": method}, flags=flags, group="")
