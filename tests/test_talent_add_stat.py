"""Giving a talent a stat it does not have (`rsmm.engine.talent_add_stat`).

The recipe was proven in game on 2026-10-05 (Fiery Dragon also reducing TRAIT
cooldown); these tests pin the general form against the shipped hero files and
skip when the game data is not on disk.
"""

from __future__ import annotations

import struct

import pytest

from rsmm.engine import corpus
from rsmm.engine import entity_append as EA
from rsmm.engine import entity_check as EC
from rsmm.engine import entity_fields as EF
from rsmm.engine import entity_graph as EG
from rsmm.engine import talent_add_stat as TA
from rsmm.engine import talent_values as TV

GEN = ".entity.ot.EntitySettingsResource.gen"


def hero_file(hero: str) -> bytes:
    for f in corpus.files(f"EntitySettings/Heroes/Hero_{hero}"):
        if f.name == f"Hero_{hero}{GEN}":
            return f.read_bytes()
    pytest.skip(f"Hero_{hero} entity not available (no mirror or game install)")


@pytest.fixture(scope="module")
def wukong() -> bytes:
    return hero_file("SunWukong")


@pytest.fixture(scope="module")
def beowulf() -> bytes:
    return hero_file("Beowulf")


def comp(raw: bytes, name: str, cls_suffix: str = "") -> EG.Component:
    return next(c for c in EG.parse(raw).components
                if c.name == name and c.cls.endswith(cls_suffix))


def test_fiery_dragon_gets_trait_cooldown(wukong):
    out, added = TA.add_stat(wukong, talent="Trait Fire", stat="CD reduce trait",
                             values=[0.10, 0.15, 0.20, 0.25])

    state = comp(out, "Skill Trait Fire", "StateSettings")
    assert [r.path.rsplit("\\", 1)[-1] for r in state.refs] == [added.modifier]

    modifier = comp(out, added.modifier)
    assert [r.path.rsplit("\\", 1)[-1] for r in modifier.refs] == [added.selector]
    assert EA.modifier_stat(out, added.modifier) == TA.stat_key_bytes("CD reduce trait")

    tiers = {t: round(v[1], 4) for t, v in TV.tier_values(out, added.selector).items()}
    assert tiers == {"Common": 0.10, "Rare": 0.15, "Epic": 0.20, "Legendary": 0.25}

    card = comp(out, "Skill String Desc Trait Fire")
    assert added.slot == 1
    assert card.refs[-1].path.endswith(added.selector)

    assert EC.check(out, wukong, name="Hero_SunWukong") == []


def test_a_talent_that_already_runs_modifiers_keeps_them(beowulf):
    before = comp(beowulf, "Skill Attack Fire Cone", "StateSettings")
    assert before.refs, "fixture: this talent's state must already have children"

    out, added = TA.add_stat(beowulf, talent="Attack Fire Cone",
                             stat="Attack power trait", values=0.1)

    after = comp(out, "Skill Attack Fire Cone", "StateSettings")
    assert [r.guid for r in after.refs[:-1]] == [r.guid for r in before.refs]
    assert after.refs[-1].path.endswith(added.modifier)
    assert EC.check(out, beowulf, name="Hero_Beowulf") == []


def test_an_ultimate_upgrade_takes_a_per_rarity_stat(wukong):
    """An ultimate upgrade card has rarities like any card: the new number
    is keyed on its own controller."""
    out, added = TA.add_stat(wukong, talent="Ultimate 1 Upgrade 1", stat="CD reduce trait",
                             values=[0.1, 0.2, 0.3, 0.4])
    graph = EG.parse(out)
    ctl = comp(out, "Skill Controller Ultimate 1 Upgrade 1")
    sel = next(c for c in graph.components if c.name == added.selector)
    # the controller overrides Hero_Common's: the engine knows it by that GUID
    assert any(r.guid == ctl.override.guid for r in sel.refs)
    assert EC.check(out, wukong, name="Hero_SunWukong") == []


def test_an_ultimate_power_card_is_refused_with_a_reason(wukong):
    with pytest.raises(TA.AddStatError, match="no state"):
        TA.add_stat(wukong, talent="Ultimate Power 1", stat="CD reduce trait",
                    values=[0.1, 0.2, 0.3, 0.4])


def test_unknown_talent_and_stat_are_refused(wukong):
    with pytest.raises(TA.AddStatError, match="no talent"):
        TA.add_stat(wukong, talent="No Such Talent", stat="CD reduce trait", values=0.1)
    with pytest.raises(TA.AddStatError):
        TA.add_stat(wukong, talent="Trait Fire", stat="not a stat at all", values=0.1)


def test_the_same_stat_twice_is_refused(wukong):
    out, _ = TA.add_stat(wukong, talent="Trait Fire", stat="CD reduce trait", values=0.1)
    with pytest.raises(TA.AddStatError, match="already"):
        TA.add_stat(out, talent="Trait Fire", stat="CD reduce trait", values=0.2)


def test_two_different_stats_stack(wukong):
    out, a = TA.add_stat(wukong, talent="Trait Fire", stat="CD reduce trait", values=0.1)
    out, b = TA.add_stat(out, talent="Trait Fire", stat="Crit damage", values=0.2)
    assert (a.slot, b.slot) == (1, 2)
    state = comp(out, "Skill Trait Fire", "StateSettings")
    assert len(state.refs) == 2
    assert EC.check(out, wukong, name="Hero_SunWukong") == []


@pytest.mark.parametrize("values, want", [
    (0.25, {"Common": 0.25, "Rare": 0.25, "Epic": 0.25, "Legendary": 0.25}),
    ([1, 2, 3, 4], {"Common": 1.0, "Rare": 2.0, "Epic": 3.0, "Legendary": 4.0}),
    ({"legendary": 4, "Epic": 3, "rare": 2, "COMMON": 1},
     {"Common": 1.0, "Rare": 2.0, "Epic": 3.0, "Legendary": 4.0}),
])
def test_values_forms(values, want):
    assert TA.normalise_values(values) == want


@pytest.mark.parametrize("bad", [[1, 2, 3], {"Common": 1}, "a lot", True])
def test_bad_values_are_refused(bad):
    with pytest.raises(TA.AddStatError):
        TA.normalise_values(bad)


def test_the_talent_kind_applies_add_stats(tmp_path, wukong):
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import talents

    defn = ContentDef(kind="talent", id="dragon_cd", fields={
        "hero": "SunWukong",
        "add_stats": [{"talent": "Trait Fire", "stat": "CD reduce trait",
                       "values": [0.10, 0.15, 0.20, 0.25]}],
    })
    written = talents.emit("test-mod", defn, tmp_path)

    assert len(written) == 1
    out = written[0].read_bytes()
    state = comp(out, "Skill Trait Fire", "StateSettings")
    assert len(state.refs) == 1
    assert struct.unpack("<I", EA.modifier_stat(out, state.refs[0].path.rsplit("\\", 1)[-1]))[0] \
        == struct.unpack("<I", TA.stat_key_bytes("CD reduce trait"))[0]


# --- the talent builder: rebuild a talent from scratch -----------------------

def test_rebuild_turns_the_talents_own_effect_off(beowulf):
    before = EG.parse(beowulf)
    old_state = next(c for c in before.components
                     if c.name == "Skill Attack Fire Cone" and c.cls.endswith("StateSettings"))

    out, cleared = TA.rebuild_talent(beowulf, talent="Attack Fire Cone")

    g = EG.parse(out)
    ctl = next(c for c in g.components if c.name == "Skill Controller Attack Fire Cone")
    # The controller switches on the new, empty state, never the old one.
    assert not any(r.guid == old_state.guid for r in ctl.refs)
    new = next(c for c in g.components if c.name == TA.rebuilt_name("Attack Fire Cone"))
    assert any(r.guid == new.guid for r in ctl.refs)
    assert new.refs == []
    # Its card's old numbers are gone, so the rebuilt card numbers from {0}.
    assert cleared >= 1
    _c, _s, fmt = TA.card_parts(g, "Attack Fire Cone")
    assert fmt.refs == []
    assert EC.check(out, beowulf, name="Hero_Beowulf") == []


def test_stats_added_after_a_rebuild_attach_to_the_new_state(beowulf):
    out, _ = TA.rebuild_talent(beowulf, talent="Attack Fire Cone")
    out, added = TA.add_stat(out, talent="Attack Fire Cone",
                             stat="Crit chance primary", values=[0.05, 0.1, 0.15, 0.2])

    assert added.slot == 0
    new = comp(out, TA.rebuilt_name("Attack Fire Cone"))
    assert [r.path.rsplit("\\", 1)[-1] for r in new.refs] == [added.modifier]
    old = comp(out, "Skill Attack Fire Cone", "StateSettings")
    assert all(not r.path.endswith(added.modifier) for r in old.refs)
    assert EC.check(out, beowulf, name="Hero_Beowulf") == []


def test_rebuilding_twice_is_refused(beowulf):
    out, _ = TA.rebuild_talent(beowulf, talent="Attack Fire Cone")
    with pytest.raises(TA.AddStatError, match="already rebuilt"):
        TA.rebuild_talent(out, talent="Attack Fire Cone")


def test_the_talent_kind_rebuilds_before_adding(tmp_path, beowulf):
    # `beowulf` is unused below: it skips the test where no game data is reachable.
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import talents

    defn = ContentDef(kind="talent", id="keen_eye", fields={
        "hero": "Beowulf",
        "rebuild": ["Attack Fire Cone"],
        "add_stats": [{"talent": "Attack Fire Cone", "stat": "Crit chance primary",
                       "values": 0.1}],
    })
    out = talents.emit("test-mod", defn, tmp_path)[0].read_bytes()

    new = comp(out, TA.rebuilt_name("Attack Fire Cone"))
    assert len(new.refs) == 1


# --- conditions: "during <ability>" -------------------------------------------

@pytest.fixture(scope="module")
def aladdin() -> bytes:
    return hero_file("Aladdin")


def test_ability_states_come_from_the_buttons_controllers():
    beowulf = EG.parse(hero_file("Beowulf"))
    assert TA.ability_state(beowulf, "DEFENSE").name == "State Ability Defensive"
    assert TA.ability_state(beowulf, "ATTACK").name == "State Basic Attack"
    assert TA.ability_state(beowulf, "DASH").name == "Child State Dash Ability"
    # Snow Queen's DEFENSE controller runs a state named "Secondary": the
    # controller decides, not the name.
    snow = EG.parse(hero_file("Snow_Queen"))
    assert TA.ability_state(snow, "DEFENSE").name == "State Ability Secondary"


def test_a_momentary_event_state_is_refused_for_during():
    merlin = EG.parse(hero_file("Merlin"))
    with pytest.raises(TA.AddStatError, match="only signals its start"):
        TA.ability_state(merlin, "DEFENSE")


def test_during_makes_the_amount_conditional(beowulf):
    out, added = TA.add_stat(beowulf, talent="Attack Flurry",
                             stat="Attack power basic", values=[0.1, 0.15, 0.2, 0.25],
                             during="DEFENSE")

    g = EG.parse(out)
    modifier = comp(out, added.modifier)
    cond = next(c for c in g.components if c.guid == modifier.refs[0].guid)
    # "DEFENSE's state active -> the per-rarity number, else 0".
    assert [r.path.rsplit("\\", 1)[-1] for r in cond.refs] == \
        ["State Ability Defensive", added.selector]
    # The card still shows the per-rarity number itself.
    tiers = {t: round(v[1], 4) for t, v in TV.tier_values(out, added.selector).items()}
    assert tiers["Legendary"] == 0.25
    assert EC.check(out, beowulf, name="Hero_Beowulf") == []


@pytest.mark.parametrize("stat", ["Attack power", "Invulnerable"])
def test_when_during_is_byte_identical_to_flat_during(wukong, stat):
    args = {"talent": "Trait Fire", "stat": stat, "values": 0.3, "seed": "dragon"}
    flat, added = TA.add_stat(wukong, **args, during="POWER")
    nested, _ = TA.add_stat(wukong, **args, when={"during": "power"})
    assert added.selector.endswith(" During POWER Selector")
    assert nested == flat
    assert not any(c.name.endswith(" During POWER Condition Tester")
                   for c in EG.parse(nested).components)


@pytest.mark.parametrize("kw, msg", [
    ({"during": "POWER", "when": {"during": "POWER"}}, "during.*when.*not both"),
    ({"during": "POWER", "on": "damage_taken", "seconds": 3}, "not several"),
    ({"requires": "Complete", "when": {"during": "POWER"}}, "requires.*when"),
    ({"when": {}}, "non-empty table"),
    ({"when": "POWER"}, "table"),
    ({"when": {"druing": "POWER"}}, "druing.*during"),
    ({"when": {"during": "JUMP"}}, "unknown ability"),
])
def test_bad_stat_conditions_are_refused(wukong, kw, msg):
    with pytest.raises(TA.AddStatError, match=msg):
        TA.add_stat(wukong, talent="Trait Fire", stat="Attack power", values=0.3, **kw)


def test_an_empty_during_is_no_condition(wukong):
    args = {"talent": "Trait Fire", "stat": "Attack power", "values": 0.3}
    assert TA.add_stat(wukong, **args, during="") == TA.add_stat(wukong, **args)


def test_when_during_refuses_a_momentary_state():
    merlin = hero_file("Merlin")
    with pytest.raises(TA.AddStatError, match="when.during.*only signals its start"):
        TA.add_stat(merlin, talent="Trait Quest Gain Charge", stat="Crit chance",
                    values=0.1, when={"during": "DEFENSE"})


def test_the_same_stat_can_be_added_always_and_during(beowulf):
    out, _ = TA.add_stat(beowulf, talent="Attack Flurry",
                         stat="Attack power basic", values=0.1)
    out, _ = TA.add_stat(out, talent="Attack Flurry", stat="Attack power basic",
                         values=0.2, during="DEFENSE")
    assert EC.check(out, beowulf, name="Hero_Beowulf") == []


def test_unknown_ability_is_refused(beowulf):
    with pytest.raises(TA.AddStatError, match="unknown ability"):
        TA.add_stat(beowulf, talent="Attack Flurry", stat="Attack power basic",
                    values=0.1, during="JUMP")


# --- card slots must be read the way card slots read -------------------------

def _slot_accessors(raw: bytes, fmt_name: str) -> list[tuple[str, str]]:
    from rsmm.engine import entity_graph_edit as GE

    ef = GE.EntityFile(raw)
    c = ef.component(fmt_name)
    out = []
    for f in ef._format_slots(c)[0]:
        toks = EG.tokens(EG.Component(0, c.cls, "", "", b"", None,
                                      body=c.body[f.offset:f.offset + f.size], classes=c.classes))
        i = next(i for i, t in enumerate(toks) if t.kind == "ref")
        out.append((toks[i].text.rsplit("\\", 1)[-1], toks[i + 1].text))
    return out


def test_a_new_card_slot_reads_its_selector_like_the_games_slots_do(wukong):
    # Copied from Fiery Dragon's own slot (which reads a calculation), the new
    # slot kept the calculation's accessor and the card showed +0% in game.
    out, added = TA.add_stat(wukong, talent="Trait Fire",
                             stat="CD reduce trait", values=0.25)
    slots = dict(_slot_accessors(out, "Skill String Desc Trait Fire"))
    assert slots[added.selector] == "64 c9 d2 0f"
    assert slots["Skill Trait Fire Supposed Damage Operation"] == "11 78 ae 17"  # untouched


def test_a_rebuilt_card_slot_reads_its_selector_correctly(aladdin):
    out, _ = TA.rebuild_talent(aladdin, talent="Attack Dive")
    out, added = TA.add_stat(out, talent="Attack Dive", stat="Attack power basic",
                             values=[0.2, 0.3, 0.4, 0.5], during="DEFENSE")
    assert _slot_accessors(out, "Skill String Desc Attack Dive") == \
        [(added.selector, "64 c9 d2 0f")]


# --- stats the game only puts on whoever is hit ---------------------------------

def test_on_hit_stats_are_the_debuffs_not_the_buffs(wukong):
    on_hit = TA.applied_on_hit()
    for debuff in ("Ignite", "Bleed", "Chilled", "Vulnerable", "Weak", "Marked", "Rooted"):
        assert TA.resolve_stat(debuff) in on_hit, debuff
    for own in ("Strength", "Regeneration", "Shield", "Attack power", "CD reduce trait",
                "Crit damage", "Armour"):
        assert TA.resolve_stat(own) not in on_hit, own


def test_an_on_hit_stat_is_refused_because_it_would_debuff_the_hero(wukong):
    with pytest.raises(TA.AddStatError, match="debuff its own hero"):
        TA.add_stat(wukong, talent="Trait Fire", stat="Vulnerable", values=0.2)


@pytest.fixture
def charges():
    heard = TA.charges_heard()
    if not heard:
        pytest.skip("ApplicationSettings.ot not readable (no game install)")
    return heard


def test_every_charge_can_be_given(charges):
    """Five through a Modifier Listener, TRAIT through its counter's events."""
    assert {TA.stat_name(k) for k in charges} == {
        f"Ability_Charge_{a}"
        for a in ("Dash", "Defensive", "Primary", "Secondary", "Ultimate", "Trait")}


def test_a_trait_charge_fires_the_trait_charge_counter_events(wukong, charges):
    """No stat gives TRAIT charges; the owned state raises Hero_Common's TRAIT
    charge counter as it comes on and lowers it as it goes, as Snow Queen's
    Trait Charge does (Merlin's Trait Quest, the user's pointer 2026-10-23)."""
    out, added = TA.add_stat(wukong, talent="Trait Fire", stat="Ability_Charge_Trait",
                             values=1, percent=False)
    assert added.modifier == "" and added.slot is not None
    state = comp(out, "Skill Trait Fire", "StateSettings")
    paths = [r.path for r in state.refs]
    assert any(p.endswith("TRAIT_ABILITY_MAX_CHARGES_COUNTER_INC Event Sender") for p in paths)
    assert any(p.endswith("TRAIT_ABILITY_MAX_CHARGES_COUNTER_DEC Event Sender") for p in paths)
    assert EC.check(out, wukong, name="Hero_SunWukong") == []


@pytest.mark.parametrize("kw, msg", [
    ({"values": 2}, "one per talent"),
    ({"values": [1, 1, 1, 2]}, "one per talent"),
    ({"values": 1, "during": "DEFENSE"}, "do not apply"),
    ({"values": 1, "when": {"during": "POWER"}}, "when.*do not apply"),
])
def test_a_trait_charge_is_one_and_unconditional(wukong, charges, kw, msg):
    with pytest.raises(TA.AddStatError, match=msg):
        TA.add_stat(wukong, talent="Trait Fire", stat="Ability_Charge_Trait", **kw)


def test_a_charge_takes_whole_numbers(wukong, charges):
    with pytest.raises(TA.AddStatError, match="whole numbers"):
        TA.add_stat(wukong, talent="Trait Fire", stat="Ability_Charge_Primary",
                    values=[0.1, 0.15, 0.2, 1])
    out, added = TA.add_stat(wukong, talent="Trait Fire",
                             stat="Ability_Charge_Primary", values=1, percent=False)
    assert EA.modifier_stat(out, added.modifier) == TA.stat_key_bytes("Ability_Charge_Primary")


def test_a_charge_entry_is_not_a_percent_by_default(charges):
    from rsmm.sdk.kinds.talents import _coerce_add_stats
    charge, cd = _coerce_add_stats([
        {"talent": "Trait Fire", "stat": "Ability_Charge_Primary", "values": 1},
        {"talent": "Trait Fire", "stat": "CD reduce trait", "values": 0.1}])
    assert charge["percent"] is False and cd["percent"] is True


# --- conditions: "for N s after <ability>" --------------------------------------

def _refs(raw: bytes, name: str, field: str) -> list[str]:
    c = comp(raw, name)
    f = EF.named(c, field)
    items = f.items if f.kind == "ref[]" else [f]
    return [i.text.rsplit("\\", 1)[-1] for i in items if i.text and "(none)" not in i.text]


def test_after_builds_a_window_the_ability_restarts(wukong):
    out, added = TA.add_stat(wukong, talent="Trait Fire", stat="Attack power",
                             values=0.3, after="DEFENSE", seconds=4)
    tag = "Skill Trait Fire Added 15a486c4 After DEFENSE"
    # Using DEFENSE fires the restart event, which switches the window off and on...
    assert _refs(out, "State Defensive Ability", "activates")[-1] == f"Event {tag} Window Restart"
    assert _refs(out, f"Event {tag} Window Restart", "activates") == [f"{tag} Window"]
    assert _refs(out, f"Event {tag} Window Restart", "on_enter_deactivate") == [f"{tag} Window"]
    # ...the window runs only its timer, and the timer ENDS the window after 4 s
    # (a timer's `state` never switches a state on: the first build relied on
    # that and the window never came on in game)...
    assert _refs(out, f"{tag} Window", "while_active") == [f"{tag} Window Timer"]
    assert _refs(out, f"{tag} Window Timer", "state") == [f"{tag} Window"]
    timer = comp(out, f"{tag} Window Timer")
    assert next(f for f in EF.fields(timer) if f.name == "duration").text == "f32 4"
    # ...and the amount is "window on -> the per-rarity number, else 0".
    assert [r.path.rsplit("\\", 1)[-1] for r in comp(out, f"{tag} Condition Selector").refs] \
        == [f"{tag} Window", added.selector]
    assert EC.check(out, wukong, name="Hero_SunWukong") == []


def test_when_limits_a_window_only_while_owned(wukong):
    out, added = TA.add_stat(wukong, talent="Trait Fire", stat="Attack power", values=0.3,
                             after="DEFENSE", seconds=3, when={"during": "POWER"})
    tag = "Skill Trait Fire Added 15a486c4 During POWER After DEFENSE"
    tester = f"{tag} Condition Tester"
    held = f"{tag} Condition"
    assert tester in _refs(out, "Skill Trait Fire", "while_active")
    assert _refs(out, tester, "ref_6") == [held]
    selector = comp(out, f"{tag} Condition Selector")
    assert comp(out, added.modifier).refs[0].guid == selector.guid
    assert [r.guid for r in selector.refs] == [comp(out, held).guid, comp(out, added.selector).guid]
    assert EC.check(out, wukong, name="Hero_SunWukong") == []


def test_the_talent_kind_passes_when_with_an_event_window(tmp_path, wukong):
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import talents

    defn = ContentDef(kind="talent", id="dragon_when", fields={
        "hero": "SunWukong",
        "add_stats": [{"talent": "Trait Fire", "stat": "Attack power", "values": 0.3,
                       "on": "damage_taken", "seconds": 4, "cooldown": 8, "next": "ATTACK",
                       "when": {"during": "POWER"}}],
    })
    [path] = talents.emit("test-mod", defn, tmp_path)
    out = path.read_bytes()
    tag = "Skill Trait Fire Added 15a486c4 During POWER On damage_taken Next ATTACK"
    owned = _refs(out, "Skill Trait Fire", "while_active")
    assert f"{tag} Condition Tester" in owned
    assert f"{tag} Cooldown Available" in owned
    attack = TA.ability_state(EG.parse(out), "ATTACK").name
    assert f"Event {tag} Window Used Up" in _refs(out, attack, "on_exit_activate")
    assert EC.check(out, wukong, name="Hero_SunWukong") == []


def test_after_accepts_an_ability_that_only_signals_its_start():
    merlin = hero_file("Merlin")
    out, _ = TA.add_stat(merlin, talent="Trait Quest Gain Charge", stat="Crit chance",
                         values=0.1, after="DEFENSE", seconds=2)
    assert EC.check(out, merlin, name="Hero_Merlin") == []


@pytest.mark.parametrize("seconds", [None, 0, -1, True, "3"])
def test_after_needs_a_positive_number_of_seconds(wukong, seconds):
    with pytest.raises(TA.AddStatError, match="seconds"):
        TA.add_stat(wukong, talent="Trait Fire", stat="Attack power", values=0.3,
                    after="DEFENSE", seconds=seconds)


def test_during_and_after_together_are_refused(wukong):
    with pytest.raises(TA.AddStatError, match="not several"):
        TA.add_stat(wukong, talent="Trait Fire", stat="Attack power", values=0.3,
                    during="POWER", after="DEFENSE", seconds=3)


def test_the_talent_kind_passes_after_and_seconds(tmp_path, wukong):
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import talents

    defn = ContentDef(kind="talent", id="dragon_after", fields={
        "hero": "SunWukong",
        "add_stats": [{"talent": "Trait Fire", "stat": "Attack power", "values": 0.3,
                       "after": "DEFENSE", "seconds": 4}],
    })
    [path] = talents.emit("test-mod", defn, tmp_path)
    timer = comp(path.read_bytes(), "Skill Trait Fire Added 15a486c4 After DEFENSE Window Timer")
    assert next(f for f in EF.fields(timer) if f.name == "duration").text == "f32 4"


# --- "at most once every M s": Romeo's Love Shield gate ----------------------------

_ROMEO_JULIET = "Hero_Romeo_Juliet_Common"


@pytest.fixture(scope="module")
def romeo_juliet() -> bytes:
    for f in corpus.files("EntitySettings/Heroes/Hero_Juliet"):
        if f.name == f"{_ROMEO_JULIET}{GEN}":
            return f.read_bytes()
    pytest.skip(f"{_ROMEO_JULIET} entity not available (no mirror or game install)")


def test_cooldown_gates_the_window_restart(wukong):
    out, _ = TA.add_stat(wukong, talent="Trait Fire", stat="Attack power",
                         values=0.3, after="DEFENSE", seconds=3, cooldown=8)
    tag = "Skill Trait Fire Added 15a486c4 After DEFENSE"
    # DEFENSE fires the gate's tester, not the restart event directly...
    acts = _refs(out, "State Defensive Ability", "activates")
    assert acts[-1] == f"{tag} Cooldown Tester"
    assert f"Event {tag} Window Restart" not in acts
    # ...which switches the Cooldown state on; it restarts the window, and its
    # timer ends it after 8 s...
    assert _refs(out, f"{tag} Cooldown Tester", "on_true") == [f"{tag} Cooldown"]
    assert _refs(out, f"{tag} Cooldown", "activates") == [f"{tag} Cooldown Timer",
                                                          f"Event {tag} Window Restart"]
    assert _refs(out, f"{tag} Cooldown Timer", "state") == [f"{tag} Cooldown"]
    timer = comp(out, f"{tag} Cooldown Timer")
    assert next(f for f in EF.fields(timer) if f.name == "duration").text == "f32 8"
    # ...Available is held on by the owned state, and none of Romeo's shield
    # (invincibility, FX, his cooldown timer) or his file's name came along.
    assert f"{tag} Cooldown Available" in _refs(out, "Skill Trait Fire", "while_active")
    for state in (f"{tag} Cooldown", f"{tag} Cooldown Available"):
        assert _refs(out, state, "while_active") == []
    assert b"Romeo_Juliet" not in out and b"Invulnerable" not in out
    assert EC.check(out, wukong, name="Hero_SunWukong") == []


def test_cooldown_tests_its_own_copies(wukong):
    from rsmm.engine import entity_edit as EE
    out, _ = TA.add_stat(wukong, talent="Trait Fire", stat="Attack power",
                         values=0.3, after="DEFENSE", seconds=3, cooldown=8)
    tag = "Skill Trait Fire Added 15a486c4 After DEFENSE"
    ed = EE.EntityEdit(out)
    tested = sorted(b.decode() for a, z in ed._subtest_ranges(f"{tag} Cooldown Tester")
                    for b in [ed.concat[a:z].split(b"\\")[-1].split(b'"')[0]])
    assert tested == [f"{tag} Cooldown", f"{tag} Cooldown Available"]


@pytest.mark.parametrize("cooldown", [0, -2, True, "8"])
def test_cooldown_needs_a_positive_number(wukong, cooldown):
    with pytest.raises(TA.AddStatError, match="cooldown"):
        TA.add_stat(wukong, talent="Trait Fire", stat="Attack power", values=0.3,
                    after="DEFENSE", seconds=3, cooldown=cooldown)


def test_cooldown_without_after_is_refused(wukong):
    with pytest.raises(TA.AddStatError, match="give 'after' or 'on' too"):
        TA.add_stat(wukong, talent="Trait Fire", stat="Attack power", values=0.3,
                    cooldown=8)


def test_the_talent_kind_passes_cooldown(tmp_path, wukong):
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import talents

    defn = ContentDef(kind="talent", id="dragon_gated", fields={
        "hero": "SunWukong",
        "add_stats": [{"talent": "Trait Fire", "stat": "Attack power", "values": 0.3,
                       "after": "DEFENSE", "seconds": 3, "cooldown": 8}],
    })
    [path] = talents.emit("test-mod", defn, tmp_path)
    timer = comp(path.read_bytes(),
                 "Skill Trait Fire Added 15a486c4 After DEFENSE Cooldown Timer")
    assert next(f for f in EF.fields(timer) if f.name == "duration").text == "f32 8"


# --- "your next X after Y": the window ends when X's use ends ----------------------

def test_next_ends_the_window_as_that_ability_finishes(wukong):
    out, _ = TA.add_stat(wukong, talent="Trait Fire", stat="Attack power",
                         values=0.5, after="DEFENSE", seconds=4, next_ability="ATTACK")
    tag = "Skill Trait Fire Added 15a486c4 After DEFENSE Next ATTACK"
    attack = TA.ability_state(EG.parse(out), "ATTACK").name
    # ATTACK's on-exit list fires an event that only switches the window off...
    assert _refs(out, attack, "on_exit_activate") == [f"Event {tag} Window Used Up"]
    assert _refs(out, f"Event {tag} Window Used Up", "activates") == []
    assert _refs(out, f"Event {tag} Window Used Up", "on_enter_deactivate") == [f"{tag} Window"]
    # ...and DEFENSE still restarts it as before.
    assert _refs(out, "State Defensive Ability", "activates")[-1] == f"Event {tag} Window Restart"
    assert EC.check(out, wukong, name="Hero_SunWukong") == []


@pytest.mark.parametrize(("kw", "msg"), [
    ({"next_ability": "ATTACK"}, "give 'after' or 'on' too"),
    ({"after": "DEFENSE", "seconds": 3, "next_ability": "DEFENSE"}, "starts the window"),
])
def test_a_bad_next_is_refused(wukong, kw, msg):
    with pytest.raises(TA.AddStatError, match=msg):
        TA.add_stat(wukong, talent="Trait Fire", stat="Attack power", values=0.3, **kw)


def test_next_refuses_an_ability_that_only_signals_its_start():
    merlin = hero_file("Merlin")
    with pytest.raises(TA.AddStatError, match="only signals its start"):
        TA.add_stat(merlin, talent="Trait Quest Gain Charge", stat="Crit chance",
                    values=0.1, after="ATTACK", seconds=2, next_ability="DEFENSE")


def test_next_and_cooldown_combine(wukong):
    out, _ = TA.add_stat(wukong, talent="Trait Fire", stat="Attack power",
                         values=0.5, after="DEFENSE", seconds=4, next_ability="ATTACK",
                         cooldown=10)
    assert EC.check(out, wukong, name="Hero_SunWukong") == []


def test_the_talent_kind_passes_next(tmp_path, wukong):
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import talents

    defn = ContentDef(kind="talent", id="dragon_next", fields={
        "hero": "SunWukong",
        "add_stats": [{"talent": "Trait Fire", "stat": "Attack power", "values": 0.5,
                       "after": "DEFENSE", "seconds": 4, "next": "ATTACK"}],
    })
    [path] = talents.emit("test-mod", defn, tmp_path)
    comp(path.read_bytes(),
         "Event Skill Trait Fire Added 15a486c4 After DEFENSE Next ATTACK Window Used Up")


# --- talents built in a file the hero inherits ------------------------------------

def test_an_inherited_talent_is_built_in_the_file_that_holds_it(tmp_path, romeo_juliet):
    # Romeo's own file only overrides Love Shield's controller; its state, numbers
    # and card text live in the Romeo/Juliet common file, written back there.
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import talents

    defn = ContentDef(kind="talent", id="shield", fields={
        "hero": "Romeo",
        "add_stats": [{"talent": "Special Invulnerable", "stat": "Armour",
                       "values": [5, 10, 15, 20], "percent": False}],
    })
    [path] = talents.emit("test-mod", defn, tmp_path)
    assert path.relative_to(tmp_path).as_posix() == (
        f"EntitySettings/Heroes/Hero_Juliet/{_ROMEO_JULIET}{GEN}")
    out = path.read_bytes()
    owned = comp(out, "Skill Special Invulnerable", "StateSettings")
    assert any("Added" in r.path and r.path.endswith("Modifier") for r in owned.refs)
    assert EC.check(out, romeo_juliet, name=_ROMEO_JULIET) == []


def test_rebuilding_an_overridden_inherited_talent_is_refused(tmp_path, romeo_juliet):
    # `romeo_juliet` is unused below: it skips the test where no game data is reachable.
    from rsmm.sdk.content import ContentDef, ContentError
    from rsmm.sdk.kinds import talents

    defn = ContentDef(kind="talent", id="rb", fields={
        "hero": "Romeo", "rebuild": ["Special Invulnerable"]})
    with pytest.raises(ContentError, match="cannot turn an inherited talent off"):
        talents.emit("test-mod", defn, tmp_path)


def test_two_stats_on_one_talent_in_one_block_get_their_own_guids(tmp_path, wukong):
    # The kind passes one seed for the whole block; the second entry used to
    # mint the first one's GUIDs and fail ("a minted GUID collides").
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import talents

    defn = ContentDef(kind="talent", id="two", fields={
        "hero": "SunWukong",
        "add_stats": [{"talent": "Trait Fire", "stat": "CD reduce trait", "values": 0.1},
                      {"talent": "Trait Fire", "stat": "Crit chance", "values": 0.05}],
    })
    [path] = talents.emit("test-mod", defn, tmp_path)
    assert len(comp(path.read_bytes(), "Skill Trait Fire", "StateSettings").refs) == 2


def test_one_stat_on_three_talents_in_one_block_get_their_own_guids(tmp_path, wukong):
    # Same seed, same stat, different talents: the editor's "TRAIT cooldown on
    # Fiery Dragon, Frost Tiger and Supreme Polarity" failed on the second one.
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import talents

    trio = ("Trait Fire", "Trait Frost", "Trait Better Stances")
    defn = ContentDef(kind="talent", id="three", fields={
        "hero": "SunWukong",
        "add_stats": [{"talent": t, "stat": "CD reduce trait", "values": [0.10, 0.15, 0.20, 0.25]}
                      for t in trio],
    })
    [path] = talents.emit("test-mod", defn, tmp_path)
    names = {c.name for c in EG.parse(path.read_bytes()).components}
    for t in trio:
        assert any(n.startswith(f"Skill {t} Added ") and n.endswith(" Modifier") for n in names), t


# --- game state is not a stat ---------------------------------------------------

def test_game_state_is_told_apart_from_stats(wukong):
    from rsmm.engine import item_modifier as IM
    state = IM.game_state_keys()
    for flag in ("Is in cinematic", "Is in book scene", "Is day", "Current map id",
                 "Is Session Host", "Cheat version"):
        assert TA.resolve_stat(flag) in state, flag
    for stat in ("Armour", "Attack power", "CD reduce trait", "Strength", "Vulnerable",
                 "Ability_Charge_Trait", "Basic Attack Speed"):
        assert TA.resolve_stat(stat) not in state, stat


def test_a_game_state_flag_is_refused(wukong):
    with pytest.raises(TA.AddStatError, match="game state"):
        TA.add_stat(wukong, talent="Trait Fire", stat="Is in cinematic", values=1)


# --- include another talent's effect --------------------------------------------

@pytest.fixture(scope="module")
def red() -> bytes:
    return hero_file("Red")


def test_shapeshifter_can_include_short_wicks_instant_bomb(red):
    # Short Wick's "explodes on landing" is a bool wired to its state, read by
    # Hero_Red_Bomb; owning Shapeshifter now switches that state on too.
    out = TA.include_talent(red, talent="Trait Active", other="Secondary Quick Bombs")
    assert _refs(out, "Skill Trait Active", "while_active") == [
        "Skill Trait Active Max Health Modifier", "Skill Secondary Quick Bombs"]
    assert EC.check(out, red, name="Hero_Red") == []


@pytest.mark.parametrize(("talent", "other", "msg"), [
    ("Trait Active", "Trait Active", "itself"),
    ("Trait Active", "Nope", "no talent"),
])
def test_a_bad_include_is_refused(red, talent, other, msg):
    with pytest.raises(TA.AddStatError, match=msg):
        TA.include_talent(red, talent=talent, other=other)


def test_including_twice_is_refused(red):
    out = TA.include_talent(red, talent="Trait Active", other="Secondary Quick Bombs")
    with pytest.raises(TA.AddStatError, match="already includes"):
        TA.include_talent(out, talent="Trait Active", other="Secondary Quick Bombs")


def test_the_talent_kind_applies_include(tmp_path, red):
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import talents

    defn = ContentDef(kind="talent", id="wick", fields={
        "hero": "Red",
        "include": [{"talent": "Trait Active", "from": "Secondary Quick Bombs"}],
    })
    [path] = talents.emit("test-mod", defn, tmp_path)
    assert "Skill Secondary Quick Bombs" in _refs(path.read_bytes(), "Skill Trait Active",
                                                  "while_active")


# --- include another HERO's talent ----------------------------------------------

def hero_readers(hero: str) -> list[bytes]:
    return [f.read_bytes() for f in corpus.files(f"EntitySettings/Heroes/Hero_{hero}")
            if f.name.endswith(GEN) and f.name != f"Hero_{hero}{GEN}"]


@pytest.fixture(scope="module")
def piper() -> bytes:
    return hero_file("Piper")


def test_piper_can_borrow_wukongs_power_hold(piper, wukong):
    out = TA.borrow_talent(piper, wukong, talent="Attack Move Speed", other="Power Hold",
                           hero="SunWukong", readers=hero_readers("SunWukong"))
    assert _refs(out, "Skill Attack Move Speed", "while_active")[-1] == \
        "Skill Power Hold From SunWukong"
    assert _refs(out, "Skill Power Hold From SunWukong", "while_active") == [
        "Skill Power Hold AP Modifier From SunWukong"]
    # The numbers are keyed on PIPER's card now, and keep Wukong's per-rarity check.
    sel = comp(out, "Skill Power Hold AP Selector From SunWukong")
    assert {r.path for r in sel.refs} == {
        "[Dt Skill Controller] Hero_Piper\\Skills\\Skill Controller Attack Move Speed"}
    assert TV.tier_values(out, sel.name) == TV.tier_values(wukong, "Skill Power Hold AP Selector")
    assert EC.check(out, piper, name="Hero_Piper") == []


@pytest.mark.parametrize(("hero", "other", "msg"), [
    ("Aladdin", "Defense Tornado", "inside its hero's abilities"),
    ("Melusine", "Ultimate 2 Spawn More", "only numbers"),
])
def test_a_talent_bound_to_its_hero_is_not_borrowed(piper, hero, other, msg):
    with pytest.raises(TA.AddStatError, match=msg):
        TA.borrow_talent(piper, hero_file(hero), talent="Attack Move Speed", other=other,
                         hero=hero, readers=hero_readers(hero))


def test_borrowing_twice_is_refused(piper, wukong):
    out = TA.borrow_talent(piper, wukong, talent="Attack Move Speed", other="Power Hold",
                           hero="SunWukong", readers=hero_readers("SunWukong"))
    with pytest.raises(TA.AddStatError, match="already includes"):
        TA.borrow_talent(out, wukong, talent="Attack Move Speed", other="Power Hold",
                         hero="SunWukong", readers=hero_readers("SunWukong"))


def test_the_talent_kind_includes_from_another_hero(tmp_path, piper):
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import talents

    defn = ContentDef(kind="talent", id="borrow", fields={
        "hero": "Piper",
        "include": [{"talent": "Attack Move Speed", "from": "Power Hold", "hero": "SunWukong"}],
    })
    [path] = talents.emit("test-mod", defn, tmp_path)
    assert "Skill Power Hold From SunWukong" in _refs(path.read_bytes(),
                                                      "Skill Attack Move Speed", "while_active")


def test_more_bleed_damage_stacks_additively_and_scales_bleeds(wukong):
    from rsmm.engine import entity_graph_edit as GE
    from rsmm.engine import talent_writer as TW

    out, a1 = TA.add_stat(wukong, talent="Trait Fire", stat="more bleed damage",
                          values=[0.50, 0.60, 0.70, 0.80])
    out, a2 = TA.add_stat(out, talent="Power Hold", stat="More Bleed Damage",
                          values=[0.50, 0.60, 0.70, 0.80], during="DEFENSE")
    assert a1.modifier == ""
    assert a2.modifier == ""

    mult = comp(out, "Bleed Damage Multiplier Operation", "ValueOperationsSettings")
    assert not TA._is_multiply_op(mult)
    assert len(mult.refs) == 2
    assert {r.path.rsplit("\\", 1)[-1] for r in mult.refs} == {
        "Skill Trait Fire Added More Bleed Damage Bonus",
        "Skill Power Hold Added More Bleed Damage During DEFENSE Bonus",
    }
    assert EC.check(out, wukong, name="Hero_SunWukong") == []

    # Add a Bleed modifier to the hero and an owned entity, then run scale_hero_bleeds.
    hef = GE.EntityFile(out, "Hero_SunWukong")
    hw = TW.TalentWriter(hef, "test:bleed", "Base")
    hval = hw.add(TW._VALUE, "Test Hero Bleed Value",
                  {"value": TW.P.Num.f32(50.0), "flag": 0}, flags=0x101)
    hw.modifier("Test Hero Bleed Modifier", TA._BLEED_STAT, hval)

    pef = GE.EntityFile(wukong, "Hero_SunWukong_Bomb")
    pw = TW.TalentWriter(pef, "test:bomb-bleed", "Base")
    pval = pw.add(TW._VALUE, "Test Bomb Bleed Value",
                  {"value": TW.P.Num.f32(100.0), "flag": 0}, flags=0x101)
    pw.modifier("Test Bomb Bleed Modifier", TA._BLEED_STAT, pval)
    pef.add_ref("Child Event Initialize", "activates", "Test Bomb Bleed Modifier")

    scaled_hero, scaled_proj = TA.scale_hero_bleeds(
        hef.to_bytes(),
        {"Heroes/Hero_Common/Hero_SunWukong_Bomb.entity.ot": pef.to_bytes()},
        "Heroes\\Hero_SunWukong\\Hero_SunWukong.entity.ot",
        scope="Hero_SunWukong",
        seed="test",
    )

    hmod = comp(scaled_hero, "Test Hero Bleed Modifier")
    assert [r.path.rsplit("\\", 1)[-1] for r in hmod.refs] == [
        "Test Hero Bleed Modifier Bleed Scaled",
    ]
    hop = comp(scaled_hero, "Test Hero Bleed Modifier Bleed Scaled")
    assert TA._is_multiply_op(hop)
    assert {r.path.rsplit("\\", 1)[-1] for r in hop.refs} == {
        "Test Hero Bleed Value", "Bleed Damage Multiplier Operation",
    }

    bomb = scaled_proj["Heroes/Hero_Common/Hero_SunWukong_Bomb.entity.ot"]
    bef = GE.EntityFile(bomb)
    reader = comp(bomb, "Hero Bleed Damage Multiplier Reader", "GetValueSettings")
    owned, _ = bef.pointers()
    collectors = [k for k, ptr in owned.items()
                  if ptr.owner == reader.index - 1
                  and bef._class(k) == "oCOwnerEntityCollectorSettings"]
    assert len(collectors) == 1
    assert b"Hero_SunWukong.entity.ot" in bytes(bef.objects[collectors[0]])
    bop = comp(bomb, "Test Bomb Bleed Modifier Bleed Scaled")
    assert {r.path.rsplit("\\", 1)[-1] for r in bop.refs} == {
        "Test Bomb Bleed Value", "Hero Bleed Damage Multiplier Reader",
    }
    init_refs = _refs(bomb, "Child Event Initialize", "activates")
    mod_idx = init_refs.index("Test Bomb Bleed Modifier")
    assert init_refs.index("Hero Bleed Damage Multiplier Reader") < mod_idx
    assert init_refs.index("Test Bomb Bleed Modifier Bleed Scaled") < mod_idx


def test_bleed_duration_validation(wukong):
    with pytest.raises(TA.AddStatError, match="above the 5s"):
        TA.add_stat(wukong, talent="Trait Fire", stat="bleed duration", values=1.0)
    with pytest.raises(TA.AddStatError, match="above 0s"):
        TA.add_stat(wukong, talent="Trait Fire", stat="bleed duration", values=-5.0)


def test_bleed_duration_offsets_and_scales_hero_and_projectiles(wukong):
    from rsmm.engine import entity_graph_edit as GE
    from rsmm.engine import talent_writer as TW

    # percent defaults to True, but bleed duration must force non-percent card formatting.
    out, a1 = TA.add_stat(wukong, talent="Trait Fire", stat="bleed duration",
                          values=[-2.0, -2.0, -2.0, -2.0])
    out, a2 = TA.add_stat(out, talent="Trait Fire", stat="more bleed damage",
                          values=[0.50, 0.60, 0.70, 0.80])
    assert a1.modifier == ""
    assert a2.modifier == ""

    card = comp(out, "Skill String Desc Trait Fire")
    slot = GE.EntityFile(out)._format_slots(card)[0][a1.slot]
    assert struct.unpack_from("<I", card.body, slot.offset + slot.size - 8)[0] == 0

    dur_op = comp(out, "Bleed Duration Operation", "ValueOperationsSettings")
    assert not TA._is_multiply_op(dur_op)
    assert {r.path.rsplit("\\", 1)[-1] for r in dur_op.refs} == {
        "Skill Trait Fire Added Bleed Duration Bonus",
    }
    assert EC.check(out, wukong, name="Hero_SunWukong") == []

    hef = GE.EntityFile(out, "Hero_SunWukong")
    hw = TW.TalentWriter(hef, "test:bleed-dur", "Base")
    hval = hw.add(TW._VALUE, "Test Hero Bleed Value",
                  {"value": TW.P.Num.f32(50.0), "flag": 0}, flags=0x101)
    hw.modifier("Test Hero Bleed Modifier", TA._BLEED_STAT, hval)
    hef.set_value("Test Hero Bleed Modifier", "duration", 5.0)

    ival = hw.add(TW._VALUE, "Test Infinite Bleed Value",
                  {"value": TW.P.Num.f32(30.0), "flag": 0}, flags=0x101)
    hw.modifier("Test Infinite Bleed Modifier", TA._BLEED_STAT, ival)
    hef.set_value("Test Infinite Bleed Modifier", "duration", -1.0)

    zval = hw.add(TW._VALUE, "Test Zero Bleed Value",
                  {"value": TW.P.Num.f32(25.0), "flag": 0}, flags=0x101)
    hw.modifier("Test Zero Bleed Modifier", TA._BLEED_STAT, zval)

    sdur = hw.add(TW._VALUE, "Test Sourced Dur Value",
                  {"value": TW.P.Num.f32(4.0), "flag": 0}, flags=0x101)
    sval = hw.add(TW._VALUE, "Test Sourced Bleed Value",
                  {"value": TW.P.Num.f32(40.0), "flag": 0}, flags=0x101)
    hw.modifier("Test Sourced Bleed Modifier", TA._BLEED_STAT, sval)
    assert sdur is not None
    hef.source_value("Test Sourced Bleed Modifier", 0, "Test Sourced Dur Value")

    pef = GE.EntityFile(wukong, "Hero_SunWukong_Bomb")
    pw = TW.TalentWriter(pef, "test:bomb-bleed-dur", "Base")
    pval = pw.add(TW._VALUE, "Test Bomb Bleed Value",
                  {"value": TW.P.Num.f32(100.0), "flag": 0}, flags=0x101)
    pw.modifier("Test Bomb Bleed Modifier", TA._BLEED_STAT, pval)
    pef.set_value("Test Bomb Bleed Modifier", "duration", 5.0)
    pef.add_ref("Child Event Initialize", "activates", "Test Bomb Bleed Modifier")

    scaled_hero, scaled_proj = TA.scale_hero_bleeds(
        hef.to_bytes(),
        {"Heroes/Hero_Common/Hero_SunWukong_Bomb.entity.ot": pef.to_bytes()},
        "Heroes\\Hero_SunWukong\\Hero_SunWukong.entity.ot",
        scope="Hero_SunWukong",
        seed="test-dur",
    )

    hmod = comp(scaled_hero, "Test Hero Bleed Modifier")
    assert [r.path.rsplit("\\", 1)[-1] for r in hmod.refs] == [
        "Test Hero Bleed Modifier Bleed Duration",
        "Test Hero Bleed Modifier Bleed Dur Scaled",
    ]
    hop = comp(scaled_hero, "Test Hero Bleed Modifier Bleed Dur Scaled")
    assert TA._is_multiply_op(hop)
    assert {r.path.rsplit("\\", 1)[-1] for r in hop.refs} == {
        "Test Hero Bleed Value",
        "Test Hero Bleed Modifier Bleed Dur Ratio",
        "Bleed Damage Multiplier Operation",
    }
    hdur = comp(scaled_hero, "Test Hero Bleed Modifier Bleed Duration")
    assert not TA._is_multiply_op(hdur)
    assert {r.path.rsplit("\\", 1)[-1] for r in hdur.refs} == {"Bleed Duration Operation"}
    hratio = comp(scaled_hero, "Test Hero Bleed Modifier Bleed Dur Ratio")
    assert TA._is_multiply_op(hratio)
    assert {r.path.rsplit("\\", 1)[-1] for r in hratio.refs} == {
        "Test Hero Bleed Modifier Bleed Duration",
        "Test Hero Bleed Modifier Bleed Inv Base Dur",
    }

    imod = comp(scaled_hero, "Test Infinite Bleed Modifier")
    assert [r.path.rsplit("\\", 1)[-1] for r in imod.refs] == [
        "Test Infinite Bleed Modifier Bleed Scaled",
    ]
    zmod = comp(scaled_hero, "Test Zero Bleed Modifier")
    assert [r.path.rsplit("\\", 1)[-1] for r in zmod.refs] == [
        "Test Zero Bleed Modifier Bleed Scaled",
    ]
    smod = comp(scaled_hero, "Test Sourced Bleed Modifier")
    assert [r.path.rsplit("\\", 1)[-1] for r in smod.refs] == [
        "Test Sourced Dur Value",
        "Test Sourced Bleed Modifier Bleed Scaled",
    ]

    bomb = scaled_proj["Heroes/Hero_Common/Hero_SunWukong_Bomb.entity.ot"]
    bmod = comp(bomb, "Test Bomb Bleed Modifier")
    assert [r.path.rsplit("\\", 1)[-1] for r in bmod.refs] == [
        "Test Bomb Bleed Modifier Bleed Duration",
        "Test Bomb Bleed Modifier Bleed Dur Scaled",
    ]
    bop = comp(bomb, "Test Bomb Bleed Modifier Bleed Dur Scaled")
    assert {r.path.rsplit("\\", 1)[-1] for r in bop.refs} == {
        "Test Bomb Bleed Value",
        "Test Bomb Bleed Modifier Bleed Dur Ratio",
        "Hero Bleed Damage Multiplier Reader",
    }
    init_refs = _refs(bomb, "Child Event Initialize", "activates")
    mod_idx = init_refs.index("Test Bomb Bleed Modifier")
    assert init_refs.index("Hero Bleed Duration Delta Reader") < mod_idx
    assert init_refs.index("Hero Bleed Damage Multiplier Reader") < mod_idx
    assert (
        init_refs.index("Test Bomb Bleed Modifier Bleed Duration")
        < init_refs.index("Test Bomb Bleed Modifier Bleed Dur Ratio")
        < init_refs.index("Test Bomb Bleed Modifier Bleed Dur Scaled")
        < mod_idx
    )


def test_convert_crit_into_damage_stat(wukong):
    out, added = TA.add_stat(wukong, talent="Trait Fire", stat="Convert crit into damage",
                             values=1.0)
    assert EC.check(out, wukong, name="Hero_SunWukong") == []

    raw_crit = comp(out, "Raw Crit Chance")
    assert raw_crit.override is not None
    assert raw_crit.override.guid == TA._RAW_CRIT_GUID
    assert [r.path.rsplit("\\", 1)[-1] for r in raw_crit.refs] == [
        "Skill Trait Fire Added Crit To Damage Raw Crit Selector",
    ]

    mod = comp(out, added.modifier)
    assert EA.modifier_stat(out, added.modifier) == TA.stat_key_bytes("Attack power")
    state = comp(out, "Skill Trait Fire", "StateSettings")
    assert any(r.guid == mod.guid for r in state.refs)

    cc_ap = comp(out, "Skill Trait Fire Added Crit To Damage Crit Chance To AP Op")
    assert any(r.guid == TA._CRIT_CHANCE_VAL.guid for r in cc_ap.refs)
    sum_op = comp(out, "Skill Trait Fire Added Crit To Damage Crit To AP Sum Op")
    assert any(r.guid == TA._CRIT_DMG_VAL.guid for r in sum_op.refs)
    assert comp(out, "Crit Chance Display Ratio Operation").override is not None
    assert comp(out, "Crit Damage Raw Ratio Operation").override is not None


def test_convert_crit_zeroes_crit_only_while_its_condition_holds(wukong):
    """``during``: the crit is zeroed (and the HUD numbers with it) only while
    the conversion applies, not whenever the talent is owned; and a hero has
    ONE Raw Crit Chance, so a second converter is refused, not silently tied
    to the first one's state."""
    out, _ = TA.add_stat(wukong, talent="Trait Fire", stat="Convert crit into damage",
                         during="DEFENSE")
    assert EC.check(out, wukong, name="Hero_SunWukong") == []
    prefix = "Skill Trait Fire Added Crit To Damage During DEFENSE"
    for sel in (f"{prefix} Raw Crit Selector", f"{prefix} Display Mult Selector"):
        refs = {r.path.rsplit("\\", 1)[-1] for r in comp(out, sel).refs}
        assert "Skill Trait Fire" in refs
        assert any("DEFENSE" in r for r in refs), refs
    with pytest.raises(TA.AddStatError, match="only one talent"):
        TA.add_stat(out, talent="Power Hold", stat="Convert crit into damage")


def test_vitality_points_are_stored_as_a_fraction_and_shown_as_points(wukong):
    """Vitality is written in points (+10) but its modifier stores a fraction
    (one point is 0.01, the item path proven in game); the card shows it x100,
    so it still reads 10 (Golden Bean wrote +1000, audit 2026-11-16)."""
    out, added = TA.add_stat(wukong, talent="Trait Fire", stat="Vitality",
                             values=[10, 15, 20, 25], percent=False)
    tiers = {t: round(v[1], 4) for t, v in TV.tier_values(out, added.selector).items()}
    assert tiers == {"Common": 0.10, "Rare": 0.15, "Epic": 0.20, "Legendary": 0.25}
    from rsmm.engine import entity_graph_edit as GE
    card = comp(out, "Skill String Desc Trait Fire")
    slot = GE.EntityFile(out)._format_slots(card)[0][added.slot]
    # the slot's display mode, the u32 before its end mark: 1 = shown x100
    assert struct.unpack_from("<I", card.body, slot.offset + slot.size - 8)[0] == 1


def test_when_status_reads_the_shared_status_state(beowulf):
    """`when.status`: the `during` selector, on the state Character_Common's
    own listener holds while the status is there (#678)."""
    out, added = TA.add_stat(beowulf, talent="Attack Flurry",
                             stat="Attack power basic", values=[0.1, 0.15, 0.2, 0.25],
                             when={"status": "strength"})
    g = EG.parse(out)
    modifier = comp(out, added.modifier)
    cond = next(c for c in g.components if c.guid == modifier.refs[0].guid)
    assert cond.refs[0].path.endswith("\\State Has Strength Modifier")
    assert cond.refs[0].path.startswith("[State] Character_Common\\")
    assert cond.refs[1].path.endswith(added.selector)
    assert "While Strength" in added.modifier
    assert EC.check(out, beowulf, name="Hero_Beowulf") == []


def test_when_status_reaches_hero_common_states(beowulf):
    out, added = TA.add_stat(beowulf, talent="Attack Flurry", stat="Attack power basic",
                             values=0.1, when={"status": "Cursed"})
    g = EG.parse(out)
    cond = next(c for c in g.components if c.guid == comp(out, added.modifier).refs[0].guid)
    assert cond.refs[0].path.startswith("[State] Hero_Common\\")
    assert cond.refs[0].path.endswith("\\State Status Cursed")


def test_two_conditions_share_one_state_the_owned_state_holds(beowulf):
    """Two keys in one `when`: a tester held by the talent's owned state needs
    both states on, and holds the one state the bonus reads (#678)."""
    out, added = TA.add_stat(beowulf, talent="Attack Flurry", stat="Attack power basic",
                             values=0.1, when={"status": "Strength", "during": "POWER"})
    g = EG.parse(out)
    cond = next(c for c in g.components if c.guid == comp(out, added.modifier).refs[0].guid)
    held = cond.refs[0].path.rsplit("\\", 1)[-1]
    assert held.endswith("During POWER While Strength Condition")
    owned = next(f.text for f in EF.fields(comp(out, "Skill Attack Flurry"))
                 if f.name == "while_active")
    assert f"{held} Tester" in owned
    assert EC.check(out, beowulf, name="Hero_Beowulf") == []


@pytest.mark.parametrize("status", ["Haste", "Poison", "Concealed"])
def test_when_status_listens_for_untracked_statuses(beowulf, status):
    """Haste, Poison and Concealed: no shared state tracks them, so the talent
    runs its own Modifier Listener (Character_Common's Chilled one, copied) on
    the status's stat key, holding a new state the bonus reads (#678)."""
    from rsmm.engine.item_modifier import resolve_stat
    out, added = TA.add_stat(beowulf, talent="Attack Flurry", stat="Attack power basic",
                             values=0.1, when={"status": status.lower()})
    g = EG.parse(out)
    by = {c.name: c for c in g.components}
    tag = f"Skill Attack Flurry Added 15a5cf51 While {status}"
    lis, held = by[f"{tag} Listener"], f"State {tag} Carried"
    t = {f.name: f.text for f in EF.fields(lis)}
    assert lis.cls == "oCEntityCpntModifierListenerSettings"
    assert bytes.fromhex(t["bytes_3"]) == struct.pack("<I", resolve_stat(status))
    assert t["ref_6"].endswith("\\" + held)
    assert "Character_Common\\Base\\Modifier Holder" in t["ref_2"]
    assert by[held].flags == 0x1
    owned = next(f.text for f in EF.fields(by["Skill Attack Flurry"]) if f.name == "while_active")
    assert lis.name in owned
    cond = next(c for c in g.components if c.guid == comp(out, added.modifier).refs[0].guid)
    assert cond.refs[0].path.endswith("\\" + held)
    assert EC.check(out, beowulf, name="Hero_Beowulf") == []


def test_when_status_refuses_unknown_statuses(wukong):
    with pytest.raises(TA.AddStatError, match="unknown status.*Bleed.*Concealed"):
        TA.add_stat(wukong, talent="Trait Fire", stat="Attack power", values=0.3,
                    when={"status": "Sleepy"})


def test_every_status_state_exists():
    """Each state `when.status` reads is in the shared entity it names."""
    hero_file("Beowulf")  # skips when no corpus or game install is on disk
    from rsmm.engine.condition import STATUS_STATES
    for base, name in STATUS_STATES.values():
        assert TA._common_state(name, base).path.endswith("\\" + name)


def test_near_holds_a_state_while_enough_enemies_are_around(beowulf):
    """`when.near`: an enemy detector and a tester the owned state runs; the tester
    holds a new state while the count is above enemies - 1, and the bonus
    reads that state (#678)."""
    from rsmm.engine import item_effect as IE
    out, added = TA.add_stat(beowulf, talent="Attack Flurry", stat="Attack power basic",
                             values=0.2, when={"near": {"enemies": 3, "radius": 6}})
    g = EG.parse(out)
    by = {c.name: c for c in g.components}
    tag = "Skill Attack Flurry Added 15a5cf51 Near 3 In 6m"
    det, held, tester = (f"{tag} Enemies Detector", f"State {tag} Enemies Near",
                         f"{tag} Enemies Near Tester")
    assert by[det].cls == "oCEntityCpntGpnDetectorSettings"
    trav = by[f"{tag} Enemies Gpn Traverser"]
    assert struct.pack("<I", IE.ENEMY_LAYER) in trav.body
    assert by[held].flags == 0x1
    t = {f.name: f.text for f in EF.fields(by[tester])}
    assert held in t["while_true"]
    owned = next(c for c in g.components if c.name == "Skill Attack Flurry")
    run = next(f.text for f in EF.fields(owned) if f.name == "while_active")
    assert det in run and tester in run
    cond = next(c for c in g.components if c.guid == comp(out, added.modifier).refs[0].guid)
    assert cond.refs[0].path.endswith("\\" + held)
    assert EC.check(out, beowulf, name="Hero_Beowulf") == []


def test_near_is_checked(wukong):
    for bad, msg in (({"radius": 5}, "when.near.*it is"), ({"enemies": 0}, "enemies"),
                     ({"enemies": 2, "radius": 40}, "radius"),
                     ({"enemies": 2, "x": 1}, "when.near.*it is"),
                     ({"enemies": True}, "enemies")):
        with pytest.raises(TA.AddStatError, match=msg):
            TA.add_stat(wukong, talent="Trait Fire", stat="Attack power", values=0.3,
                        when={"near": bad})


#: A sub-object's end marker.
_END = b'""\xbb\xaa'


def test_health_holds_a_state_while_the_hero_is_low(beowulf):
    """`when.health = {below = R}`: a tester the owned state runs holds a new state
    while Hit Points' ratio is above 0 and at most R, as Character_Common's
    Below Half Life First Time Tester tests it; the bonus reads that state
    (#678)."""
    out, added = TA.add_stat(beowulf, talent="Attack Flurry", stat="Attack power basic",
                             values=0.2, when={"health": {"below": 0.4}})
    g = EG.parse(out)
    by = {c.name: c for c in g.components}
    tag = "Skill Attack Flurry Added 15a5cf51 Health Below 0.4"
    held, tester = f"State {tag} Health", f"{tag} Health Tester"
    assert by[held].flags == 0x1
    t = {f.name: f.text for f in EF.fields(by[tester])}
    assert held in t["while_true"]
    assert "Character_Common\\Base\\Hit Points" in out.decode("latin-1")
    assert struct.pack("<f", 0.4) + _END * 2 + struct.pack("<I", 5) in out
    owned = next(c for c in g.components if c.name == "Skill Attack Flurry")
    run = next(f.text for f in EF.fields(owned) if f.name == "while_active")
    assert tester in run
    cond = next(c for c in g.components if c.guid == comp(out, added.modifier).refs[0].guid)
    assert cond.refs[0].path.endswith("\\" + held)
    assert EC.check(out, beowulf, name="Hero_Beowulf") == []


def test_health_above_tests_greater(beowulf):
    out, _ = TA.add_stat(beowulf, talent="Attack Flurry", stat="Attack power basic",
                         values=0.2, when={"health": {"above": 0.9}})
    assert struct.pack("<f", 0.9) + _END * 2 + struct.pack("<I", 2) in out
    assert EC.check(out, beowulf, name="Hero_Beowulf") == []


def test_health_is_checked(wukong):
    for bad, msg in (({"below": 0}, "between 0 and 1"), ({"above": 1}, "between 0 and 1"),
                     ({"below": 0.5, "above": 0.2}, "when.health.*it is"),
                     ({"x": 0.5}, "when.health.*it is"),
                     ({"below": True}, "between"), (0.5, "when.health.*it is")):
        with pytest.raises(TA.AddStatError, match=msg):
            TA.add_stat(wukong, talent="Trait Fire", stat="Attack power", values=0.3,
                        when={"health": bad})
