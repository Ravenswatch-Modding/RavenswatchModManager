"""Building-block steps (engine/ability_edit.py `_expand`): `targets`,
`notify_owner`, `no_damage` write the same parts a mod used to wire by hand,
with nothing left pointing into the donor entities."""

from __future__ import annotations

import pytest

from rsmm.engine import ability_edit as AE
from rsmm.engine import entity_fields as EF
from rsmm.engine import entity_graph as EG

ORB = "Heroes\\Hero_Carmilla\\Hero_Carmilla_Power_Orb.entity.ot"


def _raw():
    try:
        return AE.CK._corpus_reader(ORB)
    except Exception:  # noqa: BLE001 — no corpus
        return None


needs_corpus = pytest.mark.skipif(_raw() is None, reason="no corpus")


def _fields(raw: bytes, part: str) -> dict[str, str]:
    c = next(c for c in EG.parse(raw).components if c.name == part)
    return {f.name: f.text for f in EF.fields(c)}


def _apply(steps):
    return AE.apply({"O": _raw()}, steps, main="O", seed="t").files["O"]


@needs_corpus
def test_targets_is_self_contained():
    out = _apply([{"targets": "Spread", "count": 3, "radius": 4.5,
                   "to": "Event Initialize", "hit": "Attacking Damage"}])
    assert b"Hero_Kintaro" not in out and b"Secondary_Gain_Charge" not in out
    comp = _fields(out, "Spread Target Computer")
    assert "Spread Traverser" in comp["traverser"] and "Spread Max Targets" in comp["max_targets"]
    assert comp["on_each_target"] == "(none)"
    assert _fields(out, "Spread Radius")["value"] == "f32 4.5"
    assert _fields(out, "Spread Max Targets")["value"] == "int 3"
    attack = _fields(out, "Spread Target Attack")
    assert "Spread Target Computer" in attack["target_computer"]
    assert "Attacking Damage" in attack["damage"]
    on = _fields(out, "Event Initialize")["activates"]
    assert all(f"Spread {p}" in on for p in ("Radius", "Max Targets", "Traverser",
                                             "Target Computer"))
    assert out.count(b"Spread Radius") >= 2       # the traverser reads it


@needs_corpus
def test_notify_owner_and_no_damage():
    out = _apply([{"event": "Event Boom"},
                  {"notify_owner": "MY_EVENT", "to": "Event Boom"},
                  {"no_damage": "Attacking Damage"}])
    assert _fields(out, "Owner MY_EVENT Sender")["event"] == "MY_EVENT"
    assert "Owner MY_EVENT Sender" in _fields(out, "Event Boom")["activates"]
    dmg = _fields(out, "Attacking Damage")
    assert dmg["value_2"] == "f32 0" and dmg["value_35"] == "int -1"


@needs_corpus
def test_notify_broadcasts_from_its_own_copy():
    out = _apply([{"event": "Event Boom"}, {"notify": "MY_EVENT", "to": "Event Boom"}])
    sender = _fields(out, "Broadcast MY_EVENT Sender")
    assert sender["event"] == "MY_EVENT" and sender["broadcast"] == "True"
    assert "targets" not in sender
    assert "Broadcast MY_EVENT Sender" in _fields(out, "Event Boom")["activates"]
    assert b"AERIAL_CATCH" not in out      # (the orb names Aladdin's blades itself)


@needs_corpus
@pytest.mark.parametrize("key, sender", [("notify", "Broadcast ONE Sender"),
                                         ("notify_owner", "Owner ONE Sender")])
@pytest.mark.parametrize("separate", [False, True])
def test_two_states_share_a_sender(key, sender, separate):
    first = [{"event": "Event A"}, {key: "ONE", "to": "Event A"}]
    second = [{"event": "Event B"}, {key: "ONE", "to": "Event B"}]
    if separate:
        out = AE.apply({"O": _apply(first)}, second, main="O", seed="next").files["O"]
    else:
        out = _apply(first + second)
    assert sum(c.name == sender for c in EG.parse(out).components) == 1
    assert _fields(out, sender)["event"] == "ONE"
    for state in ("Event A", "Event B"):
        assert sender in _fields(out, state)["activates"]


@needs_corpus
def test_notify_refuses_a_name_taken_by_another_part_or_event():
    part = "Broadcast ONE Sender"
    send = {"notify": "ONE", "to": "Event Initialize"}
    with pytest.raises(AE.AbilityEditError, match="2 components named 'Broadcast ONE Sender'"):
        _apply([{"event": part}, send])
    with pytest.raises(AE.AbilityEditError, match="2 components named 'Broadcast ONE Sender'"):
        _apply([send, {"set": f"{part}.event", "value": "TWO"}, send])


@needs_corpus
def test_a_flag_that_decides_a_field_is_stored_cannot_be_flipped():
    # `targets` is stored only while `broadcast` is False: flipping the flag in
    # place left it in the bytes and the game lost its hero (2026-12-12).
    steps = [{"event": "Event Boom"}, {"notify_owner": "MY_EVENT", "to": "Event Boom"}]
    with pytest.raises(Exception, match="decides whether targets"):
        _apply([*steps, {"set": "Owner MY_EVENT Sender.broadcast", "value": True}])
    out = _apply([*steps, {"set": "Owner MY_EVENT Sender.broadcast", "value": False},
                          {"set": "Owner MY_EVENT Sender.mode", "value": 1}])
    assert _fields(out, "Owner MY_EVENT Sender")["mode"] == "1"


@needs_corpus
@pytest.mark.parametrize("bad", [
    {"targets": "X"}, {"targets": "X", "radius": 2, "count": -1},
    {"targets": "X", "radius": 2, "bogus": 1}, {"notify_owner": "E"},
    {"no_damage": 3}, {"targets": "X", "radius": 1, "no_damage": "Y"}])
def test_bad_blocks_raise(bad):
    with pytest.raises(AE.AbilityEditError, match="step 1"):
        _apply([bad])
