"""A shipped hero's button lent whole to a hero written from scratch
(engine/ability_template.py), and the shipped linking rules it relies on."""

from __future__ import annotations

import pytest

from rsmm.engine import hero_frame as HF


def _read(ref: str):
    from rsmm.engine import corpus
    return corpus.read("EntitySettings/" + ref.replace("\\", "/") + ".EntitySettingsResource.gen")


def _corpus() -> bool:
    try:
        return _read(HF.HERO_COMMON) is not None and \
            _read("Heroes\\Hero_Red\\Hero_Red.entity.ot") is not None
    except Exception:  # noqa: BLE001
        return False


needs_corpus = pytest.mark.skipif(not _corpus(), reason="no hero corpus")


def _hero(scope: str = "Hero_T"):
    from rsmm.engine import talent_writer as TW
    from rsmm.engine.entity_graph_edit import EntityFile
    ef = EntityFile(HF.main_frame(f"Heroes\\{scope}\\{scope}_FX.entity.ot",
                                  HF.guid(scope, "main")), scope)
    TW.TalentWriter(ef, "k", "Kit").state(HF.KIT_EVENT, flags=TW.EVENT)
    return ef


def _lend(spec: str, slot: str, **knobs):
    from rsmm.engine import ability_template as AT
    ef, hc = _hero(), HF.common(_read)
    HF.fill_slot(ef, hc, slot, seed="t")
    lent = AT.lend(ef, hc, _read, AT.Template.parse(spec, knobs), slot_ctl=slot, seed="t",
                   sink=HF.KIT_EVENT)
    ef.set_ref(slot, "ref_2", lent.entry)
    return ef, hc, lent


@needs_corpus
def test_scarlets_wolf_bite_is_lent_whole():
    """The rush, the bite in reach, the bite clip and its recovery, intangible
    throughout, her effects (from Hero_Red_FX): all copied; her talents, UI
    and combo-point systems cut; nothing left that the hero cannot reach."""
    import re

    from rsmm.engine import ability_template as AT
    from rsmm.engine import entity_fields as EF
    ef, hc, lent = _lend("Red: Wolf Primary", "Primary Ability Controller")
    assert lent.entry == "State Wolf Primary Ability"
    parts = set(lent.parts)
    assert {"Wolf Primary Ability Clip Rush", "Wolf Primary Ability Clip Bite",
            "Wolf Primary Ability Instant Bite Tester", "Fx Wolf Bite"} <= parts
    assert not any(n.startswith("Skill ") for n in parts)      # her talents stay hers
    st = {f.name: f.text for f in EF.fields(ef.component("State Wolf Primary Ability"))}
    assert "Character_Common\\Base\\State Intangible" in st["while_active"]
    out = ef.to_bytes()
    assert not re.findall(rb"\] Hero_Red(?:_FX)?\\", out)       # no donor labels
    assert AT.unresolved(ef, hc, _read, only={ef.component(n).guid for n in lent.parts}) == []
    # Every list of every lent part is the donor's minus exactly what was cut:
    # a wrong offset once deleted OTHER entries per cut, until the bite state
    # had no `activates` left (clip never played, button never ended).
    from rsmm.engine import entity_graph as EG
    donor = {c.name: c for c in EG.parse(_read("Heroes\\Hero_Red\\Hero_Red.entity.ot"),
                                         "Hero_Red").components}
    cuts = [x.split(" -> ") for x in lent.cut]

    def lists(c):
        return {f.name: [t.rsplit("\\", 1)[-1] for t in f.text.split("  |  ")]
                if f.text not in ("(empty)", "(none)") else []
                for f in EF.fields(c) if f.kind == "ref[]"}
    for name in lent.parts:
        if name not in donor:
            continue
        mine, theirs = lists(ef.component(name)), lists(donor[name])
        for fld, want in theirs.items():
            gone = [t for t in want if t not in mine[fld]]
            assert len(mine[fld]) == len(want) - len(gone), (name, fld)
            for t in gone:
                assert any(p == name and t in target for p, target in cuts), (name, fld, t)
    st = {f.name: f.text for f in EF.fields(ef.component("State Wolf Primary Ability"))}
    assert "Wolf Primary Ability Clip Rush" in st["activates"]
    assert "Move Inertia Activation Tester" in st["activates"]
    # the alt-form anim player became the plain one
    anim = {f.name: f.text for f in EF.fields(ef.component("Wolf Primary Ability Anim Bite"))}
    assert any("Main Anim Player" in v for v in anim.values())
    assert not any("Alt Form" in v for v in anim.values())


@needs_corpus
def test_a_cut_operand_leaves_its_value_operation():
    """Beowulf's "Primary Ability Damage Multiplier Operation" reads 3 operands:
    its default, a nested node (1.0 and Skill Power Double's operand) and Skill
    Special Sends Power's operand. Lent, both talents are cut: left as their
    own number 0 they zeroed the product (#577), so each is dropped from its
    node and the default and the nested node's 1.0 stay."""
    import struct

    from rsmm.engine import ability_template as AT
    from rsmm.engine import entity_graph as EG
    ef, _hc, lent = _lend("Beowulf: Primary", "Primary Ability Controller")
    op = "Primary Ability Damage Multiplier Operation"
    assert op in lent.parts
    assert {c.split(" -> ")[1].split("\\")[1] for c in lent.cut if c.startswith(op)} \
        == {"Skill Special Sends Power", "Skill Power Double"}
    c = ef.component(op)
    p = ef.objects[c.index - 1]
    node = next(x for x in EG.tokens(c) if x.text == "oCEntityCpntNodeSettings")
    count_at = len(p) - len(c.body) + node.offset + 12
    assert struct.unpack_from("<I", p, count_at)[0] == 2
    spans = AT._operand_spans(p, count_at + 4, 2)
    assert b"Multiplier Default" in bytes(p[spans[0][0]:spans[0][1]])
    nested = ef.objects[struct.unpack_from("<i", p, spans[1][0] + 4)[0]]
    assert struct.unpack_from("<I", nested, 8)[0] == 1          # 1.0 alone
    assert struct.pack("<f", 1.0) in bytes(nested) and b"Power Double" not in bytes(nested)
    ef.to_bytes()


@needs_corpus
def test_a_lent_combo_links_its_button_by_the_base_slots_guid():
    ef, hc, lent = _lend("Geppetto: Basic Attack", "Basic Attack Controller")
    combo = next(n for n in lent.parts if ef.component(n).cls ==
                 "oCDtEntityCpntAttackComboSettings" and "Finisher" not in n)
    ctl = next(r for r in ef.component(combo).refs if "Controller" in r.path)
    assert ctl.guid == hc.component("Basic Attack Controller").guid


@needs_corpus
def test_template_knobs_set_numbers_and_swap_clips():
    from rsmm.engine import ability_template as AT
    from rsmm.engine import entity_fields as EF
    new = "Characters\\Heroes\\RED\\Animations\\Skills\\RED_Wolf_Attack_Flurry.fbx"
    ef, _hc, _l = _lend("Red: Wolf Primary", "Primary Ability Controller",
                        values={"Wolf Primary Ability Damage Multiplier Default": 1.0},
                        clips={"RED_Wolf_Pimary_Bite_Out": new})
    v = {f.name: f.text for f in EF.fields(ef.component(
        "Wolf Primary Ability Damage Multiplier Default"))}
    assert v["value"] == "f32 1"
    assert b"RED_Wolf_Attack_Flurry.fbx" in ef.component("Wolf Primary Ability Anim Bite").body
    with pytest.raises(AT.TemplateError, match="no part"):
        _lend("Red: Wolf Primary", "Primary Ability Controller", values={"Nope": 1})
    with pytest.raises(AT.TemplateError, match="plays no"):
        _lend("Red: Wolf Primary", "Primary Ability Controller", clips={"Nope.fbx": new})
    with pytest.raises(AT.TemplateError, match="no button"):
        _lend("Red: Flying Kick", "Primary Ability Controller")


@needs_corpus
def test_two_buttons_of_one_donor_share_their_common_parts():
    """Scarlet's bite and wolf combo both reach her combo-point parts: the
    second lend reuses the first one's copies instead of duplicating them."""
    from rsmm.engine import ability_template as AT
    ef, hc = _hero(), HF.common(_read)
    for spec, slot in (("Red: Wolf Primary", "Primary Ability Controller"),
                       ("Red: Wolf Basic", "Basic Attack Controller")):
        HF.fill_slot(ef, hc, slot, seed="t")
        lent = AT.lend(ef, hc, _read, AT.Template.parse(spec, {}), slot_ctl=slot, seed="t",
                       sink=HF.KIT_EVENT)
        ef.set_ref(slot, "ref_2", lent.entry)
    names = [c.name for c in ef.graph().components]
    assert len(names) == len(set(names))
    ef.to_bytes()


@needs_corpus
def test_timer_records_convert_between_18_and_19():
    """Update 6 added one picker after a timer's last field (version 1.9):
    copies convert both ways, and only an empty tail may be dropped."""
    from rsmm.engine import cooked
    from rsmm.engine import entity_components as EC
    raw = _read("Heroes\\Hero_Geppetto\\Hero_Geppetto.entity.ot")
    cf = cooked.parse(raw)
    up = EC.UPGRADES[("oCEntityCpntTimerSettings", (1, 8), (1, 9))]
    down = EC.UPGRADES[("oCEntityCpntTimerSettings", (1, 9), (1, 8))]
    rec = b"\x00" * 40
    assert down(up(rec, cf), cf) == rec
    pick = [c.name for c in cf.classes].index("oCEntityCpntPicker")
    set_tail = rec + cooked.MARK_BEGIN + pick.to_bytes(4, "little") + b"\x01" * 16 \
        + b"\x00" * 4 + cooked.MARK_END
    with pytest.raises(EC.EntityComponentError, match="tail link is set"):
        down(set_tail, cf)


@needs_corpus
def test_links_to_overrides_name_the_shared_parts_guid():
    """``link_overrides_by_base``: a link to the hero's override of a shared
    part names the SHARED part's GUID, as every shipped hero's does."""
    from rsmm.engine import hero_ability as HA
    ef, hc = _hero(), HF.common(_read)
    ab = HA.Ability.parse("attack", {"combo": [
        {"clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_BasicAttack01.fbx",
         "hits": [{}]},
        {"clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_BasicAttack01.fbx",
         "hits": [{}]}]})
    HA.build(ef, hc, ab, seed="t")
    raw = ef.to_bytes()
    # break it the way 0.2 was, then fix it
    from rsmm.engine.entity_graph_edit import EntityFile
    e2 = EntityFile(raw, "Hero_T")
    own = e2.component("Basic Attack Controller").guid
    base = hc.component("Basic Attack Controller").guid
    combo = e2.component("Attack Ability Combo")
    p = e2.objects[combo.index - 1]
    p[:] = bytes(p).replace(base, own)
    broken = e2.to_bytes()
    assert HF.override_links(broken, "Hero_T", _read)
    fixed = HF.link_overrides_by_base(broken, "Hero_T", _read)
    assert HF.override_links(fixed, "Hero_T", _read) == []


@needs_corpus
def test_a_manifest_button_names_a_template():
    from rsmm.engine import hero_ability as HA
    ab = HA.Ability.parse("power", {"template": "Red: Wolf Primary", "cooldown": 6,
                                    "values": {"Wolf Primary Ability Target Max Distance": 9}})
    assert ab.template is not None and ab.cooldown == 6
    keep = HA.Ability.parse("power", {"template": "Red: Wolf Primary"})
    assert keep.cooldown < 0                        # the donor's own cooldown stays
    with pytest.raises(HA.AbilityError, match="template button takes"):
        HA.Ability.parse("power", {"template": "Red: Wolf Primary", "hits": [{}]})
    ef, hc = _hero(), HF.common(_read)
    assert HA.build(ef, hc, ab, seed="t", read=_read) == "State Wolf Primary Ability"


def _reads(ef, group: str) -> list[int]:
    """The button inputs read by ``group``'s parts (and their sub-objects)."""
    from rsmm.engine import ability_template as AT
    mine = {c.index - 1: c for c in ef.graph().components if c.group == group}
    return [acc for _o, _at, acc in AT.input_reads(ef, sorted(AT._owners(ef, 0, mine)))]


@needs_corpus
def test_a_lent_buttons_input_reads_follow_its_slot():
    """Cataclysm is Merlin's ultimate-form power: its "pressed again" and
    "let go" testers read the power button. Lent to a Special they read the
    Special's, or it fires only when its clip runs out. Fireball, lent first to
    the attack, copies Cataclysm's parts too and must leave their reads alone."""
    from rsmm.engine import ability_template as AT
    from rsmm.engine import hero_ability as HA
    ef, hc = _hero(), HF.common(_read)
    for spec, slot in (("Merlin: Secondary Secondary", "Basic Attack Controller"),
                       ("Merlin: Ultimate 2 Primary", "Secondary Ability Controller")):
        HF.fill_slot(ef, hc, slot, seed="t")
        lent = AT.lend(ef, hc, _read, AT.Template.parse(spec, {}), slot_ctl=slot, seed="t",
                       sink=HF.KIT_EVENT)
        ef.set_ref(slot, "ref_2", lent.entry)
    reads = _reads(ef, "Ability Ultimate 2/Ultimate 2 Primary")
    assert HA.BUTTON_INPUT["special"] in reads
    assert HA.BUTTON_INPUT["power"] not in reads and HA.BUTTON_INPUT["attack"] not in reads
    ef.to_bytes()


@needs_corpus
def test_an_alt_form_buttons_input_reads_follow_its_slot():
    """Red's Wolf Ultimate 1 overrides an alt-form controller, which is not one
    of the hero controllers: its "pressed again" and "let go" reads of the
    ultimate input must follow it to the slot it is lent to."""
    from rsmm.engine import hero_ability as HA
    ef, _hc, lent = _lend("Red: Alt Ultimate Power 1", "Primary Ability Controller")
    reads = _reads(ef, ef.component(lent.entry).group)
    assert reads.count(HA.BUTTON_INPUT["power"]) == 2
    assert HA.BUTTON_INPUT["ultimate"] not in reads


@needs_corpus
def test_a_lent_button_keeps_the_listener_its_spawn_reports_to():
    """Juliet's flask sends ULTIMATE_2_CAN_SHOT back; her always-on "Can Shot"
    listener arms the second press that shoots it. Nothing links to the
    listener, so the walk alone dropped it and the press did nothing. Her basic
    attack reaches her Ultimate 2 states too and must not take it."""
    from rsmm.engine import ability_template as AT
    from rsmm.engine import entity_fields as EF
    ef, hc = _hero(), HF.common(_read)
    slot = "Basic Attack Controller"
    HF.fill_slot(ef, hc, slot, seed="t")
    AT.lend(ef, hc, _read, AT.Template.parse("Juliet: Basic Attack", {}), slot_ctl=slot,
            seed="t", sink=HF.KIT_EVENT)
    names = {c.name for c in ef.graph().components}
    assert "Ultimate Power 2 Can Shot Event Listener" not in names
    ef, slot = _hero(), "Ultimate Power 1 Controller"
    HF.fill_slot(ef, hc, slot, seed="t")
    AT.lend(ef, hc, _read, AT.Template.parse("Juliet: Ultimate Power 2", {}), slot_ctl=slot,
            seed="t", sink=HF.KIT_EVENT)
    tester = ef.component("Ultimate Power 2 Can Shoot Tester")
    assert "ULTIMATE_2_CAN_SHOT" in ef.component("Ultimate Power 2 Can Shot Event Listener") \
        .body.decode("latin-1")
    on_true = next(x for x in EF.fields(tester) if x.name == "on_true")
    assert "State Ultimate Power 2 Can Shoot" in on_true.text
    ef.to_bytes()


@needs_corpus
def test_a_spell_lent_as_the_attack_repeats_while_held():
    """Merlin's Fireball is a spell: its controller's value_14 (the basic-attack
    input, held = repeats) is False, and a lend copies it. On the attack slot
    it stays True, or holding the attack fires once."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_ability as HA
    ab = HA.Ability.parse("attack", {"template": "Merlin: Secondary Secondary", "cooldown": 0.5})
    ef, hc = _hero(), HF.common(_read)
    HA.build(ef, hc, ab, seed="t", read=_read)
    f = next(x for x in EF.fields(ef.component(HA.CONTROLLERS["attack"])) if x.name == "value_14")
    assert f.text == "bool True"


@needs_corpus
def test_a_lent_button_can_cast_on_release():
    """``release`` names the copied state letting the button go starts:
    Geppetto's release tester, on this slot's input, held by a flag the entry
    arms; an event casts it and disarms the flag, so it fires once per cast."""
    from rsmm.engine import hero_ability as HA
    spec = {"template": "Merlin: Ultimate 2 Primary", "release": "State Ultimate 2 Primary Out"}
    ab = HA.Ability.parse("special", spec)
    ef, hc = _hero(), HF.common(_read)
    entry = HA.build(ef, hc, ab, seed="t", read=_read)
    tester = ef.component("Special Lent Released Tester")
    assert tester.group == ef.component(entry).group
    flag = ef.component("Flag Special Lent Release Armed")
    event = ef.component("Event Special Lent Released")
    assert tester.guid in flag.body and tester.guid not in ef.component(entry).body
    assert flag.guid in ef.component(entry).body
    assert event.guid in tester.body
    assert ef.component("State Ultimate 2 Primary Out").guid in event.body
    assert flag.guid in event.body
    assert _reads(ef, tester.group).count(HA.BUTTON_INPUT["special"]) >= 1
    with pytest.raises(HA.AbilityError, match="release is the name"):
        HA.Ability.parse("attack", {**spec, "template": "Merlin: Ultimate 2 Primary"})
    with pytest.raises(HA.AbilityError, match="no part"):
        HA.build(_hero(), hc, HA.Ability.parse("special", {**spec, "release": "Nope"}),
                 seed="t", read=_read)
    not_a_state = next(c.name for c in ef.graph().components
                       if c.group == tester.group and c.cls != "oCEntityCpntStateSettings"
                       and c.name not in ("Special Lent Released Tester",))
    with pytest.raises(HA.AbilityError, match="not a state"):
        HA.build(_hero(), hc, HA.Ability.parse("special", {**spec, "release": not_a_state}),
                 seed="t", read=_read)


@needs_corpus
def test_a_release_flag_goes_off_when_the_lent_entry_ends():
    """The armed flag sits in the entry's ``while_active`` (off when the entry
    state ends), not ``activates``: a clip that times out or a stun while the
    button is held must not leave it armed for a later release."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_ability as HA
    spec = {"template": "Merlin: Ultimate 2 Primary", "release": "State Ultimate 2 Primary Out"}
    ef, hc = _hero(), HF.common(_read)
    entry = HA.build(ef, hc, HA.Ability.parse("special", spec), seed="t", read=_read)
    fields = {f.name: f.text for f in EF.fields(ef.component(entry))}
    assert "Flag Special Lent Release Armed" in fields["while_active"]
    assert "Flag Special Lent Release Armed" not in fields["activates"]


@needs_corpus
def test_release_is_refused_on_a_button_whose_entry_is_not_a_state():
    """19 shipped buttons enter through a selector or combo, not a state."""
    from rsmm.engine import hero_ability as HA
    ef, hc, lent = _lend("Red: Primary", "Primary Ability Controller")
    assert ef.component(lent.entry).cls != "oCEntityCpntStateSettings"
    state = next(n for n in lent.parts if ef.component(n).cls == "oCEntityCpntStateSettings")
    ab = HA.Ability.parse("power", {"template": "Red: Primary", "release": state})
    with pytest.raises(HA.AbilityError, match="entry .* is not a state"):
        HA.build(_hero(), hc, ab, seed="t", read=_read)


@needs_corpus
@pytest.mark.slow
def test_every_shipped_button_can_be_lent():
    """The catalog's every button lends into a hero written from scratch and
    leaves nothing the hero cannot reach (121 buttons at Update 6)."""
    from rsmm.engine import ability_template as AT
    from rsmm.engine import entity_graph as EG
    slots = {"Basic": "Basic Attack Controller", "Secondary": "Secondary Ability Controller",
             "Defensive": "Defensive Ability Controller", "Trait": "Trait Ability Controller",
             "Ultimate Power 1": "Ultimate Power 1 Controller",
             "Ultimate Power 2": "Ultimate Power 2 Controller"}
    entries = AT.catalog(_read)
    assert len(entries) > 100
    failed = []
    for e in entries:
        d = AT.Family(_read, e.hero).main
        ctl = AT.controllers(d)[e.button].name
        slot = next((v for k, v in slots.items() if k in ctl), "Primary Ability Controller")
        try:
            ef, _hc, _l = _lend(f"{e.hero}: {e.button}", slot)
            EG.parse(ef.to_bytes(), "Hero_T")
        except Exception as x:  # noqa: BLE001 — collect every failure
            failed.append(f"{e.hero}: {e.button}: {x}")
    assert failed == []


@needs_corpus
def test_a_dropped_combo_step_passes_the_wiring_check():
    """Romeo's Kick is cut from his lent basic attack; its object (ids cannot
    shift) becomes an inert copy of a kept step, owned by nothing. The scratch
    hero's wiring check must accept that copy, not fail the whole hero
    (Puss in Boots mod, 2026-11-21)."""
    from rsmm.engine import entity_check as CK
    ef, _hc, _lent = _lend("Romeo: Basic Attack", "Basic Attack Controller")
    unowned = [i for i in CK._ownership(ef, None) if "owned by nothing" in i.message]
    assert unowned and not [i for i in unowned if i.error]
    assert all("oCDtAttackComboStepSettings" in i.message for i in unowned)


@needs_corpus
def test_lent_spawner_gets_the_values_that_feed_it():
    """Beowulf's Primary Ability Effect Spawner is fed by spawner-value parts
    nothing links to. Lent without them the Shockwave spawned with its own
    defaults (Empowered Value 1): always empowered, burning every cast
    (RSMM #616). Talent values on the same spawner stay behind."""
    from rsmm.engine import entity_check as CK
    ef, _hc, lent = _lend("Beowulf: Primary", "Primary Ability Controller")
    parts = set(lent.parts)
    assert {"Primary Ability Damage Coeff Spawner Value",
            "Primary Ability Empowered Spawner Value",
            "Primary Ability Lifetime Spawner Value",
            "Primary Ability Move Speed Spawner Value",
            "Primary Ability Empowered Spawn Value Selector"} <= parts
    assert not {"Skill Power Double AP Spawner Value",
                "Skill Power End AOE Damage Multiplier Spawner Value",
                "Skill Power Trail Damage Multiplier Spawner Value",
                "Skill Power Trail Duration Spawner Value"} & parts
    value = ef.component("Primary Ability Empowered Spawner Value")
    spawner = ef.component("Primary Ability Effect Spawner")
    assert value.refs[0].guid == spawner.guid
    assert [i for i in CK._ownership(ef, None) if i.error] == []


@needs_corpus
@pytest.mark.parametrize("spec, slot, want", [
    ("Juliet: Basic Attack", "Basic Attack Controller", {
        "Common Ability Damage Multiplier Spawner Value":
            "Hero_Juliet_Spawned_Attack_Base\\Spawning Param\\Damage Multiplier",
        "Common Ability Visual Y Offset Spawner Value":
            "Hero_Juliet_Spawned_Attack_Base\\Spawning Param\\Y Offset",
        "Common Ability Is Perfect Shot Spawner Value":
            "Hero_Juliet_Spawned_Attack_Base\\Spawning Param\\Is Perfect Shot",
        "Common Ability Projectile Max Disctance Spawner Value":
            "Projectile_Model\\Max Distance Value"}),
    ("Romeo: Ultimate 2", "Ultimate Power 2 Controller", {
        "Ultimate Power 2 Projectile Damage Multiplier Spawner Value":
            "Hero_Romeo_Ultimate_2_Projectile\\Damage Multiplier Default"}),
])
def test_a_spawner_value_keeps_a_target_the_shot_inherits(spec, slot, want):
    """The part a spawner value sets can be one its entity inherits. The lend
    cut or copied those links, so Juliet's lent shots had no damage, range or
    height: no bullet showed and nothing was hurt (play test 2026-12-17)."""
    from rsmm.engine import entity_fields as EF
    ef, _hc, _lent = _lend(spec, slot)
    for part, target in want.items():
        assert EF.named(ef.component(part), "target_value").text == f"<- [Value] {target}"
    # the bullet's parts stay on the bullet
    assert not [c.path for c in ef.graph().components if c.group == "Spawning Param"]


@needs_corpus
def test_a_stale_spawner_value_is_left_behind():
    """"Ultimate Power 1 Use Alternate Clip Spawner Value" names the older
    Wyrm Ultimate 1 entity, which its spawner (the _v2 one) never spawns."""
    _ef, _hc, lent = _lend("Beowulf: Ultimate 1", "Ultimate Power 1 Controller")
    assert "Ultimate Power 1 Use Alternate Clip Spawner Value" not in lent.parts


@needs_corpus
def test_lend_disambiguates_duplicate_names_within_one_donor_batch():
    """Two parts in different groups of the same donor sharing a name do not
    collide or overwrite each other's rename in ``AT.lend``."""
    from rsmm.engine import ability_template as AT
    from rsmm.engine.entity_graph_edit import EntityFile, _rewrite_header

    red_ref = "Heroes\\Hero_Red\\Hero_Red.entity.ot"
    donor = EntityFile(_read(red_ref), "Hero_Red")
    entry = donor.component("State Wolf Primary Ability")
    parts = AT.walk(AT.Family(_read, "Red"), entry)
    other = next(c for s, c in parts if s == "Hero_Red" and c.guid != entry.guid
                 and c.group != entry.group and c.cls == "oCEntityCpntValueSettings")
    dup_name = "Wolf Primary Ability Damage Multiplier Default"
    target = donor.component(dup_name)
    assert other.name != target.name and other.group != target.group
    donor.objects[other.index - 1][:] = _rewrite_header(
        bytes(donor.objects[other.index - 1]), dup_name, other.group)
    patched = donor.to_bytes()

    def fake_read(ref: str):
        return patched if ref == red_ref else _read(ref)

    for pre_taken in (False, True):
        ef, hc = _hero(), HF.common(_read)
        if pre_taken:
            ef.clone([target.path], seed="pre", source=EntityFile(_read(red_ref), "Hero_Red"))
        HF.fill_slot(ef, hc, "Primary Ability Controller", seed="t")
        lent = AT.lend(ef, hc, fake_read, AT.Template.parse("Red: Wolf Primary", {}),
                       slot_ctl="Primary Ability Controller", seed="t", sink=HF.KIT_EVENT)
        assert len(lent.parts) == len(set(lent.parts))
        names = [c.name for c in ef.graph().components]
        assert len(names) == len(set(names))
        ef.to_bytes()


@needs_corpus
def test_repoint_inputs_leaves_sibling_subgroups_untouched():
    """Merlin places distinct spells in sibling subgroups under
    ``Ability Ultimate 2/...``; lending ``Ultimate 2 Secondary`` to ``attack``
    must not rewrite ``Ultimate 2 Primary``'s input reads."""
    from rsmm.engine import ability_template as AT
    from rsmm.engine import hero_ability as HA
    ef, hc = _hero(), HF.common(_read)
    HF.fill_slot(ef, hc, "Basic Attack Controller", seed="t")
    lent = AT.lend(ef, hc, _read, AT.Template.parse("Merlin: Ultimate 2 Secondary", {}),
                   slot_ctl="Basic Attack Controller", seed="t", sink=HF.KIT_EVENT)
    assert ef.component(lent.entry).group == "Ability Ultimate 2/Ultimate 2 Secondary"
    pri_reads = _reads(ef, "Ability Ultimate 2/Ultimate 2 Primary")
    assert HA.BUTTON_INPUT["power"] in pri_reads
    assert HA.BUTTON_INPUT["attack"] not in pri_reads


@needs_corpus
def test_release_is_refused_when_two_slots_share_a_lent_entry():
    """Sharing one ``lent.entry`` across two button slots with ``release`` on
    either slot would arm both release testers at once."""
    from rsmm.engine import hero_ability as HA

    def build_both(first_spec: dict, second_spec: dict):
        ef, hc = _hero(), HF.common(_read)
        HA.build(ef, hc, HA.Ability.parse("power", first_spec), seed="t", read=_read)
        HA.build(ef, hc, HA.Ability.parse("special", second_spec), seed="t", read=_read)

    plain = {"template": "Merlin: Ultimate 2 Primary"}
    with_rel = {**plain, "release": "State Ultimate 2 Primary Out"}
    with pytest.raises(HA.AbilityError, match="already shares lent entry"):
        build_both(plain, with_rel)
    with pytest.raises(HA.AbilityError, match="uses release"):
        build_both(with_rel, plain)
    with pytest.raises(HA.AbilityError, match="already shares lent entry"):
        build_both(with_rel, with_rel)

    # Side-effect walk copies (Fireball copying Ultimate 2 Primary parts) do not
    # claim the entry in a controller slot, so special+release still works.
    ef, hc = _hero(), HF.common(_read)
    HA.build(ef, hc, HA.Ability.parse("attack", {"template": "Merlin: Secondary Secondary"}),
             seed="t", read=_read)
    HA.build(ef, hc, HA.Ability.parse("special", with_rel), seed="t", read=_read)


@needs_corpus
def test_lent_button_keeps_donor_cooldown_unless_overridden():
    """``template`` copies the donor controller's literal cooldown (``value_4``)
    when ``cooldown`` is omitted, and explicit ``cooldown`` overrides it."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_ability as HA

    def cd_of(spec: dict) -> str:
        ef, hc = _hero(), HF.common(_read)
        HA.build(ef, hc, HA.Ability.parse("defense", spec), seed="t", read=_read)
        ctl = ef.component(HA.CONTROLLERS["defense"])
        return next(f.text for f in EF.fields(ctl) if f.name == "value_4")

    assert cd_of({"template": "Beowulf: Defensive"}) == "f32 6"
    assert cd_of({"template": "Beowulf: Defensive", "cooldown": 3}) == "f32 3"


@needs_corpus
def test_omit_drops_a_lent_buttons_effects_and_sounds_but_keeps_its_timing():
    """``omit = ["vfx", "sfx"]`` copies the button without its effects and
    sounds; the cut links leave nothing the hero cannot reach (lend raises
    otherwise), and the bite's timing parts stay."""
    import pytest

    from rsmm.engine import ability_template as AT
    ef0, _, full = _lend("Red: Wolf Primary", "Primary Ability Controller")
    cls0 = {c.name: c.cls for c in ef0.graph().components}
    ef, _, lent = _lend("Red: Wolf Primary", "Primary Ability Controller", omit=["vfx", "sfx"])
    cls = {c.name: c.cls for c in ef.graph().components}
    kept = {cls[n] for n in lent.parts}
    assert AT.OMIT_LAYERS["vfx"] in {cls0[n] for n in full.parts}
    assert not kept & {AT.OMIT_LAYERS["vfx"], AT.OMIT_LAYERS["sfx"]}
    assert "Wolf Primary Ability Instant Bite Tester" in lent.parts
    assert lent.cut
    with pytest.raises(AT.TemplateError, match="omit"):
        AT.Template.parse("Red: Wolf Primary", {"omit": ["smell"]})
    with pytest.raises(AT.TemplateError, match="clips"):
        AT.Template.parse("Red: Wolf Primary", {"omit": ["anim"]})


def _lend_wolf_twice(first, second):
    from rsmm.engine import ability_template as AT
    spec = "Red: Wolf Primary"
    ef, hc, power = _lend(spec, "Primary Ability Controller", omit=first)
    slot = "Secondary Ability Controller"
    HF.fill_slot(ef, hc, slot, seed="t")
    special = AT.lend(ef, hc, _read, AT.Template.parse(spec, {"omit": second}),
                      slot_ctl=slot, seed="t", sink=HF.KIT_EVENT)
    ef.set_ref(slot, "ref_2", special.entry)
    return ef, power, special


@needs_corpus
@pytest.mark.parametrize("first, second", [([], ["vfx", "sfx"]), (["vfx", "sfx"], [])])
def test_a_shared_button_refuses_different_omit_lists(first, second):
    from rsmm.engine import ability_template as AT
    with pytest.raises(AT.TemplateError, match="Red: Wolf Primary.*same omit"):
        _lend_wolf_twice(first, second)


@needs_corpus
@pytest.mark.parametrize("omit", [[], ["vfx"], ["vfx", "sfx"]])
def test_a_shared_button_reuses_parts_with_the_same_omit(omit):
    ef, power, special = _lend_wolf_twice(omit, omit)
    assert power.entry == special.entry
    assert power.parts == special.parts
    assert sum(c.name == power.entry for c in ef.graph().components) == 1
    ef.to_bytes()


@needs_corpus
def test_lend_adds_its_event_only_to_a_frame_entity():
    """A file with no kit event is a clone hero's unless the caller says it is
    a frame.entities child: only that one gets the event, the rest refuse."""
    import pytest

    from rsmm.engine import ability_edit as AE
    from rsmm.engine.entity_graph_edit import EntityFile
    ef = EntityFile(HF.main_frame("Heroes\\Hero_T\\Hero_T_FX.entity.ot",
                                  HF.guid("Hero_T", "main")), "Hero_T")
    with pytest.raises(AE.AbilityEditError, match="frame and no base"):
        AE._lend(ef, {"lend": "X", "from": "Piper"}, "s", None)
    with pytest.raises(AE.AbilityEditError, match="omit"):
        AE._lend(ef, {"lend": "X", "from": "Piper", "omit": ["smell"]}, "s", None, child=True)
    assert any(c.name == HF.KIT_EVENT for c in ef.graph().components)


@needs_corpus
def test_the_catalog_says_what_a_button_copies_and_spawns():
    """Piper's Secondary: its ground zone is a spawned entity (the lend keeps
    pointing at it), and its own parts include effects, a sound and a clip."""
    from rsmm.engine import ability_template as AT
    e = next(x for x in AT.catalog(_read, ["Piper"]) if "Secondary" in x.names)
    assert any(s.endswith("Hero_Piper_Fortissimo_Zone.entity.ot") for s in e.spawns)
    assert e.layers["effects"] and e.layers["sounds"] and e.layers["clips"]
    assert e.parts >= sum(e.layers.values())


@needs_corpus
def test_a_trial_lend_lists_what_the_copy_cuts():
    from rsmm.cli.cmd_templates import trial_cuts
    cuts = trial_cuts("Piper", "Secondary")
    assert cuts and any("Skill Secondary Chill" in c for c in cuts)


@needs_corpus
def test_a_part_with_a_leftover_editor_path_is_lent():
    """Carmilla attacks with a whip during her second ultimate. The whip's
    header names her wings beside a zero GUID: it is her own part, not an
    override. The lend skipped it, so the borrowed attack had no whip. The
    attack's state shows it, and it is off until then."""
    from rsmm.engine import entity_fields as EF
    ef, _hc, lent = _lend("Carmilla: Ultimate 2 Basic Attack", "Primary Ability Controller")
    assert {"Character Mesh Whip", "Whip Visible Tester"} <= set(lent.parts)
    whip = ef.component("Character Mesh Whip")
    assert whip.override is None and not whip.flags & 0x100      # not on from the start
    state = ef.component("State Ultimate 2 Basic Attack")
    assert "\\Character Mesh Whip" in EF.named(state, "while_active").text
