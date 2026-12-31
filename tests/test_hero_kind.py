"""`hero` kind: a clone is a new herodef + its own resource cache.

The hero-select roster is every registered oCDtHeroDefinition (FUN_140209b00
copies Registry_EnumInstances unfiltered), so these two files are the whole
contract — the same self-registration the enemy clone proved in game.
"""

from __future__ import annotations

import re
import struct
from pathlib import Path

import pytest

from rsmm.engine import cooked, corpus
from rsmm.engine import enemy_pools as EP
from rsmm.engine import rsc_cache as RC
from rsmm.sdk.content import ContentDef, ContentError
from rsmm.sdk.kinds import heros

needs_corpus = pytest.mark.skipif(not heros.shipped_heroes(), reason="no hero corpus")


def _emit(tmp_path, id="Zz_Piper_Clone", **fields):
    return heros.emit("m", ContentDef(kind="hero", id=id, fields={"base": "Piper", **fields}),
                      tmp_path)


@needs_corpus
def test_clone_is_the_base_bytes_under_a_new_name_with_its_own_cache(tmp_path):
    gen, cache = _emit(tmp_path)
    assert gen.name == "Zz_Piper_Clone.herodef.ot.DtHeroDefinition.gen"
    from rsmm.engine import herodefs
    assert gen.read_bytes() == EP.corpus_read(herodefs.rel("Piper"))
    lines = RC.parse(cache.read_bytes())
    assert lines == sorted(lines)
    assert "Definitions|Heroes\\Zz_Piper_Clone.herodef.ot|oCDtHeroDefinition" in lines
    assert not any("Heroes\\Piper.herodef.ot" in ln for ln in lines)


@needs_corpus
@pytest.mark.parametrize("fields,msg", [
    ({"base": "Merlin"}, "paid DLC hero"),
    ({"base": "Merlin", "dlc_owner": True}, "unsupported field"),
    ({"base": "Nobody"}, "no shipped hero"),
    ({"display_name": "X"}, "unsupported field"),
])
def test_bad_clones_are_refused(tmp_path, fields, msg):
    with pytest.raises(ContentError, match=msg):
        _emit(tmp_path, **fields)


@needs_corpus
def test_a_paid_hero_is_never_a_base(tmp_path):
    """Merlin is paid DLC: a clone would play for anyone who installs the mod, so
    it is refused with no opt-out. Carmilla is not paid and clones normally."""
    with pytest.raises(ContentError, match="paid DLC hero"):
        _emit(tmp_path, base="Merlin")
    _emit(tmp_path, id="Zz_Carmilla_Clone", base="Carmilla")


def test_borrowing_a_paid_heros_art_is_refused():
    from rsmm.sdk.kinds import heros as H
    for ref in ("Heroes\\Hero_Merlin\\Merlin.entity.ot", "3D\\Characters\\Heroes\\Merlin\\M.mat"):
        with pytest.raises(ContentError, match="paid DLC hero"):
            H._refuse_paid("X", [ref])
    H._refuse_paid("X", ["Heroes\\Hero_Piper\\Piper.entity.ot", "Merlinesque\\x.ot"])


@needs_corpus
def test_a_shipped_id_is_refused(tmp_path):
    with pytest.raises(ContentError, match="collides"):
        _emit(tmp_path, id="Juliet")


@needs_corpus
def test_apply_appends_a_new_hero_to_the_versiondef_hero_vector():
    """A herodef registered only in UsedRscList never loads (12 live in game,
    2026-09-24): heroes load through the versiondef's hero vector."""
    from rsmm.cli import apply_mods as A
    from rsmm.engine import cooked

    rel = "Heroes\\Zz_Piper_Clone.herodef.ot"
    assert A._hero_versiondef_path(
        "Definitions/Heroes/Zz_Piper_Clone.herodef.ot.DtHeroDefinition.gen") == rel
    assert A._hero_versiondef_path("Definitions/Heroes/Piper.herodef.UsedRscCache.ot") is None
    vd = EP.corpus_read(f"Definitions/Versions/{A.VERSIONDEF_GEN_LEAF}")
    co, _, cnt = A._find_hero_vector(vd)
    assert cnt == 13                                    # Kintaro joined in Update 6
    out = A._patch_versiondef_heroes(vd, [rel])
    co2, _, cnt2 = A._find_hero_vector(out)
    entries = [e[2] for e in A._mo_vector_entries(out, co2, cnt2)]
    assert cnt2 == cnt + 1 and entries[-1] == rel and entries[:cnt] == [
        e[2] for e in A._mo_vector_entries(vd, co, cnt)]
    assert A._patch_versiondef_heroes(out, [rel]) == out      # idempotent
    cooked.parse(out)


def _install():
    from rsmm.cli.apply_mods import find_game_dir
    try:
        return find_game_dir()
    except Exception:  # noqa: BLE001 — no install reachable
        return None


needs_install = pytest.mark.skipif(_install() is None, reason="no game install")


@needs_corpus
@needs_install
def test_a_named_hero_points_its_herodef_at_its_own_text_keys(tmp_path):
    from rsmm.engine import entity_strings as ES
    files = _emit(tmp_path, id="Nyx", name="Nyx", description="Test.")
    names = {p.name for p in files}
    assert "Nyx.herodef.ot.DtHeroDefinition.gen" in names
    assert any(n.endswith(".LangEN") for n in names)          # values, or the game crashes
    gen = next(p for p in files if p.name.startswith("Nyx.herodef"))
    ts = [t for _s, _o, t in ES.list_strings(gen.read_bytes())]
    assert "Hero_Nyx_Name" in ts and "Hero_Nyx_Desc" in ts and "Hero_Name" not in ts
    # Name only: no entity family, no alias; the base's skins stay.
    assert "Heroes\\Hero_Piper\\Hero_Piper_Default.entity.ot" in ts
    assert not any("ApplicationSettings" in str(p) for p in files)


@needs_corpus
@needs_install
def test_an_own_entity_hero_clones_the_family_and_adds_an_alias(tmp_path):
    from rsmm.engine import entity_strings as ES
    from rsmm.engine import hero_cook as H
    files = _emit(tmp_path, id="Nyx", own_entity=True)
    ents = [p for p in files if p.name.endswith(H.ENTITY_SUFFIX)]
    assert ents and all(p.name.startswith("Hero_Nyx") for p in ents)
    app = next(p for p in files if p.name == "ApplicationSettings.ot").read_text()
    alias = H.aliases(app)[-1]
    assert alias.name == "Hero_Nyx" and alias.stream == "Heroes\\Hero_Piper\\Hero_Nyx.entity.ot"
    default = next(p for p in ents if p.name.startswith("Hero_Nyx_Default.entity"))
    assert H._alias_guid_of(default.read_bytes()) == alias.guid
    gen = next(p for p in files if p.name.startswith("Nyx.herodef"))
    ts = [t for _s, _o, t in ES.list_strings(gen.read_bytes())]
    assert "Heroes\\Hero_Piper\\Hero_Nyx_Default.entity.ot" in ts
    cache = RC.parse(next(p for p in files if p.name == "Nyx.herodef.UsedRscCache.ot")
                     .read_bytes())
    assert "EntitySettings|Heroes\\Hero_Piper\\Hero_Nyx.entity.ot|oCEntitySettingsResource" \
        in cache


@needs_corpus
def test_an_own_entity_hero_gets_its_own_life_bar_reading_its_names(tmp_path):
    """Scarlet's life bar reads ``] Hero_Red\\Life Bar\\...`` by name; a clone
    that keeps it shows no rage or combo (reported on a Red clone, 2026-11)."""
    from rsmm.engine import corpus
    from rsmm.engine import entity_strings as ES
    from rsmm.engine import hero_cook as H
    from rsmm.engine import prop_cook as PC
    files = heros.emit("m", ContentDef(kind="hero", id="Nyx",
                                       fields={"base": "Red", "own_entity": True}), tmp_path)
    bar = next(p for p in files if p.name.startswith("Life_Bar_Hero_Red_Nyx.entity.ot"))
    ts = [t for _s, _o, t in ES.list_strings(bar.read_bytes())]
    assert any(t.startswith("[") and "] Hero_Nyx\\" in t for t in ts)
    assert not any("] Hero_Red\\" in t or "] Life_Bar_Hero_Red\\" in t for t in ts)
    main = next(p for p in files if p.name.startswith("Hero_Nyx.entity.ot"))
    refs = [t for _s, _o, t in ES.list_strings(main.read_bytes())]
    assert "GameUis\\Common_Ui\\Life_Bar_Hero_Red_Nyx.entity.ot" in refs
    assert "GameUis\\Common_Ui\\Life_Bar_Hero_Red.entity.ot" not in refs
    shipped = set(PC.component_guids(corpus.read(
        H.entity_rel("GameUis\\Common_Ui\\Life_Bar_Hero_Red.entity.ot"))))
    assert not shipped & set(PC.component_guids(bar.read_bytes()))
    # Piper has no hero-specific UI: nothing outside her folder is cloned.
    piper = _emit(tmp_path / "p", id="Nyx", own_entity=True)
    assert not any("GameUis" in p.as_posix() for p in piper)


@needs_corpus
def test_a_custom_hero_id_must_be_a_plain_name(tmp_path):
    with pytest.raises(ContentError, match="letters and digits|reserved"):
        _emit(tmp_path, id="Alice", name="X")


@needs_corpus
@needs_install
def test_outfits_fill_the_skin_slots_after_default(tmp_path):
    from rsmm.engine import entity_strings as ES
    from rsmm.engine import image
    png = image.encode_png(4, 4, bytes([0, 200, 200, 255]) * 16)
    (tmp_path / "c.png").write_bytes(png)
    files = heros.emit("m", ContentDef(kind="hero", id="Nyx", fields={
        "base": "Piper", "outfits": [{"name": "Frost", "albedo": "c.png"}]}),
        tmp_path / "assets")
    gen = next(p for p in files if p.name.startswith("Nyx.herodef.ot"))
    ts = [t for _s, _o, t in ES.list_strings(gen.read_bytes())]
    skins = [t for t in ts if t.endswith(".entity.ot") and "LowRes" not in t
             and t.startswith("Heroes\\")]
    assert skins[:2] == ["Heroes\\Hero_Piper\\Hero_Nyx_Default.entity.ot",
                         "Heroes\\Hero_Piper\\Hero_Nyx_Outfit1.entity.ot"]
    assert "Hero_Nyx_Outfit1_Title" in ts
    outfit = next(p for p in files if p.name.startswith("Hero_Nyx_Outfit1.entity.ot"))
    assert "Characters\\Heroes\\Piper\\Textures\\M_Nyx_Outfit1.mat.ot" in [
        t for _s, _o, t in ES.list_strings(outfit.read_bytes())]


@needs_corpus
@needs_install
def test_references_swap_inside_the_heros_own_files_and_borrow_their_preloads(tmp_path):
    from rsmm.engine import entity_strings as ES
    old = "Settings\\Heroes\\Hero_Piper_FX\\Piper_Note_Day_01.vfx.ot"
    new = "Settings\\Heroes\\Hero_Juliet_FX\\Juliet_Basic_Bullet_Trail_01.vfx.ot"
    files = _emit(tmp_path, id="Nyx", references={old: new})
    proj = next(p for p in files if p.name.startswith("Hero_Nyx_Projectile.entity.ot"))
    ts = [t for _s, _o, t in ES.list_strings(proj.read_bytes())]
    assert new in ts and old not in ts
    cache = RC.parse(next(p for p in files if p.name == "Nyx.herodef.UsedRscCache.ot")
                     .read_bytes())
    assert any(ln.split("|")[1] == new for ln in cache)       # or a null at load
    with pytest.raises(ContentError, match="never use"):
        _emit(tmp_path / "x", id="Nyx", references={"No\\Such.vfx.ot": new})


@needs_corpus
@needs_install
def test_the_clone_owns_its_component_identities_and_keeps_its_internal_links(tmp_path):
    """Measured in game 2026-09-25: a family clone carrying the base's component
    GUIDs spawned a body-less, light-less hero with no health, and the pause
    menu crashed on it. The links between members (and the herodef's 22) are
    GUIDs too, so they must follow the same mapping."""
    from rsmm.engine import corpus
    from rsmm.engine import hero_cook as H
    from rsmm.engine import prop_cook as PC
    files = _emit(tmp_path, id="Nyx", own_entity=True)
    base = [corpus.read(r) for r in corpus.rels("EntitySettings/Heroes/Hero_Piper/",
                                                H.ENTITY_SUFFIX)]
    piper = {g for raw in base for g in PC.component_guids(raw)}
    ours = [p.read_bytes() for p in files if p.name.endswith(H.ENTITY_SUFFIX)]
    owned = {g for raw in ours for g in PC.component_guids(raw)}
    assert owned and owned.isdisjoint(piper)
    assert not any(g in raw for raw in ours for g in piper)          # no stale link
    herodef = next(p for p in files if p.name == "Nyx.herodef.ot.DtHeroDefinition.gen")
    assert sum(g in herodef.read_bytes() for g in owned) >= 20


@needs_corpus
@needs_install
def test_a_weapon_keeps_its_authored_shape(tmp_path):
    """In game 2026-09-25 the prop fit's auto-upright turned Piper's flute on end
    and squeezed it to a sliver: no flute in the hero's hand."""
    from rsmm.engine import cooked, corpus
    from rsmm.engine import geometry_cook as GC
    from rsmm.engine.cooked_schemas import geometry as G
    from rsmm.sdk.kinds.poi import _mesh_glb
    ref = "Characters\\Heroes\\Piper\\Piper_Flute.fbx"
    glb = _mesh_glb(ref)
    if glb is None:
        pytest.skip("flute not in the corpus")
    (tmp_path / "flute.glb").write_bytes(glb)
    files = heros.emit("m", ContentDef(kind="hero", id="Nyx", fields={
        "base": "Piper", "weapons": {"Weapon In Left Hand Mesh": "flute.glb"}}),
        tmp_path / "assets")

    def verts(raw):
        cf = cooked.parse(raw)
        t = next(i for i, s in enumerate(cf.sections) if GC._find_records(s.payload))
        return [p for s in G._parse_meshbuffers(cf.sections[t].payload) for p in s.positions]
    ours = next(p for p in files if p.name.startswith("Nyx_Weapon1_GEO"))
    shipped = corpus.read("3D/Characters/Heroes/Piper/Piper_Flute.fbx.Geometry.gen")
    assert verts(ours.read_bytes()) == pytest.approx(verts(shipped), abs=1e-5)


@needs_corpus
@needs_install
def test_a_companion_material_takes_maps_but_no_model(tmp_path):
    """Beowulf's Wyrm has a material of its own but no attachment: `weapons`
    retextures it (Jack's Golden Hen) and refuses a model for it."""
    (tmp_path / "gold.png").write_bytes(_tiny_png())
    files = heros.emit("m", ContentDef(kind="hero", id="Jack", fields={
        "base": "Beowulf", "weapons": {"Chatacter Mesh Wyrm": {"albedo": "gold.png"}}}),
        tmp_path / "assets")
    default = next(p for p in files if p.name.startswith("Hero_Jack_Default.entity.ot"))
    assert b"M_Jack_Weapon1.mat.ot" in default.read_bytes()
    assert b"M_BeowulfWyrm.mat.ot" not in default.read_bytes()
    with pytest.raises(ContentError, match="maps only"):
        heros.emit("m", ContentDef(kind="hero", id="Jack", fields={
            "base": "Beowulf", "weapons": {"Chatacter Mesh Wyrm": {"model": "x.glb"}}}),
            tmp_path / "assets2")


def _tiny_png() -> bytes:
    import struct
    import zlib

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))
    raw = b"".join(b"\x00" + bytes([230, 180, 60, 255]) * 4 for _ in range(4))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


_ECHO = [
    {"clone": "Ability Secondary", "as": "Echo"},
    {"set": "Primary Ability Shots Delay.value", "value": 0.2},
    {"link": "Primary Ability Shoot Timer.on_end", "to": "State Secondary Ability Echo"},
]


@needs_corpus
@needs_install
def test_ability_edits_land_in_the_heros_own_entity_under_its_names(tmp_path):
    from rsmm.engine import corpus
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import prop_cook as PC
    files = _emit(tmp_path, id="Nyx", abilities=_ECHO)
    main = next(p for p in files if p.name == "Hero_Nyx.entity.ot.EntitySettingsResource.gen")
    g = EG.parse(main.read_bytes(), "Hero_Nyx")
    echo = g.groups()["Echo"]
    piper = corpus.read("EntitySettings/Heroes/Hero_Piper/Hero_Piper.entity.ot"
                        ".EntitySettingsResource.gen")
    assert len(echo) == len(EG.parse(piper).groups()["Ability Secondary"])
    timer = next(c for c in g.components if c.name == "Primary Ability Shoot Timer")
    on_end = next(f for f in EF.fields(timer) if f.name == "on_end")
    assert on_end.text.endswith("Hero_Nyx\\Echo\\State Secondary Ability Echo")
    delay = next(c for c in g.components if c.name == "Primary Ability Shots Delay")
    assert next(f for f in EF.fields(delay) if f.name == "value").text == "f32 0.2"
    assert not set(PC.component_guids(main.read_bytes())) & set(PC.component_guids(piper))


@needs_corpus
@needs_install
def test_an_ability_edit_that_binds_to_nothing_is_refused(tmp_path):
    """Juliet's secondary links into Hero_Romeo_Juliet_Common, which a hero
    built on Piper does not carry: installed, it would do nothing."""
    with pytest.raises(ContentError, match="Hero_Romeo_Juliet_Common"):
        _emit(tmp_path, id="Nyx", abilities=[
            {"clone": "Ability Secondary", "as": "Kiss", "from": "Juliet"}])


@needs_corpus
@needs_install
@pytest.mark.parametrize("step,msg", [
    ({"clone": "Ability Secondary"}, "needs 'as'"),
    ({"set": "Primary Ability Shots Delay.value"}, "needs a value"),
    ({"set": "No Such Part.value", "value": 1}, "0 components named"),
    ({"link": "x", "to": "y", "set": "z"}, "exactly one of"),
])
def test_malformed_ability_steps_are_refused(tmp_path, step, msg):
    with pytest.raises(ContentError, match=msg):
        _emit(tmp_path, id="Nyx", abilities=[step])


_RED = "EntitySettings/Heroes/Hero_Red/Hero_Red.entity.ot.EntitySettingsResource.gen"


@needs_corpus
def test_a_third_combo_step_from_a_renamed_clone_and_a_copied_combo_entry():
    """The Blood Wolf combo (a community manifest): clone step 2 under exact
    names, then append a copy of the combo's second entry pointed at it."""
    from rsmm.engine import ability_edit as AE
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    step2, step3 = "State Wolf Basic Attack Step 2", "State Wolf Basic Attack Step 3"
    base = {"Hero_Red": corpus.read(_RED)}
    append = {"add_subobject": "Wolf Basic Attack Combo.bytes_4", "donor_index": 1,
              "replace_ref": {step2: step3}}
    long_form = AE.apply(base, [{"clone": [step2], "rename": {step2: step3}}, append],
                         main="Hero_Red", seed="t")
    out = AE.apply(base, [{"clone": {step2: step3}}, append], main="Hero_Red", seed="t")
    assert out.files == long_form.files
    ef = EntityFile(out.files["Hero_Red"], "Hero_Red")
    combo = ef.component("Wolf Basic Attack Combo")
    f = next(x for x in EF.fields(combo) if x.name == "bytes_4")
    ids = f.text.split()
    assert ids[0] == "03"                     # three entries now
    new = int("".join(reversed(ids[-4:])), 16)
    assert ef.component(step3).guid in bytes(ef.objects[new])


@needs_corpus
def test_numbered_steps_match_handwritten_edits_byte_for_byte():
    from rsmm.engine import ability_edit as AE
    from rsmm.engine.entity_graph_edit import EntityFile

    stem = "Hero_Piper"
    rel = f"EntitySettings/Heroes/{stem}/{stem}.entity.ot.EntitySettingsResource.gen"
    base = {stem: corpus.read(rel)}
    part = "Primary Ability Shots Delay"
    values = [0.2, 0.3, 0.4]
    tail = {"clone": {part: "Tail Copy"}}
    handwritten = [{"clone": {part: f"Extra Delay {index}"}} for index in range(4, 7)]
    handwritten += [{"set": f"Extra Delay {index}.value", "value": value}
                    for index, value in enumerate(values, 4)]
    templates = [
        {"each": [4, 6], "clone": {part: "Extra Delay {n}"}},
        {"each": [4, 6], "set": "Extra Delay {n}.value", "values": values},
    ]
    before = AE.apply(base, [*handwritten, tail], main=stem, seed="run")
    after = AE.apply(base, [*templates, tail], main=stem, seed="run")
    assert after.files == before.files
    ef = EntityFile(after.files[stem], stem)
    assert [ef.get_value(f"Extra Delay {index}", "value") for index in range(4, 7)] \
        == pytest.approx(values)


def test_numbered_steps_expand_literals_and_preserve_native_values():
    from rsmm.engine.ability_edit import expand_numbered_steps

    steps = [
        {"each": [4, 5], "set": "Hit {n}.position", "values": [[1, 2, 3], [4, 5, 6]]},
        {"each": [4, 5], "set": "Hit {n}.enabled", "value": False},
        {"each": [4, 4], "clone": {"Hit {n}": "Extra {n}"}, "from": "Donor {n}"},
        {"each": [5, 5], "talent_number": "Hit {n}", "values": [1, 2, 3, 4]},
    ]
    assert expand_numbered_steps(steps) == [
        {"set": "Hit 4.position", "value": [1, 2, 3]},
        {"set": "Hit 5.position", "value": [4, 5, 6]},
        {"set": "Hit 4.enabled", "value": False},
        {"set": "Hit 5.enabled", "value": False},
        {"clone": {"Hit 4": "Extra 4"}, "from": "Donor 4"},
        {"talent_number": "Hit 5", "values": [1, 2, 3, 4]},
    ]


@pytest.mark.parametrize(("fields", "message"), [
    ({"each": [True, 2], "set": "Hit {n}.value"}, "integer bounds"),
    ({"each": [2, 1], "set": "Hit {n}.value"}, "integer bounds"),
    ({"each": [1, 10_001], "set": "Hit {n}.value"}, "at most 10,000 edits"),
    ({"each": [1, 1], "clone": {"Hit {n}": "A", "Hit 1": "B"}}, "repeats key 'Hit 1'"),
    ({"each": [1, 1], "set": "Hit {n}.value", "value": 1, "values": [1]},
     "either value or values"),
])
def test_numbered_steps_reject_invalid_templates(fields, message):
    from rsmm.engine.ability_edit import AbilityEditError, expand_numbered_steps

    with pytest.raises(AbilityEditError, match=message):
        expand_numbered_steps([fields])


def test_one_edit_runs_on_each_named_entity():
    from rsmm.engine.ability_edit import expand_numbered_steps

    steps = [{"entities": ["Bomb", "SpreadBomb"], "set": "Explosion Timer.duration", "value": 0.1},
             {"entities": ["Bomb"], "each": [1, 2], "set": "Hit {n}.value", "value": 0}]
    assert expand_numbered_steps(steps) == [
        {"set": "Explosion Timer.duration", "value": 0.1, "entity": "Bomb"},
        {"set": "Explosion Timer.duration", "value": 0.1, "entity": "SpreadBomb"},
        {"set": "Hit 1.value", "value": 0, "entity": "Bomb"},
        {"set": "Hit 2.value", "value": 0, "entity": "Bomb"},
    ]


@pytest.mark.parametrize(("fields", "message"), [
    ({"entities": ["Bomb"], "entity": "Bomb", "set": "A.value"}, "entity or entities"),
    ({"entities": [], "set": "A.value"}, "list of entity names"),
    ({"entities": "Bomb", "set": "A.value"}, "list of entity names"),
])
def test_entities_rejects_a_bad_list(fields, message):
    from rsmm.engine.ability_edit import AbilityEditError, expand_numbered_steps

    with pytest.raises(AbilityEditError, match=message):
        expand_numbered_steps([fields])


@needs_corpus
def test_one_edit_changes_every_named_entity_file():
    from rsmm.engine import ability_edit as AE
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    bomb = corpus.read(_RED_BOMB)
    files = {"Hero_Red": corpus.read(_RED), "Hero_Red_Bomb": bomb, "Hero_Red_SpreadBomb": bomb}
    out = AE.apply(files, [{"entities": ["Bomb", "SpreadBomb"],
                            "set": "Explosion Damage.bytes_30", "value": 0}],
                   main="Hero_Red", seed="t")
    for stem in ("Hero_Red_Bomb", "Hero_Red_SpreadBomb"):
        ef = EntityFile(out.files[stem], stem)
        assert next(f.text for f in EF.fields(ef.component("Explosion Damage"))
                    if f.name == "bytes_30") == "00"


_RED_BOMB = "EntitySettings/Heroes/Hero_Red/Hero_Red_Bomb.entity.ot.EntitySettingsResource.gen"
_ALT_FORM = "Heroes/Hero_Common/Hero_Alt_Form_Common"
_FORM_VALUE = "Initialize In Default Form Value"
_ORB = "Heroes/Hero_Carmilla/Hero_Carmilla_Power_Orb"


@needs_corpus
def test_an_override_replaces_the_ancestors_part_instead_of_adding_one():
    """Blood Wolf starts in wolf form: its own version of Hero_Alt_Form_Common's
    form value, marked as that part's override (a clone would be a second)."""
    from rsmm.engine import ability_edit as AE
    from rsmm.engine.entity_graph_edit import EntityFile
    out = AE.apply({"Hero_Red": corpus.read(_RED)}, [
        {"override": _FORM_VALUE, "from": _ALT_FORM},
        {"set": f"{_FORM_VALUE}.value", "value": False},
    ], main="Hero_Red", seed="t")
    mine = [c for c in EntityFile(out.files["Hero_Red"], "Hero_Red").graph().components
            if c.name == _FORM_VALUE]
    anc = EntityFile(corpus.read(f"EntitySettings/{_ALT_FORM}.entity.ot"
                                 ".EntitySettingsResource.gen"), "Hero_Alt_Form_Common")
    assert len(mine) == 1 and mine[0].override.guid == anc.component(_FORM_VALUE).guid
    assert mine[0].override.path.endswith(f"] Hero_Alt_Form_Common\\Base\\{_FORM_VALUE}")


@needs_corpus
def test_a_relinked_number_takes_its_new_targets_accessor():
    """A modifier moved from a selector onto an operation must read it with the
    operation's accessor. set_ref learned accessors AFTER writing the link, so
    the half-edited link was counted as the file's own evidence and kept the
    selector's: Blood Wolf's 3rd hit dealt 0 bleed in game (2026-11-01)."""
    from rsmm.engine.entity_graph_edit import EntityFile
    ef = EntityFile(corpus.read(_RED), "Hero_Red")
    op = "Wolf Basic Attack Supposed Damage Operation"
    ef.clone([op], rename={op: "Bleed Op"}, seed="a")
    ef.clone(["Skill Primary Bleed Modifier"],
             rename={"Skill Primary Bleed Modifier": "Bleed Mod"}, seed="b")
    ef.set_ref("Bleed Mod", "amount", "Bleed Op")
    p = bytes(ef.objects[ef.component("Bleed Mod").index - 1])
    at = p.find(b"\\Bleed Op") + len(b"\\Bleed Op") + 4
    assert p[at:at + 4] == EntityFile.F32_ACCESSOR[
        "oCEntityCpntValueOperationsSettings"].to_bytes(4, "little")


@needs_corpus
def test_a_copy_across_class_versions_is_refused():
    """A record copied from a file whose class is a NEWER version than the
    target's is read with the wrong layout: Scarlet's bomb (damage records
    1.21) never loaded in game with Character_Common's 1.23 copied in
    (2026-11-01). The 2026-11-17 patch recooked every damage record to 1.23,
    so the bomb's own class is lowered to 1.21 here to keep the guard tested.
    Copying the bomb's own record works."""
    import struct

    from rsmm.engine import ability_edit as AE
    bomb = bytearray(corpus.read(_RED_BOMB))
    name = b"oCDtEntityCpntDamageSettings"
    at = bomb.find(name) + len(name) + 8          # class id, major, MINOR
    assert struct.unpack_from("<I", bomb, at)[0] in (21, 23)
    struct.pack_into("<I", bomb, at, 21)
    files = {"Hero_Red": corpus.read(_RED), "Hero_Red_Bomb": bytes(bomb)}
    with pytest.raises(AE.AbilityEditError, match="version 1.21 of it, the source 1.23"):
        AE.apply(files, [{"entity": "Bomb", "clone": ["Bleed Damage"],
                          "from": "Character_Common/Character_Common"}],
                 main="Hero_Red", seed="t")
    AE.apply(files, [{"entity": "Bomb", "clone": ["Explosion Damage Heroes"],
                      "rename": {"Explosion Damage Heroes": "Bleed Damage"}}],
             main="Hero_Red", seed="t")


@needs_corpus
def test_a_one_byte_flag_field_can_be_set():
    """A damage record's bytes_30 is 1 on Scarlet's bomb and 0 on DoT damage;
    left at 1 the bomb's bleed ignored armour plates in game (2026-11-01)."""
    from rsmm.engine import ability_edit as AE
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    files = {"Hero_Red": corpus.read(_RED), "Hero_Red_Bomb": corpus.read(_RED_BOMB)}
    out = AE.apply(files, [{"entity": "Bomb", "set": "Explosion Damage.bytes_30", "value": 0}],
                   main="Hero_Red", seed="t")
    ef = EntityFile(out.files["Hero_Red_Bomb"], "Hero_Red_Bomb")
    assert next(f.text for f in EF.fields(ef.component("Explosion Damage"))
                if f.name == "bytes_30") == "00"
    with pytest.raises(AE.AbilityEditError, match="one byte"):
        AE.apply(files, [{"entity": "Bomb", "set": "Explosion Damage.bytes_30", "value": 300}],
                 main="Hero_Red", seed="t")


@needs_corpus
def test_linking_a_literal_number_makes_it_read_the_target():
    from rsmm.engine import ability_edit as AE
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    out = AE.apply({"Hero_Red": corpus.read(_RED), "Hero_Red_Bomb": corpus.read(_RED_BOMB)}, [
        {"entity": "Bomb", "link": "Explosion Damage Heroes.value_2",
         "to": "Explosion Damage Multiplier"},
    ], main="Hero_Red", seed="t")
    ef = EntityFile(out.files["Hero_Red_Bomb"], "Hero_Red_Bomb")
    f = next(x for x in EF.fields(ef.component("Explosion Damage Heroes")) if x.name == "value_2")
    assert f.text.endswith("Hero_Red_Bomb\\Explosion Damage Multiplier")


@needs_corpus
def test_sub_objects_copy_in_from_another_entity_and_replace_in_place():
    """The burst wears Carmilla's blood VFX: entry 0 of the bomb's Fx list
    becomes a copy of her orb's, in the same place; another is appended."""
    from rsmm.engine import ability_edit as AE
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    def fx(raw):
        ef = EntityFile(raw, "Hero_Red_Bomb")
        c = ef.component("Fx_Explosion")
        f = next(x for x in EF.fields(c) if x.name == "bytes_1")
        n = int.from_bytes(c.body[f.offset:f.offset + 4], "little")
        ids = [int.from_bytes(c.body[f.offset + 4 + 4 * i:f.offset + 8 + 4 * i], "little")
               for i in range(n)]
        return [bytes(ef.objects[i]) for i in ids]
    before = fx(corpus.read(_RED_BOMB))
    out = AE.apply({"Hero_Red": corpus.read(_RED), "Hero_Red_Bomb": corpus.read(_RED_BOMB)}, [
        {"entity": "Bomb", "replace_subobject": "Fx_Explosion.bytes_1[0]", "from": _ORB,
         "donor": "Explosion Fx Active.bytes_1[0]",
         "replace_ref": {"Mesh": "Mesh", "Owner Explosion Radius Get Value": "Explosion Radius",
                         "Owner Current Radius Get Value": "Explosion Radius"}},
        {"entity": "Bomb", "add_subobject": "Fx_Explosion.bytes_1", "from": _ORB,
         "donor": "Explosion Fx Active.bytes_1[1]", "replace_ref": {"Mesh": "Mesh"}},
    ], main="Hero_Red", seed="t")
    after = fx(out.files["Hero_Red_Bomb"])
    assert len(after) == len(before) + 1 and after[1:3] == before[1:3]
    assert b"Carmilla_Power_Orb_Explosion_01" in after[0]
    assert b"RED_Bomb_Explosion_5m" not in after[0]
    assert b"Carmilla_Power_Orb_Core_Explosion_01" in after[-1]


@needs_corpus
@pytest.mark.parametrize("step,msg", [
    ({"clone": ["Wolf Basic Attack Combo"], "renme": {}}, "no key renme"),
    ({"clone": ["Wolf Basic Attack Combo"], "rename": {"Other": "X"}}, "does not copy"),
    ({"add_subobject": "Wolf Basic Attack Combo.bytes_4", "donor_index": 5}, "entries 0..1"),
    ({"override": _FORM_VALUE}, "needs from"),
    ({"override": "Explosion Damage", "from": "Heroes/Hero_Red/Hero_Red_Bomb"},
     "not an ancestor"),
    ({"replace_subobject": "Wolf Basic Attack Combo.bytes_4"}, "names one entry"),
    ({"add_subobject": "Wolf Basic Attack Combo.bytes_4", "from": _ORB}, "needs donor"),
])
def test_bad_new_steps_are_refused(step, msg):
    from rsmm.engine import ability_edit as AE
    with pytest.raises(AE.AbilityEditError, match=msg):
        AE.apply({"Hero_Red": corpus.read(_RED)}, [step], main="Hero_Red", seed="t")


@needs_corpus
@needs_install
def test_cards_of_its_own_repoint_its_controllers_and_leave_the_base_alone(tmp_path):
    """A card's text is read by the key its controller names: the hero's copy
    is pointed at Hero_<id>_ keys, appended to the bank with the name (one
    append; two would each write the whole bank and the second would win)."""
    from rsmm.engine import entity_strings as ES
    from rsmm.engine import text_patches as TP
    files = _emit(tmp_path, id="Nyx", name="Nyx", skills={
        "Dash Trap": {"name": "Echo Step", "description": "• #DASH@ sends &{0}~ notes"},
        "Ability Power": {"name": "Solo"}})
    main = next(p for p in files if p.name == "Hero_Nyx.entity.ot.EntitySettingsResource.gen")
    strings = {t for _s, _o, t in ES.list_strings(main.read_bytes())}
    assert {"Hero_Nyx_Skill_Dash_Trap_Name", "Hero_Nyx_Skill_Dash_Trap_Desc",
            "Hero_Nyx_Ability_Power_Name"} <= strings
    assert not {"Skill_Dash_Trap_Name", "Skill_Dash_Trap_Desc", "Ability_Power_Name"} & strings
    assert "Ability_Power_Desc" in strings                  # not asked for: kept
    bank = next(p for p in files if p.name == "Hero_Piper_Common~GAM.xls.LocalText.gen")
    en = next(p for p in files if p.name.endswith(".LocalText.gen.LangEN"))
    text = dict(zip(TP.parse_text_file(bank).entries, TP.parse_text_file(en).entries, strict=True))
    assert text["Hero_Nyx_Skill_Dash_Trap_Name"] == "Echo Step"
    assert text["Hero_Nyx_Ability_Power_Name"] == "Solo"
    assert text["Hero_Nyx_Name"] == "Nyx"
    assert text["Skill_Dash_Trap_Name"] == "Music of the Spheres"   # Piper's card
    # The book and the HUD read the row cached in front of the key, not the
    # key: every new key must carry ITS row, or those show Piper's text.
    import struct
    row = {k: i for i, k in enumerate(TP.parse_text_file(bank).entries)}
    herodef = next(p for p in files if p.name == "Nyx.herodef.ot.DtHeroDefinition.gen")
    for blob, key in ((main.read_bytes(), "Hero_Nyx_Skill_Dash_Trap_Name"),
                      (main.read_bytes(), "Hero_Nyx_Ability_Power_Name"),
                      (herodef.read_bytes(), "Hero_Nyx_Name")):
        k = key.encode()
        at = blob.find(struct.pack("<I", len(k)) + k)
        assert at != -1 and struct.unpack_from("<I", blob, at - 4)[0] == row[key], key


@needs_corpus
@needs_install
def test_a_card_the_base_does_not_have_is_refused(tmp_path):
    with pytest.raises(ContentError, match="no talent 'Fireball'"):
        _emit(tmp_path, id="Nyx", skills={"Fireball": {"name": "x"}})


@needs_corpus
@needs_install
def test_a_placeholder_paints_every_borrowed_image_and_material(tmp_path):
    """Whatever the hero still borrows from its base (character materials,
    icons, book art) is swapped for its own copy of ONE image, so what is left
    to replace is visible; nothing of the base's own art stays referenced."""
    from rsmm.engine import entity_strings as ES
    from rsmm.engine import image
    (tmp_path / "pink.png").write_bytes(image.encode_png(4, 4, bytes([255, 0, 255, 255]) * 16))
    files = _emit(tmp_path, id="Nyx", placeholder="pink.png")
    left = set()
    for p in files:
        if p.name.endswith((".entity.ot.EntitySettingsResource.gen", ".DtHeroDefinition.gen")):
            for _s, _o, t in ES.list_strings(p.read_bytes()):
                if (t.lower().endswith(".png") and "Nyx_" not in t) or (
                        t.endswith(".mat.ot") and t.startswith("Characters\\Heroes\\Piper\\")
                        and "Nyx" not in t):
                    left.add(t)
    assert not left, sorted(left)[:5]
    assert any(p.name.startswith("Nyx_Skill") and p.name.endswith(".Texture.dxt") for p in files)


@needs_corpus
@needs_install
def test_story_pages_of_its_own_and_placeholders_for_the_rest(tmp_path):
    import struct

    from rsmm.engine import entity_strings as ES
    from rsmm.engine import image
    from rsmm.engine import text_patches as TP
    (tmp_path / "pink.png").write_bytes(image.encode_png(4, 4, bytes([255, 0, 255, 255]) * 16))
    files = _emit(tmp_path, id="Nyx", name="Nyx", placeholder="pink.png",
                  memoirs=[{"title": "The Flute", "text": "Nyx found a flute."}])
    herodef = next(p for p in files if p.name == "Nyx.herodef.ot.DtHeroDefinition.gen")
    blob = herodef.read_bytes()
    strings = [t for _s, _o, t in ES.list_strings(blob)]
    assert not any(re.fullmatch(r"Piper_Memoir\d_(Title|Desc)", t) for t in strings)
    bank = next(p for p in files if p.name == "Hero_Piper_Memoirs~GAM.xls.LocalText.gen")
    en = next(p for p in files if p.name == "Hero_Piper_Memoirs~GAM.xls.LocalText.gen.LangEN")
    keys = TP.parse_text_file(bank).entries
    text = dict(zip(keys, TP.parse_text_file(en).entries, strict=True))
    assert text["Hero_Nyx_Memoir1_Title"] == "The Flute"
    assert text["Hero_Nyx_Memoir2_Desc"].startswith("PLACEHOLDER: Nyx's story, page 2")
    for key in ("Hero_Nyx_Memoir1_Desc", "Hero_Nyx_Memoir3_Title"):
        k = key.encode()
        at = blob.find(struct.pack("<I", len(k)) + k)
        assert struct.unpack_from("<I", blob, at - 4)[0] == keys.index(key), key
    # The pages' voice-over is named after the hero (Voice_<lang>.bank holds
    # Piper_Memoir<n>_Desc): Piper must not read her story over Nyx's pages.
    assert "Nyx/Nyx_Memoir{}_Desc" in strings
    assert not any(t.endswith("_Memoir{}_Desc") and not t.startswith("Nyx/") for t in strings)
    # Skin slots no outfit takes read as skins still to design.
    skins = next(p for p in files if p.name.endswith("_Skins~GAM.xls.LocalText.gen"))
    skins_en = next(p for p in files if p.name.endswith("_Skins~GAM.xls.LocalText.gen.LangEN"))
    stext = dict(zip(TP.parse_text_file(skins).entries,
                     TP.parse_text_file(skins_en).entries, strict=True))
    assert stext["Hero_Nyx_Skin1_Title"] == "[Skin 1: to be designed]"
    assert "Hero_Nyx_Skin1_Title" in strings


@needs_corpus
@needs_install
def test_effects_of_its_own_recoloured_and_pink_under_a_placeholder(tmp_path):
    """Every effect in the base's own FX folder is copied under the hero's
    name with its own materials and textures; the hero's entities play only the
    copies; textures keep their alpha, recoloured (pink = still the base's)."""
    from rsmm.engine import cooked, icon_decode, image
    from rsmm.engine import entity_strings as ES
    from rsmm.engine.cooked_schemas.texture import TextureHandler
    (tmp_path / "pink.png").write_bytes(image.encode_png(4, 4, bytes([255, 0, 255, 255]) * 16))
    files = _emit(tmp_path, id="Nyx", placeholder="pink.png",
                  effects={"Piper_Note_Day_01": {"tint": "#00ff00"}})
    names = {p.name for p in files}
    ents = [p for p in files if p.name.endswith(".entity.ot.EntitySettingsResource.gen")]
    played = {t for p in ents for _s, _o, t in ES.list_strings(p.read_bytes())
              if t.endswith(".vfx.ot")}
    own = {t for t in played if "\\Hero_Piper_FX\\" in t}
    assert own and all(t.rsplit("\\", 1)[-1].startswith("Nyx_") for t in own), sorted(own)[:3]
    assert any(t.startswith("Settings\\FX\\Common_FX\\") for t in played)   # shared: kept
    assert "Nyx_Piper_Note_Day_01.vfx.ot.ScheduledVfxSettings.gen" in names

    def colour(name):
        raw = next(p for p in files if p.name == name).read_bytes()
        s = TextureHandler.parse_payload(cooked.parse(raw).sections[-1].payload)
        px = icon_decode.decode_to_rgba(s.pixels, s.width, s.height, s.format_name)
        lit = [px[i:i + 4] for i in range(0, len(px), 4) if px[i + 3] and max(px[i:i + 3]) > 60]
        return lit[len(lit) // 2], any(px[i] < 255 for i in range(3, len(px), 4))

    fx_tex = [p.name for p in files if "/FX/" in p.as_posix() and p.name.endswith(".Texture.dxt")]
    pink = next(n for n in fx_tex if n.startswith("Nyx_") and not n.startswith("Nyx_00ff00_"))
    (r, g, b, _a), has_alpha = colour(pink)
    assert r > 3 * g and b > 3 * g and has_alpha                         # pink, alpha kept
    green = next(n for n in fx_tex if n.startswith("Nyx_00ff00_"))
    (r, g, b, _a), _ = colour(green)
    assert g > 3 * r and g > 3 * b                                        # the named tint wins


@needs_corpus
@needs_install
def test_effect_colour_ramps_take_the_tint_at_their_own_brightness(tmp_path):
    """Fire is orange through the effect's colour ramps (HDR multipliers on
    the texture), not only the texture: a recolour must reach them too."""
    import struct

    from rsmm.engine import cooked, corpus
    from rsmm.sdk.kinds.heros import _RAMP_TAILS, _recolour_effect
    rel = "FX/Settings/Heroes/Hero_Piper_FX/"
    raw = next(corpus.read(r) for r in corpus.rels(rel, ".ScheduledVfxSettings.gen")
               if b"oC3dParticleEffectorColorRampSettings" in corpus.read(r))
    out, skipped = _recolour_effect(raw, (1.0, 0.0, 1.0))
    assert skipped == 0
    before, after = cooked.parse(raw), cooked.parse(out)
    names = [c.name for c in after.classes]
    ci = names.index("oC3dParticleEffectorColorRampSettings")
    keys = 0
    for s0, s1 in zip(before.sections[1:], after.sections[1:], strict=True):
        if struct.unpack_from("<I", s1.payload, 0)[0] != ci:
            assert s0.payload == s1.payload          # nothing else moves
            continue
        for k in range(struct.unpack_from("<I", s1.payload, 17)[0]):
            r0, g0, b0, a0 = struct.unpack_from("<4f", s0.payload, 25 + 20 * k)
            r1, g1, b1, a1 = struct.unpack_from("<4f", s1.payload, 25 + 20 * k)
            assert (r1, g1, b1, a1) == pytest.approx((max(r0, g0, b0), 0.0, max(r0, g0, b0), a0))
            keys += 1
    assert keys and "oC3dTrailEffectorColorRampSettings" in _RAMP_TAILS


@needs_corpus
@needs_install
def test_a_hidden_mesh_is_an_invisible_copy_on_the_same_skeleton(tmp_path):
    """Gretel has no dragon: `hide` swaps the mesh, in her entities only, for
    the same mesh shrunk to nothing, so its bones (the breath's origin) stay."""
    import json
    import struct

    from rsmm.engine import character_export as CE
    from rsmm.engine import entity_strings as ES
    files = _emit(tmp_path, id="Nyx", base="Beowulf", hide=["Wyrm_GEO"])
    geo = next(p for p in files if p.name == "Nyx_Hidden1_GEO.fbx.Geometry.gen")
    used = {t for p in files if p.name.endswith(".entity.ot.EntitySettingsResource.gen")
            for _s, _o, t in ES.list_strings(p.read_bytes())}
    assert "Characters\\Heroes\\Beowulf\\Nyx_Hidden1_GEO.fbx" in used
    assert "Characters\\Heroes\\Beowulf\\Wyrm_GEO.fbx" not in used
    glb = CE.export(geo.read_bytes(), textures=False)
    n = struct.unpack_from("<I", glb, 12)[0]
    gltf, binary = json.loads(glb[20:20 + n]), glb[20 + n + 8:]
    joints = gltf["skins"][0]["joints"]
    assert any(gltf["nodes"][j].get("name") == "DEF.HeadDragon" for j in joints)
    bound = set()
    for prim in (p for m in gltf["meshes"] for p in m["primitives"]):
        pos = gltf["accessors"][prim["attributes"]["POSITION"]]
        assert max(hi - lo for hi, lo in zip(pos["max"], pos["min"], strict=True)) < 0.01
        # Every vertex rides ONE bone: a skinned mesh merely shrunk toward
        # the origin scattered back out in game once the bones moved.
        ja = gltf["accessors"][prim["attributes"]["JOINTS_0"]]
        wa = gltf["accessors"][prim["attributes"]["WEIGHTS_0"]]
        jv, wv = gltf["bufferViews"][ja["bufferView"]], gltf["bufferViews"][wa["bufferView"]]
        for i in range(ja["count"]):
            js = struct.unpack_from("<4H", binary, jv.get("byteOffset", 0)
                                    + ja.get("byteOffset", 0) + 8 * i)
            ws = struct.unpack_from("<4f", binary, wv.get("byteOffset", 0)
                                    + wa.get("byteOffset", 0) + 16 * i)
            bound |= {j for j, w in zip(js, ws, strict=True) if w > 1e-3}
    assert len(bound) == 1
    with pytest.raises(ContentError, match="not a mesh"):
        _emit(tmp_path, id="Nyx", base="Beowulf", hide=["No_Such_GEO"])


@needs_corpus
def test_every_hero_tab_block_builds_on_scarlet():
    """The Hero tab's blocks (mods/hero-builder-test's kit): fire with fan,
    side offsets and per-shot numbers and status effects, a hit area, a heal,
    wait and repeat, all expand into steps that pass the ability check."""
    from rsmm.engine import ability_edit as AE
    from rsmm.engine import hero_kit as HK
    laser = "Enemies/Tentacle_Nightmares/Projectile_Tentacle_Nightmare_Laser_Shot"
    kit = {"form": "wolf", "dash": "none",
           "power": {"replace": True, "steps": [
               {"fire": "Heroes/Hero_Piper/Hero_Piper_Ghost_Note_Projectile",
                "offsets": [-1, 0, 1], "damage": 150, "burn": 4, "explode": 3},
               {"wait": 0.3}, {"hit": {"radius": 6, "damage": 200}}]},
           "special": {"replace": True, "steps": [
               {"heal": 30}, {"fire": laser, "angles": [-25, 0, 25], "poison": 3, "curse": True}]},
           "ultimate": {"replace": True, "steps": [
               {"repeat": 5, "every": 0.15, "steps": [{"fire": laser, "damage": 120}]},
               {"hit": {"radius": 9, "damage": 300, "delay": 0.5}}]}}
    steps = HK.expand(kit, corpus.read(_RED), "Hero_Red")
    out = AE.apply({"Hero_Red": corpus.read(_RED)}, steps, main="Hero_Red", seed="t")
    assert HK.HIT_ENTITY in out.resources
    names = " ".join(s.get("rename", {}).get(next(iter(s.get("rename") or {"": ""})), "")
                     for s in steps if "rename" in s)
    for part in ("Kit Power Shot 3", "Kit Power Hit 4 Radius", "Kit Special Heal",
                 "Kit Power Shot 1 Burn Time", "Kit Ultimate Moment 5 Timer"):
        assert part in names, part
    # `explode` sizes the area the splash hits ("Splash Radius", read by the
    # splash traverser), not only its knockback radius ("Splash Radius Value")
    aimed = {s["node"] for s in steps if "retarget" in s and "Explode" in s["retarget"]}
    assert any(n.endswith("|Splash Radius") for n in aimed), aimed
    assert any(n.endswith("|Splash Radius Value") for n in aimed), aimed
    with pytest.raises(HK.KitError, match="0.5..30"):
        HK.expand({"power": {"steps": [{"hit": {"radius": 99}}]}}, corpus.read(_RED), "Hero_Red")


@needs_corpus
def test_a_fire_step_with_negative_knockback_sets_a_pull():
    """A negative ``knockback`` on ``fire`` writes "Pushback Value" below zero,
    so the projectile pulls enemies in."""
    from rsmm.engine import hero_kit as HK
    laser = "Enemies/Tentacle_Nightmares/Projectile_Tentacle_Nightmare_Laser_Shot"
    steps = HK.expand({"power": {"steps": [{"fire": laser, "knockback": -20}]}},
                      corpus.read(_RED), "Hero_Red")
    assert any(s.get("node", "").endswith("|Pushback Value") for s in steps)
    assert any(s.get("set", "").endswith(".value") and s.get("value") == -20.0 for s in steps)


def test_a_fire_step_knockback_past_minus_50_is_refused():
    from rsmm.engine import hero_kit as HK
    laser = "Enemies/Tentacle_Nightmares/Projectile_Tentacle_Nightmare_Laser_Shot"
    with pytest.raises(HK.KitError, match="knockback is -50..50"):
        HK.timeline([{"fire": laser, "knockback": -60}])


def test_zone_step_validation_and_range_rejection():
    from rsmm.engine import hero_kit as HK
    assert HK.timeline([{"zone": {}}]) == [(0.0, {"zone": {}})]
    assert HK.timeline([{"zone": {"radius": 6, "damage": 40}, "forward": 4}]) == [
        (0.0, {"zone": {"radius": 6, "damage": 40}, "forward": 4})]
    for bad in (
        [{"zone": "snow"}],
        [{"zone": {"lifetime": 5}}],
        [{"zone": {"radius": True}}],
        [{"zone": {"damage": False}}],
        [{"zone": {"radius": 0.4}}],
        [{"zone": {"radius": 30.1}}],
        [{"zone": {"damage": -1}}],
        [{"zone": {"damage": 5001}}],
        [{"zone": {"radius": 5}, "forward": True}],
        [{"zone": {"radius": 5}, "forward": -31}],
        [{"zone": {"radius": 5}, "forward": 31}],
    ):
        with pytest.raises(HK.KitError):
            HK.timeline(bad)


def test_auto_aim_validation_and_angles_conflict():
    from rsmm.engine import hero_kit as HK
    laser = "Enemies/Tentacle_Nightmares/Projectile_Tentacle_Nightmare_Laser_Shot"
    assert HK.timeline([{"fire": laser, "auto_aim": True}]) == [
        (0.0, {"fire": laser, "auto_aim": True})]
    assert HK.timeline([{"fire": laser, "auto_aim": False, "angles": [-20, 20]}]) == [
        (0.0, {"fire": laser, "auto_aim": False, "angles": [-20, 20]})]
    for bad in (
        [{"fire": laser, "auto_aim": 1}],
        [{"fire": laser, "auto_aim": "yes"}],
        [{"fire": laser, "auto_aim": True, "angles": [-20, 20]}],
    ):
        with pytest.raises(HK.KitError):
            HK.timeline(bad)


def test_lob_step_validation_and_range_rejection():
    from rsmm.engine import hero_kit as HK
    assert HK.timeline([{"lob": {}}]) == [(0.0, {"lob": {}})]
    assert HK.timeline([{"lob": {"distance": 10, "radius": 5, "damage": 120}}]) == [
        (0.0, {"lob": {"distance": 10, "radius": 5, "damage": 120}})]
    assert HK.timeline([{"lob": {"min_distance": 3, "max_distance": 14, "hold_time": 1.0}}]) == [
        (0.0, {"lob": {"min_distance": 3, "max_distance": 14, "hold_time": 1.0}})]
    for bad in (
        [{"lob": "rock"}],
        [{"lob": {"forward": 5}}],
        [{"lob": {"distance": True}}],
        [{"lob": {"radius": False}}],
        [{"lob": {"damage": True}}],
        [{"lob": {"distance": 0.5}}],
        [{"lob": {"distance": 31}}],
        [{"lob": {"radius": 0.4}}],
        [{"lob": {"radius": 31}}],
        [{"lob": {"damage": -1}}],
        [{"lob": {"damage": 5001}}],
        [{"lob": {"min_distance": 3}}],
        [{"lob": {"max_distance": 14}}],
        [{"lob": {"min_distance": 10, "max_distance": 10}}],
        [{"lob": {"min_distance": 12, "max_distance": 6}}],
        [{"lob": {"distance": 8, "min_distance": 3, "max_distance": 14}}],
        [{"lob": {"hold_time": 1.0}}],
        [{"lob": {"min_distance": 3, "max_distance": 14, "hold_time": 0.05}}],
        [{"lob": {"min_distance": 3, "max_distance": 14, "hold_time": 11}}],
        [{"lob": {"min_distance": 0.5, "max_distance": 14}}],
        [{"lob": {"min_distance": 3, "max_distance": 31}}],
    ):
        with pytest.raises(HK.KitError):
            HK.timeline(bad)


def test_beam_step_validation_and_range_rejection():
    from rsmm.engine import hero_kit as HK
    assert HK.timeline([{"beam": {}}]) == [(0.0, {"beam": {}})]
    assert HK.timeline([
        {"beam": {"range": 12, "width": 2.0, "damage": 35, "duration": 1.5, "tick": 0.25},
         "forward": 0.5}
    ]) == [(0.0, {"beam": {"range": 12, "width": 2.0, "damage": 35, "duration": 1.5, "tick": 0.25},
                  "forward": 0.5})]
    for bad in (
        [{"beam": "ice"}],
        [{"beam": {"radius": 3}}],
        [{"beam": {"range": True}}],
        [{"beam": {"width": False}}],
        [{"beam": {"damage": True}}],
        [{"beam": {"duration": False}}],
        [{"beam": {"tick": True}}],
        [{"beam": {"range": 0.5}}],
        [{"beam": {"range": 51}}],
        [{"beam": {"width": 0.1}}],
        [{"beam": {"width": 11}}],
        [{"beam": {"damage": -1}}],
        [{"beam": {"damage": 5001}}],
        [{"beam": {"duration": 0.01}}],
        [{"beam": {"duration": 31}}],
        [{"beam": {"tick": 0.01}}],
        [{"beam": {"tick": 6}}],
        [{"beam": {}, "forward": True}],
        [{"beam": {}, "forward": -31}],
        [{"beam": {}, "forward": 31}],
    ):
        with pytest.raises(HK.KitError):
            HK.timeline(bad)


def test_target_attack_step_validation_and_range_rejection():
    from rsmm.engine import hero_kit as HK
    assert HK.timeline([{"target_attack": {}}]) == [(0.0, {"target_attack": {}})]
    assert HK.timeline([{"target_attack": {"range": 12, "damage": 150}}]) == [
        (0.0, {"target_attack": {"range": 12, "damage": 150}})]
    assert HK.timeline([{"target_attack": {
        "range": 12, "damage": 150, "chain": 3,
        "chain_range": 8, "chain_delay": 0.2, "chain_damage": 80,
    }}]) == [(0.0, {"target_attack": {
        "range": 12, "damage": 150, "chain": 3,
        "chain_range": 8, "chain_delay": 0.2, "chain_damage": 80,
    }})]
    for bad in (
        [{"target_attack": "bolt"}],
        [{"target_attack": {"radius": 5}}],
        [{"target_attack": {"range": 10}, "forward": 2}],
        [{"target_attack": {"range": True}}],
        [{"target_attack": {"damage": False}}],
        [{"target_attack": {"range": 0.4}}],
        [{"target_attack": {"range": 30.1}}],
        [{"target_attack": {"damage": -1}}],
        [{"target_attack": {"damage": 5001}}],
        [{"target_attack": {"chain": True}}],
        [{"target_attack": {"chain": 1.5}}],
        [{"target_attack": {"chain": -1}}],
        [{"target_attack": {"chain": 21}}],
        [{"target_attack": {"chain_range": 8}}],
        [{"target_attack": {"chain": 0, "chain_delay": 0.2}}],
        [{"target_attack": {"chain": 2, "chain_range": 0.4}}],
        [{"target_attack": {"chain": 2, "chain_range": 31}}],
        [{"target_attack": {"chain": 2, "chain_delay": -0.1}}],
        [{"target_attack": {"chain": 2, "chain_delay": 5.1}}],
        [{"target_attack": {"chain": 2, "chain_damage": -1}}],
        [{"target_attack": {"chain": 2, "chain_damage": 5001}}],
    ):
        with pytest.raises(HK.KitError):
            HK.timeline(bad)


@needs_corpus
@needs_install
def test_hero_talents_are_rebuilt_from_generated_parts(tmp_path):
    """`talents`: a slot's base logic cut, a generated stat and an action that
    fires on a game event only while the talent is owned; `materials` repaints
    a material by name (Kintaro's boy is his "Alt Form" mesh, not `albedo`'s)."""
    from rsmm.engine import entity_graph as EG
    (tmp_path / "boy.png").write_bytes(_tiny_png())
    files = heros.emit("m", ContentDef(kind="hero", id="Jack", fields={
        "base": "Kintaro",
        "materials": {"M_Kintaro": {"albedo": "boy.png"}},
        "talents": {
            "Passive Move Speed": {
                "name": "Light Feet", "description": "• Gain &+{0}%~ #MOVE SPEED@",
                "add_stats": [{"stat": "Move Speed Ratio", "values": [0.1, 0.1, 0.1, 0.1]}]},
            "Dash Attack": {"actions": [{"on": "dash", "steps": [{"hit": {"radius": 3}}]}]},
        }}), tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Jack.entity.ot.EntitySettingsResource.gen")
    names = {c.name for c in EG.parse(main.read_bytes(), "Hero_Jack").components}
    assert {"Skill Passive Move Speed Rebuilt", "Skill Dash Attack Rebuilt",
            "Skill Dash Attack Action 1"} <= names
    assert any(n.startswith("Kit Talent 1") for n in names)
    default = next(p for p in files if p.name.startswith("Hero_Jack_Default.entity.ot"))
    assert b"M_Jack_Mat1.mat.ot" in default.read_bytes()
    with pytest.raises(ContentError, match="not a material"):
        heros.emit("m", ContentDef(kind="hero", id="Jack", fields={
            "base": "Kintaro", "materials": {"M_Nope": {"albedo": "boy.png"}}}),
            tmp_path / "assets2")
    with pytest.raises(ContentError, match="on = "):
        heros.emit("m", ContentDef(kind="hero", id="Jack", fields={
            "base": "Kintaro", "talents": {"Dash Attack": {
                "actions": [{"on": "nope", "steps": [{"heal": 1}]}]}}}),
            tmp_path / "assets3")


@needs_corpus
@needs_install
def test_kit_talent_hooks_sit_beside_the_slots(tmp_path):
    """`talents` hangs timelines on talents' own events while the slots stay
    free for the buttons (Jack: both on Beowulf)."""
    from rsmm.engine import ability_edit as AE
    from rsmm.engine import corpus
    from rsmm.engine import hero_kit as HK
    beo = "EntitySettings/Heroes/Hero_Beowulf/Hero_Beowulf.entity.ot.EntitySettingsResource.gen"
    kit = {"defense": {"when": "Event Defensive Ability Attack Active",
                       "steps": [{"hit": {"radius": 3}}]},
           "talents": [{"when": "Event Skill Dash Attack Active",
                        "steps": [{"hit": {"radius": 3}}]},
                       {"when": "Event Skill Trait AOE Active", "steps": [{"heal": 40}]}]}
    steps = HK.expand(kit, corpus.read(beo), "Hero_Beowulf")
    AE.apply({"Hero_Beowulf": corpus.read(beo)}, steps, main="Hero_Beowulf", seed="t")
    names = " ".join(v for s in steps for v in (s.get("rename") or {}).values())
    for part in ("Kit Defense", "Kit Talent 1", "Kit Talent 2 Heal"):
        assert part in names, part
    with pytest.raises(HK.KitError, match="when is required"):
        HK.expand({"talents": [{"steps": [{"heal": 1}]}]}, corpus.read(beo), "Hero_Beowulf")


@needs_corpus
@needs_install
def test_a_projectile_that_reads_its_hero_fires_as_a_copy_reading_this_hero(tmp_path):
    """Return (Kintaro's axe: rebounds and timeout from Kintaro) and refresh
    (the Snow Queen's shard: seeking from her) on a Scarlet clone: each fires
    as a copy of the hero's own whose reads aim at numbers in this hero."""
    from rsmm.engine import entity_graph as EG
    kit = {"power": {"steps": [{"fire": "Heroes/Hero_Kintaro/Hero_Kintaro_Thrown_Axe",
                                "reads": {"Max Rebound": 4}}]},
           "special": {"steps": [{"fire": "Heroes/Hero_Snow_Queen/Hero_Snow_Queen_Projectile",
                                  "reads": {"Skill Seeking Available": True}}]}}
    heros.emit("m", ContentDef(kind="hero", id="Howler", fields={"base": "Red", "kit": kit}),
               tmp_path)
    copies = sorted(tmp_path.rglob("Hero_Howler_Kit*.EntitySettingsResource.gen"))
    assert [p.name.split(".")[0] for p in copies] == ["Hero_Howler_Kit1", "Hero_Howler_Kit2"]
    main = next(tmp_path.rglob("Hero_Howler.entity.ot.EntitySettingsResource.gen"))
    hero = {c.guid: c.name for c in EG.parse(main.read_bytes()).components}
    for p in copies:
        reads = [c for c in EG.parse(p.read_bytes()).components
                 if c.cls == "oCEntityCpntGetValueSettings" and c.name.startswith("Owner ")]
        assert reads
        for c in reads:
            assert "Heroes\\Hero_Red\\Hero_Howler.entity.ot" in c.literals, c.name
            assert hero.get(c.refs[-1].guid, "").startswith("Kit Copy"), c.name
    # Preloaded by every skin's cache (the hero's main entity has none of its own).
    caches = [p.read_text(errors="replace")
              for p in tmp_path.rglob("Hero_Howler_*.UsedRscCache.ot")]
    assert caches and all("Hero_Howler_Kit1.entity.ot" in t for t in caches)


@needs_corpus
@needs_install
def test_a_frame_hero_holds_no_other_heros_parts(tmp_path):
    """`frame`: main and FX written from scratch on the shared base; every
    herodef talent row reaches one of its own controllers."""
    import re

    from rsmm.engine import entity_components as EC
    from rsmm.engine import entity_graph as EG
    files = heros.emit("m", ContentDef(kind="hero", id="Self", fields={
        "base": "Kintaro", "frame": {
            "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot"}}),
        tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Self.entity.ot.EntitySettingsResource.gen")
    raw = main.read_bytes()
    assert EC.parents(raw) == ["Heroes\\Hero_Kintaro\\Hero_Self_FX.entity.ot"]
    assert set(re.findall(rb"\] (Hero_[A-Za-z_0-9]+)\\", raw)) <= {
        b"Hero_Common", b"Hero_Common_Update5", b"Hero_Self"}
    g = EG.parse(raw, "Hero_Self")
    assert {c.override.path.split("] ", 1)[1].split("\\")[0]
            for c in g.components if c.override} <= {"Hero_Common", "Character_Common"}
    herodef = next(p for p in files if p.name.startswith("Self.herodef.ot")).read_bytes()
    ctls = [c for c in g.components if c.name.startswith("Skill Controller ")]
    assert len(ctls) == 22 and all(c.guid in herodef for c in ctls)
    with pytest.raises(ContentError, match="from scratch"):
        heros.emit("m", ContentDef(kind="hero", id="Self", fields={
            "base": "Kintaro", "frame": True, "kit": {"dash": "none"}}), tmp_path / "a2")


def _card_hero(tmp_path, text, edits, name="a"):
    frame = {"rig": "Hero_Sun_Wukong", "mesh": "Characters\\Heroes\\Wukong\\Wukong_GEO.fbx",
             "material": "Characters\\Heroes\\Wukong\\Textures\\M_Wukong.mat.ot",
             "talents": [{"name": "Defense Charge", "title": "Charge", "description": text}],
             "edits": edits}
    return heros.emit("m", ContentDef(kind="hero", id="Card", fields={"name": "Card",
                                                                      "frame": frame}),
                      tmp_path / name)


@needs_corpus
@needs_install
def test_a_frame_card_names_its_hero_and_has_a_slot_for_every_placeholder(tmp_path, capsys):
    """Beowulf's Shield Charge card says "{0} ... {1}%": {0} his name, {1} a
    number. A frame card copying that text needs both slots (#577);
    ``talent_text = "Hero_Name"`` is the frame hero's own name. A placeholder
    with no slot fails the build; a slot no placeholder shows is a warning."""
    number = {"talent_number": "Charge Damage", "talent": "Defense Charge",
              "values": [0.1, 0.2, 0.3, 0.4], "percent": True}
    files = _card_hero(tmp_path, "&{0}~ charges for &{1}~%",
                       [{"talent_text": "Hero_Name", "talent": "Defense Charge"}, number])
    main = next(p for p in files if p.name == "Hero_Card.entity.ot.EntitySettingsResource.gen")
    assert b"Hero_Card_Name" in main.read_bytes()
    with pytest.raises(ContentError, match=r"uses \{1\} but it has 1 slot"):
        _card_hero(tmp_path, "&{0}~ charges for &{1}~%", [number], "b")
    capsys.readouterr()
    _card_hero(tmp_path, "Charges.", [number], "c")
    assert "{0} are not in its text" in capsys.readouterr().err


@needs_corpus
@needs_install
def test_an_own_entity_reading_its_donor_hero_is_named(tmp_path, capsys):
    """Beowulf's Shockwave copied as an entity of a frame hero's own reads its
    damage multiplier from Hero_Beowulf, which is not its owner, so it reads
    nothing and dealt no damage (#577). The build names each such read."""
    frame = {"rig": "Hero_Sun_Wukong", "mesh": "Characters\\Heroes\\Wukong\\Wukong_GEO.fbx",
             "material": "Characters\\Heroes\\Wukong\\Textures\\M_Wukong.mat.ot",
             "talents": [{"name": "Attack One", "title": "One"}],
             "entities": {"Wave": {"from": "Heroes/Hero_Beowulf/Hero_Beowulf_Shockwave"}}}
    heros.emit("m", ContentDef(kind="hero", id="Wave", fields={"name": "Wave", "frame": frame}),
               tmp_path / "assets")
    err = capsys.readouterr().err
    assert "Owner Damage Multiplier Get Value Store reads" in err
    assert "owner_read" in err


def _puss(tmp_path, abilities, weapon="Romeo"):
    """The Puss in Boots mod's shape (built with the editor only, 2026-11-21):
    Wukong rig, a lent hand weapon, lent buttons."""
    frame = {"rig": "Hero_Sun_Wukong", "mesh": "Characters\\Heroes\\Wukong\\Wukong_GEO.fbx",
             "material": "Characters\\Heroes\\Wukong\\Textures\\M_Wukong.mat.ot",
             "talents": [{"name": "Attack One", "title": "One"}],
             "abilities": {s: {"template": t, "cooldown": 5} for s, t in abilities.items()}}
    if weapon:
        frame["weapon"] = {"from": weapon}
    return heros.emit("m", ContentDef(kind="hero", id="Puss", fields={"name": "Puss",
                                                                      "frame": frame}),
                      tmp_path / "assets")


@needs_corpus
@needs_install
def test_the_puss_in_boots_hero_builds(tmp_path):
    """It failed twice over: Romeo's weapon links his body by label with a null
    GUID, and Romeo's lent attack drops his Kick, leaving an inert copy of a
    combo step that the wiring check called an orphan."""
    files = _puss(tmp_path, {"attack": "Romeo: Basic Attack", "power": "Red: Primary",
                             "special": "Beowulf: Secondary", "defense": "Aladdin: Defensive"})
    assert any(p.name == "Hero_Puss.entity.ot.EntitySettingsResource.gen" for p in files)


@needs_corpus
@needs_install
def test_a_frame_hero_carries_beowulfs_shield(tmp_path):
    """``weapon.parts`` adds Beowulf's shield on the back (#577); the build's
    wiring check passes it, and nothing links Hero_Beowulf. An unknown part
    fails with the donor's choices."""
    import re
    frame = {"rig": "Hero_Sun_Wukong", "mesh": "Characters\\Heroes\\Wukong\\Wukong_GEO.fbx",
             "material": "Characters\\Heroes\\Wukong\\Textures\\M_Wukong.mat.ot",
             "talents": [{"name": "Attack One", "title": "One"}],
             "weapon": {"from": "Beowulf", "parts": ["Weapon Shield Back Mesh"]}}
    files = heros.emit("m", ContentDef(kind="hero", id="Shield", fields={"name": "Shield",
                                                                         "frame": frame}),
                       tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Shield.entity.ot.EntitySettingsResource.gen")
    raw = main.read_bytes()
    assert b"Weapon Shield Back Mesh Material Value" in raw
    assert not re.findall(rb"\] Hero_Beowulf\\", raw)
    frame["weapon"] = {"from": "Beowulf", "parts": ["Shield"]}
    with pytest.raises(ContentError, match="Weapon Shield Back Mesh"):
        heros.emit("m", ContentDef(kind="hero", id="Shield", fields={"name": "Shield",
                                                                     "frame": frame}),
                   tmp_path / "a2")


@needs_corpus
@needs_install
@pytest.mark.slow
@pytest.mark.parametrize("abilities", [
    {"trait": "Carmilla: Trait"},                 # a label-only (null GUID) link
    {"trait": "Kintaro: Trait"},                  # a number read as a node's owner
    {"trait": "SunWukong: Trait"},
    {"ultimate": "Kintaro: Ultimate Power 2"},    # #768 = 0x300, one spawn entry
    {"ultimate": "Red: Alt Ultimate Power 2"},    # the inert step, spelled as data
    {"attack": "Romeo: Basic Attack",             # a copy the scan could not place
     "ultimate": "Romeo: Ultimate Power 2"},
], ids=lambda a: " + ".join(a.values()))
def test_every_offered_template_builds(tmp_path, abilities):
    """The templates the editor offered that failed the build (audit 2026-11-21:
    every option swept through herobuilder.build_check)."""
    _puss(tmp_path, {"attack": "Romeo: Basic Attack", **abilities}, weapon=None)


@needs_corpus
@needs_install
def test_a_hero_with_no_base_copies_no_hero(tmp_path):
    """`frame` without `base`: entities, buttons and roster record written from
    data; the rig lends assets only (no hero entity file is written but its own)."""
    import re

    from rsmm.engine import herodef_frame as HDF
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "name": "Solo", "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "talents": [{"name": "Attack One", "title": "One"}],
            "abilities": {"power": {
                "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
                "duration": 0.9, "hits": [{"at": 0.3}]}}}}), tmp_path / "assets")
    entities = [p for p in files if p.name.endswith(".EntitySettingsResource.gen")]
    assert sorted(p.name.split(".")[0] for p in entities) == [
        "Hero_Solo", "Hero_Solo_Default", "Hero_Solo_Default_LowRes", "Hero_Solo_FX"]
    main = next(p for p in entities if p.name.startswith("Hero_Solo.entity")).read_bytes()
    assert set(re.findall(rb"\] (Hero_[A-Za-z_0-9]+)\\", main)) <= {
        b"Hero_Common", b"Hero_Common_Update5", b"Hero_Solo"}
    h = HDF.decode(next(p for p in files if p.name.startswith("Solo.herodef.ot")).read_bytes())
    rows = [d for c, d in h.objects if c == HDF.SKILL]
    assert rows[0]["name"] == "Skill Controller Attack One" and rows[0]["controller"] in main
    assert [r["name"] for r in rows if r["tail"][5] == 1] == [
        "Skill Controller Ultimate 2 Upgrade 2"]
    assert h.root["new_hero"] == ("", "")             # unlocked: no "new hero" picture


@needs_corpus
@needs_install
def test_a_scratch_hero_links_original_parts_not_override_records(tmp_path):
    """Every link and override a from-scratch hero writes names a shared
    part's ORIGINAL GUID. A link to an override record's own GUID never
    resolves: talents linked to Hero_Common_Update5's Hero Controller record
    found no hero, joined no offer pool, and every pick window closed empty
    (Jack, playtest 2026-11-08)."""
    from rsmm.engine import corpus
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "talents": [{"name": "Attack One", "starter": True}, {"name": "Power Two"}]}}),
        tmp_path / "assets")
    records = set()
    for scope in ("Hero_Common", "Hero_Common_Update5"):
        ef = EntityFile(corpus.read(f"EntitySettings/Heroes/Hero_Common/{scope}.entity.ot"
                                    ".EntitySettingsResource.gen"), scope)
        records |= {c.guid for c in ef.graph().components if c.override is not None}
    hc = EntityFile(corpus.read("EntitySettings/Heroes/Hero_Common/Hero_Common.entity.ot"
                                ".EntitySettingsResource.gen"), "Hero_Common")
    original = hc.component("Hero Controller").guid
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    raw = main.read_bytes()
    assert not [g.hex() for g in records if g in raw]
    ef = EntityFile(raw, "Hero_Solo")
    for name in ("Skill Controller Attack One", "Skill Controller Power Two"):
        c = ef.component(name)
        f = next(f for f in EF.fields(c) if f.name == "ref_2")
        assert original in c.body[f.offset:f.offset + f.size]


def _png(path, rgba=(200, 40, 40, 255), size=8):
    import struct
    import zlib
    row = b"\x00" + bytes(rgba) * size
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"
                     + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(row * size)) + chunk(b"IEND", b""))


@needs_corpus
@needs_install
def test_a_scratch_heros_effects_are_written_not_borrowed(tmp_path):
    """`frame.effects`: an effect written from its layers (the layer's texture
    in a material of the hero's own), named `fx:<name>` by a hit and by a
    projectile's trail; it decodes as the effect it describes and is preloaded
    with the hero."""
    from rsmm.engine import vfx_codec as V
    mod = tmp_path / "mod"
    _png(mod / "art" / "leaf.png")
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "effects": {"Leaves": {"layers": [
                {"texture": "art/leaf.png", "burst": 12, "lifetime": [0.4, 0.8],
                 "size": [0.5, 0.9], "speed": 6, "colors": [[0.6, 1, 0.4, 1], [0.6, 1, 0.4, 0]]},
                {"material": "Materials\\Glow_Orange_01.mat.ot", "size": 3, "lifetime": 0.2}]}},
            "abilities": {"power": {
                "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
                "duration": 0.9, "hits": [{"at": 0.3, "fx": "fx:Leaves"}]}},
            "projectiles": {"Bean": {"model": "art/bean.glb", "trail": "fx:Leaves"}}}}),
        mod / "assets") if (mod / "art" / "bean.glb").exists() else None
    if files is None:                 # no glb at hand: the effect and the hit alone
        files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
            "frame": {
                "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
                "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
                "effects": {"Leaves": {"layers": [
                    {"texture": "art/leaf.png", "burst": 12, "lifetime": [0.4, 0.8],
                     "speed": 6, "colors": [[0.6, 1, 0.4, 1], [0.6, 1, 0.4, 0]]},
                    {"material": "Materials\\Glow_Orange_01.mat.ot", "size": 3}]}},
                "abilities": {"power": {
                    "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
                    "duration": 0.9, "hits": [{"at": 0.3, "fx": "fx:Leaves"}]}}}}),
            mod / "assets")
    names = {p.name for p in files}
    assert "Hero_Solo_Leaves.vfx.ot.ScheduledVfxSettings.gen" in names
    assert "Hero_Solo_Leaves_1.mat.ot.Material.gen" in names
    assert "Hero_Solo_Leaves_1.png.Texture.dxt" in names
    vfx = next(p for p in files if p.name == "Hero_Solo_Leaves.vfx.ot.ScheduledVfxSettings.gen")
    raw = vfx.read_bytes()
    v = V.decode(raw)
    assert V.encode(v) == raw
    mats = [o.fields["material"] for o in v.objects
            if o.cls == "oI3dBillboardParticleRendererSettings"]
    assert mats == ["Materials\\Hero_Solo_Leaves_1.mat.ot", "Materials\\Glow_Orange_01.mat.ot"]
    main = next(p for p in files
                if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen").read_bytes()
    assert b"Settings\\FX\\Common_FX\\Hero_Solo_Leaves.vfx.ot" in main
    cache = next(p for p in files if p.name == "Solo.herodef.UsedRscCache.ot")
    text = cache.read_text(encoding="utf-8", errors="replace")
    assert "FX|Settings\\FX\\Common_FX\\Hero_Solo_Leaves.vfx.ot|oCScheduledVfxSettings" in text
    assert "FX|Materials\\Glow_Orange_01.mat.ot|oCMaterial" in text


@needs_corpus
@needs_install
def test_blood_wolf_special_howl_animation_walk_and_audio(tmp_path):
    """Blood Wolf special:
    - Alt Secondary Ability Controller does not disable movement (value_9 = false, value_10 = false)
    - Controller points directly to State Wolf Secondary Ability (starts 8s cooldown on exit)
    - Clip plays Wolf Secondary Howl Anim (cloned from Wolf Defensive Howl, on Top Move Anim player)
    - Clip has ref_11 cleared so it cannot re-activate State Wolf Secondary Ability on loop
    - Cinebloc 0 is unlinked so no moon/trails VFX play
    - State Wolf Secondary Ability.while_active enables upper/lower split, audio, and anim clip
    """
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph_edit as EE

    abilities = [
        {"set": "Alt Secondary Ability Controller.value_9", "value": False},
        {"set": "Alt Secondary Ability Controller.value_10", "value": False},
        {"link": "Alt Secondary Ability Controller.ref_2",
         "to": "State Wolf Secondary Ability"},
        {"clone": ["Wolf Defensive Ability Anim Default"],
         "rename": {"Wolf Defensive Ability Anim Default": "Wolf Secondary Howl Anim"}},
        {"link": "Wolf Secondary Howl Anim.cinebloc[0]", "to": ""},
        {"link": "Wolf Secondary Ability Default Clip.ref_3", "to": "Wolf Secondary Howl Anim"},
        {"link": "Wolf Secondary Ability Default Clip.ref_11", "to": ""},
        {"add_link": "State Wolf Secondary Ability.while_active",
         "from": "Heroes/Hero_Common/Hero_Alt_Form_Common",
         "to": "State Anim Split Alt Form Enable"},
        {"add_link": "State Wolf Secondary Ability.while_active",
         "to": "Wolf Defensive Ability Anim Default FMod Event"},
        {"add_link": "State Wolf Secondary Ability.while_active",
         "to": "Wolf Secondary Ability Default Clip"},
    ]
    kit = {
        "pets": {
            "entity": "Enemies/Wolves/Standard_Wolf_Dire",
            "button": "special",
            "when": "State Wolf Secondary Ability",
            "spawn": "button",
            "hold": 1.0,
        }
    }
    files = _emit(tmp_path, id="BloodWolfTest", base="Red", abilities=abilities, kit=kit)
    main = next(p for p in files
                if p.name == "Hero_BloodWolfTest.entity.ot.EntitySettingsResource.gen")
    ef = EE.EntityFile(main.read_bytes(), "Hero_BloodWolfTest")

    # 1. Controller settings
    c_ctrl = ef.component("Alt Secondary Ability Controller")
    assert next(f.text for f in EF.fields(c_ctrl) if f.name == "value_9") == "bool False"
    assert next(f.text for f in EF.fields(c_ctrl) if f.name == "value_10") == "bool False"
    assert next(f.text for f in EF.fields(c_ctrl) if f.name == "value_4") == "f32 8"
    f_ref2 = next(f.text for f in EF.fields(c_ctrl) if f.name == "ref_2")
    assert "State Wolf Secondary Ability" in f_ref2

    # 2. Clip wiring
    c_clip = ef.component("Wolf Secondary Ability Default Clip")
    f_ref3 = next(f.text for f in EF.fields(c_clip) if f.name == "ref_3")
    f_ref11 = next(f.text for f in EF.fields(c_clip) if f.name == "ref_11")
    assert "Wolf Secondary Howl Anim" in f_ref3
    assert f_ref11 == "(none)"

    # 3. Howl animatic (upper body player, unlinked cinebloc 0)
    c_anim = ef.component("Wolf Secondary Howl Anim")
    f_anim_ref2 = next(f.text for f in EF.fields(c_anim) if f.name == "ref_2")
    assert "Top Move Anim Alt Form Player" in f_anim_ref2
    _cls, b0 = ef._cinebloc("Wolf Secondary Howl Anim", 0)
    a, _ = ef._only_picker(b0, "cinebloc 0")
    assert ef.objects[b0][a + 8:a + 24] == bytes(16)

    # 4. State while_active (walking split + howl audio + howl anim clip)
    c_state = ef.component("State Wolf Secondary Ability")
    f_while = next((f.text or [i.text for i in f.items])
                   for f in EF.fields(c_state) if f.name == "while_active")
    while_text = " ".join(f_while) if isinstance(f_while, list) else f_while
    assert "State Anim Split Alt Form Enable" in while_text
    assert "Wolf Defensive Ability Anim Default FMod Event" in while_text
    assert "Wolf Secondary Ability Default Clip" in while_text

    # 5. Kit pets hold timer (holds State Wolf Secondary Ability for 1.0s animation duration)
    c_tm = ef.component("Kit Pet Order Timer")
    assert next(f.text for f in EF.fields(c_tm) if f.name == "duration") == "f32 1"


@needs_corpus
@needs_install
def test_a_scratch_heros_ui_art_is_its_own(tmp_path):
    """Portrait, book portraits, new-hero picture, skin icon, codex, HUD banner
    and talent/ultimate icons: a PNG in the mod is cooked as the hero's own
    picture, named in its herodef/entity and listed in its preload cache; an
    absent one keeps the rig's."""
    from rsmm.engine import herodef_frame as HDF
    mod = tmp_path / "mod"
    for n in ("portrait", "book", "new", "skin", "c1", "banner", "icon", "ult"):
        _png(mod / "art" / f"{n}.png")
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "portrait": "art/portrait.png", "book": {"standard": "art/book.png"},
            "new_hero": "art/new.png", "skin_icon": "art/skin.png", "codex": ["art/c1.png"],
            "banner": "art/banner.png",
            "talents": [{"name": "Attack One", "icon": "art/icon.png"}],
            "ultimates": {"Ultimate Power 1": {"title": "U", "icon": "art/ult.png"}}}}),
        mod / "assets")
    ui = sorted(p.name for p in files if p.name.endswith(".png.Texture.dxt"))
    assert ui == sorted(f"Hero_Solo_{n}.png.Texture.dxt" for n in (
        "Portrait", "Book_Standard", "NewHero", "Skin_Default", "Codex_1", "HUD_Banner",
        "Skill_Attack_One", "Skill_Ultimate_Power_1"))
    h = HDF.decode(next(p for p in files if p.name.startswith("Solo.herodef.ot")).read_bytes())
    r = h.root
    assert r["portrait"][1].endswith("\\Hero_Solo_Portrait.png")
    assert r["book_standard"][1].endswith("\\Hero_Solo_Book_Standard.png")
    assert "Kintaro" in r["book_active"][1]                     # not given: the rig's
    assert all(c[1].endswith("\\Hero_Solo_Codex_1.png") for c in r["codex"])
    main = next(p for p in files
                if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen").read_bytes()
    for n in ("Portrait", "HUD_Banner", "Skill_Attack_One", "Skill_Ultimate_Power_1"):
        assert f"Hero_Solo_{n}.png".encode() in main
    cache = next(p for p in files if p.name == "Solo.herodef.UsedRscCache.ot")
    text = cache.read_text(encoding="utf-8", errors="replace")
    assert all(f"Hero_Solo_{n}.png|oCTexture" in text for n in ("Portrait", "Codex_1",
                                                                 "Skill_Attack_One"))


@needs_corpus
@needs_install
@pytest.mark.parametrize("frame", [True, False], ids=["frame", "clone"])
def test_hero_talents_pass_when_to_add_stat(tmp_path, frame):
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import talent_add_stat as TA

    stat = {"stat": "Crit chance basic", "values": 0.1, "when": {"during": "POWER"}}
    if frame:
        fields = {"frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "abilities": {"power": {
                "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
                "duration": 0.9, "hits": [{"at": 0.3}]}},
            "talents": [{"name": "Power Edge", "description": "• +{0}", "add_stats": [stat]}]}}
    else:
        fields = {"base": "Kintaro", "talents": {"Passive Move Speed": {"add_stats": [stat]}}}
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields=fields), tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    graph = EG.parse(main.read_bytes(), "Hero_Solo")
    selector = next(c for c in graph.components
                    if c.name.endswith(" During POWER Condition Selector"))
    assert selector.refs[0].guid == TA.ability_state(graph, "POWER").guid


@needs_corpus
@needs_install
def test_a_scratch_heros_talents_take_effects(tmp_path):
    """A from-scratch talent takes a rarity stat (card {0}) and an action
    (area hits each time its event fires while owned)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "talents": [
                {"name": "Attack Edge", "description": "• +{0}",
                 "add_stats": [{"stat": "Crit chance basic", "values": [0.1, 0.1, 0.1, 0.1]}]},
                {"name": "Dash Burst",
                 "actions": [{"on": "dash", "hits": [{"at": 0.2, "radius": 3}]}]}]}}),
        tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    g = {c.name: c for c in EG.parse(main.read_bytes(), "Hero_Solo").components}
    fmt = g["Skill String Desc Attack Edge"]
    assert sum(1 for f in EF.fields(fmt) if f.name.startswith("obj_")) == 1
    action = g["Skill Dash Burst Action 1"]
    acts = next(f.text for f in EF.fields(action) if f.name == "activates")
    assert "Dash Burst Action 1 Hit 1 Timer" in acts
    owned = next(f.text for f in EF.fields(g["Skill Dash Burst"]) if f.name == "while_active")
    assert "Listener" in owned
    # the trigger is a one-frame event: a state that STAYS on is switched on
    # once and never re-enters, so the action fired once per run
    assert action.is_event and not g["Skill Dash Burst"].is_event


@needs_corpus
@needs_install
def test_a_scratch_heros_quest_and_proc_talents(tmp_path):
    """`quest`: Red's counter on the talent, counted by the power's kills while
    the quest is open, its reward on the complete state; `proc`: hits fired by
    the power's hits at most once every cooldown; `bleed` overrides the Bleed
    record so its kills are heard (#627)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "abilities": {"power": {
                "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
                "duration": 0.9, "hits": [{"at": 0.3}]}},
            "talents": [
                {"name": "Power Hunger", "description": "• +{0}",
                 "quest": {"count": "kill", "by": ["power", "bleed"], "times": 12, "reward": {
                     "add_stats": [{"stat": "Max health", "values": 0.1}]}}},
                {"name": "Power Echo",
                 "proc": {"on": "hit", "by": "power", "cooldown": 3, "when": {"chance": 0.4},
                          "hits": [{"at": 0.1, "radius": 2}]}},
                {"name": "Third Blow",
                 "proc": {"on": "hit", "by": "power", "when": {"every": 3},
                          "hits": [{"at": 0.1, "radius": 2}]}},
                {"name": "Crowd", "description": "• +{0}",
                 "add_stats": [{"stat": "Attack power", "values": 0.2,
                                "when": {"near": {"enemies": 3, "radius": 5}}}]}]}}),
        tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    g = {c.name: c for c in EG.parse(main.read_bytes(), "Hero_Solo").components}

    def field(part, name):
        return next(f.text for f in EF.fields(g[part]) if f.name == name)
    counter = "Power Hunger Quest Counter"
    assert field(counter, "value_5").startswith("int 12")
    assert "State Power Hunger Quest Complete" in field(counter, "ref_3")
    up = bytes.fromhex(field(counter, "bytes_6"))[4:39].decode()
    assert up.startswith("RSMM_Q_") and up.endswith("_INC")
    assert up in field("Power Hunger Quest Inc Sender", "event")
    assert counter in field("Skill Controller Power Hunger", "value_7")
    assert counter in field("Skill Power Hunger", "while_active")
    # the reward hangs off the complete state, not the owned one
    done = field("State Power Hunger Quest Complete", "while_active")
    assert "Modifier" in done and "Modifier" not in field("Skill Power Hunger", "while_active")
    # the power's kills and Bleed's kills both reach the quest's gate
    assert "Bleed Damage" in g and g["Bleed Damage"].override
    hears = "Event On Power Hunger Quest Kill"
    assert "Power Hunger Quest Count Tester" in field(hears, "activates")
    for rec in ("Bleed Damage", "Power Ability Hit 1 Damage"):
        hub = field(rec, "ref_33").rsplit("\\", 1)[-1]
        assert hears in field(hub, "activates")
    # the proc: the power's hits roll its chance, a pass fires its cooldown
    # gate, which fires its hits
    assert "Power Echo Proc Hit 1 Timer" in field("Skill Power Echo Proc", "activates")
    hub = field("Power Ability Hit 1 Damage", "ref_32").rsplit("\\", 1)[-1]
    assert "Event On Power Echo Proc Hit" in field(hub, "activates")
    assert "Skill Power Echo Proc Chance Tester" in field("Event On Power Echo Proc Hit",
                                                          "activates")
    assert field("Skill Power Echo Proc Chance Random", "chance").startswith("f32 0.4")
    assert "Skill Power Echo Proc Cooldown Tester" in field(
        "Skill Power Echo Proc Chance Random", "on_true")
    # `when.near`: the bonus reads a state an enemy count holds on
    cond = next(n for n in g if n.startswith("Skill Crowd Added")
                and n.endswith("Near 3 In 5m Condition Selector"))
    assert "Enemies Near" in field(cond, "entries")
    # the proc's own hits count as no ability's, so they don't fire it again
    own_hit = field("Power Echo Proc Hit 1 Damage", "ref_32").rsplit("\\", 1)[-1]
    assert "Event On Power Echo Proc Hit" not in field(own_hit, "activates")
    # every = 3: the power's hits count on a wrapping counter the talent holds,
    # which fires the proc each third time
    assert "Skill Third Blow Proc Every Tester" in field("Event On Third Blow Proc Hit",
                                                         "activates")
    every = "Skill Third Blow Proc Every Counter"
    assert field(every, "value_5").startswith("int 3") and field(every, "mode") == "0"
    assert every in field("Skill Third Blow", "while_active")
    assert "Skill Third Blow Proc" in field("Event Skill Third Blow Proc Every", "activates")


def _heard_hero(tmp_path, abilities, by, hook_steps=None, on="hit"):
    """A hero whose proc, quest and hook all listen to ``by``: {file stem:
    {part name: part}} of its entities."""
    from rsmm.engine import entity_graph as EG
    shot = {"fire": "Heroes/Hero_Red/Hero_Red_Projectile_Spike"}
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "abilities": abilities,
        "hooks": [{"on": on, "by": by, "steps": hook_steps or [shot]}],
        "talents": [
            {"name": "Power Echo", "proc": {"on": on, "by": by,
                                            "hits": [{"at": 0.1, "radius": 2}]}},
            {"name": "Power Hunger", "quest": {"count": "kill", "by": by, "times": 3, "reward": {
                "add_stats": [{"stat": "Max health", "values": 0.1}]}}}]}}), tmp_path / "assets")
    out = {}
    for p in files:
        if p.name.endswith(".EntitySettingsResource.gen"):
            stem = p.name.split(".")[0]
            out[stem] = {c.name: c for c in EG.parse(p.read_bytes(), stem).components}
    return out


def _spawns(hero, spawner):
    return next(x for x in hero[spawner].literals if x.endswith(".entity.ot"))


_STEPS_CLIP = {"clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
               "duration": 0.9}


@needs_corpus
@needs_install
def test_a_lent_shot_that_tells_its_hits_keeps_every_value_set_on_it(tmp_path):
    """Romeo's spawner lists its stun value instead of the value naming the
    spawner. The copy that tells its hits has GUIDs of its own, so that value
    must move to it as well."""
    from rsmm.engine import entity_fields as EF
    ents = _heard_hero(tmp_path, {"ultimate": {"template": "Romeo: Ultimate 2"}}, "ultimate")
    hero = ents["Hero_Solo"]
    copy = _spawns(hero, "Ultimate Power 2 Projectile Spawner")
    parts = ents[copy.rsplit("\\", 1)[-1].split(".")[0]]
    for value, part in (("Damage Multiplier", "Damage Multiplier Default"),
                        ("Stun", "Stun Duration Value")):
        c = hero[f"Ultimate Power 2 Projectile {value} Spawner Value"]
        assert copy in c.literals
        # a part that overrides its parent's is named by the parent's GUID
        t = parts[part].override or parts[part]
        assert t.guid in {r.guid for r in c.refs}, EF.named(c, "target_value").text


@needs_corpus
@needs_install
@pytest.mark.parametrize("step, spawner", [
    ({"fire": "Heroes/Hero_Red/Hero_Red_Projectile_Spike"}, "Kit Talent 1 Shot 1"),
    ({"lob": {"distance": 5}}, "Kit Talent 1 Lob 1 Spawner"),
    ({"hit": {"radius": 4}}, "Kit Talent 1 Hit 1"),
    ({"zone": {"radius": 4}}, "Kit Talent 1 Zone 1"),
], ids=["fire", "lob", "hit", "zone"])
def test_what_a_button_spawns_is_heard_by_procs_quests_and_hooks(tmp_path, step, spawner):
    """A projectile's record is in its own file, so its hits and kills reach
    the hero as a named event of the button that fired it."""
    from rsmm.engine import entity_fields as EF
    ents = _heard_hero(tmp_path, {"power": {**_STEPS_CLIP, "steps": [step]}}, "power")
    hero = ents["Hero_Solo"]
    shot = ents[_spawns(hero, spawner).rsplit("\\", 1)[-1].removesuffix(".entity.ot")]
    for event, hears in (("HIT", ("Event On Power Echo Proc Hit", "Event On Hook 1 Hit")),
                         ("KILL", ("Event On Power Hunger Quest Kill",))):
        name = f"RSMM_SOLO_BUTTON_POWER_{event}"
        sender = f"Owner {name} Sender"
        assert EF.named(shot[sender], "event").text == name
        hooks = [c for c in shot.values() if c.cls.endswith("StateSettings")
                 and sender in EF.named(c, "activates").text]
        assert hooks
        assert EF.named(hero[f"{name} Event Listener"], "event").text == name
        for state in hears:
            assert state in EF.named(hero[f"Event On {name}"], "activates").text
    # the hook's own shot is no button's: the shipped one, telling no one
    assert _spawns(hero, "Kit Talent 2 Shot 1") == \
        "Heroes\\Hero_Red\\Hero_Red_Projectile_Spike.entity.ot"


@needs_corpus
@needs_install
@pytest.mark.parametrize("step, spawner", [
    ({"fire": "Heroes/Hero_Red/Hero_Red_Projectile_Spike"}, "Kit Talent 1 Shot 1"),
    ({"lob": {"distance": 5}}, "Kit Talent 1 Lob 1 Spawner"),
    ({"hit": {"radius": 4}}, "Kit Talent 1 Hit 1"),
    ({"zone": {"radius": 4}}, "Kit Talent 1 Zone 1"),
], ids=["fire", "lob", "hit", "zone"])
def test_what_a_button_spawns_tells_its_first_hit_once(tmp_path, step, spawner):
    """A projectile's record runs its own first-hit event on every landing
    (played 2026-12-12), so its report goes through a state that stays on."""
    from rsmm.engine import entity_fields as EF
    ents = _heard_hero(tmp_path, {"power": {**_STEPS_CLIP, "steps": [step]}}, "power",
                       on="first_hit")
    hero = ents["Hero_Solo"]
    shot = ents[_spawns(hero, spawner).rsplit("\\", 1)[-1].removesuffix(".entity.ot")]
    name = "RSMM_SOLO_BUTTON_POWER_FIRST_HIT"
    once = shot["Power First Hit Report Once"]
    assert not once.is_event
    states = [c for c in shot.values() if c.cls.endswith("StateSettings")]
    assert [c.name for c in states if f"Owner {name} Sender" in EF.named(c, "activates").text] \
        == [once.name]
    assert any(once.name in EF.named(c, "activates").text for c in states)
    for state in ("Event On Power Echo Proc First Hit", "Event On Hook 1 First Hit"):
        assert state in EF.named(hero[f"Event On {name}"], "activates").text


@needs_corpus
@needs_install
def test_a_buttons_own_hit_tells_its_first_hit(tmp_path):
    """The hero's own record says it itself, on the state its `outputs` or
    `gain_on` already put there."""
    from rsmm.engine import entity_fields as EF
    hero = _heard_hero(tmp_path, {"power": {**_STEPS_CLIP, "hits": [
        {"at": 0.3}, {"at": 0.5, "outputs": ["first_hit"]}]}}, "power",
        on="first_hit")["Hero_Solo"]
    for n, hub in ((1, "Event On Power Ability Hit 1 Damage First Hit"),
                   (2, "Event Power Ability Hit 2 First Hit")):
        assert hub in EF.named(hero[f"Power Ability Hit {n} Damage"], "ref_41").text
        for state in ("Event On Power Echo Proc First Hit", "Event On Hook 1 First Hit"):
            assert state in EF.named(hero[hub], "activates").text


@needs_corpus
@needs_install
def test_a_shot_with_an_empty_hit_slot_tells_its_hits_and_its_first_hit():
    """Both reports hear the same slot: the second keeps the first one's state."""
    from rsmm.engine import entity_check as CK
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_frame as HF
    from rsmm.engine import hit_report as HI
    from rsmm.engine import projectile_frame as PF
    from rsmm.engine.entity_graph_edit import EntityFile
    read = CK._corpus_reader
    ef = EntityFile(read("Heroes\\Hero_Red\\Hero_Red_Projectile_Spike.entity.ot"), "Spike")
    base = EntityFile(read(PF.BASE), "Projectile_Model")
    for part in ("Damage", "Splash Damage"):
        HF.fill_slot(ef, base, part)
        ef.set_ref(part, "ref_32", None)
    built = EntityFile(HI.write(ef.to_bytes(), "Shot", read, {
        "power": {"hit": "X_HIT", "first_hit": "X_FIRST"}}, by_ability=False), "Shot")
    for part in ("Damage", "Splash Damage"):
        assert "Event On Projectile Hit Report" in EF.named(built.component(part), "ref_32").text
    told = EF.named(built.component("Event On Projectile Hit Report"), "activates").text
    assert "Owner X_HIT Sender" in told and "Power First Hit Report Once" in told


def test_first_hit_is_a_buttons_not_bleeds():
    from rsmm.engine import talent_quest as TQ
    spec = {"count": "first_hit", "by": "power", "times": 3}
    assert TQ.parse_quest(spec, "q")["count"] == "first_hit"
    with pytest.raises(TQ.QuestError, match=r"q\.by: first_hit counts a button's hits"):
        TQ.parse_quest({**spec, "by": ["power", "bleed"]}, "q")


@needs_corpus
@needs_install
def test_a_lent_projectile_tells_the_button_it_counts_as(tmp_path):
    """Piper fires one projectile from her attack and her power; it reads which
    from a part, so each button's report tests that part as the shot lands."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.hero_ability import DAMAGE_TYPE
    ents = _heard_hero(tmp_path, {"attack": {"template": "Piper: Basic Attack"},
                                  "power": {"template": "Piper: Primary"}}, ["attack", "power"])
    hero = ents["Hero_Solo"]
    refs = {_spawns(hero, f"Attack Shoot Projectile Spawner 0{n}") for n in range(1, 6)}
    assert len(refs) == 1
    shot = ents[refs.pop().rsplit("\\", 1)[-1].removesuffix(".entity.ot")]
    for button in ("attack", "power"):
        for event, hook in (("hit", "Child Event On Impact Character"),
                            ("kill", "Event On Character Killed")):
            tester = f"{button.title()} {event.title()} Report Tester 1"
            assert tester in EF.named(shot[hook], "activates").text
            assert f"Owner RSMM_SOLO_BUTTON_{button.upper()}_{event.upper()} Sender" in \
                EF.named(shot[tester], "on_true").text
    # what it did before is kept beside the report
    assert "Character Kill Message Selector" in EF.named(
        shot["Event On Character Killed"], "activates").text

    from rsmm.engine import entity_check as CK
    from rsmm.engine import hit_report as HI
    from rsmm.engine.entity_graph_edit import EntityFile
    read = CK._corpus_reader
    raw = read("Heroes\\Hero_Piper\\Hero_Piper_Projectile.entity.ot")
    built = HI.write(raw, "Shot", read, {"power": {"hit": "X"}}, by_ability=True)
    ef = EntityFile(built, "Shot")
    tests = [bytes(o) for i, o in enumerate(ef.objects)
             if i and ef._class(i) == "oCEntityCpntIntTestSettings"]
    assert len(tests) == 1
    assert b"Modifier Type Selector" in tests[0] and tests[0].endswith(bytes(4))
    assert int(DAMAGE_TYPE["power"]).to_bytes(4, "little") in tests[0][-40:]


@needs_corpus
@needs_install
def test_buttons_that_share_a_silent_record_are_both_told(tmp_path):
    """Melusine's attack and power share a wisp whose records have no kill state:
    the one written for the first button serves the second."""
    from rsmm.engine import entity_fields as EF
    ents = _heard_hero(tmp_path, {"attack": {"template": "Melusine: Basic Attack"},
                                  "power": {"template": "Melusine: Primary"}},
                       ["attack", "power"])
    senders = {EF.named(c, "event").text for stem, parts in ents.items() if stem != "Hero_Solo"
               for n, c in parts.items() if n.startswith("Owner RSMM_SOLO_BUTTON_")}
    assert senders == {f"RSMM_SOLO_BUTTON_{b}_{e}" for b in ("ATTACK", "POWER")
                       for e in ("HIT", "KILL")}


@needs_corpus
@needs_install
@pytest.mark.parametrize("cleared, event", [("ref_33", "kill"), ("ref_32", "hit")])
def test_a_projectile_with_one_empty_slot_still_tells_both_events(cleared, event):
    """An edit can empty a shot's kill slot and leave its hit slot working. The
    quest on its kills must not wait for an event nothing sends."""
    from rsmm.engine import entity_check as CK
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_frame as HF
    from rsmm.engine import hit_report as HI
    from rsmm.engine import projectile_frame as PF
    from rsmm.engine.entity_graph_edit import EntityFile
    read = CK._corpus_reader
    ef = EntityFile(read("Heroes\\Hero_Red\\Hero_Red_Projectile_Spike.entity.ot"), "Spike")
    base = EntityFile(read(PF.BASE), "Projectile_Model")
    shots = ("Damage", "Splash Damage")
    for part in shots:
        HF.fill_slot(ef, base, part)
        ef.set_ref(part, cleared, None)
    reports = {"power": {"hit": "X_HIT", "kill": "X_KILL"}}
    built = EntityFile(HI.write(ef.to_bytes(), "Shot", read, reports, by_ability=False), "Shot")
    state = f"Event On Projectile {event.title()} Report"
    for part in shots:
        assert state in EF.named(built.component(part), cleared).text
    assert f"Owner X_{event.upper()} Sender" in EF.named(built.component(state), "activates").text
    # the hit on neutral things it flies through stays unheard
    assert not any(c.name == "Neutral Projectile Through Damage"
                   for c in built.graph().components)

    # with both slots empty nothing can send it, and the build says so
    other = {"ref_32": "ref_33", "ref_33": "ref_32"}[cleared]
    for part in shots:
        ef.set_ref(part, other, None)
    with pytest.raises(HI.HitReportError, match="power listens for its"):
        HI.write(ef.to_bytes(), "Shot", read, reports, by_ability=False)


@needs_corpus
@needs_install
@pytest.mark.parametrize("step", [
    {"beam": {"range": 8, "damage": 10}},
    {"target_attack": {"range": 8, "damage": 10}},
], ids=["beam", "target_attack"])
def test_a_hooks_own_damage_never_sets_it_off_again(tmp_path, step):
    """The hero's own records a hook's steps write count as no ability (-1), so
    a hook on every button's hits does not hear them."""
    from rsmm.engine import entity_fields as EF
    hero = _heard_hero(tmp_path, {"power": {**_STEPS_CLIP, "hits": [{"at": 0.3}]}},
                       "power", [step])["Hero_Solo"]
    mine = [c for n, c in hero.items() if n.startswith("Kit Talent 1")
            and c.cls == "oCDtEntityCpntDamageSettings"]
    assert mine
    for c in mine:
        assert EF.named(c, "value_35").text == "int -1"
        assert "Hook 1" not in EF.named(c, "ref_32").text


@needs_corpus
@needs_install
def test_hits_of_a_spawned_character_are_refused_and_bad_hooks_named(tmp_path):
    """A summon's records include the damage it takes, so a button that only
    summons has nothing to hear, and the build says so."""
    with pytest.raises(ContentError, match="no damage record of trait to hear"):
        _heard_hero(tmp_path, {"trait": {"template": "Geppetto: Trait"}}, "trait")
    base = {"rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot"}
    steps = [{"fire": "Heroes/Hero_Red/Hero_Red_Projectile_Spike"}]
    for hook, said in (({"on": "crit", "steps": steps}, r"hooks\[0\].on is one of hit, kill"),
                       ({"on": "hit", "by": "jump", "steps": steps}, r"hooks\[0\].by is one of"),
                       ({"when": "State X", "by": "power", "steps": steps}, "one name")):
        with pytest.raises(ContentError, match=said):
            heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
                "frame": {**base, "hooks": [hook]}}), tmp_path / "b")


@needs_corpus
@needs_install
def test_a_scratch_hero_only_rank_locks_talents_with_an_explicit_rank(tmp_path):
    """Regular talents default to open; explicit talent and book locks still work."""
    from rsmm.engine import herodef_frame as HDF
    from rsmm.sdk.content import ContentError

    def emit(hid, talents, memoirs=()):
        return heros.emit("m", ContentDef(kind="hero", id=hid, fields={
            "memoirs": list(memoirs),
            "frame": {"rig": "Hero_Kintaro",
                      "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
                      "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
                      "talents": talents}}), tmp_path / hid)

    talents = [{"name": "Attack Start", "starter": True},
               {"name": "Attack Pinned", "unlock_rank": 0},
               {"name": "Dash Late", "unlock_rank": 9}]
    talents += [{"name": f"Basic Extra {n}"} for n in range(18)]
    files = emit("Lock", talents, [{"title": "a", "text": "b"}] * 8)
    gen = next(p for p in files if p.name == "Lock.herodef.ot.DtHeroDefinition.gen")
    h = HDF.decode(gen.read_bytes())

    def ranks(cls):
        out = {}
        for c, d in h.objects:
            if c == cls:
                conds = [h.objects[i] for i in d["lock"].ids]
                assert all(k == HDF.RANK and v["hero"] == ("Definitions", "Heroes\\Lock.herodef.ot")
                           for k, v in conds)
                out[d.get("name", len(out))] = [v["rank"] for _k, v in conds]
        return out

    rows = {k.removeprefix("Skill Controller "): v for k, v in ranks(HDF.SKILL).items()}
    assert rows["Attack Start"] == rows["Attack Pinned"] == []
    assert rows["Dash Late"] == [9]
    assert all(rows[f"Basic Extra {n}"] == [] for n in range(18))
    assert rows["Ultimate Power 1"] == rows["Ultimate 1 Upgrade 1"] == []
    assert rows["Ultimate Power 2"] == rows["Ultimate 2 Upgrade 1"] == [6]
    assert rows["Ultimate 1 Upgrade 2"] == rows["Ultimate 2 Upgrade 2"] == [9]
    assert list(ranks(HDF.STORY).values()) == [[2], [4], [6], [8], [9], [9], [9], [9]]
    # byte-stable: what the reader takes back out writes the same file
    assert HDF.encode(h) == gen.read_bytes()

    assert {v["text"].key for k, v in h.objects if k == HDF.RANK} == {
        "Book_Page_Skill_Unlock_Lvl",
    }

    # nothing locked: no lock classes in the table (no shipped table lists an unused class)
    rec = HDF.decode(gen.read_bytes())
    assert HDF.RANK in rec.names
    from rsmm.engine import herodefs
    bare = HDF.Record(hid="Bare", sort=0, name=HDF.Text(), desc=HDF.Text(), portrait=("", ""),
                      book=(("", ""),) * 4, new_hero=("", ""), codex=[], talents=[], pages=[],
                      skins=[], lowres="")
    assert HDF.RANK not in HDF.decode(HDF.build(bare, EP.corpus_read(herodefs.rel("Piper")))).names

    for bad, msg in (({"name": "Attack X", "unlock_rank": 10}, "0..9"),
                     ({"name": "Attack X", "unlock_rank": True}, "0..9"),
                     ({"name": "Attack X", "starter": True, "unlock_rank": 2}, "starter")):
        with pytest.raises(ContentError, match=msg):
            emit("Bad", [bad])


@needs_corpus
@needs_install
def test_blood_wolf_pet_talent_upgrade_branching(tmp_path):
    """Blood Wolf pet upgrade:
    - Base pet (DirewolfClaw) spawns by default, bursts on death after 8s
    - Rabid Direwolf (Skill Secondary Can Hold) upgrades spawn to DirewolfBite (20s, burst on hit)
    - Kit Pet Spawn Selector branches between base spread pos and upgrade spread pos
    - Both spawners receive PET_MASTER_ATTACK_MOVE_ORDER and PET_MASTER_RECALL_ORDER
    """
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import entity_graph_edit as EE

    kit = {
        "pets": {
            "entity": "Enemies/Wolves/Standard_Wolf_Dire",
            "name": "DirewolfClaw",
            "button": "special",
            "when": "State Wolf Secondary Ability",
            "spawn": "button",
            "hold": 1.0,
            "burst": "Heroes/Hero_Red/Hero_BloodWolf_Bomb",
            "burst_on_hit": False,
            "lifetime": 8,
            "talent": "Skill Secondary Can Hold",
            "upgrade": {
                "name": "DirewolfBite",
                "attack": "Bite",
                "attack_area": 1.2,
                "attack_reach": 2.0,
                "attack_range": 1.0,
                "attack_targets": 0,
                "attack_speed": 1.35,
                "attack_debuffs": False,
                "attack_cooldown": 0.5,
                "burst": "Heroes/Hero_Red/Hero_BloodWolf_Bomb",
                "burst_on_hit": True,
                "lifetime": 20,
            },
        }
    }
    skills = {
        "Secondary Can Hold": {
            "name": "Rabid Direwolf",
            "description": "Your Special calls a rabid dire wolf.",
        }
    }
    files = _emit(tmp_path, id="BloodWolfUpgradeTest", base="Red", kit=kit, skills=skills)
    main = next(p for p in files
                if p.name == "Hero_BloodWolfUpgradeTest.entity.ot.EntitySettingsResource.gen")
    ef = EE.EntityFile(main.read_bytes(), "Hero_BloodWolfUpgradeTest")

    # 1. Spawners point to their respective entities
    s_base = ef.component("Kit Pet Spawner")
    s_up = ef.component("Kit Pet Spawner Upgrade")
    assert "Hero_BloodWolfUpgradeTest_DirewolfClaw.entity.ot" in next(
        f.text for f in EF.fields(s_base) if "template" in f.name)
    assert "Hero_BloodWolfUpgradeTest_DirewolfBite.entity.ot" in next(
        f.text for f in EF.fields(s_up) if "template" in f.name)

    # 2. Tester branches between Spread Pos Upgrade and Base Spread Pos
    c_test, f_test, at = ef._field("Kit Pet Upgrade Tester", "test")
    f_true = next(f.text for f in EF.fields(c_test) if f.name == "on_true")
    f_false = next(f.text for f in EF.fields(c_test) if f.name == "on_false")
    assert "Kit Pet Spread Pos Upgrade" in f_true
    assert "Kit Pet Spread Pos" in f_false
    test_sub = ef._pointee(c_test, f_test, at)
    cls_picker = ef.cf.classes.index(
        next(x for x in ef.cf.classes if x.name == "oCEntityCpntPicker"))
    sub_bytes = bytes(ef.objects[test_sub])
    test_refs = [r.path for _pos, r in EG._pickers(sub_bytes, cls_picker)]
    assert any("Skill Secondary Can Hold" in p for p in test_refs)
    assert b"\x2a\x83\xd2\x0f" in sub_bytes

    # 3. Trigger activates Kit Pet Upgrade Tester
    c_state = ef.component("State Wolf Secondary Ability")
    f_act = next((f.text or [i.text for i in f.items])
                 for f in EF.fields(c_state) if f.name == "activates")
    act_text = " ".join(f_act) if isinstance(f_act, list) else f_act
    assert "Kit Pet Upgrade Tester" in act_text
    assert "Kit Pet Attack Order" in act_text

    # 4. Attack and Recall orders target both spawners
    owned, _ = ef.pointers()
    c_atk = ef.component("Kit Pet Attack Order")
    subs = [x for x, ptr in owned.items() if ptr.owner == c_atk.index - 1]
    pickers = []
    cls_picker = ef.cf.classes.index(
        next(x for x in ef.cf.classes if x.name == "oCEntityCpntPicker"))
    for s in subs:
        for _pos, r in EG._pickers(bytes(ef.objects[s]), cls_picker):
            pickers.append(r.path)
    assert any(p.endswith("Kit Pet Spawner") for p in pickers)
    assert any(p.endswith("Kit Pet Spawner Upgrade") for p in pickers)

    # 5. Check emitted summon entities exist
    assert any("Hero_BloodWolfUpgradeTest_DirewolfClaw.entity.ot" in p.name for p in files)
    assert any("Hero_BloodWolfUpgradeTest_DirewolfBite.entity.ot" in p.name for p in files)


@needs_corpus
@needs_install
def test_a_scratch_hero_cooks_and_uses_its_own_clips(tmp_path):
    """`frame.animations`: a glb cooked into a NEW clip of the hero's own beside
    the rig's; `anim:<name>` puts it in a slot or a button and its preload."""
    from rsmm.engine import cooked
    from rsmm.engine.cooked_schemas import animation as A
    rel = "3D/Characters/Heroes/Kintaro/Animations/Kintaro_BasicAttack01.fbx.Animation.gen"
    payload = b"".join(s.payload for s in cooked.parse(corpus.read(rel)).sections)
    (tmp_path / "chop.glb").write_bytes(A._build_glb_preview(A.parse_payload(payload), payload))
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "animations": {"Chop": {"source": "chop.glb", "template": "Kintaro_BasicAttack01"}},
            "slots": {"Default Idle Anim": {"clip": "anim:Chop"}},
            "abilities": {"attack": {"clip": "anim:Chop", "hits": [{"at": 0.2}]}}}}),
        tmp_path / "assets")
    clip = next(p for p in files if p.name == "Hero_Solo_Chop.fbx.Animation.gen")
    assert b"".join(s.payload for s in cooked.parse(clip.read_bytes()).sections) == payload
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    assert main.read_bytes().count(b"Hero_Solo_Chop.fbx") == 2
    cache = next(p for p in files if p.name == "Solo.herodef.UsedRscCache.ot").read_bytes()
    assert b"Animations\\Hero_Solo_Chop.fbx|oCAnimation" in cache
    with pytest.raises(ContentError, match="no animations.Nope"):
        heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "slots": {"Default Idle Anim": {"clip": "anim:Nope"}}}}), tmp_path / "a2")


@needs_corpus
@needs_install
def test_a_scratch_heros_own_materials_and_cross_rig_clips(tmp_path):
    """`frame.materials`: a template material cloned with the mod's albedo,
    named `mat:<name>` in `frame.edits`; a `Characters\\...` animation template
    cooks a clip beside that template, not on the hero's rig."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine.cooked_schemas import animation as A
    tpl = "Characters\\Enemies\\Wolves\\Animations\\Wolf_Alpha_GiantLeap"
    rel = f"3D/{tpl.replace(chr(92), '/')}.fbx.Animation.gen"
    payload = b"".join(s.payload for s in cooked.parse(corpus.read(rel)).sections)
    mod = tmp_path / "mod"
    (mod / "art").mkdir(parents=True)
    (mod / "art" / "leap.glb").write_bytes(A._build_glb_preview(A.parse_payload(payload), payload))
    _png(mod / "art" / "big.png")
    wolf_mat = "Characters\\Enemies\\Wolves\\Textures\\M_WolfAlpha.mat.ot"
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "materials": {"Big": {"template": wolf_mat, "albedo": "art/big.png"}},
        "animations": {"Leap": {"source": "art/leap.glb", "template": tpl}},
        "edits": [{"set": "Character Mesh Material Value.value", "value": "mat:Big"}]}}),
        mod / "assets")
    names = {p.name for p in files}
    assert any(n.startswith("T_Hero_Solo_Big_ALB.tga") for n in names)
    assert any(n.startswith("M_Hero_Solo_Big.mat.ot") for n in names)
    clip = next(p for p in files if p.name == "Hero_Solo_Leap.fbx.Animation.gen")
    assert "Wolves" in clip.parts
    mref = "Characters\\Enemies\\Wolves\\Textures\\M_Hero_Solo_Big.mat.ot"
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    c = next(c for c in EG.parse(main.read_bytes(), "Hero_Solo").components
             if c.name == "Character Mesh Material Value")
    assert mref.replace("\\", "\\\\") in next(f for f in EF.fields(c) if f.name == "value").text
    cache = next(p for p in files if p.name == "Solo.herodef.UsedRscCache.ot").read_bytes()
    assert f"3D|{mref}|oCMaterial".encode() in cache
    assert b"Wolves\\Animations\\Hero_Solo_Leap.fbx|oCAnimation" in cache
    with pytest.raises(ContentError, match="no materials.Nope"):
        heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "edits": [{"set": "Character Mesh Material Value.value", "value": "mat:Nope"}]}}),
            mod / "a2")
    # another rig's clip never plays on the hero's own slots
    with pytest.raises(ContentError, match="another rig's bones"):
        heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "animations": {"Leap": {"source": "art/leap.glb", "template": tpl}},
            "slots": {"Default Idle Anim": {"clip": "anim:Leap"}}}}), mod / "a3")
    # a name goes into a file name: nothing that could leave the mod's folder
    with pytest.raises(ContentError, match="letters, digits and _"):
        heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "materials": {"x/../../pwn": {"template": wolf_mat, "albedo": "art/big.png"}}}}),
            mod / "a4")


@needs_corpus
@needs_install
def test_a_scratch_heros_own_body_carries_its_own_skeleton(tmp_path):
    """`frame.model`: the glb is cooked onto the rig mesh and the skeleton is
    rewritten with the glb armature's rest pose (here: the rig's own, so it
    must come back as the game's)."""
    from rsmm.cli.cmd_export_character import main as export
    from rsmm.engine import skeleton_codec as SK
    glb = tmp_path / "body.glb"
    try:
        export(["Kintaro", "--clips", "", "-o", str(glb)])
    except SystemExit:
        pass
    if not glb.exists():
        pytest.skip("character export unavailable")
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "model": "body.glb"}}), tmp_path / "assets")
    geo = next(p for p in files if p.name == "Hero_Solo_GEO.fbx.Geometry.gen")
    mine = {b.name: b for b in SK.decode(geo.read_bytes()).bones}
    rig = SK.decode(corpus.read("3D/Characters/Heroes/Kintaro/Kintaro_GEO.fbx.Geometry.gen"))
    for b in rig.bones:
        assert max(abs(x - y) for x, y in zip(mine[b.name].local, b.local, strict=True)) < 1e-4
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    assert b"Hero_Solo_GEO.fbx" in main.read_bytes()
    # the rig's own proportions: its clips play as they are, none is copied
    assert not [p for p in files if p.name.endswith(".Animation.gen")]


@needs_corpus
@needs_install
def test_a_scratch_heros_own_mesh_gets_a_material_slot_per_submesh(tmp_path):
    """The own mesh is cooked from `frame.model`, so the game files do not hold
    it: its slot count comes from the cooked bytes. Juliet's rig has three
    submeshes; the base body slot takes two, so the third drew with no material."""
    from rsmm.cli.cmd_export_character import main as export
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    glb = tmp_path / "body.glb"
    try:
        export(["Juliet", "--clips", "", "-o", str(glb)])
    except SystemExit:
        pass
    if not glb.exists():
        pytest.skip("character export unavailable")
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Juliet", "mesh": "Characters\\Heroes\\Juliet\\Juliet_GEO.fbx",
        "material": "Characters\\Heroes\\Juliet\\Textures\\M_Juliet.mat.ot",
        "model": "body.glb"}}), tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    ef = EntityFile(main.read_bytes(), "Hero_Solo")
    f = {x.name: x.text for x in EF.fields(ef.component("Character Mesh"))}
    assert f["bytes_14"].split()[-4:] == ["03", "00", "00", "00"]


_JACK_BODY = Path(__file__).resolve().parents[1] / "mods/jack-frame/art/jack_body.glb"


@needs_corpus
@needs_install
@pytest.mark.skipif(not _JACK_BODY.is_file(), reason="needs mods/jack-frame's body glb")
def test_a_scratch_heros_own_body_gets_the_rigs_clips_re_proportioned(tmp_path):
    """A body of other proportions plays the rig's clips re-proportioned
    (anim_cook.retarget): copies of its own whose translation keys are scaled
    by each bone's length ratio, rotations untouched; the slots point at them."""
    import shutil

    from rsmm.engine import skeleton_codec as SK
    from rsmm.engine.cooked_schemas import animation as A
    shutil.copy(_JACK_BODY, tmp_path / "body.glb")
    files = heros.emit("m", ContentDef(kind="hero", id="Prop", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "model": "body.glb"}}), tmp_path / "assets")
    run = next(p for p in files if p.name == "Hero_Prop_Kintaro_Run_Loop.fbx.Animation.gen")
    own = SK.rest_translations(SK.decode(next(
        p for p in files if p.name == "Hero_Prop_GEO.fbx.Geometry.gen").read_bytes()))
    rig = SK.rest_translations(SK.decode(corpus.read(
        "3D/Characters/Heroes/Kintaro/Kintaro_GEO.fbx.Geometry.gen")))

    def anim(raw):
        return A.parse_payload(b"".join(s.payload for s in cooked.parse(raw).sections))
    mine = {t.name: t for t in anim(run.read_bytes()).tracks}
    for t in anim(corpus.read("3D/Characters/Heroes/Kintaro/Animations/"
                              "Kintaro_Run_Loop.fbx.Animation.gen")).tracks:
        assert mine[t.name].r_values == t.r_values
        la = sum(c * c for c in rig.get(t.name, (0, 0, 0))) ** 0.5
        if t.name not in own or la < 0.01 or not t.t_values:
            assert mine[t.name].t_values == t.t_values
            continue
        k = sum(c * c for c in own[t.name]) ** 0.5 / la
        got = A._decode_trans_scale(mine[t.name].t_values[0])
        want = [c * k for c in A._decode_trans_scale(t.t_values[0])]
        assert max(abs(g - w) for g, w in zip(got, want, strict=True)) < 2e-3
    every = b"".join(p.read_bytes() for p in files
                     if p.name.endswith(".EntitySettingsResource.gen"))
    assert b"Hero_Prop_Kintaro_Run_Loop.fbx" in every


@needs_corpus
@needs_install
@pytest.mark.parametrize("pets, msg", [
    ({"name": "..\\..\\Evil"}, "name is letters"),
    ({"talent": "Skill Secondary Can Hold", "upgrade": {"count": 3}}, "upgrade has no count"),
    ({"entity": "Heroes/Hero_Piper/Hero_Piper_Rat_Pet", "talent": "Skill Secondary Can Hold",
      "upgrade": {"lifetime": 5}}, "only an enemy copy"),
])
def test_kit_pets_name_and_upgrade_are_checked(tmp_path, pets, msg):
    kit = {"pets": {"entity": "Enemies/Wolves/Standard_Wolf_Dire", "button": "special",
                    "when": "State Wolf Secondary Ability", **pets}}
    with pytest.raises(ContentError, match=msg):
        _emit(tmp_path, id="PetCheck", base="Red", kit=kit)


@needs_corpus
@needs_install
def test_a_scratch_hero_keeps_each_class_in_one_run(tmp_path):
    """Every entity file a hero from scratch writes groups its components one
    run per class, as all 4,769 shipped entities do (Jack's main had 23 of 25
    classes split, its states in 66 runs, while his buttons froze)."""
    from rsmm.engine import entity_append as EA
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "talents": [{"name": "Attack One", "starter": True}, {"name": "Power Two"}],
            "abilities": {"power": {
                "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
                "duration": 0.9, "hits": [{"at": 0.3}]}}}}), tmp_path / "assets")
    ents = [p for p in files if p.name.endswith(".EntitySettingsResource.gen")]
    assert ents
    assert {p.name: EA.class_runs_split(p.read_bytes()) for p in ents} == \
        {p.name: [] for p in ents}


@needs_corpus
@needs_install
def test_a_scratch_heros_resource_gets_a_life_bar_gauge(tmp_path):
    """``frame.resources`` (#542): the hero spawns a life bar of its own (a
    copy of Carmilla's blood gauge) whose get-values read the hero's resource
    parts, and preloads it; a hit's ``gain`` fills it."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "talents": [{"name": "Attack One", "starter": True}, {"name": "Power Two"}],
            "resources": {"Energy": {"max": 30}},
            "abilities": {"power": {
                "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
                "duration": 0.9, "hits": [{"at": 0.3, "gain": {"Energy": 2}}]}}}}),
        tmp_path / "assets")
    by = {p.name: p for p in files}
    bar = next(p for n, p in by.items() if n.startswith("Life_Bar_Hero_Solo.entity.ot"))
    getters = {c.name: {f.name: f.text for f in EF.fields(c)}
               for c in EG.parse(bar.read_bytes(), "Life_Bar_Hero_Solo").components
               if c.cls.endswith("GetValueSettings")}
    assert getters["Blood Current Store Get Value"]["value"].endswith(
        "Hero_Solo\\Resource Energy\\Energy Current")
    assert all("Hero_Solo.entity.ot" in g["template"] for g in getters.values())
    main = next(p for n, p in by.items() if n.startswith("Hero_Solo.entity.ot"))
    assert b"Life_Bar_Hero_Solo.entity.ot" in main.read_bytes()
    caches = [p for p in files if "Cache" in p.name]
    assert caches and all(b"Life_Bar_Hero_Solo.entity.ot" in p.read_bytes() for p in caches)


@needs_corpus
@needs_install
def test_a_scratch_heros_fan_turns_each_shot_through_a_yaw_value(tmp_path):
    """A fan (`angles`) turns each shot through a VALUE its aim node reads, the
    way Piper fans her notes: an inline yaw is ignored by the game (Jack's six
    beans all flew one way, playtest 2026-11-12)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "abilities": {"special": {
                "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
                "duration": 0.9,
                "steps": [{"fire": "Heroes/Hero_Red/Hero_Red_Projectile_Spike",
                           "angles": [0, 90, 180]}]}}}}), tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    ef = EntityFile(main.read_bytes(), "Hero_Solo")
    aims = sorted(c.name for c in ef.graph().components
                  if c.name.endswith(" Aim") and " Shot " in c.name)
    assert len(aims) == 3
    reads = []
    for name in aims:
        f = next(x for x in EF.fields(ef.component(name)) if x.name == "obj_4")
        yaw = f.text.rsplit("<- [Value] ", 1)[-1]
        reads.append(yaw.rsplit("\\", 1)[-1])
        assert "Hero_Piper" not in f.text
    values = {r: next(x.text for x in EF.fields(ef.component(r)) if x.name == "value")
              for r in reads if r != "Kit Aim Y Angle"}
    assert sorted(values.values()) == ["f32 1.5708", "f32 3.14159"]


@needs_corpus
@needs_install
def test_a_scratch_button_without_an_icon_wears_the_rigs(tmp_path):
    """No `icon`: the button shows the rig hero's own picture for it (a blank
    HUD button otherwise), as the rig lends its other art."""
    from rsmm.engine import hero_ability as HA
    from rsmm.engine.entity_graph_edit import EntityFile
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "abilities": {"power": {
                "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
                "duration": 0.9}}}}), tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    pairs = HA.icons_of(EntityFile(main.read_bytes(), "Hero_Solo"), "Primary Ability Controller")
    assert pairs == [(("Ui", "Heroes\\Kintaro\\Ability_Kintaro_Mounted_Power.png"),
                      ("Ui", "Heroes\\Kintaro\\Ability_Kintaro_Mounted_Power_Disabled.png"))]


@needs_corpus
@needs_install
def test_a_scratch_heros_side_offsets_set_each_shots_own_x(tmp_path):
    """`offsets` (parallel shots) set the inline X of each shot's own aim node.
    Kit Aim is a node that turns with the hero and holds X and Z as numbers
    (no X-offset value to re-point), so the shots stay side by side."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "abilities": {"special": {
                "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
                "duration": 0.9,
                "steps": [{"fire": "Heroes/Hero_Red/Hero_Red_Projectile_Spike",
                           "offsets": [-1, 1]}]}}}}), tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    ef = EntityFile(main.read_bytes(), "Hero_Solo")
    sides = []
    for c in ef.graph().components:
        if c.name.endswith(" Aim") and " Shot " in c.name:
            f = next(x for x in EF.fields(c) if x.name == "obj_4")
            literals, *reads = f.text.split("  <- ")
            assert not any("X Offset" in r or "Side" in r for r in reads)
            sides.append(literals.split("  ")[3])            # the node's X
    assert sorted(sides) == ["f32 -1", "f32 1"]


@needs_corpus
@needs_install
def test_a_scratch_projectiles_material_names_only_preloaded_maps(tmp_path):
    """A projectile's material is cloned from the template dagger's. A map the
    projectile does not bring must not stay the dagger's: no preload cache of
    this hero lists it (it would load as null), and it was painted for another
    mesh. It wears the engine's neutral maps, and every map it names is in the
    hero's preload cache."""
    from rsmm.engine import gltf
    from rsmm.engine import prop_cook as PC
    mod = tmp_path / "mod"
    _png(mod / "art" / "bean.png")
    b = gltf.GlbBuilder()
    pi = b.add_positions([(0, 0, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0)])
    ni = b.add_vec3([(0, 1, 0)] * 4)
    ui = b.add_vec2([(0, 0)] * 4)
    ii = b.add_indices([0, 1, 2, 0, 1, 3, 0, 2, 3, 1, 2, 3])
    m = b.add_mesh(gltf.Mesh(name="t", primitives=[gltf.Primitive(
        attributes={"POSITION": pi, "NORMAL": ni, "TEXCOORD_0": ui}, indices=ii)]))
    b.add_node(gltf.Node(name="t", mesh=m), is_root=True)
    (mod / "art" / "bean.glb").write_bytes(b.build_glb())
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "projectiles": {"Bean": {"model": "art/bean.glb", "albedo": "art/bean.png"}},
            "abilities": {"special": {
                "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
                "duration": 0.9, "steps": [{"fire": "own:Bean"}]}}}}), mod / "assets")
    mat = next(p for p in files if p.name == "M_Solo_Bean.mat.ot.Material.gen").read_bytes()
    refs = PC._refs_doc("oCMaterial", mat)[1]["asset_refs"]
    assert not [r for r in refs if "Dagger" in r]
    cache = next(p for p in files if p.name == "Solo.herodef.UsedRscCache.ot")
    listed = {ln.split("|")[1] for ln in RC.parse(cache.read_bytes()) if ln.count("|") == 2}
    assert not [r for r in refs if r not in listed]


@needs_corpus
@needs_install
def test_skin_block_adds_multiple_wolf_skins_and_preserves_dlc_ownership(tmp_path):
    from rsmm.engine import hero_cook as H
    from rsmm.engine import herodef_frame as HDF
    from rsmm.engine import herodef_skins as HS
    from rsmm.engine import herodefs
    from rsmm.sdk.content import ContentRegistry
    from rsmm.sdk.kinds.skins import frame_materials

    registry = ContentRegistry("wolf_skins")
    registry.register("skin", id="WolfSkins", hero="SoloWolf",
                      skins=[{"from": n}
                             for n in ("Carnage", "Huntress", "Cinder", "FullMoon", "Raven")])
    registry.register("hero", id="SoloWolf", frame={
        "rig": "Hero_Red",
        "mesh": r"Characters\Heroes\RED\RED_wolf_GEO.fbx",
        "material": r"Characters\Heroes\RED\Textures\M_RED_Wolf.mat.ot",
    }, memoirs=[{"title": "A wolf's story", "text": "The first page.", "unlock_rank": 3}])
    registry.emit(tmp_path)
    hero = tmp_path / heros._rel("SoloWolf")
    blob = hero.read_bytes()
    skins = HS.skins(blob)
    assert [s.entity.rsplit("\\", 1)[-1] for s in skins] == [
        "Hero_SoloWolf_Default.entity.ot",
        "Hero_SoloWolf_Carnage.entity.ot",
        "Hero_SoloWolf_Huntress.entity.ot",
        "Hero_SoloWolf_Cinder.entity.ot",
        "Hero_SoloWolf_Fullmoon.entity.ot",
        "Hero_SoloWolf_Raven.entity.ot",
    ]
    for skin in skins[1:]:
        entity = tmp_path / H.entity_rel(skin.entity)
        materials = frame_materials(entity.read_bytes()).values()
        assert materials and all("wolf" in material.lower() for material in materials)
        cache = RC.parse((tmp_path / RC.cache_path_for(H.entity_rel(skin.entity))).read_bytes())
        assert {f"3D|{material}|oCMaterial" for material in materials} <= set(cache)
    assert all(s.unlocked for s in skins[:-1])
    raven = skins[-1]
    source_blob = corpus.read(herodefs.rel("Scarlet"))
    shipped = next(s for s in HS.skins(source_blob) if s.entity.endswith("_Raven.entity.ot"))
    original = HDF.decode(source_blob)
    emitted = HDF.decode(blob)
    [(original_kind, original_lock)] = [original.objects[i] for i in shipped.conditions]
    [(emitted_kind, emitted_lock)] = [emitted.objects[i] for i in raven.conditions]
    assert original_kind == emitted_kind == HDF.DLC
    assert emitted_lock["app"] == original_lock["app"] > 0
    assert emitted.objects[raven.obj_id][1]["desc2"] == original.objects[shipped.obj_id][1]["desc2"]
    [(page_lock,)] = [emitted.objects[i][1]["lock"].ids for i in emitted.root["stories"]]
    assert emitted.objects[page_lock][0] == HDF.RANK
    assert emitted.objects[page_lock][1]["rank"] == 3

    retail = ContentRegistry("retail_skins")
    retail.register("skin", id="RetailSkins", hero="Scarlet",
                    skins=[{"from": "Raven", "name": "Raven Variant"}])
    retail.emit(tmp_path / "retail")
    retail_blob = (tmp_path / "retail" / herodefs.rel("Scarlet")).read_bytes()
    retail_skins = HS.skins(retail_blob)
    assert retail_skins[:-1] == HS.skins(source_blob)
    variant = retail_skins[-1]
    assert variant.conditions == shipped.conditions
    assert HDF.decode(retail_blob).objects[variant.obj_id][1]["desc2"] == \
        original.objects[shipped.obj_id][1]["desc2"]


@needs_corpus
@needs_install
def test_a_default_skin_replaces_the_default_entity_and_adds_no_row(tmp_path):
    """`default = true`: written over the Default skin entity, herodef and text
    untouched, so other players keep sending and receiving index 0."""
    from rsmm.engine import hero_cook as H
    from rsmm.engine import herodef_skins as HS
    from rsmm.engine import herodefs
    from rsmm.sdk.content import ContentRegistry
    from rsmm.sdk.kinds.skins import _hero_mats

    reg = ContentRegistry("crimson")
    reg.register("skin", id="ScarletCrimson", hero="Scarlet",
                 skins=[{"id": "Crimson", "tint": "#c01818", "default": True}])
    files = reg.emit(tmp_path)
    default = HS.skins(corpus.read(herodefs.rel("Scarlet")))[0]
    rel = H.entity_rel(default.entity)
    assert not (tmp_path / herodefs.rel("Scarlet")).exists()
    assert not [p for p in files if p.name.endswith(".LocalText.gen")]
    mats = _hero_mats((tmp_path / rel).read_bytes(), H.resolve_base(
        herodefs.stem("Scarlet"), H.pristine_app_settings(_install())).art_dir)
    assert mats and all("Crimson" in m for m in mats)
    cache = set(RC.parse((tmp_path / RC.cache_path_for(rel)).read_bytes()))
    assert set(RC.parse(corpus.read(RC.cache_path_for(rel)))) <= cache
    assert {f"3D|{m}|oCMaterial" for m in mats} <= cache

    two = ContentRegistry("two")
    two.register("skin", id="Two", hero="Scarlet",
                 skins=[{"id": "A", "default": True}, {"id": "B", "default": True}])
    with pytest.raises(Exception, match="only one skin"):
        two.emit(tmp_path / "two")


@needs_corpus
@needs_install
def test_a_scratch_hero_on_a_two_form_rig_with_a_bleeding_combo_and_a_dressed_summon(tmp_path):
    """Three things a second from-scratch hero (a wolf on Scarlet's rig) hit:
    - a two-form rig fills slots of its own form base (`Alt Form Preview
      Default Animatic`) that the shared bases lack: they are not lent;
    - a combo step's hit takes a `status` (it is put on that step's own
      damage record; it used to stop the build);
    - a summon step's `look` is written (its own material + map, the copy
      pointed at it), not accepted and dropped."""
    from rsmm.engine.entity_graph_edit import EntityFile
    mod = tmp_path / "mod"
    _png(mod / "art" / "red.png")
    skills = "Characters\\Heroes\\RED\\Animations\\Skills\\"
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Red", "mesh": "Characters\\Heroes\\RED\\RED_wolf_GEO.fbx",
            "material": "Characters\\Heroes\\RED\\Textures\\M_RED_Wolf.mat.ot",
            "abilities": {
                "attack": {"combo": [
                    {"clip": skills + "RED_Wolf_BasicAttack_Claws_1.fbx",
                     "hit_at": 0.37, "hits": [{"radius": 2.8, "damage": 150}]},
                    {"clip": skills + "RED_Wolf_Skill_DoubleStrike.fbx",
                     "hit_at": 0.23, "hits": [{"radius": 3, "damage": 180, "status": "Bleed"}]}]},
                "special": {
                    "clip": skills + "RED_Wolf_Defensive_Howl.fbx", "duration": 0.6,
                    "steps": [{"summon": "Enemies/Wolves/Standard_Wolf_Dire", "lifetime": 20,
                               "look": {"albedo": "art/red.png"}}]}}}}), mod / "assets")
    names = {p.name for p in files}
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    ef = EntityFile(main.read_bytes(), "Hero_Solo")
    parts = {c.name for c in ef.graph().components}
    assert "Alt Form Preview Default Animatic" not in parts
    damage = ef.component("Attack Ability Step 2 Hit 1 Damage")
    assert any("Bleed" in r.path for r in damage.refs) or b"Bleed" in ef.objects[damage.index - 1] \
        or any("Bleed" in n for n in parts)
    assert "M_Solo_Summon1.mat.ot.Material.gen" in names
    assert "T_Solo_Summon1_ALB.tga.Texture.dxt" in names
    summon = b"".join(p.read_bytes() for p in files if "Solo_Summon1" in p.name
                      and p.name.endswith(".EntitySettingsResource.gen"))
    assert b"Textures\\M_Solo_Summon1.mat.ot" in summon
    cache = next(p for p in files if p.name == "Solo.herodef.UsedRscCache.ot").read_text()
    assert "3D|Characters\\Enemies\\Wolves\\Textures\\M_Solo_Summon1.mat.ot|oCMaterial" in cache


@needs_corpus
@needs_install
def test_a_scratch_hero_takes_what_a_shipped_hero_has(tmp_path):
    """The parts a from-scratch hero lacked next to a shipped one:
    - the rig lends its hero sounds (footsteps, hurt, death ...) as overrides
      of the shared sound slots, `sounds` renames or drops one;
    - the rig lends its bone layers: the move split and the physics layer
      with its physics part, on the hero's own skeleton;
    - a combo runs three steps (a copy of the layout's last step + entry);
    - animations move the hero by their root motion, as shipped; a button
      may be used on the move (`moving`);
    - an entity of its own made from a shipped one (`entities`), named
      "own:<Id>" by a summon's `burst`, preloaded with what its edits bring;
    - a talent action fires on the trait button."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_frame as HF
    from rsmm.engine.entity_graph_edit import EntityFile
    skills = "Characters\\Heroes\\RED\\Animations\\Skills\\"
    step = {"hit_at": 0.37, "link_at": 0.42, "exit_at": 0.62,
            "hits": [{"radius": 2.8, "damage": 150}]}
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Red", "mesh": "Characters\\Heroes\\RED\\RED_wolf_GEO.fbx",
            "material": "Characters\\Heroes\\RED\\Textures\\M_RED_Wolf.mat.ot",
            "sounds": {"Hurt Voice FMod Event": "none",
                       "Footstep FMod Event Default":
                           "Heroes\\Hero_Geppetto\\Hero_Geppetto.entity.ot | "
                           "Footstep FMod Event Default"},
            "entities": {"Bomb": {"from": "Heroes/Hero_Red/Hero_Red_Bomb", "edits": [
                {"set": "Explosion Timer.duration", "value": 0.1},
                {"clone": ["Explosion FMod Event Active"],
                 "from": "Heroes/Hero_Carmilla/Hero_Carmilla_Power_Orb",
                 "rename": {"Explosion FMod Event Active": "Blood Burst FMod Event"}}]}},
            "abilities": {
                "attack": {"combo": [
                    {"clip": skills + "RED_Wolf_BasicAttack_Claws_1.fbx", **step},
                    {"clip": skills + "RED_Wolf_BasicAttack_Claws_2.fbx", **step},
                    {"clip": skills + "RED_Wolf_Skill_DoubleStrike.fbx", **step}]},
                "trait": {"clip": skills + "RED_Wolf_Pimary_Bite_In.fbx", "duration": 0.6},
                "defense": {"clip": skills + "RED_Wolf_Defensive_Howl.fbx", "duration": 0.6,
                            "root_motion": 0},
                "special": {
                    "clip": skills + "RED_Wolf_Defensive_Howl.fbx", "duration": 0.6,
                    "moving": True,
                    "steps": [{"summon": "Enemies/Wolves/Standard_Wolf_Dire", "lifetime": 20,
                               "burst": "own:Bomb", "burst_on_hit": True}]}},
            "talents": [{"name": "Trait Tear", "title": "Tear", "description": "x",
                         "actions": [{"on": "trait", "hits": [{"at": 0.5, "radius": 3}]}]}],
        }}), tmp_path / "assets")
    by_name = {p.name: p for p in files}
    ef = EntityFile(by_name["Hero_Solo.entity.ot.EntitySettingsResource.gen"].read_bytes(),
                    "Hero_Solo")
    parts = {c.name: c for c in ef.graph().components}

    # sounds: overrides of the shared slots; one dropped, one from another hero
    lent = HF.rig_sounds(lambda r: corpus.read(
        "EntitySettings/" + r.replace("\\", "/") + ".EntitySettingsResource.gen"), "Hero_Red")
    assert len(lent) >= 15 and "Hurt Voice FMod Event" in lent
    assert "Hurt Voice FMod Event" not in parts
    steps = parts["Footstep FMod Event Default"]
    assert steps.override is not None and "Character_Common" in steps.override.path
    geppetto = EntityFile(corpus.read(
        "EntitySettings/Heroes/Hero_Geppetto/Hero_Geppetto.entity.ot.EntitySettingsResource.gen"),
        "Hero_Geppetto").component("Footstep FMod Event Default")
    assert [f.text for f in EF.fields(steps) if f.name == "obj_2"] == \
        [f.text for f in EF.fields(geppetto) if f.name == "obj_2"]
    assert parts["Deathdooor FMod Event In"].override is not None

    # bone layers on its own skeleton (the wolf's 98 bones)
    assert HF.layer_bones(ef, "Move Split Layer") == 98
    assert HF.layer_bones(ef, "Physic Layer") == 98
    assert [r.path.rsplit("\\", 1)[-1] for r in parts["Physic Skeleton Anim"].refs] == \
        ["Mesh Skeleton"]
    assert any(r.path.endswith("Physic Skeleton Anim") for r in parts["Physic Layer"].refs)
    assert not [r.path for n in ("Move Split Layer", "Physic Layer", "Physic Skeleton Anim")
                for r in parts[n].refs if "Hero_Red" in r.path or "Alt_Form" in r.path]

    # three combo steps, each with its own state, clip and entry
    combo = next(f.text for f in EF.fields(parts["Attack Ability Combo"]) if f.name == "bytes_4")
    assert combo.startswith("03 00 00 00")
    assert [r.path.rsplit("\\", 1)[-1] for r in parts["Attack Ability Clip Step 3"].refs] == \
        ["Attack Ability Anim Step 3", "State Attack Ability Step 3"]
    assert "Event Attack Ability Step 3 Hit 1" in parts

    # root motion: every filled animation slot moves the hero as shipped (1),
    # a button's animation reads Hero_Common's in-range selector, `root_motion`
    # sets a number instead
    def root(name):
        return next(f.text for f in EF.fields(parts[name]) if f.name == "value_7")
    assert root("Dash Ability Anim") == "f32 1"
    assert root("Trait Ability Anim").endswith(
        "Hero_Solo\\Ability Common\\Ability Root Motion Selector")
    copy = {f.name: f.text for f in EF.fields(parts["Ability Root Motion Selector"])}
    assert "Hero_Common\\Ability Common\\Ability In Range Default Condition" in copy["entries"]
    assert root("Defense Ability Anim") == "f32 0"
    # the button used on the move
    assert any(r.path.endswith("State Anim Split Enable")
               for r in parts["State Special Ability"].refs)
    # ... without the move inertia a still one starts: no shipped state that
    # holds the split does, and it resets the walk's step
    def inertia(state):
        return any(r.path.endswith("Move Inertia Activation Tester")
                   for r in parts[state].refs)
    assert not inertia("State Special Ability") and inertia("State Defense Ability")
    ctl = {f.name: f.text for f in EF.fields(parts["Secondary Ability Controller"])}
    assert ctl["value_9"] == ctl["value_10"] == "bool False"

    # its own bomb: written, burst into, and preloaded with what the edit brought
    bomb = by_name["Hero_Solo_Bomb.entity.ot.EntitySettingsResource.gen"].read_bytes()
    shipped = corpus.read(
        "EntitySettings/Heroes/Hero_Red/Hero_Red_Bomb.entity.ot.EntitySettingsResource.gen")
    assert b"Blood Burst FMod Event" in bomb
    ours = {c.guid for c in EntityFile(bomb, "Hero_Solo_Bomb").graph().components}
    theirs = {c.guid for c in EntityFile(shipped, "Hero_Red_Bomb").graph().components}
    assert not ours & theirs                       # identities of its own
    summon = b"".join(p.read_bytes() for p in files if "Solo_Summon1" in p.name)
    assert b"Hero_Solo_Bomb.entity.ot" in summon
    # every entity it writes sits in a folder the game ships: apply cannot place
    # a new file in a folder of its own (no sibling to take the encoded path
    # from) and skipped Blood Wolf's wolf and bomb copy without an error
    folders = {p.parent.name for p in files if p.name.endswith(".EntitySettingsResource.gen")}
    assert folders == {"Hero_Common"}, folders
    cache = by_name["Solo.herodef.UsedRscCache.ot"].read_text()
    assert "Hero_Solo_Bomb.entity.ot|oCEntitySettingsResource" in cache

    # a talent action on the trait button: its listener filters the Trait flag
    listener = next(c for n, c in parts.items() if n.startswith("Trait Use Event Listener"))
    assert next(f.text for f in EF.fields(listener) if f.name == "listener") == "'Trait'"


def test_a_combo_is_at_least_two_steps_and_root_motion_is_checked():
    from rsmm.engine import hero_ability as HA
    step = {"clip": "x.fbx", "hits": [{"radius": 2}]}
    with pytest.raises(HA.AbilityError, match="at least 2 steps"):
        HA.Ability.parse("attack", {"combo": [step]})
    assert len(HA.Ability.parse("attack", {"combo": [step] * 4}).combo) == 4
    assert len(HA.Ability.parse("attack", {"combo": [step] * 12, "cooldown": 0}).combo) == 12
    for bad in (-1, 9, True, "1"):
        with pytest.raises(HA.AbilityError, match="root_motion is"):
            HA.Ability.parse("power", {"clip": "x.fbx", "root_motion": bad})
    assert HA.Ability.parse("power", {"clip": "x.fbx", "root_motion": 0.5}).root_motion == 0.5


@needs_corpus
@needs_install
def test_a_scratch_heros_running_states_stay_on(tmp_path):
    """Header bit 0x10000 makes a state a one-frame EVENT (1370 of 1373
    shipped "Event ..." states carry it; 1049 of 1049 "State ..." states do
    not). A button's state, a combo's, a lunge's and a talent's owned state
    must stay on: written as events, every button of Jack and Blood Wolf
    ended in the frame it started (no clip, no hit, no summon)."""
    import struct

    from rsmm.engine.entity_graph_edit import EntityFile
    skills = "Characters\\Heroes\\RED\\Animations\\Skills\\"
    step = {"hit_at": 0.37, "hits": [{"radius": 2.8}]}
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Red", "mesh": "Characters\\Heroes\\RED\\RED_wolf_GEO.fbx",
            "material": "Characters\\Heroes\\RED\\Textures\\M_RED_Wolf.mat.ot",
            "abilities": {
                "attack": {"combo": [
                    {"clip": skills + "RED_Wolf_BasicAttack_Claws_1.fbx", **step},
                    {"clip": skills + "RED_Wolf_BasicAttack_Claws_2.fbx", **step}]},
                "power": {"clip": skills + "RED_Wolf_Pimary_Bite_Out.fbx", "duration": 0.8,
                          "hits": [{"at": 0.2}]}},
            "talents": [{"name": "Passive Pelt", "title": "Pelt", "description": "x",
                         "add_stats": [{"stat": "Armour", "values": [5, 8, 11, 15],
                                        "percent": False}]}]}}), tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    ef = EntityFile(main.read_bytes(), "Hero_Solo")

    def header(name: str) -> int:
        c = ef.component(name)
        p = bytes(ef.objects[c.index - 1])
        return struct.unpack_from("<I", p, len(p) - len(c.body) - 8
                                  - len(c.group.encode("latin-1")))[0]
    for name in ("State Attack Ability", "State Attack Ability Finisher Off",
                 "State Power Ability", "Skill Passive Pelt"):
        assert not header(name) & 0x10000, f"{name} is written as a one-frame event"
    assert header("Event Power Ability Hit 1") & 0x10000      # a real event stays one


@needs_corpus
@needs_install
def test_a_scratch_heros_late_steps_are_refused_and_its_pets_are_pets(tmp_path):
    """A button's step timed after the button ends never happens (its timers
    stop with its state): refused. A from-scratch hero's `pets` are written on
    Hero_Pet_Model (they follow it and fight; a plain `summon` step stood
    idle), in a folder the game ships, with that base preloaded."""
    skills = "Characters\\Heroes\\RED\\Animations\\Skills\\"
    frame = {"rig": "Hero_Red", "mesh": "Characters\\Heroes\\RED\\RED_wolf_GEO.fbx",
             "material": "Characters\\Heroes\\RED\\Textures\\M_RED_Wolf.mat.ot"}
    with pytest.raises(ContentError, match="after the button ends"):
        heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {**frame,
            "abilities": {"power": {"clip": skills + "RED_Wolf_Pimary_Bite_Out.fbx",
                                    "duration": 0.8,
                                    "steps": [{"wait": 1.75}, {"hit": {"radius": 3}}]}}}}),
            tmp_path / "late")
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {**frame,
        "abilities": {"special": {"clip": skills + "RED_Wolf_Defensive_Howl.fbx",
                                  "duration": 0.6}},
        "pets": {"entity": "Enemies/Wolves/Standard_Wolf_Dire", "button": "special",
                 "spawn": "button", "counter": "none", "aggro": True, "lifetime": 20}}}),
        tmp_path / "assets")
    model = next(p for p in files if p.name.endswith("_Model.entity.ot.EntitySettingsResource.gen"))
    assert model.parent.name == "Hero_Common"
    assert b"Heroes\\Hero_Pets\\Hero_Pet_Model.entity.ot" in model.read_bytes()
    cache = next(p for p in files if p.name == "Solo.herodef.UsedRscCache.ot").read_text()
    assert "EntitySettings|Heroes\\Hero_Pets\\Hero_Pet_Model.entity.ot|" in cache
    # Every trigger the kit writes is a one-frame event: a persistent "Order
    # End" ended the special once, then stayed on, and the second press locked
    # every button (Blood Wolf, playtest 2026-11-13).
    from rsmm.engine import entity_graph as EG
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    g = EG.parse(main.read_bytes(), "Hero_Solo")
    kit = [c for c in g.components if c.cls == "oCEntityCpntStateSettings"
           and c.name in ("Kit Pet Order End", "Kit Pet Aggro")]
    assert len(kit) == 2 and all(c.is_event for c in kit), [(c.name, hex(c.flags)) for c in kit]


@needs_corpus
@needs_install
def test_a_scratch_heros_edits_reach_its_own_parts_and_entities(tmp_path):
    """`frame.edits` runs a clone hero's ability steps on a hero written from
    scratch: Pam's blood seed (Carmilla's debuff on the power's bite, her burst
    listener on Character_Common's Initialize, its spawner naming "own:Bomb")."""
    import struct

    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    skills = "Characters\\Heroes\\RED\\Animations\\Skills\\"
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Red", "mesh": "Characters\\Heroes\\RED\\RED_wolf_GEO.fbx",
        "material": "Characters\\Heroes\\RED\\Textures\\M_RED_Wolf.mat.ot",
        "entities": {"Bomb": {"from": "Heroes/Hero_Red/Hero_Red_Bomb"}},
        "abilities": {"power": {"clip": skills + "RED_Wolf_Pimary_Bite_In.fbx", "duration": 0.9,
                                "hits": [{"at": 0.45, "radius": 3, "damage": 250}]}},
        "edits": [
            {"clone": ["Skill Power Special Bomb Modifier",
                       "Skill Power Special Bomb Time Before Explosion Value"], "from": "Carmilla",
             "rename": {"Skill Power Special Bomb Modifier": "Seed Modifier",
                        "Skill Power Special Bomb Time Before Explosion Value": "Seed Time"}},
            {"clone": {"Blood Bomb Explode Listener": "Seed Listener",
                       "Skill Power Special Bomb Spawner": "Seed Spawner"}, "from": "Carmilla"},
            {"remove_link": "Seed Spawner.spawner_values[0]"},
            {"set": "Seed Spawner.template[1]", "value": "own:Bomb"},
            {"override": "Child Event Initialize", "from": "Character_Common/Character_Common"},
            {"add_link": "Child Event Initialize.activates", "to": "Seed Listener"},
            {"add_subobject": "Power Ability Hit 1 Damage.bytes_36", "from": "Carmilla",
             "donor": "Skill Defense Aoe Bleed Damage.bytes_36[0]",
             "replace_ref": {"Skill Defense Aoe Bleed Modifier": "Seed Modifier"}}]}}),
        tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    ef = EntityFile(main.read_bytes(), "Hero_Solo")
    assert ef.component("Child Event Initialize").override is not None
    spawner = {f.name: f.text for f in EF.fields(ef.component("Seed Spawner"))}
    assert "Heroes\\\\Hero_Common\\\\Hero_Solo_Bomb.entity.ot" in spawner["template"]
    d = ef.component("Power Ability Hit 1 Damage")
    f = next(x for x in EF.fields(d) if x.name == "bytes_36")
    n = struct.unpack_from("<I", d.body, f.offset)[0]
    ids = struct.unpack_from(f"<{n}I", d.body, f.offset + 4)
    seed = ef.component("Seed Modifier").guid
    assert any(seed in bytes(ef.objects[i]) for i in ids)


@needs_corpus
@needs_install
def test_an_own_entity_is_checked_after_frame_edits_repoint_it(tmp_path):
    """A Hero_Common tester cloned in `entities.Orb` keeps its test's link to
    Character_Common's Deathdoor state, which the orb does not inherit.
    Bloodwolf 0.9.6 re-points it from `frame.edits` (`entity = ...`); the check
    judges the orb as finally written, so that builds, and the clone left
    alone still fails, as does an entity made from the orb ("own:Orb") that
    keeps the link the orb's own fix never reached."""
    from rsmm.engine.entity_graph_edit import EntityFile
    skills = "Characters\\Heroes\\RED\\Animations\\Skills\\"
    tester = "Orb Spread Tester"
    repoint = [{"entity": "Hero_Solo_Orb", "link": f"{tester}.test", "to": ""}]

    def hero(edits: list[dict], **more: dict) -> list:
        return heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
            "rig": "Hero_Red", "mesh": "Characters\\Heroes\\RED\\RED_wolf_GEO.fbx",
            "material": "Characters\\Heroes\\RED\\Textures\\M_RED_Wolf.mat.ot",
            "entities": {"Orb": {"from": "Heroes/Hero_Carmilla/Hero_Carmilla_Power_Orb",
                                 "edits": [{"clone": {
                                     "Teleport Out From Deathdoor Or Regular Tester": tester},
                                     "from": "Hero_Common"}]}, **more},
            "abilities": {"power": {"clip": skills + "RED_Wolf_Pimary_Bite_In.fbx",
                                    "duration": 0.9,
                                    "hits": [{"at": 0.45, "radius": 3, "damage": 250}]}},
            "edits": edits}}), tmp_path / "assets")

    with pytest.raises(ContentError) as left:
        hero([])
    errors = str(left.value).split("\n  ")[1:]
    assert "entities.Orb" in str(left.value)
    assert len(errors) == 1 and tester in errors[0] and "Deathdoor" in errors[0], errors
    files = hero(repoint)
    orb = next(p for p in files if p.name == "Hero_Solo_Orb.entity.ot.EntitySettingsResource.gen")
    assert EntityFile(orb.read_bytes(), "Hero_Solo_Orb").component(tester)
    with pytest.raises(ContentError) as child:
        hero(repoint, Child={"from": "own:Orb"})
    assert "entities.Child" in str(child.value) and "Deathdoor" in str(child.value)


def test_kit_form_reads_the_lock_and_the_old_spellings():
    """B1 (#202): `form = { lock = "alt" | "base" }`; "wolf" and "human" were
    one mod's words for the same and still read."""
    from rsmm.engine import hero_kit as HK
    assert HK.form_lock({"lock": "alt"}) == HK.form_lock("wolf") == "alt"
    assert HK.form_lock({"lock": "base"}) == HK.form_lock("human") == "base"
    assert HK.form_lock(None) is None
    for bad in ("bear", {"lock": "wolf"}, {"lock": "alt", "x": 1}):
        with pytest.raises(HK.KitError, match="lock"):
            HK.form_lock(bad)


@needs_corpus
def test_a_form_lock_builds_the_same_steps_under_either_spelling():
    """The table entry's parts, not Scarlet's names in the code: the new and
    the old spelling expand identically, and a base with no table entry is
    refused."""
    from rsmm.engine import hero_kit as HK
    red = corpus.read(_RED)
    for new, old in (({"lock": "alt"}, "wolf"), ({"lock": "base"}, "human")):
        assert HK.expand({"form": new}, red, "Hero_Red") == HK.expand({"form": old}, red,
                                                                      "Hero_Red")
    alt = HK.expand({"form": {"lock": "alt"}}, red, "Hero_Red")
    assert {"add_link": "Child Event Initialize.activates",
            "to": "Wolf Lock In Run Tester"} in alt
    other = next(r for r in corpus.rels("EntitySettings/Heroes/Hero_Piper/", ".gen")
                 if r.endswith("/Hero_Piper.entity.ot.EntitySettingsResource.gen"))
    with pytest.raises(HK.KitError, match="ALT_FORMS"):
        HK.expand({"form": {"lock": "alt"}}, corpus.read(other), "Hero_Piper")


@needs_corpus
@needs_install
def test_a_projectile_reading_another_owned_entity_links_its_final_component_guid(tmp_path):
    """A child projectile's `owner_read` with `from` naming another projectile
    records that projectile's component GUID; every projectile is restamped when
    written, so the link must carry the owner's FINAL GUID."""
    from rsmm.engine import entity_graph as EG
    from rsmm.engine.entity_graph_edit import EntityFile
    wisp = "Heroes/Hero_Melusine/Hero_Melusine_Wisp"
    if corpus.read(f"EntitySettings/{wisp}.entity.ot.EntitySettingsResource.gen") is None:
        pytest.skip("no Melusine wisp")
    mod = tmp_path / "mod"

    def build(edits):
        return heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "entities": {"Parent": {"from": wisp}, "Child": {"from": wisp}},
            "abilities": {"special": {
                "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
                "duration": 0.9, "steps": [{"fire": "own:Parent"}, {"fire": "own:Child"}]}},
            "edits": edits}}), mod / "assets")

    def entity(files, stem):
        return next(p for p in files if p.name == f"{stem}.entity.ot.EntitySettingsResource.gen"
                    ).read_bytes()

    probe = entity(build([]), "Hero_Solo_Parent")
    owner_part = EG.parse(probe, "Hero_Solo_Parent").components[0].name
    files = build([{"owner_read": "Parent Read", "entity": "Child", "from": "Parent",
                    "node": owner_part}])
    parent = EntityFile(entity(files, "Hero_Solo_Parent"), "Hero_Solo_Parent")
    child = EntityFile(entity(files, "Hero_Solo_Child"), "Hero_Solo_Child")
    final = parent.component(owner_part).guid
    assert [r.guid for r in child.component("Parent Read").refs] == [final]


@needs_corpus
@needs_install
def test_components_added_by_edits_stay_distinct_across_entities_of_one_donor(tmp_path):
    """Entities built from one donor share their own GUIDs until restamped, and
    the edits then add components to each; no GUID may repeat across the files."""
    from rsmm.engine import entity_graph as EG
    wisp = "Heroes/Hero_Melusine/Hero_Melusine_Wisp"
    if corpus.read(f"EntitySettings/{wisp}.entity.ot.EntitySettingsResource.gen") is None:
        pytest.skip("no Melusine wisp")
    stems = ("Parent", "A", "B")
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "entities": {s: {"from": wisp} for s in stems},
        "abilities": {"special": {
            "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
            "duration": 0.9, "steps": [{"fire": f"own:{s}"} for s in stems]}},
        "edits": [{"owner_read": f"{s} Read", "entity": s, "from": "Parent",
                   "node": "Event Initialize"} for s in ("A", "B")]}}), tmp_path / "assets")
    seen: dict[bytes, str] = {}
    for s in stems:
        name = f"Hero_Solo_{s}.entity.ot.EntitySettingsResource.gen"
        raw = next(p for p in files if p.name == name).read_bytes()
        for c in EG.parse(raw, s).components:
            assert seen.setdefault(c.guid, f"{s}:{c.name}") == f"{s}:{c.name}", c.name


@needs_corpus
@needs_install
def test_a_skin_wears_its_own_body_and_staff(tmp_path):
    """`model` cooks over the body the source skin names, `meshes` over any
    other mesh it names; the skin entity and its cache point at the new ones."""
    from rsmm.engine import character_export as CE
    from rsmm.engine import entity_strings as ES
    from rsmm.engine import hero_cook as H
    from rsmm.engine import herodef_skins as HS
    from rsmm.engine import herodefs
    from rsmm.sdk.content import ContentRegistry

    body = "Characters\\Heroes\\Merlin\\Skin\\Merlin_Raven_SKIN_GEO.fbx"
    staff = "Characters\\Heroes\\Merlin\\Merlin_Staff_Raven_GEO.fbx"
    art = tmp_path / "art"
    art.mkdir()
    for ref, name in ((body, "body.glb"), (staff, "staff.glb")):
        geo = corpus.read("3D/" + ref.replace("\\", "/") + ".Geometry.gen")
        (art / name).write_bytes(CE.export(geo, {}, name=name, textures=False))
    reg = ContentRegistry("own_mesh")
    reg.register("skin", id="MerlinOwn", hero="Merlin", skins=[{
        "id": "Own", "name": "Own", "from": "Raven", "model": "art/body.glb",
        "meshes": {"Merlin_Staff_Raven_GEO": "art/staff.glb"}}])
    reg.emit(tmp_path)
    own = HS.skins((tmp_path / herodefs.rel("Merlin")).read_bytes())[-1]
    rel = H.entity_rel(own.entity)
    names = {t for _s, _o, t in ES.list_strings((tmp_path / rel).read_bytes())}
    new = ["Characters\\Heroes\\Merlin\\Skin\\Merlin_Own_GEO.fbx",
           "Characters\\Heroes\\Merlin\\Merlin_Own_1_GEO.fbx"]
    assert set(new) <= names and body not in names and staff not in names
    cache = set(RC.parse((tmp_path / RC.cache_path_for(rel)).read_bytes()))
    for ref in new:
        assert f"3D|{ref}|oCGeometry" in cache
        assert (tmp_path / ("3D/" + ref.replace("\\", "/") + ".Geometry.gen")).exists()

    bad = ContentRegistry("no_body")
    bad.register("skin", id="Bad", hero="Merlin",
                 skins=[{"id": "Bad", "name": "Bad", "model": "art/body.glb"}])
    with pytest.raises(Exception, match="body of its own"):
        bad.emit(tmp_path / "bad")


_SOLO_FRAME = {"rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
               "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot"}
_SOLO_CLIP = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx"
_SPIKE = "Heroes/Hero_Red/Hero_Red_Projectile_Spike"


def _solo(tmp_path, **frame):
    return heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {**_SOLO_FRAME, **frame}}), tmp_path)


def _solo_main(files):
    from rsmm.engine import entity_graph as EG
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    return EG.parse(main.read_bytes(), "Hero_Solo")


@needs_corpus
@needs_install
def test_timerless_frame_channel_fires(tmp_path):
    from rsmm.engine import entity_fields as EF
    main = _solo_main(_solo(tmp_path, abilities={"attack": {
        "clip": _SOLO_CLIP, "cooldown": 1, "channel": 0.2, "steps": [{"fire": _SPIKE}]}}))
    shoot = next(c for c in main.components if c.name == "Event Attack Ability Shoot")
    assert "Kit Talent 1 Shot 1" in EF.named(shoot, "activates").text


@needs_corpus
@needs_install
def test_timerless_frame_event_hits(tmp_path):
    main = _solo_main(_solo(tmp_path, hooks=[{
        "event": "TEST", "steps": [{"hit": {"radius": 3, "damage": 100}}]}]))
    event = next(c for c in main.components if c.name == "Event On TEST")
    assert any("Kit Talent 1 Hit 1" in r.path for r in event.refs)


@needs_corpus
@needs_install
def test_timerless_frame_pet_starts(tmp_path):
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_kit as HK
    main = _solo_main(_solo(tmp_path, pets={
        "entity": "Enemies/Wolves/Standard_Wolf_Dire", "base": "ally"}))
    timer = next(c for c in main.components if c.name == "Kit Pet Start Timer")
    assert "Kit Pet Spawn" in EF.named(timer, "on_end").text
    assert all(HK._LIFE_TIMER[0].split("/")[-1] not in r.path for r in timer.refs)


@needs_corpus
@needs_install
def test_frame_own_timer_is_cloned(tmp_path, monkeypatch):
    from rsmm.engine import hero_kit as HK
    expand = HK.expand
    clones = []

    def record(*args, **kwargs):
        steps = expand(*args, **kwargs)
        clones.extend(s for s in steps
                      if "Kit Talent 1 Moment 1 Timer" in s.get("rename", {}).values())
        return steps

    monkeypatch.setattr(HK, "expand", record)
    _solo(tmp_path, abilities={"power": {"clip": _SOLO_CLIP, "duration": 1,
                                        "steps": [{"wait": 0.1}, {"fire": _SPIKE}]}})
    assert clones == [{"clone": ["Power Ability End Timer"],
                       "rename": {"Power Ability End Timer": "Kit Talent 1 Moment 1 Timer"}}]


@needs_corpus
@needs_install
def test_channel_release_stops_beams_moves_and_waits(tmp_path):
    from rsmm.engine import entity_fields as EF
    main = _solo_main(_solo(tmp_path, abilities={"power": {
        "clip": _SOLO_CLIP, "channel": 0.2, "hits": [{"at": 0, "radius": 3}],
        "steps": [{"repeat": 2, "every": 0.2, "steps": [
            {"wait": 0.1}, {"beam": {"duration": 1}}, {"move": {"speed": 9}}]},
            {"fire": _SPIKE}]}}))
    parts = {c.name: c for c in main.components}
    stops = EF.named(parts["State Power Ability"], "on_exit_deactivate").text
    for n in (1, 2):
        assert f"Kit Talent 1 Moment {n} Timer" in stops
        for part in ("State", "Timer"):
            assert f"Kit Talent 1 Beam {2 * n - 1} {part}" in stops
            assert f"Kit Talent 1 Move {2 * n} {part}" in stops
    assert "Kit Talent 1 Moment 3 Timer" in stops
    assert "Shot" not in stops and "Hit" not in stops
    assert "Power Ability Hit 1" in EF.named(parts["Event Power Ability Shoot"], "activates").text


_RANGED_LOB = {"lob": {"min_distance": 3, "max_distance": 14}}


@needs_corpus
@needs_install
@pytest.mark.parametrize("frame", [
    {"abilities": {"special": {"clip": _SOLO_CLIP, "steps": [_RANGED_LOB]}}},
    {"talents": [{"name": "Echo", "actions": [{"on": "attack", "steps": [_RANGED_LOB]}]}]},
    {"talents": [{"name": "Echo", "proc": {"on": "hit", "by": "attack", "steps": [_RANGED_LOB]}}]},
])
def test_ranged_lob_needs_a_held_button(tmp_path, frame):
    with pytest.raises(ContentError, match="lob needs hold = true or a fixed distance"):
        _solo(tmp_path, **frame)


@needs_corpus
@needs_install
@pytest.mark.parametrize("steps", [
    [_RANGED_LOB, _RANGED_LOB],
    [{"repeat": 2, "steps": [_RANGED_LOB]}],
])
def test_ranged_lob_only_once_per_button(tmp_path, steps):
    with pytest.raises(ContentError, match="only one ranged lob"):
        _solo(tmp_path, abilities={"special": {"clip": _SOLO_CLIP, "hold": True, "steps": steps}})


@needs_corpus
@needs_install
def test_ranged_lob_wait_delays_aim_but_throw_stays_on_exit(tmp_path):
    from rsmm.engine import entity_fields as EF
    main = _solo_main(_solo(tmp_path, abilities={"special": {
        "clip": _SOLO_CLIP, "duration": 1.5, "hold": True,
        "steps": [{"wait": 0.3}, _RANGED_LOB]}}))
    parts = {c.name: c for c in main.components}
    state = parts["State Special Ability"]
    timer = "Kit Talent 1 Lob 1 Hold Timer"
    assert timer not in EF.named(state, "activates").text
    assert timer in EF.named(parts["Kit Talent 1 Moment 1"], "activates").text
    assert "Kit Talent 1 Lob 1 Spawner" in EF.named(state, "on_exit_activate").text
    # Until aiming starts the distance is min_distance, not a finished timer's.
    picked = EF.named(parts["Kit Talent 1 Lob 1 Aim Dist"], "entries").text
    assert "Kit Talent 1 Lob 1 Aiming" in picked and "Kit Talent 1 Lob 1 Dist Op" in picked
    assert "bool True  f32 3" in picked
    assert "Kit Talent 1 Lob 1 Aim Dist" in EF.named(
        parts["Kit Talent 1 Lob 1 Target Pos"], "obj_4").text
    assert "Kit Talent 1 Lob 1 Aiming" in EF.named(parts["Kit Talent 1 Moment 1"], "activates").text
    assert "Kit Talent 1 Moment 1 Timer" in EF.named(state, "on_exit_deactivate").text


@needs_corpus
@needs_install
@pytest.mark.parametrize("steps", [[_RANGED_LOB], [{"wait": 0.3}, _RANGED_LOB]])
def test_each_press_of_a_held_button_restarts_its_timers(tmp_path, steps):
    from rsmm.engine import entity_fields as EF
    main = _solo_main(_solo(tmp_path, abilities={"special": {
        "clip": _SOLO_CLIP, "duration": 1.5, "hold": True, "steps": steps}}))
    parts = {c.name: c for c in main.components}
    state = parts["State Special Ability"]
    off = EF.named(state, "on_enter_deactivate").text
    for timer in ("Special Ability End Timer", "Kit Talent 1 Lob 1 Hold Timer"):
        assert timer in off
    assert ("Kit Talent 1 Moment 1 Timer" in off) == (len(steps) == 2)


@pytest.mark.parametrize("key,value", [("screen", "level_up"), ("slow_motion", {"scale": 0.2})])
@pytest.mark.parametrize("button,reason", [
    ({"passive": True}, "passive has no press"),
    ({"combo": [{"clip": _SOLO_CLIP, "hits": [{"radius": 3}]}] * 2},
     "on a hit inside a combo step"),
])
def test_button_effects_refused_without_press(key, value, button, reason):
    from rsmm.engine import hero_ability as HA
    with pytest.raises(HA.AbilityError, match=reason) as exc:
        HA.Ability.parse("attack", {**button, key: value})
    assert key in str(exc.value)


@needs_corpus
@needs_install
def test_combo_hit_plays_button_effects(tmp_path):
    from rsmm.engine import entity_fields as EF
    step = {"clip": _SOLO_CLIP, "duration": 2, "hit_at": 0.2, "hits": [
        {"radius": 3, "screen": "level_up", "slow_motion": {"scale": 0.2}}]}
    main = _solo_main(_solo(tmp_path, abilities={"attack": {"combo": [step, step]}}))
    event = next(c for c in main.components if c.name == "Event Attack Ability Step 1 Hit 1")
    plays = EF.named(event, "activates").text
    assert "Level Up Render Settings Cinematic" in plays
    assert "Attack Ability Step 1 Hit 1 Slow Motion" in plays


@needs_corpus
def test_clone_kit_accepts_ranged_lob_without_hold():
    from rsmm.engine import hero_kit as HK
    kit = {"power": {"steps": [_RANGED_LOB]}}
    steps = HK.expand(kit, corpus.read(_RED), "Hero_Red")
    assert any(s.get("to") == "Kit Power Lob 1 Spawner"
               and s.get("add_link", "").endswith(".on_exit_activate") for s in steps)


@needs_corpus
@needs_install
def test_free_hook_accepts_ranged_lob_without_hold(tmp_path):
    from rsmm.engine import entity_fields as EF
    main = _solo_main(_solo(tmp_path, abilities={"special": {"clip": _SOLO_CLIP}},
                            hooks=[{"when": "State Special Ability", "steps": [_RANGED_LOB]}]))
    state = next(c for c in main.components if c.name == "State Special Ability")
    assert "Kit Talent 1 Lob 1 Hold Timer" in EF.named(state, "activates").text


@needs_corpus
@needs_install
def test_ordinary_button_does_not_stop_kit_steps_on_exit(tmp_path):
    from rsmm.engine import entity_fields as EF
    main = _solo_main(_solo(tmp_path, abilities={"special": {
        "clip": _SOLO_CLIP, "duration": 1,
        "steps": [{"wait": 0.1}, {"move": {"speed": 9}}, {"beam": {"duration": 1}}]}}))
    state = next(c for c in main.components if c.name == "State Special Ability")
    assert "Kit Talent" not in EF.named(state, "on_exit_deactivate").text


@needs_corpus
@needs_install
def test_a_scratch_button_set_to_none_is_cut_from_the_shared_base(tmp_path):
    """`frame.abilities.dash = "none"`: the hero's dash controller points at no
    state, as the base's empty slots do. Left out, Hero_Common's dash stays."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile

    def dash_state(files):
        main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
        ef = EntityFile(main.read_bytes(), "Hero_Solo")
        names = [c.name for c in ef.graph().components]
        if "Dash Ability Controller" not in names:
            return None
        return next(f.text for f in EF.fields(ef.component("Dash Ability Controller"))
                    if f.name == "ref_2")

    assert dash_state(_solo(tmp_path / "a")) is None            # inherited, not written
    off = dash_state(_solo(tmp_path / "b", abilities={"dash": "none"}))
    assert off is not None and "(none)" in off
    with pytest.raises(ContentError, match="a button is one of"):
        _solo(tmp_path / "c", abilities={"nope": "none"})


@needs_corpus
@needs_install
@pytest.mark.parametrize("value", ["off", False, 3, ["clip"]])
def test_a_button_that_is_not_a_table_or_none_is_refused(tmp_path, value):
    """A typo such as `dash = "off"` is a ContentError, not a Python traceback,
    on a scratch hero and on a clone with `frame` alike."""
    with pytest.raises(ContentError, match=r"frame\.abilities\.dash: a button is a table"):
        _solo(tmp_path / "a", abilities={"dash": value})
    with pytest.raises(ContentError, match=r"frame\.abilities\.dash: a button is a table"):
        heros.emit("m", ContentDef(kind="hero", id="Self", fields={
            "base": "Kintaro", "frame": {
                "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
                "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
                "abilities": {"dash": value}}}), tmp_path / "b")


@needs_corpus
@needs_install
def test_a_scratch_anim_step_is_refused_not_dropped(tmp_path):
    """A kit `anim` step swaps a clone's clip; on a scratch hero nothing would
    swap it, so it is refused and points at the button's `clip`."""
    ok = {"clip": _SOLO_CLIP, "duration": 0.9}
    with pytest.raises(ContentError, match=r"frame\.abilities\.<slot>\.clip"):
        _solo(tmp_path / "a", abilities={"power": {**ok, "steps": [{"anim": _SOLO_CLIP}]}})
    with pytest.raises(ContentError, match=r"frame\.hooks\[0\]\.steps.*clip"):
        _solo(tmp_path / "b", abilities={"power": ok}, hooks=[{
            "when": "State Power Ability",
            "steps": [{"repeat": 2, "steps": [{"anim": _SOLO_CLIP}]}]}])


@needs_corpus
@needs_install
def test_frame_hooks_build_a_timeline_on_their_state(tmp_path):
    files = _solo(tmp_path / "a", abilities={"power": {"clip": _SOLO_CLIP, "duration": 0.9}},
                  hooks=[{"when": "State Power Ability", "steps": [{"fire": _SPIKE}]}])
    g = _solo_main(files)
    shots = [c.name for c in g.components if " Shot " in c.name and c.name.startswith("Kit ")]
    assert shots, "the hook built no shot"
    plain = _solo(tmp_path / "b", abilities={"power": {"clip": _SOLO_CLIP, "duration": 0.9}})
    assert not [c for c in _solo_main(plain).components if c.name.startswith("Kit Talent")]


@needs_corpus
@needs_install
def test_a_frame_hook_can_hang_on_a_named_event(tmp_path):
    """`event = "ENEMY_DEAD_AROUND"`: a listener of the hero's own switches a new
    state on, and the hook's timeline hangs on that state. The listener is
    Hero_Common's own for the same event, field for field."""
    from rsmm.engine import corpus
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    files = _solo(tmp_path / "a", abilities={"power": {"clip": _SOLO_CLIP, "duration": 0.9}},
                  hooks=[{"event": "ENEMY_DEAD_AROUND", "steps": [{"fire": _SPIKE}]}])
    g = _solo_main(files)
    assert [c.name for c in g.components if " Shot " in c.name and c.name.startswith("Kit ")]
    own = next(c for c in g.components if c.cls == "oCEntityCpntNamedEventListenerSettings"
               and c.name == "ENEMY_DEAD_AROUND Event Listener")
    shipped = EG.parse(corpus.read("EntitySettings/Heroes/Hero_Common/Hero_Common.entity.ot"
                                   ".EntitySettingsResource.gen"), "Hero_Common")
    base = next(c for c in shipped.components if c.name == "ENEMY_DEAD_AROUND Event Listener")

    def shape(c):
        return {f.name: f.text.split("<-")[0].strip() for f in EF.fields(c)
                if f.name != "on_event"}
    assert shape(own) == shape(base)
    on = next(f.text for f in EF.fields(own) if f.name == "on_event")
    assert on.endswith("Event On ENEMY_DEAD_AROUND")


@needs_corpus
@needs_install
def test_frame_hooks_on_one_event_share_its_state_and_listener(tmp_path):
    """Two hooks on the same event build one state and one listener, and both
    hooks' shots hang on that state."""
    files = _solo(tmp_path / "a", abilities={"power": {"clip": _SOLO_CLIP, "duration": 0.9}},
                  hooks=[{"event": "ABILITY_EXIT", "steps": [{"fire": _SPIKE}]},
                         {"event": "ABILITY_EXIT", "steps": [{"fire": _SPIKE, "speed": 20}]}])
    g = _solo_main(files)
    assert [c.name for c in g.components].count("Event On ABILITY_EXIT") == 1
    assert [c.name for c in g.components].count("ABILITY_EXIT Event Listener") == 1
    state = next(c for c in g.components if c.name == "Event On ABILITY_EXIT")
    shots = [r.path for r in state.refs if " Shot " in r.path]
    assert len(shots) == 2, shots


@needs_corpus
@needs_install
@pytest.mark.parametrize("hook", [
    {"event": "A", "when": "State X", "steps": [{"wait": 1}]},
    {"event": "", "steps": [{"wait": 1}]}, {"event": "A", "steps": []}])
def test_a_frame_hook_names_a_state_or_an_event_not_both(tmp_path, hook):
    with pytest.raises(ContentError, match=r"hooks\[0\]"):
        _solo(tmp_path, hooks=[hook])


@needs_corpus
@needs_install
def test_a_hit_step_spawns_a_copy_owned_by_this_hero(tmp_path):
    """Kintaro's delayed AOE takes its damage from an owner of type
    Hero_Kintaro only: spawned by another hero it hit for nothing (play test
    2026-12-12). The hero fires a copy whose collector names it, its spawner
    values on the copy's numbers."""
    from rsmm.engine import entity_graph as EG
    files = _solo(tmp_path, abilities={"power": {"clip": _SOLO_CLIP, "duration": 0.9}},
                  hooks=[{"when": "State Power Ability",
                          "steps": [{"hit": {"radius": 5, "damage": 50}}]}])
    copy = next(p for p in files if "_Lent" in p.name and p.name.endswith(".gen"))
    raw = copy.read_bytes()
    assert b"Hero_Kintaro.entity.ot" not in raw and b"Hero_Solo.entity.ot" in raw
    theirs = {c.guid for c in EG.parse(raw).components}
    svs = [c for c in _solo_main(files).components
           if c.cls == "oCEntityCpntSpawnerValueSettings"
           and c.name.startswith("Kit Talent 1 Hit 1")]
    assert len(svs) == 3 and all(any(r.guid in theirs for r in c.refs) for c in svs)


@needs_corpus
@needs_install
def test_a_hit_step_counts_as_its_buttons_or_actions_ability(tmp_path):
    """A button's `hit` steps count as that button's damage, and a talent
    action's as its `on` ability's: the hero gets a copy of the AOE per
    ability, its damage records' ability type set (Kintaro's counts as
    SPECIAL, 2), and each spawner fires the copy for its ability (#678)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine.hero_ability import DAMAGE_TYPE
    files = _solo(tmp_path, abilities={"power": {
        "clip": _SOLO_CLIP, "duration": 0.9, "steps": [{"hit": {"radius": 3}}]}},
        talents=[{"name": "Echo", "description": "x",
                  "actions": [{"on": "attack", "steps": [{"hit": {"radius": 2}}]}]}])
    copies = {p.name.split(".")[0]: p for p in files
              if "_Hit_" in p.name and p.name.endswith(".gen")}
    assert set(copies) == {"Hero_Solo_Hit_Power", "Hero_Solo_Hit_Attack"}
    for name, slot in (("Hero_Solo_Hit_Power", "power"), ("Hero_Solo_Hit_Attack", "attack")):
        g = EG.parse(copies[name].read_bytes())
        dmg = [c for c in g.components if c.cls == "oCDtEntityCpntDamageSettings"]
        assert dmg and all(next(f.text for f in EF.fields(c) if f.name == "value_35")
                           == f"int {DAMAGE_TYPE[slot]}" for c in dmg)
    main = _solo_main(files)
    spawned = {c.name: c.literals for c in main.components
               if c.cls == "oCEntityCpntEntitySpawnerSettings" and " Hit " in c.name}
    assert any(any("Hero_Solo_Hit_Power" in x for x in lit) for lit in spawned.values())
    assert any(any("Hero_Solo_Hit_Attack" in x for x in lit) for lit in spawned.values())
    # Each spawner's radius, damage and delay point into the copy it fires:
    # the values share a group, and POWER's went into the ATTACK copy, so its
    # hit dealt nothing (play test 2026-12-12).
    by_guid = {c.guid: c for c in main.components}
    for v in main.components:
        if v.cls != "oCEntityCpntSpawnerValueSettings" or not v.refs:
            continue
        sp = by_guid.get(v.refs[0].guid)
        if sp is None or sp.name not in spawned:
            continue
        copy = next(x for x in spawned[sp.name] if "_Hit_" in x)
        assert any(copy in x for x in v.literals), (v.name, v.literals)


@needs_corpus
@needs_install
def test_a_zone_step_emits_self_contained_zone_with_button_damage_type_and_forward(tmp_path):
    """Row 5 (#674): ``zone`` spawns a self-contained lasting zone copy whose
    damage counts as its button's ability, with ``Radius`` / ``Damage Multiplier``
    spawner values and optional ``forward`` offset on the aim node."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine.hero_ability import DAMAGE_TYPE
    files = _solo(tmp_path, abilities={"power": {
        "clip": _SOLO_CLIP, "duration": 0.9,
        "steps": [{"wait": 0.15}, {"zone": {"radius": 6, "damage": 40}, "forward": 4}]}})
    copies = {p.name.split(".")[0]: p for p in files
              if "_Zone_" in p.name and p.name.endswith(".gen")}
    assert set(copies) == {"Hero_Solo_Zone_Power"}
    zone_graph = EG.parse(copies["Hero_Solo_Zone_Power"].read_bytes())
    dmg = [c for c in zone_graph.components if c.cls == "oCDtEntityCpntDamageSettings"]
    assert dmg and all(EF.named(c, "value_35").text == f"int {DAMAGE_TYPE['power']}" for c in dmg)

    main = _solo_main(files)
    by_guid = {c.guid: c for c in main.components}
    spawners = [c for c in main.components
                if c.cls == "oCEntityCpntEntitySpawnerSettings" and " Zone " in c.name]
    assert len(spawners) == 1
    sp = spawners[0]
    assert any("Hero_Solo_Zone_Power" in x for x in sp.literals)

    svs = {v.name: v for v in main.components
           if v.cls == "oCEntityCpntSpawnerValueSettings" and v.refs
           and v.refs[0].guid == sp.guid}
    assert len(svs) == 2
    for v in svs.values():
        assert any("Hero_Solo_Zone_Power" in x for x in v.literals)
    vals = {EF.named(v, "value").text for v in svs.values()}
    assert any("f32 6" in x for x in vals) and any("f32 0.4" in x for x in vals)

    aim = next(by_guid[r.guid] for r in sp.refs
               if r.guid in by_guid and by_guid[r.guid].cls == "oCEntityCpnt3dNodeSettings")
    assert "f32 4" in EF.named(aim, "obj_4").text

    # Kit Aim and its cloned Zone aim node must use entity-facing direction mode
    # (00 00 00 00), not world +Z (02 00 00 00), and spawners must link both
    # position and launch_direction to their aim node.
    def dir_mode(node):
        toks = list(EG.tokens(node))
        locs = [i for i, t in enumerate(toks)
                if t.kind == "object" and t.text == "oCEntity3dLocatorSettings"]
        sub = toks[locs[0]:]
        nlocs = [i for i, t in enumerate(sub)
                 if t.kind == "object" and t.text == "oCEntity3dNodeCpntLocatorSettings"]
        return sub[nlocs[1] - 1].text

    by_name = {c.name: c for c in main.components}
    assert dir_mode(by_name["Kit Aim"]) == "00 00 00 00"
    assert dir_mode(aim) == "00 00 00 00"
    for spawner, aim_name in ((by_name["Kit Projectile Spawner"], "Kit Aim"), (sp, aim.name)):
        assert aim_name in EF.named(spawner, "position").text
        assert aim_name in EF.named(spawner, "launch_direction").text


@needs_corpus
@needs_install
@pytest.mark.parametrize("hooks,msg", [
    ("State X", "list of"), ([], "list of"), (["State X"], "list of"),
    ([{"steps": [{"wait": 1}]}], r"hooks\[0\]"),
    ([{"when": "", "steps": [{"wait": 1}]}], r"hooks\[0\]"),
    ([{"when": "State X", "steps": []}], r"hooks\[0\]"),
    ([{"when": "State X", "steps": [{"wait": 1}], "replace": True}], r"hooks\[0\]"),
])
def test_bad_frame_hooks_are_refused(tmp_path, hooks, msg):
    with pytest.raises(ContentError, match=msg):
        _solo(tmp_path, hooks=hooks)


@needs_corpus
@needs_install
@pytest.mark.parametrize("card", ["talent", "ultimate"])
@pytest.mark.parametrize("action,msg", [
    ({"on": "power", "fire": "Heroes/Hero_Red/Hero_Red_Projectile_Spike", "angles": [-15, 15]},
     r"actions\[0\] takes no angles, fire; .* \(fire goes in steps\)"),
    ({"on": "power"}, r"actions\[0\] does nothing"),
    ({"steps": [{"heal": 1}]}, r"actions\[0\] is \{ on"),
    ({"on": "power", "steps": [{"hit": {"damage": [100, 120, 140, 160]}}]},
     "hit damage is one number"),
    ({"on": "power", "hits": [{"at": 0.1, "damage": [100, 120, 140, 160]}]},
     r"hits\[1\]\.damage = \[100, 120, 140, 160\]: one number"),
])
def test_an_action_that_would_do_nothing_is_refused(tmp_path, card, action, msg):
    """`fire` beside `on` built a card whose action fired nothing, and a number
    per rarity raised a bare TypeError."""
    cards = ({"talents": [{"name": "Echo", "actions": [action]}]} if card == "talent"
             else {"ultimates": {"Ultimate 1 Upgrade 1": {"actions": [action]}}})
    with pytest.raises(ContentError, match=msg):
        _solo(tmp_path, **cards)


@needs_corpus
@needs_install
def test_an_ultimate_cards_action_steps_are_built(tmp_path):
    """Its `hits` were built and its `steps` were dropped."""
    from rsmm.engine import entity_fields as EF
    main = {c.name: c for c in _solo_main(_solo(tmp_path, ultimates={
        "Ultimate 1 Upgrade 1": {"title": "Volley", "actions": [{"on": "power", "steps": [
            {"fire": "Heroes/Hero_Red/Hero_Red_Projectile_Spike"}]}]}})).components}
    action = main["Skill Ultimate 1 Upgrade 1 Action 1"]
    fired = next(f for f in EF.fields(action) if f.name == "activates").items
    assert len(fired) == 1
    spawner = main[fired[0].text.rsplit("\\", 1)[-1].strip()]
    assert any("Hero_Red_Projectile_Spike" in x for x in spawner.literals)


@needs_corpus
@needs_install
def test_a_scratch_hero_refusal_names_the_frame_counterpart(tmp_path):
    with pytest.raises(ContentError) as e:
        heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
            "frame": dict(_SOLO_FRAME), "kit": {}, "attacks": {}, "talents": {},
            "transform": {}, "own_entity": True}), tmp_path)
    msg = str(e.value)
    assert "kit to frame.abilities" in msg and "frame.hooks" in msg
    assert "attacks to frame.projectiles" in msg and "talents to frame.talents" in msg
    assert "transform has no frame counterpart yet" in msg
    assert "own_entity has no frame counterpart: a frame hero always has its own entities" in msg
    assert "effects" not in msg and "albedo" not in msg      # only what was passed


@needs_corpus
@needs_install
def test_a_frame_clone_hero_takes_a_none_button(tmp_path):
    """`_frame_family` (a clone with `frame`) reads each button as a table;
    `"none"` is skipped there and cuts the slot, as on a scratch hero."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    files = heros.emit("m", ContentDef(kind="hero", id="Self", fields={
        "base": "Kintaro", "frame": {
            "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "abilities": {"dash": "none"}}}), tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Self.entity.ot.EntitySettingsResource.gen")
    ef = EntityFile(main.read_bytes(), "Hero_Self")
    dash = next(f.text for f in EF.fields(ef.component("Dash Ability Controller"))
                if f.name == "ref_2")
    assert "(none)" in dash
    with pytest.raises(ContentError, match="a button is one of"):
        heros.emit("m", ContentDef(kind="hero", id="Self", fields={
            "base": "Kintaro", "frame": {
                "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
                "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
                "abilities": {"nope": "none"}}}), tmp_path / "b")


@needs_corpus
def test_a_frame_clone_hero_refuses_a_paid_heros_button(tmp_path):
    """A clone with `frame` checks what its lent buttons bring in, as a hero
    written from scratch does: Merlin's Fireball is paid DLC."""
    with pytest.raises(ContentError, match="paid DLC hero"):
        _emit(tmp_path, id="Self", frame={"abilities": {"power": {
            "template": "Merlin: Secondary Secondary"}}})


@needs_corpus
def test_a_scratch_heros_effect_edit_is_preloaded_by_its_own_cache(tmp_path):
    """`set_effect` on a hero written from scratch: no shipped cache preloads
    the hero, but the cache it writes lists the new look. A look no shipped
    cache lists is still refused."""
    from rsmm.engine import ability_edit as AE
    from rsmm.engine.entity_graph_edit import EntityFile
    flames = "Settings\\Avalon\\Ambient_Flames_Small_01.vfx.ot"   # a map's look

    def emit(look, out):
        return heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "abilities": {"special": {"template": "Piper: Secondary"}},
            "edits": [{"set_effect": "Fx_Secondary_Channel", "value": look}]}}), out)
    files = emit(flames, tmp_path / "a")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    ef = EntityFile(main.read_bytes(), "Hero_Solo")
    assert AE._looks(ef, "Ability Secondary\\Fx_Secondary_Channel") == {flames}
    cache = next(p for p in files if p.name == "Solo.herodef.UsedRscCache.ot").read_bytes()
    assert f"FX|{flames}|oCScheduledVfxSettings".encode() in cache
    with pytest.raises(ContentError, match="no shipped preload cache lists"):
        emit("Settings\\Nowhere\\Not_A_Look.vfx.ot", tmp_path / "b")


@needs_corpus
def test_a_scratch_hero_lends_a_donors_part_with_what_it_reaches(tmp_path):
    """`lend` in frame.edits: Piper's Defense blast, copied from its event the
    way a template copies a button (her FX file's parts included), started by
    nothing until a step links it (Sforzando: the Special's activate fires it)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG

    def emit(edits, out):
        return heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "abilities": {"special": {"template": "Piper: Secondary"}},
            "edits": edits}}), out)
    files = emit([{"lend": "Event Defensive Ability Active", "from": "Piper"},
                  {"add_link": "Event Secondary Ability Activate.activates",
                   "to": "Event Defensive Ability Active"}], tmp_path / "a")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    g = EG.parse(main.read_bytes(), "Hero_Solo")
    names = {c.name for c in g.components if c.group == "Ability Defensive"}
    assert {"Defensive Ability Attack", "Fx Defensive Ability Blast"} <= names
    act = next(c for c in g.components if c.name == "Event Secondary Ability Activate")
    assert any("Ability Defensive\\Event Defensive Ability Active" in f.text
               for f in EF.fields(act))
    with pytest.raises(ContentError, match="lend needs from"):
        emit([{"lend": "Event Defensive Ability Active"}], tmp_path / "b")
    with pytest.raises(ContentError, match="own system"):
        emit([{"lend": "Defensive Ability Controller", "from": "Piper"}], tmp_path / "c")


@needs_corpus
def test_a_lent_buttons_spawned_entity_reads_the_hero_and_gets_its_spawner_values(tmp_path):
    """A lent spawner whose entity reads its donor's own button parts fires a
    copy of the hero's own: Melusine's wave sizes its hit from her width and
    lengths, which it now reads, live, from the hero's lent copies; her talent
    reads are left alone. A lent spawner value (Piper's zone duration) sets its
    number on that copy, not on a part of the hero."""
    from rsmm.engine import ability_template as AT
    from rsmm.engine import entity_graph as EG
    from rsmm.engine.entity_graph_edit import EntityFile
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "abilities": {"power": {"template": "Melusine: Secondary"},
                      "special": {"template": "Piper: Secondary"}}}}), tmp_path)
    main_ref = "Heroes\\Hero_Common\\Hero_Solo.entity.ot"
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    ef = EntityFile(main.read_bytes(), "Hero_Solo")
    mine = {c.guid: c.name for c in ef.graph().components}
    copies = {p.name.split(".")[0]: EG.parse(p.read_bytes(), p.name.split(".")[0])
              for p in files if "_Lent" in p.name}
    spawned = {c.name: AT.spawned_entity(c) for c in ef.graph().components
               if c.cls == AT._SPAWNER}
    wave = copies[spawned["Secondary Ability Spawner"].rsplit("\\", 1)[-1][:-10]]
    reads = {c.name: c for c in wave.components if c.cls == AT._GET_VALUE}
    for gv, part in (("Owner Width Get Value", "Secondary Ability Attack Width"),
                     ("Owner Max Length Get Value", "Secondary Ability Attack Max Length")):
        assert main_ref in reads[gv].literals
        assert mine.get(reads[gv].refs[-1].guid) == part
    assert "Heroes\\Hero_Melusine\\Hero_Melusine.entity.ot" in reads["Owner Skill Heal"].literals
    zone = copies[spawned["Secondary Ability Zone Spawner Static"].rsplit("\\", 1)[-1][:-10]]
    in_zone = {c.guid: c.name for c in zone.components}
    sv = ef.component("Secondary Ability Duration Spawn Value")
    assert [in_zone.get(pk.guid) for pk in AT.deep_picks(ef, sv, AT._children(ef))
            if pk.guid not in mine] == ["Duration"]


@needs_corpus
def test_a_lend_repoints_only_its_own_groups_links_into_the_shared_entity(tmp_path, monkeypatch):
    """Lent spawners in different groups fire one shipped entity with different
    reads, so each gets its own copy: a call for another group must leave this
    group's spawner values and links on the shipped entity for its own call."""
    from rsmm.engine import ability_template as AT
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_kit as HK
    from rsmm.engine.entity_graph_edit import EntityFile, _rewrite_header
    seen = {}
    real = HK.lent_reads

    def spy(main, scope, **kw):
        seen["main"], seen["read"] = main, kw["read"]
        return real(main, scope, **kw)
    monkeypatch.setattr(HK, "lent_reads", spy)
    heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "abilities": {"special": {"template": "Piper: Secondary"}}}}), tmp_path)
    ef = EntityFile(seen["main"], "Hero_Solo")
    ent = "Heroes\\Hero_Piper\\Hero_Piper_Fortissimo_Zone.entity.ot"
    a = "Heroes\\Hero_Common\\Hero_Solo_Lent1.entity.ot"
    b = "Heroes\\Hero_Common\\Hero_Solo_Lent2.entity.ot"
    theirs = {c.guid for c in EG.parse(seen["read"](ent)).components}

    def state():
        kids = AT._children(ef)
        vals = {c.name: next(r for r in (ent, a, b) if r in c.literals)
                for c in ef.graph().components
                if c.cls == "oCEntityCpntSpawnerValueSettings"}
        links = sum(pk.guid in theirs for c in ef.graph().components
                    for pk in AT.deep_picks(ef, c, kids))
        return vals, links
    before, links = state()
    assert set(before.values()) == {ent} and links
    HK._repoint_into_copy(ef, ent, b, seen["read"], "Ability Other")
    assert state() == (before, links)
    # Groups nest with "/": parts in a subgroup belong to the lent group too.
    for c in ef.graph().components:
        if c.group == "Ability Secondary":
            ef.objects[c.index - 1][:] = _rewrite_header(
                bytes(ef.objects[c.index - 1]), c.name, "Ability Secondary/Sub")
    assert {c.group for c in ef.graph().components} >= {"Ability Secondary/Sub"}
    HK._repoint_into_copy(ef, ent, a, seen["read"], "Ability Secondary")
    vals, left = state()
    assert set(vals.values()) == {a} and left == 0


def _lent_copies(files, hid="Solo"):
    from rsmm.engine import entity_graph as EG
    return {p.name.split(".")[0]: EG.parse(p.read_bytes(), p.name.split(".")[0])
            for p in files if f"Hero_{hid}_Lent" in p.name}


@needs_corpus
def test_two_donors_lent_parts_of_one_name_are_each_read_by_their_own_copy(tmp_path):
    """Beowulf's and the Snow Queen's Ultimate 1 each have an `Ability Ultimate 1
    Damage Multiplier`; the second is lent as `... (Snow_Queen)`, and her
    spawned entity reads that one, not Beowulf's."""
    from rsmm.engine.entity_graph_edit import EntityFile
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "abilities": {"ultimate": {"template": "Beowulf: Ultimate 1"},
                      "special": {"template": "Snow_Queen: Ultimate 1"}}}}), tmp_path)
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    mine = {c.guid: c.name for c in EntityFile(main.read_bytes(), "Hero_Solo").graph().components}
    seen = {}
    for g in _lent_copies(files).values():
        for c in g.components:
            if c.cls == "oCEntityCpntGetValueSettings" and c.refs and c.refs[-1].guid in mine:
                seen.setdefault(mine[c.refs[-1].guid], 0)
                seen[mine[c.refs[-1].guid]] += 1
    assert "Ability Ultimate 1 Damage Multiplier" in seen
    assert "Ability Ultimate 1 Damage Multiplier (Snow_Queen)" in seen


@needs_corpus
def test_a_lent_copy_sends_a_shared_base_read_to_the_hero(tmp_path, monkeypatch):
    """A lent spawner's entity can read parts every hero has through the donor's
    own entity (Hero_Common's AP, Vitality); its copy has them read the hero,
    as a pet's copy does."""
    from rsmm.engine import hero_kit as HK
    seen = []
    real = HK.lent_reads

    def spy(main, scope, **kw):
        out = real(main, scope, **kw)
        seen.extend(kw["copies"])
        return out
    monkeypatch.setattr(HK, "lent_reads", spy)
    heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "abilities": {"power": {"template": "Geppetto: Ultimate 2"}}}}), tmp_path)
    shared = [(c, r["part"]) for c in seen for r in HK.owner_reads(c.source) if not r["own"]]
    assert shared
    assert all(c.reads.get(part, "absent") is None for c, part in shared)


def _solo_edits(tmp_path, abilities, edits):
    b = chr(92)
    return heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": f"Characters{b}Heroes{b}Kintaro{b}Kintaro_GEO.fbx",
        "material": f"Characters{b}Heroes{b}Kintaro{b}Textures{b}M_Kintaro.mat.ot",
        "abilities": abilities, "edits": edits}}), tmp_path)


@needs_corpus
def test_a_spawner_lent_by_an_edit_fires_a_copy_of_the_heros_own(tmp_path):
    """`lend` in frame.edits reaches Melusine's wave spawner: like a template
    button's, it fires a `_Lent` copy that reads the hero, not her."""
    files = _solo_edits(tmp_path, {}, [{"lend": "State Secondary Ability", "from": "Melusine"}])
    assert any("_Lent" in p.name for p in files)


@needs_corpus
def test_an_edit_lend_reuses_the_parts_a_template_button_of_that_donor_copied(tmp_path):
    from rsmm.engine import entity_graph as EG
    files = _solo_edits(
        tmp_path, {"special": {"template": "Piper: Secondary"}},
        [{"lend": "Event Secondary Ability Activate", "from": "Piper"}])
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    names = [c.name for c in EG.parse(main.read_bytes(), "Hero_Solo").components]
    assert not [n for n in names if "(Piper" in n]


@needs_corpus
def test_two_edit_lends_from_one_donor_build(tmp_path):
    from rsmm.engine import entity_graph as EG
    files = _solo_edits(
        tmp_path, {"special": {"template": "Piper: Secondary"}},
        [{"lend": "Event Secondary Ability Activate", "from": "Piper"},
         {"lend": "State Secondary Ability", "from": "Piper"}])
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    names = [c.name for c in EG.parse(main.read_bytes(), "Hero_Solo").components]
    assert len(names) == len(set(names))


@needs_corpus
def test_lent_reads_resolves_numeric_suffix_disambiguated_donor_parts():
    """``lent_reads`` resolves donor parts disambiguated with ``(<Donor> 2)``
    both via minted GUID when ``seed`` is passed and via numeric suffix when
    ``seed`` is omitted."""
    from rsmm.engine import ability_template as AT
    from rsmm.engine import hero_frame as HF
    from rsmm.engine import hero_kit as HK
    from rsmm.engine.entity_graph_edit import EntityFile

    def read(ref: str):
        return corpus.read(
            "EntitySettings/" + ref.replace("\\", "/") + ".EntitySettingsResource.gen")

    hc = HF.common(read)
    scope = "Hero_T"
    from rsmm.engine import talent_writer as TW
    ef = EntityFile(HF.main_frame(f"Heroes\\{scope}\\{scope}_FX.entity.ot",
                                  HF.guid(scope, "main")), scope)
    TW.TalentWriter(ef, "k", "Kit").state(HF.KIT_EVENT, flags=TW.EVENT)
    # Pre-seed the un-suffixed and first-suffix names so Melusine's lent part
    # gets the numeric suffix "(Melusine 2)".
    ef.clone(["Secondary Ability Attack Width"], seed="pre1",
             source=EntityFile(read("Heroes\\Hero_Melusine\\Hero_Melusine.entity.ot"),
                               "Hero_Melusine"))
    ef.clone(["Secondary Ability Attack Width"],
             rename={"Secondary Ability Attack Width": "Secondary Ability Attack Width (Melusine)"},
             seed="pre2",
             source=EntityFile(read("Heroes\\Hero_Melusine\\Hero_Melusine.entity.ot"),
                               "Hero_Melusine"))
    HF.fill_slot(ef, hc, "Primary Ability Controller", seed="s")
    AT.lend(ef, hc, read, AT.Template.parse("Melusine: Secondary", {}),
            slot_ctl="Primary Ability Controller", seed="s", sink=HF.KIT_EVENT)
    assert any(c.name == "Secondary Ability Attack Width (Melusine 2)"
               for c in ef.graph().components)
    raw = ef.to_bytes()

    copies_seeded: list[HK.Copy] = []
    HK.lent_reads(raw, scope, hid="T", folder="Hero_Common", copies=copies_seeded,
                  read=read, seed="s")
    want = "Secondary Ability Attack Width (Melusine 2)"
    assert any(cp.reads.get("Owner Width Get Value") == want for cp in copies_seeded)

    copies_unseeded: list[HK.Copy] = []
    HK.lent_reads(raw, scope, hid="T", folder="Hero_Common", copies=copies_unseeded, read=read)
    assert any(cp.reads.get("Owner Width Get Value") == want for cp in copies_unseeded)


@needs_corpus
@needs_install
def test_check_scratch_catches_broken_owner_reads_and_missing_preloads_in_copies(tmp_path):
    """``_check_scratch`` validates ``copy_blobs`` directly: a broken
    owner-read GUID or an unpreloaded resource inside a ``_Lent`` copy fails
    the build."""
    from rsmm.engine import hero_cook as H
    from rsmm.engine import hero_kit as HK
    from rsmm.engine import rsc_cache as RC
    from rsmm.engine.entity_graph_edit import EntityFile
    from rsmm.sdk.kinds import heros as HMod

    files = HMod.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "abilities": {"power": {"template": "Melusine: Secondary"}}}}), tmp_path)
    app = H.pristine_app_settings(HMod._game_dir())
    main_ref = "Heroes\\Hero_Common\\Hero_Solo.entity.ot"
    fx_ref = "Heroes\\Hero_Common\\Hero_Solo_FX.entity.ot"
    main_b = next(p for p in files
                  if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen").read_bytes()
    fx_b = next(p for p in files
                if p.name == "Hero_Solo_FX.entity.ot.EntitySettingsResource.gen").read_bytes()
    lent_p = next(p for p in files if "Hero_Solo_Lent" in p.name)
    lent_ref = f"Heroes\\Hero_Common\\{lent_p.name.removesuffix('.EntitySettingsResource.gen')}"
    lent_b = lent_p.read_bytes()
    cache = next(p for p in files if p.name == "Solo.herodef.UsedRscCache.ot").read_bytes()
    lines = set(RC.parse(cache))
    alias = H.Alias(H.alias_guid("m", "Solo"), "Hero_Solo", main_ref)
    entities = {main_ref: main_b, fx_ref: fx_b}

    # Baseline passes
    HMod._check_scratch("Solo", entities, app, alias, lines, {lent_ref: lent_b})

    # 1. Broken owner read inside the _Lent copy
    lef = EntityFile(lent_b, "Hero_Solo_Lent1")
    HK.point(lef, "Owner Width Get Value", "value", b"\xab" * 16, "[Value] Hero_Solo\\Broken")
    with pytest.raises(ContentError, match="wiring problem.*which has no such part"):
        HMod._check_scratch("Solo", entities, app, alias, lines, {lent_ref: lef.to_bytes()})

    # 2. Missing preload resource inside the _Lent copy (both without and with
    # a restamped donor baseline)
    from rsmm.engine import entity_check as CK
    from rsmm.engine import entity_strings as ES
    weak = next(p for p in sorted(CK.resource_paths(lent_b)) if p != main_ref)
    bad_rsc = ES.replace_strings(lent_b, {weak: "Heroes\\Nowhere\\Unpreloaded.entity.ot"})
    with pytest.raises(ContentError, match="wiring problem.*Unpreloaded"):
        HMod._check_scratch("Solo", entities, app, alias, lines, {lent_ref: bad_rsc})
    with pytest.raises(ContentError, match="wiring problem.*Unpreloaded"):
        HMod._check_scratch("Solo", entities, app, alias, lines, {lent_ref: bad_rsc},
                            {lent_ref: lent_b})


@needs_corpus
@needs_install
def test_frame_skins_matches_beowulf_irregular_body_slot(tmp_path):
    """Beowulf's Default skin names its body slot ``Chatacter Mesh Beowulf
    Material Value`` (#577); ``frame.skins`` matches it instead of failing on
    the two weapon ``Mesh Material Value`` slots."""
    from rsmm.engine import hero_cook as H
    from rsmm.engine import herodef_skins as HS
    from rsmm.sdk.kinds import heros as HMod
    from rsmm.sdk.kinds.skins import frame_materials

    HMod.emit("m", ContentDef(kind="hero", id="BeoFrame", fields={"frame": {
        "rig": "Hero_Beowulf",
        "mesh": r"Characters\Heroes\Beowulf\Beowulf_GEO.fbx",
        "material": r"Characters\Heroes\Beowulf\Textures\M_Beowulf.mat.ot",
        "skins": [{"from": "Yggdrasil"}],
    }}), tmp_path)
    hero = tmp_path / HMod._rel("BeoFrame")
    skins = HS.skins(hero.read_bytes())
    assert [s.entity.rsplit("\\", 1)[-1] for s in skins] == [
        "Hero_BeoFrame_Default.entity.ot",
        "Hero_BeoFrame_Yggdrasil.entity.ot",
    ]
    ygg = tmp_path / H.entity_rel(skins[1].entity)
    mats = frame_materials(ygg.read_bytes())
    assert "M_BeowulfYggdrasil" in mats["Base\\Character Mesh Material Value"]


@needs_corpus
@needs_install
def test_frame_fire_step_sets_moment_count_root_id_and_juliet_damage(tmp_path):
    """Frame ``steps`` set ``count = 1`` on moment timers, set ``Root ID Value = 1``
    when ``root`` is used, and forward ``damage``/``stagger`` to
    ``Hero_Juliet_Spawned_Attack_Base`` for Juliet's projectiles (#523)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile
    from rsmm.sdk.kinds import heros as HMod

    files = HMod.emit("m", ContentDef(kind="hero", id="ProjFix", fields={"frame": {
        "rig": "Hero_Kintaro",
        "mesh": r"Characters\Heroes\Kintaro\Kintaro_GEO.fbx",
        "material": r"Characters\Heroes\Kintaro\Textures\M_Kintaro.mat.ot",
        "abilities": {
            "attack": {"template": "Beowulf: Defensive"},
            "defense": {
                "clip": r"Characters\Heroes\Kintaro\Animations\Kintaro_Defense.fbx",
                "duration": 0.8,
                "steps": [
                    {"wait": 0.2},
                    {"fire": "Heroes/Hero_Red/Hero_Red_Projectile_Spike", "root": 1.5},
                    {"fire": "Heroes/Hero_Juliet/Hero_Juliet_Projectile", "damage": 200},
                ],
            },
        },
    }}), tmp_path)
    main = next(p for p in files if p.name == "Hero_ProjFix.entity.ot.EntitySettingsResource.gen")
    ef = EntityFile(main.read_bytes(), "Hero_ProjFix")
    shot1 = ef.component("Kit Talent 1 Shot 1")
    assert next(f.text for f in EF.fields(shot1) if f.name == "selector") == "(none)"
    assert next(f.text for f in EF.fields(shot1) if f.name == "placement") == "0"
    tmr = ef.component("Kit Talent 1 Moment 1 Timer")
    assert next(f.text for f in EF.fields(tmr) if f.name == "count") == "int 1"
    svs = [c for c in ef.graph().components if c.cls == "oCEntityCpntSpawnerValueSettings"]
    root_id = [c for c in svs
               if any(f.name == "target_value" and "Root ID Value" in f.text for f in EF.fields(c))]
    assert len(root_id) == 1
    assert next(f.text for f in EF.fields(root_id[0]) if f.name == "value") == "int 2"
    kit_proj = next(p for p in files if p.name.startswith("Hero_ProjFix_Kit")
                    and p.name.endswith(".EntitySettingsResource.gen"))
    kef = EntityFile(kit_proj.read_bytes(), kit_proj.name)
    root_flag = kef.component("Applies Root Debuff Flag")
    assert root_flag.override is not None and (root_flag.flags & 0x100)
    jul_dmg = [c for c in svs
               if any(f.name == "target_value" and "Hero_Juliet_Spawned_Attack_Base" in f.text
                      and "Damage Multiplier" in f.text for f in EF.fields(c))]
    assert len(jul_dmg) == 1
    assert next(f.text for f in EF.fields(jul_dmg[0]) if f.name == "value") == "f32 2"

@needs_corpus
@needs_install
def test_a_quest_reward_charge_pays_out_on_completion(tmp_path):
    """A TRAIT charge reward is not held on: its +1 sender fires as a state
    comes on. Left on the talent's owned state it paid out when the talent
    was picked; every list the stat grew moves to the complete state."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "abilities": {"power": {
            "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
            "duration": 0.9, "hits": [{"at": 0.3}]}},
        "talents": [{"name": "Power Hunger", "description": "• +{0}", "quest": {
            "count": "kill", "by": ["power"], "times": 12,
            "reward": {"add_stats": [{"stat": "Ability_Charge_Trait", "values": 1}]}}}]}}),
        tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    g = {c.name: c for c in EG.parse(main.read_bytes(), "Hero_Solo").components}

    def lists(part):
        return {f.name: f.text for f in EF.fields(g[part]) if f.kind == "ref[]"}
    owned, done = lists("Skill Power Hunger"), lists("State Power Hunger Quest Complete")
    assert not any("CHARGES_COUNTER" in t for t in owned.values())
    assert "COUNTER_INC" in done["activates"]
    assert any("COUNTER_DEC" in t for f, t in done.items() if f != "activates")


def _quest_hero(tmp_path, quest):
    """{part name: part} of a hero with one quest talent, "Power Hunger"."""
    from rsmm.engine import entity_graph as EG
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "abilities": {"power": {
            "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
            "duration": 0.9, "hits": [{"at": 0.3}]}},
        "talents": [{"name": "Power Hunger", "description": "• +{0} +{1} +{2}", "quest": {
            "count": "kill", "by": "power", "times": 12, **quest}}]}}), tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    return {c.name: c for c in EG.parse(main.read_bytes(), "Hero_Solo").components}


@needs_corpus
@needs_install
def test_a_quests_per_step_grows_with_its_count(tmp_path):
    """`per_step`: the modifier the talent holds reads the quest's counter times
    the card's number, through the same reads as Red's Primary Wolf Quest."""
    import struct

    from rsmm.engine import entity_check as CK
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import talent_quest as TQ
    from rsmm.engine import talent_writer as TW
    g = _quest_hero(tmp_path, {
        "reward": {"add_stats": [{"stat": "Attack power", "values": [10, 15, 20, 25],
                                  "percent": False}]},
        "per_step": [{"stat": "Attack power", "values": [1, 2, 3, 4], "percent": False},
                     {"stat": "Max health", "values": 0.01}]})

    def field(part, name):
        return next(f.text for f in EF.fields(g[part]) if f.name == name)
    steps = [n.removesuffix(" Total") for n in g if n.endswith(" Per Step Total")]
    assert len(steps) == 2
    held = field("Skill Power Hunger", "while_active")
    done = field("State Power Hunger Quest Complete", "while_active")
    for s in steps:
        product = field(f"{s} Total", "operations")
        assert "Power Hunger Quest Counter" in product and f"{s} Selector" in product
        assert f"{s} Total" in field(f"{s} Modifier", "amount")
        assert f"{s} Modifier" in held and f"{s} Modifier" not in done
    # points are stored as hundredths, as the reward's are
    assert "f32 0.04" in field(f"{steps[0]} Selector", "entries")
    # the card numbers the reward first, then what each count gives
    slots = [f.text for f in EF.fields(g["Skill String Desc Power Hunger"])
             if f.name.startswith("obj_")]
    assert ["Per Step" in t for t in slots] == [False, True, True]
    # the same reads as the shipped quest's
    red = {c.name: c for c in EG.parse(CK._corpus_reader(TQ.RED), "Hero_Red").components}
    count, result = (struct.pack("<I", k) for k in (TW.READ_COUNT, TW.READ_RESULT))
    for op in (g[f"{steps[0]} Total"], red["Skill Primary Wolf Quest DMG Operation"]):
        assert count in op.body
    for mod in (g[f"{steps[0]} Modifier"],
                red["Skill Primary Wolf Quest Gain AP On Kill Modifier"]):
        assert result in mod.body


@needs_corpus
@needs_install
@pytest.mark.parametrize("stat", ["More bleed damage", "Convert crit into damage",
                                  "Ability_Charge_Dash", "Ability_Charge_Trait"])
def test_a_quests_per_step_refuses_what_cannot_grow(tmp_path, stat):
    with pytest.raises(ContentError, match="does not grow by the step"):
        _quest_hero(tmp_path, {"per_step": [{"stat": stat, "values": 1}]})


@needs_corpus
@needs_install
def test_a_quest_reward_bleed_bonus_waits_for_completion(tmp_path):
    """More bleed damage is read through a bonus that tests the owned state,
    not through a part the owned state holds, so moving lists left it on from
    the pick. Its bonus tests the complete state too."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "abilities": {"power": {
            "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
            "duration": 0.9, "hits": [{"at": 0.3}]}},
        "talents": [{"name": "Power Hunger", "description": "• +{0}", "quest": {
            "count": "kill", "by": ["power"], "times": 12,
            "reward": {"add_stats": [{"stat": "More bleed damage", "values": 0.2}]}}}]}}),
        tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    g = {c.name: c for c in EG.parse(main.read_bytes(), "Hero_Solo").components}
    bonus = "\n".join(f.text for f in EF.fields(
        g["Skill Power Hunger Added More Bleed Damage Bonus"]))
    assert "State Power Hunger Quest Complete" in bonus


@needs_corpus
@needs_install
def test_an_entity_of_its_own_with_a_damage_owner_is_warned_about(tmp_path, caplog):
    """A bomb given its own Remote Damage Owner owns the Bleed it deals; once
    it despawns, the next Bleed on an enemy it hit calls a dead component and
    the game crashes (Blood Wolf, 2026-12-09). The shipped bomb has none."""
    skills = "Characters\\Heroes\\RED\\Animations\\Skills\\"

    def emit(edits):
        caplog.clear()
        heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
            "rig": "Hero_Red", "mesh": "Characters\\Heroes\\RED\\RED_wolf_GEO.fbx",
            "material": "Characters\\Heroes\\RED\\Textures\\M_RED_Wolf.mat.ot",
            "entities": {"Bomb": {"from": "Heroes/Hero_Red/Hero_Red_Bomb", "edits": edits}},
            "abilities": {"power": {"clip": skills + "RED_Wolf_Pimary_Bite_In.fbx",
                                    "duration": 0.9,
                                    "hits": [{"at": 0.45, "radius": 3, "damage": 250}]}},
        }}), tmp_path / "assets")
        return [r.getMessage() for r in caplog.records if "Remote Damage Owner" in r.getMessage()]

    assert emit([]) == []
    got = emit([{"clone": ["Remote Damage Owner"],
                 "from": "Character_Common/Character_Common"}])
    assert len(got) == 1 and "entities.Bomb" in got[0] and "crashes" in got[0]


@needs_corpus
def test_a_child_entity_can_lend_a_donors_part(tmp_path):
    """`lend` in a frame.entities edit (a summon): the entity gets its own
    empty event, then Piper's Defense blast lands in it, not in the hero."""
    from rsmm.engine import entity_graph as EG
    b = chr(92)
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": f"Characters{b}Heroes{b}Kintaro{b}Kintaro_GEO.fbx",
        "material": f"Characters{b}Heroes{b}Kintaro{b}Textures{b}M_Kintaro.mat.ot",
        "entities": {"Pet": {"from": f"Enemies{b}NPC_Common{b}Ally_Model.entity.ot",
                             "edits": [{"lend": "Event Defensive Ability Active",
                                        "from": "Piper"}]}}}}), tmp_path)
    pet = next(p for p in files if p.name == "Hero_Solo_Pet.entity.ot.EntitySettingsResource.gen")
    names = {c.name for c in EG.parse(pet.read_bytes(), "Hero_Solo_Pet").components}
    assert {"Event Kit Trigger", "Event Defensive Ability Active"} <= names


@needs_corpus
@needs_install
def test_a_projectiles_gain_tells_its_hero_and_the_hero_pays_it(tmp_path):
    """`projectiles.<Id>.gain`: each landing on a character sends the hero a
    named event of the projectile's own; the hero's listener state pays the
    gain (#679)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import gltf
    mod = tmp_path / "mod"
    b = gltf.GlbBuilder()
    pi = b.add_positions([(0, 0, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0)])
    ni = b.add_vec3([(0, 1, 0)] * 4)
    ui = b.add_vec2([(0, 0)] * 4)
    ii = b.add_indices([0, 1, 2, 0, 1, 3, 0, 2, 3, 1, 2, 3])
    m = b.add_mesh(gltf.Mesh(name="t", primitives=[gltf.Primitive(
        attributes={"POSITION": pi, "NORMAL": ni, "TEXCOORD_0": ui}, indices=ii)]))
    b.add_node(gltf.Node(name="t", mesh=m), is_root=True)
    (mod / "art").mkdir(parents=True)
    (mod / "art" / "bean.glb").write_bytes(b.build_glb())
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "resources": {"Energy": {"max": 30}},
            "projectiles": {"Bean": {"model": "art/bean.glb", "gain": {"Energy": 3}}},
            "abilities": {"special": {
                "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
                "duration": 0.9, "steps": [{"fire": "own:Bean"}]}}}}), mod / "assets")

    def comps(stem):
        raw = next(p for p in files if p.name == f"{stem}.entity.ot.EntitySettingsResource.gen")
        return {c.name: c for c in EG.parse(raw.read_bytes(), stem).components}

    event = "RSMM_SOLO_BEAN_HIT"
    for stem in ("Hero_Solo_Bean", "Hero_Solo_Bean_Special"):
        bean = comps(stem)
        assert EF.named(bean[f"Owner {event} Sender"], "event").text == event
        assert f"Owner {event} Sender" in EF.named(
            bean["Child Event On Impact Character"], "activates").text
    hero = comps("Hero_Solo")
    assert EF.named(hero[f"{event} Event Listener"], "event").text == event
    assert "Event Energy Gain" in EF.named(hero[f"Event On {event}"], "activates").text
    with pytest.raises(ContentError, match="gain"):
        heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "projectiles": {"Bean": {"model": "art/bean.glb", "gain": {"Energy": 0}}}}}),
            mod / "assets")
    # gain_on = "first_hit": every landing switches on a lasting state that
    # runs the sender, so only a shot's first landing sends
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "resources": {"Energy": {"max": 30}},
        "projectiles": {"Bean": {"model": "art/bean.glb", "gain": {"Energy": 3},
                                 "gain_on": "first_hit"}},
        "abilities": {"special": {
            "clip": "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx",
            "duration": 0.9, "steps": [{"fire": "own:Bean"}]}}}}), mod / "assets")
    bean = comps("Hero_Solo_Bean")
    hook = EF.named(bean["Child Event On Impact Character"], "activates").text
    assert "Owner Notify Once" in hook and f"Owner {event} Sender" not in hook
    assert not bean["Owner Notify Once"].is_event
    assert f"Owner {event} Sender" in EF.named(bean["Owner Notify Once"], "activates").text
    for bad in ({"gain_on": "kill", "gain": {"Energy": 3}}, {"gain_on": "first_hit"}):
        with pytest.raises(ContentError, match="gain_on"):
            heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
                "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
                "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
                "projectiles": {"Bean": {"model": "art/bean.glb", **bad}}}}), mod / "assets")


@needs_corpus
@needs_install
def test_every_frame_hero_of_a_mod_keeps_its_alias(tmp_path):
    """Two frame heroes in one mod: the second hero's ApplicationSettings.ot
    still carries the first one's alias. Each wrote the game's own file plus
    its own alias, so the first lost its alias and its select-screen model,
    which inherits the hero through it, came up empty (2026-12-12)."""
    from rsmm.engine import hero_cook as H
    out = tmp_path / "assets"
    from rsmm.engine import text_patches as TP
    for hid in ("One", "Two"):
        heros.emit("m", ContentDef(kind="hero", id=hid, fields={
            "name": f"Hero {hid}", "description": f"About {hid}", "frame": {
                "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
                "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot"}}), out)
    text = (out / H.APP_SETTINGS_DECODED).read_bytes().decode("utf-8", "surrogateescape")
    names = {a.name for a in H.aliases(text)}
    assert {"Hero_One", "Hero_Two"} <= names
    # ... and both heroes' text is in the one bank, each herodef pointing at
    # its own rows (the second hero's bank had dropped the first's keys)
    bank = next(out.rglob("*.LocalText.gen"))
    keys = TP.parse_text_file(bank).entries
    values = TP.parse_text_file(bank.with_name(bank.name + ".LangEN")).entries
    for hid in ("One", "Two"):
        assert f"Hero {hid}" in values and f"About {hid}" in values
        row = values.index(f"Hero {hid}")
        herodef = next(out.rglob(f"{hid}.herodef.ot.DtHeroDefinition.gen")).read_bytes()
        key = keys[row].encode()
        at = herodef.find(struct.pack("<I", len(key)) + key)
        assert at > 0 and struct.unpack_from("<I", herodef, at - 4)[0] == row


def _tiny_glb() -> bytes:
    from rsmm.engine import gltf
    b = gltf.GlbBuilder()
    pi = b.add_positions([(0, 0, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0)])
    ni = b.add_vec3([(0, 1, 0)] * 4)
    ui = b.add_vec2([(0, 0)] * 4)
    ii = b.add_indices([0, 1, 2, 0, 1, 3, 0, 2, 3, 1, 2, 3])
    m = b.add_mesh(gltf.Mesh(name="t", primitives=[gltf.Primitive(
        attributes={"POSITION": pi, "NORMAL": ni, "TEXCOORD_0": ui}, indices=ii)]))
    b.add_node(gltf.Node(name="t", mesh=m), is_root=True)
    return b.build_glb()


@needs_corpus
@needs_install
def test_a_homing_frame_projectile_wires_steering_and_keeps_non_piercing(tmp_path):
    """Row 22 (#674): ``homing`` on ``frame.projectiles.<Id>`` activates
    Carmilla's bat steering on ``Child State Alive`` with custom range/turn/speed
    while keeping ``pierce = false`` and leaking no donor hero strings."""
    import math

    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import projectile_frame as PF
    (tmp_path / "art").mkdir(parents=True)
    (tmp_path / "art" / "bean.glb").write_bytes(_tiny_glb())
    files = _solo(tmp_path, projectiles={"Seeker": {
        "model": "art/bean.glb", "pierce": False,
        "homing": {"range": 18, "turn": 450, "speed": 16}}},
        abilities={"special": {
            "clip": _SOLO_CLIP, "duration": 0.9,
            "steps": [{"fire": "own:Seeker"}]}})
    proj_file = next(
        p for p in files
        if p.name == "Hero_Solo_Seeker_Special.entity.ot.EntitySettingsResource.gen"
    )
    raw = proj_file.read_bytes()
    assert b"Hero_Carmilla" not in raw
    comps = {c.name: c for c in EG.parse(raw, "Hero_Solo_Seeker_Special").components}
    activates = EF.named(comps["Child State Alive"], "activates").text
    for part in PF.HOMING_PARTS:
        assert part in comps
        assert part in activates
    assert EF.named(comps["Target Radius"], "value").text == "f32 18"
    assert EF.named(comps["Move"], "value_2").text == "f32 16"
    turn_val = float(EF.named(comps["Target Look At"], "value_7").text.split()[-1])
    assert math.isclose(turn_val, math.radians(450), rel_tol=1e-4)
    sel = EF.named(comps["Projectile Attack Selector"], "obj_2").text
    assert "Projectile_Model\\Projectile Attack" in sel and "Piercing" not in sel


@needs_corpus
@needs_install
def test_auto_aim_on_fire_wires_snow_queen_target_angle_to_shot_aim(tmp_path):
    """Row 30 (#674): ``auto_aim = true`` on a ``fire`` step clones Snow
    Queen's auto-aim chain, activates it on the button state, and links the
    shot's aim Y angle to the auto-aim selector without leaking donor strings."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_kit as HK
    (tmp_path / "art").mkdir(parents=True)
    (tmp_path / "art" / "bean.glb").write_bytes(_tiny_glb())
    files = _solo(tmp_path, projectiles={"Bolt": {"model": "art/bean.glb", "pierce": False}},
                  abilities={"power": {
                      "clip": _SOLO_CLIP, "duration": 0.9,
                      "steps": [{"wait": 0.15},
                                {"fire": "own:Bolt", "speed": 20, "damage": 40,
                                 "auto_aim": True}]}})
    main_raw = next(p for p in files
                    if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen").read_bytes()
    assert b"Hero_Snow_Queen" not in main_raw
    main = _solo_main(files)
    by_name = {c.name: c for c in main.components}
    prefix = "Kit Talent 1 Auto Aim 1"
    names = {sfx: f"{prefix} {sfx}" for _, sfx in HK.AUTO_AIM_PARTS}
    for part in names.values():
        assert part in by_name
    assert names["State"] in EF.named(by_name["State Power Ability"], "while_active").text
    aa_while = EF.named(by_name[names["State"]], "while_active").text
    for sfx in ("Traverser", "Target", "Angle", "Valid", "Selector"):
        assert names[sfx] in aa_while
    aim = next(c for c in main.components
               if c.cls == "oCEntityCpnt3dNodeSettings" and " Shot 1 Aim" in c.name)
    assert names["Selector"] in EF.named(aim, "obj_4").text


@needs_corpus
@needs_install
def test_a_lob_step_emits_ballistic_computer_and_lobbed_spawner(tmp_path):
    """Row 20 (#674): ``lob`` clones Juliet's ballistic computer + entity-facing
    target node, points ``launch_speed`` at the ballistic computer, and spawns
    ``LOB_ENTITY`` with radius, damage, and button damage-type spawner values."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_ability as HA
    from rsmm.engine import hero_kit as HK
    files = _solo(tmp_path, abilities={"power": {
        "clip": _SOLO_CLIP, "duration": 0.9,
        "steps": [{"wait": 0.15}, {"lob": {"distance": 10, "radius": 5, "damage": 120}}]}})
    main_raw = next(p for p in files
                    if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen").read_bytes()
    assert b"Hero_Juliet" not in main_raw
    main = _solo_main(files)
    by_name = {c.name: c for c in main.components}
    prefix = "Kit Talent 1"
    fp = by_name[f"{prefix} Lob 1 Firing Pos"]
    tp = by_name[f"{prefix} Lob 1 Target Pos"]
    bc = by_name[f"{prefix} Lob 1 Ballistic"]
    sp = by_name[f"{prefix} Lob 1 Spawner"]
    dist = by_name[f"{prefix} Lob 1 Distance"]

    assert EF.named(dist, "value").text == "f32 10"
    assert dist.name in EF.named(tp, "obj_4").text
    assert tp.name in EF.named(bc, "value_6").text
    assert HK.LOB_ENTITY in sp.literals
    assert bc.name in EF.named(sp, "launch_speed").text

    svs = {v.name: v for v in main.components
           if v.cls == "oCEntityCpntSpawnerValueSettings" and v.refs
           and v.refs[0].guid == sp.guid}
    assert len(svs) == 3
    vals = {EF.named(v, "value").text for v in svs.values()}
    assert {"f32 5", "f32 1.2", f"int {HA.DAMAGE_TYPE['power']}"} <= vals
    assert all(HK.LOB_BASE in v.literals for v in svs.values())
    assert dist.name in EF.named(by_name["State Power Ability"], "while_active").text
    moment = EF.named(by_name[f"{prefix} Moment 1"], "activates").text
    for part in (fp, tp, bc, sp):
        assert part.name in moment


@needs_corpus
@needs_install
def test_a_hold_lob_step_wires_timer_lerp_and_fires_on_release(tmp_path):
    """Row 7 (#674): hold-to-aim ``lob`` clones Red's timer-progress lerp
    operation and ground indicator decal, interpolates between ``min_distance``
    and ``max_distance`` over ``hold_time``, and evaluates ``Dist Op`` ->
    ``Target Pos`` -> ``Ballistic`` -> ``Spawner`` on ``on_exit_activate``."""
    from rsmm.engine import entity_fields as EF
    files = _solo(tmp_path, abilities={"special": {
        "clip": _SOLO_CLIP, "duration": 1.5, "hold": True, "loop": True,
        "steps": [{"lob": {"min_distance": 3, "max_distance": 14, "hold_time": 1.0}}]}})
    main_raw = next(p for p in files
                    if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen").read_bytes()
    assert b"Hero_Red" not in main_raw and b"Hero_Juliet" not in main_raw
    main = _solo_main(files)
    by_name = {c.name: c for c in main.components}
    prefix = "Kit Talent 1"
    dist_op = by_name[f"{prefix} Lob 1 Dist Op"]
    hold_tm = by_name[f"{prefix} Lob 1 Hold Timer"]
    ind = by_name[f"{prefix} Lob 1 Indicator"]
    mn = by_name[f"{prefix} Lob 1 Min Dist"]
    mx = by_name[f"{prefix} Lob 1 Max Dist"]
    tp = by_name[f"{prefix} Lob 1 Target Pos"]
    bc = by_name[f"{prefix} Lob 1 Ballistic"]
    sp = by_name[f"{prefix} Lob 1 Spawner"]

    assert EF.named(mn, "value").text == "f32 3"
    assert EF.named(mx, "value").text == "f32 14"
    assert EF.named(hold_tm, "duration").text == "f32 1"
    ops_text = EF.named(dist_op, "operations").text
    assert mn.name in ops_text and mx.name in ops_text and hold_tm.name in ops_text
    assert dist_op.name in EF.named(ind, "obj_3").text
    assert dist_op.name in EF.named(ind, "obj_4").text
    assert dist_op.name in EF.named(tp, "obj_4").text
    assert ind.name in EF.named(by_name["State Special Ability"], "while_active").text
    on_exit = EF.named(by_name["State Special Ability"], "on_exit_activate").text
    for part in (dist_op, tp, bc, sp):
        assert part.name in on_exit


@needs_corpus
@needs_install
def test_path_hit_width_on_frame_projectile_and_fire_step(tmp_path):
    """Row 25 (#674): ``width`` on ``frame.projectiles.<Id>`` fills
    ``Projectile Attack Width`` (feeding ``GpnProjectileAttack.width``) and
    ``width`` on a ``fire`` step emits a spawner value targeting it."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import hero_kit as HK
    (tmp_path / "art").mkdir(parents=True)
    (tmp_path / "art" / "bean.glb").write_bytes(_tiny_glb())
    files = _solo(tmp_path, projectiles={
        "Wave": {"model": "art/bean.glb", "pierce": True, "width": 3.5},
    }, abilities={"power": {
        "clip": _SOLO_CLIP, "duration": 0.9,
        "steps": [
            {"fire": "own:Wave", "width": 4.2},
        ],
    }})
    wave = next(
        p for p in files
        if p.name == "Hero_Solo_Wave_Power.entity.ot.EntitySettingsResource.gen"
    )
    comps = {c.name: c for c in EG.parse(wave.read_bytes(), "Hero_Solo_Wave_Power").components}
    assert EF.named(comps["Projectile Attack Width"], "value").text == "f32 3.5"
    main = _solo_main(files)
    svs = [c for c in main.components
           if c.cls == "oCEntityCpntSpawnerValueSettings"
           and any("Projectile Attack Width" in r.path for r in c.refs)]
    assert len(svs) == 1
    assert EF.named(svs[0], "value").text == "f32 4.2"
    assert HK.PROJ_MODEL in svs[0].literals

    with pytest.raises(ContentError, match="width"):
        _solo(tmp_path / "bad", projectiles={
            "Wave": {"model": "art/bean.glb", "width": 25.0},
        })


@needs_corpus
@needs_install
def test_enemy_spread_uses_targets_and_fallback_positions(tmp_path):
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_kit as HK

    with pytest.raises(HK.KitError, match="spread count"):
        HK.timeline([{"fire": _SPIKE, "spread": {"count": 7}}])
    files = _solo(tmp_path, abilities={"power": {
        "clip": _SOLO_CLIP, "steps": [{"fire": _SPIKE, "spread": {"count": 4, "radius": 6}}]}})
    parts = {part.name: part for part in _solo_main(files).components}
    shot = "Kit Talent 1 Shot 1"
    prefix = f"{shot} Spread"
    assert f"{prefix} Target Pos Selector" in EF.named(parts[shot], "position").text
    selector = parts[f"{prefix} Target Pos Selector"]
    entries = EF.named(selector, "entries").text
    assert f"{prefix} Target Computer" in entries
    assert f"{prefix} No Target Spread Pos" in entries
    assert EF.named(parts[f"{prefix} Radius Value"], "value").text == "f32 6"
    assert f"{prefix} Event Spawn Starfall" in EF.named(
        parts[f"{prefix} No Target Spread Pos"], "ref_17").text


@needs_corpus
@needs_install
def test_fire_select_switches_spawned_entity_by_condition(tmp_path):
    """Row 31 (#674): ``select`` on a ``fire`` step builds an ordered
    ``oCEntitySelectorToSpawnEntityCpntSettings`` linked to ``spawner.selector``,
    checking declared conditions first and falling back to ``fire``."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    (tmp_path / "art").mkdir(parents=True)
    (tmp_path / "art" / "bean.glb").write_bytes(_tiny_glb())
    files = _solo(
        tmp_path,
        projectiles={
            "BaseBolt": {"model": "art/bean.glb", "pierce": False},
            "EmpoweredBolt": {"model": "art/bean.glb", "pierce": True, "width": 3.0},
        },
        talents=[{
            "name": "Power Empower",
            "title": "Empower",
            "description": "Upgrades power shot.",
            "starter": True,
        }],
        abilities={"power": {
            "clip": _SOLO_CLIP,
            "duration": 0.9,
            "steps": [{
                "fire": "own:BaseBolt",
                "select": [{"when": "Skill Power Empower", "entity": "own:EmpoweredBolt"}],
            }],
        }},
    )
    main_raw = next(
        p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen"
    ).read_bytes()
    assert b"Hero_Kintaro" not in main_raw
    main = _solo_main(files)
    by_name = {c.name: c for c in main.components}
    sel = by_name["Kit Talent 1 Select 1"]
    assert sel.cls == "oCEntitySelectorToSpawnEntityCpntSettings"
    assert EF.named(sel, "random?").text == "False"
    entries_fld = EF.named(sel, "entries")
    ids = [int(tok.lstrip("#")) for tok in entries_fld.text.split()]
    assert len(ids) == 2

    from rsmm.engine.entity_graph_edit import EntityFile
    ef = EntityFile(main_raw, "Hero_Solo")
    e0 = EG.Component(0, "oCEntitySelectorToSpawnEntrySettings", "", "", b"", None,
                      body=bytes(ef.objects[ids[0]][4:]),
                      classes=[x.name for x in ef.cf.classes])
    e1 = EG.Component(0, "oCEntitySelectorToSpawnEntrySettings", "", "", b"", None,
                      body=bytes(ef.objects[ids[1]][4:]),
                      classes=[x.name for x in ef.cf.classes])
    t0 = [(t.kind, t.text) for t in EG.tokens(e0)]
    t1 = [(t.kind, t.text) for t in EG.tokens(e1)]
    assert any(k == "ref" and "Skill Power Empower" in v for k, v in t0)
    assert any(k == "string" and "Hero_Solo_EmpoweredBolt_Power.entity.ot" in v for k, v in t0)
    assert not any(k == "ref" for k, _ in t1)
    assert any(k == "value" and v == "bool True" for k, v in t1)
    assert any(k == "string" and "Hero_Solo_BaseBolt_Power.entity.ot" in v for k, v in t1)

    sp = next(c for c in main.components if c.cls == "oCEntityCpntEntitySpawnerSettings"
              and c.name == "Kit Talent 1 Shot 1")
    assert sel.name in EF.named(sp, "selector").text

    # Validation rejections: unknown condition, bad entry shape, unknown own: id
    with pytest.raises(ContentError, match="select"):
        _solo(tmp_path / "bad_shape", projectiles={"BaseBolt": {"model": "art/bean.glb"}},
              abilities={"power": {"clip": _SOLO_CLIP, "duration": 0.9,
                                   "steps": [{"fire": "own:BaseBolt", "select": []}]}})
    with pytest.raises(ContentError, match="select when"):
        _solo(tmp_path / "bad_when", projectiles={"BaseBolt": {"model": "art/bean.glb"}},
              abilities={"power": {"clip": _SOLO_CLIP, "duration": 0.9,
                                   "steps": [{"fire": "own:BaseBolt",
                                              "select": [{"when": "No Such State",
                                                          "entity": "own:BaseBolt"}]}]}})


@needs_corpus
@needs_install
def test_a_beam_step_wires_raycasts_end_pos_op_traverser_and_fx(tmp_path):
    """Row 26 (#674): ``beam`` wires a wall raycast, ground end raycast,
    End Pos Op, Dir Op, in-line traverser (reading wall hit distance
    0x1B5E390A), ZoneAttack + Damage, and beam FX under a timed beam state,
    with zero donor hero strings leaked."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_ability as HA
    files = _solo(tmp_path, abilities={"power": {
        "clip": _SOLO_CLIP, "duration": 0.9,
        "steps": [{"wait": 0.15},
                  {"beam": {"range": 14, "width": 2.0, "damage": 35,
                            "duration": 1.2, "tick": 0.25}, "forward": 0.5}]}})
    main_raw = next(p for p in files
                    if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen").read_bytes()
    assert b"Hero_Merlin" not in main_raw and b"Hero_Snow_Queen\\" not in main_raw
    assert b"Hero_Snow_Queen_FX\\Ultimate1_Frost_Beam.vfx.ot" in main_raw
    main = _solo_main(files)
    by_name = {c.name: c for c in main.components}
    prefix = "Kit Talent 1 Beam 1"

    start_nd = by_name[f"{prefix} Start"]
    wall_rc = by_name[f"{prefix} Wall Raycast"]
    end_rc = by_name[f"{prefix} End Raycast"]
    end_pos_op = by_name[f"{prefix} End Pos Op"]
    dir_op = by_name[f"{prefix} Dir Op"]
    end_nd = by_name[f"{prefix} End"]
    beam_trav = by_name[f"{prefix} Traverser"]
    beam_atk = by_name[f"{prefix} Attack"]
    beam_dmg = by_name[f"{prefix} Damage"]
    beam_fx = by_name[f"{prefix} Fx"]
    beam_state = by_name[f"{prefix} State"]
    beam_tm = by_name[f"{prefix} Timer"]
    beam_end = by_name[f"{prefix} End Event"]
    range_val = by_name["Kit Talent 1 Beam 1 Range"]

    assert EF.named(range_val, "value").text == "f32 14"
    assert "f32 0.5" in EF.named(start_nd, "obj_4").text
    assert start_nd.name in EF.named(wall_rc, "obj_2").text
    assert start_nd.name in EF.named(wall_rc, "obj_3").text
    assert range_val.name in EF.named(wall_rc, "obj_3").text
    assert wall_rc.name in EF.named(end_rc, "obj_2").text
    assert wall_rc.name in EF.named(end_rc, "obj_3").text
    assert end_rc.name in EF.named(end_pos_op, "operations").text
    assert start_nd.name in EF.named(dir_op, "operations").text
    assert end_pos_op.name in EF.named(dir_op, "operations").text
    assert end_pos_op.name in EF.named(end_nd, "obj_4").text
    assert dir_op.name in EF.named(end_nd, "obj_4").text

    assert EF.named(beam_atk, "hit_once").text == "False"
    assert EF.named(beam_atk, "hit_interval").text == "f32 0.25"
    assert EF.named(beam_dmg, "value_28").text == "f32 0.35"
    assert EF.named(beam_dmg, "value_35").text == f"int {HA.DAMAGE_TYPE['power']}"
    assert EF.named(beam_tm, "duration").text == "f32 1.2"
    assert beam_state.name in EF.named(beam_end, "on_enter_deactivate").text

    while_active = EF.named(beam_state, "while_active").text
    for p in (start_nd, wall_rc, end_rc, end_pos_op, dir_op, end_nd, beam_trav,
              beam_atk, beam_fx):
        assert p.name in while_active
    moment = EF.named(by_name["Kit Talent 1 Moment 1"], "activates").text
    assert beam_state.name in moment and beam_tm.name in moment


@needs_corpus
@needs_install
def test_a_target_attack_step_emits_single_target_computer_and_attack(tmp_path):
    """Row 18 (#674): ``target_attack`` clones Kintaro's target computer,
    traverser, and target attack with ``Max Targets = 1`` and Hero_Common's
    clean damage record, without leaking donor hero strings."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_ability as HA
    files = _solo(tmp_path, abilities={"power": {
        "clip": _SOLO_CLIP, "duration": 0.9,
        "steps": [{"wait": 0.15}, {"target_attack": {"range": 12, "damage": 160}}]}})
    main_raw = next(p for p in files
                    if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen").read_bytes()
    assert b"Hero_Kintaro" not in main_raw
    main = _solo_main(files)
    by_name = {c.name: c for c in main.components}
    prefix = "Kit Talent 1 Target 1"
    ta = by_name[f"{prefix} Attack"]
    tc = by_name[f"{prefix} Computer"]
    trv = by_name[f"{prefix} Traverser"]
    rad = by_name[f"{prefix} Radius"]
    mx = by_name[f"{prefix} Max Targets"]
    dmg = by_name[f"{prefix} Damage"]

    assert EF.named(rad, "value").text == "f32 12"
    assert EF.named(mx, "value").text == "int 1"
    assert EF.named(tc, "value_6").text == "bool False"
    assert EF.named(tc, "ref_12").text == "(none)"
    assert trv.name in EF.named(tc, "ref_3").text
    assert mx.name in EF.named(tc, "value_5").text
    assert tc.name in EF.named(ta, "ref_2").text
    assert dmg.name in EF.named(ta, "ref_4").text
    assert EF.named(dmg, "value_28").text == "f32 1.6"
    assert EF.named(dmg, "value_35").text == f"int {HA.DAMAGE_TYPE['power']}"
    moment_acts = EF.named(by_name["Kit Talent 1 Moment 1"], "activates").text
    for part in (rad, mx, trv, tc, ta):
        assert part.name in moment_acts
    assert tc.name in EF.named(by_name["Kit Talent 1 Moment 1"], "on_exit_deactivate").text


@needs_corpus
@needs_install
def test_channelled_attack_wires_continuous_attack_and_tick_event(tmp_path):
    """Row 32 (#674): ``channel`` on a button clones Piper's
    ``oCDtEntityCpntContinuousAttackSettings`` + delay/release operations,
    points the controller at it, loops the clip without an end timer, and fires
    ``steps``/``hits`` on ``Event <Slot> Ability Shoot``."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_ability as HA
    (tmp_path / "art").mkdir(parents=True)
    (tmp_path / "art" / "bean.glb").write_bytes(_tiny_glb())
    files = _solo(
        tmp_path,
        projectiles={"Note": {"model": "art/bean.glb", "pierce": False}},
        abilities={
            "attack": {
                "clip": _SOLO_CLIP,
                "moving": True,
                "channel": {"interval": 0.15, "release": 0.25},
                "steps": [{"fire": "own:Note", "speed": 18, "damage": 60}],
            },
            "power": {
                "clip": _SOLO_CLIP,
                "cooldown": 4,
                "channel": 0.3,
                "hits": [{"at": 0.0, "radius": 3.5, "damage": 40}],
            },
        },
    )
    main_raw = next(
        p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen"
    ).read_bytes()
    assert b"Hero_Piper" not in main_raw
    main = _solo_main(files)
    by_name = {c.name: c for c in main.components}

    # Attack channel: explicit interval + release
    ca = by_name["Attack Ability Continuous Attack"]
    assert ca.cls == "oCDtEntityCpntContinuousAttackSettings"
    assert "Basic Attack Controller" in EF.named(ca, "controller").text
    assert "Attack Ability Delay Operation" in EF.named(ca, "delay").text
    assert "Attack Ability Release Duration Operation" in EF.named(ca, "release_duration").text
    assert "State Attack Ability" in EF.named(ca, "state").text
    assert "Event Attack Ability Shoot" in EF.named(ca, "on_tick").text
    assert EF.named(by_name["Attack Ability Delay"], "value").text == "f32 0.15"
    assert EF.named(by_name["Attack Ability Release Duration Operation"], "b").text == "f32 0.25"
    assert "Attack Ability Continuous Attack" in EF.named(
        by_name["Basic Attack Controller"], "state"
    ).text
    assert by_name["Event Attack Ability Shoot"].is_event
    assert "Kit Talent 1 Shot 1" in EF.named(
        by_name["Event Attack Ability Shoot"], "activates"
    ).text
    assert "Attack Ability End Timer" not in by_name
    assert "(none)" in EF.named(by_name["Attack Ability Clip"], "ref_11").text

    # Power channel: default release (Delay Operation + 0.05) and hits on Shoot event
    pca = by_name["Power Ability Continuous Attack"]
    assert "State Power Ability" in EF.named(pca, "state").text
    assert "Event Power Ability Shoot" in EF.named(pca, "on_tick").text
    assert EF.named(by_name["Power Ability Delay"], "value").text == "f32 0.3"
    assert "Power Ability Delay Operation" in EF.named(
        by_name["Power Ability Release Duration Operation"], "a"
    ).text
    assert EF.named(by_name["Power Ability Release Duration Operation"], "b").text == "f32 0.05"
    assert "Power Ability Hit 1 Timer" in EF.named(
        by_name["Event Power Ability Shoot"], "activates"
    ).text
    assert "Power Ability Continuous Attack" in EF.named(
        by_name["Primary Ability Controller"], "state"
    ).text

    # Validation rejections
    for bad_spec in (
        {"clip": _SOLO_CLIP, "channel": 0.01},
        {"clip": _SOLO_CLIP, "channel": {"interval": 0.2, "unknown": 1}},
        {"clip": _SOLO_CLIP, "channel": True, "hold": True},
        {"clip": _SOLO_CLIP, "channel": True, "strike": {"clip": _SOLO_CLIP}},
    ):
        with pytest.raises(HA.AbilityError):
            HA.Ability.parse("power", bad_spec)


@needs_corpus
@needs_install
def test_zone_clamp_spawns_at_ground_raycast(tmp_path):
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_kit as HK

    with pytest.raises(HK.KitError, match="positive forward"):
        HK.timeline([{"zone": {}, "clamp": True}])
    files = _solo(tmp_path, abilities={"power": {
        "clip": _SOLO_CLIP, "steps": [{"zone": {}, "forward": 8, "clamp": True}]}})
    parts = {part.name: part for part in _solo_main(files).components}
    zone = "Kit Talent 1 Zone 1"
    wall, ground = f"{zone} Wall Raycast", f"{zone} Ground Raycast"
    socket = f"{zone} Ground Socket"
    # Played 2026-12-14: a spawner fed straight from the raycast spawned at
    # the hero. It must read a 3d node that holds the ground hit.
    assert socket in EF.named(parts[zone], "position").text
    assert ground not in EF.named(parts[zone], "position").text
    assert ground in EF.named(parts[socket], "obj_4").text
    assert wall in EF.named(parts[ground], "obj_2").text
    assert "Zone 1 Range" in EF.named(parts[wall], "obj_3").text
    assert wall in EF.named(parts["State Power Ability"], "activates").text


@needs_corpus
@needs_install
def test_pathfinding_and_return_projectiles():
    from rsmm.engine import entity_check as CK
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import projectile_frame as PF
    from rsmm.engine.entity_graph_edit import EntityFile

    kw = {"stem": "Hero_T_Steer", "mesh": "test.fbx", "material": "", "lifetime": 2}
    read = CK._corpus_reader
    follow = EntityFile(PF.build(read, **kw, follow=True), "Hero_T_Steer")
    pathfinder = follow.component("Kit Steering Attack Pos Computer")
    assert pathfinder.cls == "oCEntityCpntAttackPosComputerSettings"
    assert "Kit Steering Follow Target Pos Selector" in EF.named(pathfinder, "value_3").text
    assert "Kit Steering Pathfinding Profile" in EF.named(pathfinder, "ref_9").text

    returning = EntityFile(PF.build(read, **kw, return_after=0.5), "Hero_T_Steer")
    timer = returning.component("Kit Return Timer")
    steering = returning.component("Kit Steering Recall Steering")
    assert EF.named(timer, "duration").text == "f32 0.5"
    assert "Kit Steering Active" in EF.named(timer, "on_end").text
    assert "Kit Steering Owner Position Listener" in EF.named(steering, "value_7").text
    with pytest.raises(PF.ProjectileError, match="return_after"):
        PF.build(read, **kw, return_after=2)
    with pytest.raises(PF.ProjectileError, match="choose one"):
        PF.build(read, **kw, follow=True, return_after=0.5)


@needs_corpus
@needs_install
def test_a_chained_target_attack_wires_first_and_next_target_computers(tmp_path):
    """Row 19 (#674): ``target_attack`` with ``chain`` wires First Target
    Computer -> Last Hit Pos/Radius Store -> Next Target Computer (with
    Sun Wukong's target-centered traverser shape), Counter, Timer, and clean
    termination gates without leaking donor hero strings."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_ability as HA
    files = _solo(tmp_path, abilities={"special": {
        "clip": _SOLO_CLIP, "duration": 0.9,
        "steps": [{"target_attack": {
            "range": 10, "damage": 150, "chain": 3,
            "chain_range": 7, "chain_delay": 0.2, "chain_damage": 80,
        }}]}})
    main_raw = next(p for p in files
                    if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen").read_bytes()
    assert b"Hero_Kintaro" not in main_raw
    assert b"Hero_SunWukong" not in main_raw
    main = _solo_main(files)
    by_name = {c.name: c for c in main.components}
    prefix = "Kit Talent 1 Target 1"
    tc = by_name[f"{prefix} Computer"]
    next_tc = by_name[f"{prefix} Next Computer"]
    next_trv = by_name[f"{prefix} Next Traverser"]
    next_ta = by_name[f"{prefix} Next Attack"]
    next_dmg = by_name[f"{prefix} Next Damage"]
    chain_rad = by_name[f"{prefix} Chain Range"]
    chain_lim = by_name[f"{prefix} Chain Limit"]
    counter = by_name[f"{prefix} Counter"]
    pos_store = by_name[f"{prefix} Pos Store"]
    rad_store = by_name[f"{prefix} Radius Store"]
    chain_tm = by_name[f"{prefix} Chain Timer"]
    first_gate = by_name[f"{prefix} First Gate"]
    next_gate = by_name[f"{prefix} Next Gate"]
    hit_gate = by_name[f"{prefix} Hit Gate"]
    count_gate = by_name[f"{prefix} Count Gate"]

    assert f"{prefix} Has First" in EF.named(tc, "ref_4").text
    assert f"{prefix} Has Next" in EF.named(next_tc, "ref_4").text
    assert next_trv.name in EF.named(next_tc, "ref_3").text
    assert next_tc.name in EF.named(next_ta, "ref_2").text
    assert next_dmg.name in EF.named(next_ta, "ref_4").text
    assert EF.named(chain_rad, "value").text == "f32 7"
    assert EF.named(chain_lim, "value").text == "int 4"
    assert EF.named(counter, "value_5").text == "int 4"
    assert EF.named(counter, "ref_3").text == "(none)"
    assert EF.named(next_dmg, "value_28").text == "f32 0.8"
    assert EF.named(next_dmg, "value_35").text == f"int {HA.DAMAGE_TYPE['special']}"
    assert EF.named(chain_tm, "duration").text == "f32 0.2"
    assert hit_gate.name in EF.named(chain_tm, "on_end").text
    assert f"{prefix} First Hit" in EF.named(first_gate, "on_true").text
    assert f"{prefix} End" in EF.named(first_gate, "on_false").text
    assert chain_tm.name in EF.named(next_gate, "on_true").text
    assert f"{prefix} End" in EF.named(next_gate, "on_false").text
    assert f"{prefix} Chain Hit" in EF.named(hit_gate, "on_true").text
    assert f"{prefix} End" in EF.named(hit_gate, "on_false").text
    assert f"{prefix} End" in EF.named(count_gate, "on_true").text
    assert f"{prefix} Step" in EF.named(count_gate, "on_false").text
    assert tc.name in EF.named(pos_store, "entries").text
    assert next_tc.name in EF.named(pos_store, "entries").text
    assert tc.name in EF.named(rad_store, "entries").text
    assert next_tc.name in EF.named(rad_store, "entries").text
    assert f"{prefix} Start" in EF.named(by_name["State Special Ability"], "activates").text


def test_hero_movement_step_validation():
    from rsmm.engine import hero_kit as HK

    for step in ({"teleport": {"target": "cursor"}}, {"teleport": {"distance": True}},
                 {"teleport": {"distance": 31}}, {"move": {"speed": 0}},
                 {"move": {"duration": 11}}, {"move": {"other": 1}},
                 {"move": {"direction": "cursor"}}):
        with pytest.raises(HK.KitError):
            HK.timeline([step])
    assert HK.timeline([{"teleport": {"target": "enemy", "distance": 12}}])
    assert HK.timeline([{"move": {"speed": 8, "duration": 0.5}}])
    assert HK.timeline([{"move": {"direction": "aim"}}])


@needs_corpus
@needs_install
def test_hero_movement_steps_emit_teleport_and_timed_move(tmp_path):
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile

    files = _solo(tmp_path, abilities={"power": {
        "clip": _SOLO_CLIP, "duration": 0.9,
        "steps": [{"teleport": {"distance": 6}},
                  {"wait": 0.1}, {"teleport": {"target": "enemy", "distance": 12}},
                  {"wait": 0.1}, {"move": {"speed": 8, "duration": 0.5}}]}})
    raw = next(p for p in files
               if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen").read_bytes()
    entity = EntityFile(raw, "Hero_Solo")
    parts = {c.name: c for c in entity.graph().components}
    first, second, move = ("Kit Talent 1 Teleport 1", "Kit Talent 1 Teleport 2",
                           "Kit Talent 1 Move 3")

    for name in (first, second):
        assert parts[name].cls == "oCEntityCpntTeleportSettings"
        assert f"{name} Ground" in EF.named(parts[name], "obj_2").text
        assert f"{name} Profile" in EF.named(parts[name], "ref_5").text
    # Played 2026-12-14: 0.25 / 01 made the blink a dash; shipped teleports use 0 / 00.
    assert EF.named(parts[first], "value_6").text == "f32 0"
    assert EF.named(parts[first], "bytes_7").text == "00"
    # Played 2026-12-14: the earlier enemy search (Snow Queen's passive
    # condition as a tester) never fired. It now runs on the parts the
    # chained target_attack proved: computer -> Has First flag -> gate ->
    # Go, which reads the target through the Pos Store into the raycast.
    assert EF.named(parts[f"{second} Radius"], "value").text == "f32 12"
    assert f"{second} Has First" in EF.named(parts[f"{second} Computer"], "ref_4").text
    assert f"{second} Go" in EF.named(parts[f"{second} Gate"], "on_true").text
    assert second in EF.named(parts[f"{second} Go"], "activates").text
    assert f"{second} Pos Store" in EF.named(parts[f"{second} Ground"], "obj_2").text
    assert f"{second} Computer" in EF.named(parts[f"{second} Pos Store"], "entries").text
    assert EF.named(parts[f"{move} Speed"], "value").text == "f32 8"
    assert f"{move} Move" in EF.named(parts[f"{move} State"], "while_active").text
    assert EF.named(parts[f"{move} Timer"], "duration").text == "f32 0.5"
    assert f"{move} End" in EF.named(parts[f"{move} Timer"], "on_end").text
    assert f"{move} State" in EF.named(parts[f"{move} End"], "on_enter_deactivate").text
    assert f"{move} Look At Aim" not in parts


@needs_corpus
@needs_install
def test_hero_move_toward_aim_turns_with_dash_look_at(tmp_path):
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile

    files = _solo(tmp_path, abilities={"power": {
        "clip": _SOLO_CLIP, "duration": 0.9,
        "steps": [{"move": {"speed": 8, "duration": 0.5, "direction": "aim"}}]}})
    raw = next(p for p in files
               if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen").read_bytes()
    parts = {c.name: c for c in EntityFile(raw, "Hero_Solo").graph().components}
    move = "Kit Talent 1 Move 1"
    look = parts[f"{move} Look At Aim"]

    assert look.cls == "oCEntityCpntLookAtSettings"
    assert "Hero Controller" in EF.named(look, "value_5").text
    active = EF.named(parts[f"{move} State"], "while_active").text
    assert look.name in active and f"{move} Move" in active


@needs_corpus
@needs_install
def test_frame_pets_link_hero_common_init_event(tmp_path):
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile

    files = _solo(
        tmp_path,
        abilities={"trait": {"clip": _SOLO_CLIP, "duration": 0.5}},
        pets={
            "entity": "Enemies/Wolves/Standard_Wolf_Dire",
            "count": 2,
            "button": "trait",
        },
    )
    raw = next(p for p in files
               if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen").read_bytes()
    parts = {c.name: c for c in EntityFile(raw, "Hero_Solo").graph().components}
    init_ev = parts["Child Event Initialize Hero Common"]
    assert init_ev.override is not None
    assert "Kit Pet In Run Tester" in EF.named(init_ev, "activates").text


@needs_corpus
@needs_install
def test_frame_pets_ally_base_wires_autonomous_following_companion(tmp_path):
    """Row 34 (#674): ``base = "ally"`` wires Bear-style autonomous following
    and auto-fighting on ``Ally_Model`` without Piper's command button."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine.entity_graph_edit import EntityFile

    files = _solo(
        tmp_path,
        abilities={"trait": {"clip": _SOLO_CLIP, "duration": 0.5}},
        pets={
            "entity": "Enemies/Wolves/Standard_Wolf_Dire",
            "base": "ally",
            "count": 2,
        },
    )
    hero_raw = next(p for p in files
                    if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen").read_bytes()
    hero_parts = {c.name for c in EntityFile(hero_raw, "Hero_Solo").graph().components}
    assert "Kit Pet Spawner" in hero_parts
    assert "Kit Pet Attack Order" not in hero_parts
    assert "Kit Pet HUD" not in hero_parts

    model_raw = next(p for p in files
                     if p.name.endswith("_Model.entity.ot.EntitySettingsResource.gen")).read_bytes()
    assert b"Hero_Kintaro_Bear" not in model_raw
    parts = {c.name: c for c in EntityFile(model_raw, "Hero_Solo_Summon1_Model").graph().components}
    assert "Event Behaviour Default Following" in EF.named(
        parts["Spawning End Next Behaviour Tester"], "on_false").text
    follow_active = EF.named(parts["Child Behaviour Following"], "while_active").text
    assert "Kit Follow Scan Tester" in follow_active
    assert "Following Entity Position Listener" not in follow_active
    assert "Kit Follow Scan" in EF.named(
        parts["Child Behaviour Following"], "on_exit_deactivate").text
    assert "Kit Follow Scan" in EF.named(parts["Kit Follow Scan Tester"], "while_true").text
    scan_active = EF.named(parts["Kit Follow Scan"], "while_active").text
    for expected in ("Kit Follow Target Computer", "Kit Follow To Fight Tester"):
        assert expected in scan_active
    assert "Kit Follow Leashed Flag" in EF.named(
        parts["State Following Seek Target Idle"], "on_enter_deactivate").text
    default = EF.named(parts["Child Behaviour Default"], "while_active").text
    assert "Following Entity Position Listener" in default and "Kit Search Centre" in default
    assert "Child Behaviour Fighting" not in parts
    assert "Kit Follow Traverser" in EF.named(parts["Kit Follow Target Computer"], "ref_3").text
    assert "Kit Command Listener" not in parts
    assert EF.named(parts["Fighting Max Leash Distance"], "value").text == "f32 15"
    assert EF.named(parts["Fighting Target Detection Radius"], "value").text == "f32 8"
    assert "Kit Move Speed" in EF.named(parts["Move Locomotion Max Speed Operation"], "a").text
    tester = parts["Kit Follow To Fight Tester"]
    assert not (tester.flags & EG.EVENT_FLAG)
    ef_m = EntityFile(model_raw, "Hero_Solo_Summon1_Model")
    f_test = EF.named(tester, "test")
    tbuf = ef_m.objects[tester.index - 1]
    import struct
    at = len(tbuf) - len(tester.body) + f_test.offset
    assert struct.unpack_from("<I", tbuf, at + 10)[0] == 1  # single condition only
    sub_idx = struct.unpack_from("<I", tbuf, at + 14)[0]
    sub = bytes(ef_m.objects[sub_idx])
    tc_guid = parts["Kit Follow Target Computer"].guid
    pos = sub.find(tc_guid)
    assert pos >= 0
    path_len = struct.unpack_from("<I", sub, pos + 16)[0]
    assert struct.unpack_from("<I", sub, pos + 16 + 4 + path_len + 4)[0] == 0x0FA1B260
    scan_t = parts["Kit Follow Scan Tester"]
    sbuf = ef_m.objects[scan_t.index - 1]
    sat = len(sbuf) - len(scan_t.body) + EF.named(scan_t, "test").offset
    assert struct.unpack_from("<I", sbuf, sat + 10)[0] == 1
    ssub = bytes(ef_m.objects[struct.unpack_from("<I", sbuf, sat + 14)[0]])
    spos = ssub.find(parts["Kit Follow Leashed Flag"].guid)
    assert spos >= 0
    spath_len = struct.unpack_from("<I", ssub, spos + 16)[0]
    assert struct.unpack_from("<I", ssub, spos + 16 + 4 + spath_len + 4)[0] == 0x0FD2833C
    assert "Following Entity Position Listener" in EF.named(
        parts["Fighting Current Leash Distance Selector"], "entries").text
    leash_cond = parts["Fighting Leashed Condition"]
    lbuf = ef_m.objects[leash_cond.index - 1]
    lat = len(lbuf) - len(leash_cond.body) + EF.named(leash_cond, "test").offset
    assert struct.unpack_from("<I", lbuf, lat + 10)[0] == 1  # owner distance only, no spawn pos
    assert "Behaviour Following" in EF.named(parts["Fighting Exit Tester"], "on_true").text
    assert "Behaviour Following" in EF.named(parts["Fighting Exit Tester"], "on_false").text
    leashed = EF.named(parts["State Fighting Leashed"], "activates").text
    assert "Kit Follow Leashed Flag" in leashed
    assert "Behaviour Following" in leashed and "Behaviour Wandering" not in leashed


@needs_corpus
@needs_install
def test_frame_pets_ally_base_button_wires_remote_command(tmp_path, monkeypatch):
    """Row 34 (#674): ``base = "ally"`` with ``button = "trait"`` wires
    Kintaro-style ``REMOTE_CONTROL_DESTINATION`` cursor commands on Trait."""
    import struct

    from rsmm.engine import entity_check as CK
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_parts as P
    from rsmm.engine.entity_graph_edit import EntityFile

    read = CK._corpus_reader

    def without_donor(ref):
        assert "Hero_Kintaro" not in ref
        return read(ref)

    monkeypatch.setattr(CK, "_corpus_reader", without_donor)
    files = _solo(
        tmp_path,
        abilities={"trait": {"clip": _SOLO_CLIP, "duration": 0.5}},
        pets={
            "entity": "Enemies/Wolves/Standard_Wolf_Dire",
            "base": "ally",
            "count": 2,
            "button": "trait",
        },
    )
    hero_raw = next(p for p in files
                    if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen").read_bytes()
    assert b"Hero_Kintaro" not in hero_raw
    hero_parts = {c.name: c for c in EntityFile(hero_raw, "Hero_Solo").graph().components}
    assert "Kit Pet Command Pos" in hero_parts
    assert "Kit Pet Command Order" in hero_parts
    assert "Kit Pet HUD" not in hero_parts
    pos = hero_parts["Kit Pet Command Pos"]
    assert struct.pack("<I", 0x17147B56) in pos.body
    assert struct.pack("<I", 0x17147B58) in pos.body
    assert "Entity Node" in EF.named(pos, "entries").text
    order = P.decode(hero_parts["Kit Pet Command Order"])
    assert order["event"] == "REMOTE_CONTROL_DESTINATION"
    assert order["payload"].source.guid == pos.guid
    assert not order["broadcast"]
    hero = EntityFile(hero_raw, "Hero_Solo")
    sender = hero_parts["Kit Pet Command Order"].index - 1
    assert any(hero_parts["Kit Pet Spawner"].guid in hero.objects[i]
               for i in hero.subtree({sender}) if i != sender)
    model_raw = next(p for p in files
                     if p.name.endswith("_Model.entity.ot.EntitySettingsResource.gen")).read_bytes()
    assert b"Hero_Kintaro" not in model_raw
    model = EntityFile(model_raw, "Hero_Solo_Summon1_Model")
    parts = {c.name: c for c in model.graph().components}
    assert "Child Behaviour Goto" not in parts
    assert "Kit Command Listener" in EF.named(parts["Child Behaviour Default"], "while_active").text
    assert P.decode(parts["Kit Command Listener"])["mode_191"] == 3
    command = P.decode(parts["Kit Command Event"])
    assert [r.path.split("\\")[-1] for r in command["on_enter_deactivate"]] == [
        "Kit Follow Leashed Flag", "State Move UTurn", "State Attack Double Slash"]
    assert [r.path.split("\\")[-1] for r in command["activates"]] == [
        "Kit Command Spread Pos", "Kit Command Duration", "Kit Command Refresh",
        "Kit Command Flag", "Behaviour Fighting"]
    # The combo can outlast the travel timer. Start it on movement, then
    # refresh on a new order only if the companion is already moving.
    start = P.decode(parts["Kit Command Start"])
    for key in ("on_enter_deactivate", "activates"):
        assert [r.guid for r in start[key]] == [parts["Kit Command Timer"].guid]
    movement = P.decode(parts["Kit Command Move"])
    assert movement["activates"][-1].guid == parts["Kit Command Start"].guid
    refresh = parts["Kit Command Refresh"]
    assert P.decode(refresh)["on_true"].guid == parts["Kit Command Start"].guid
    assert any(parts["Kit Command Move"].guid in model.objects[i]
               for i in model.subtree({refresh.index - 1}) if i != refresh.index - 1)
    timer = P.decode(parts["Kit Command Timer"])
    assert timer["duration"].source.guid == parts["Kit Command Duration"].guid
    assert timer["on_end_deactivate"].guid == parts["Kit Command Flag"].guid
    for n in ("Custom Move Target Pos Selector", "Custom Move Look At Value Selector"):
        assert parts[n].flags == 0x101
        assert parts[n].refs[0].guid == parts["Kit Command Pos"].guid
    variant = next(p for p in files
                   if p.name == "Hero_Solo_Summon1.entity.ot.EntitySettingsResource.gen")
    selector = EntityFile(variant.read_bytes(), "Hero_Solo_Summon1").component(
        "Bhv Fighting State Selector")
    assert selector.refs[0].path.endswith("State Fighting Leashed")
    assert selector.refs[2].guid == parts["Kit Command Move"].guid
    assert selector.refs[3].guid == parts["Kit Command Flag"].guid
    assert any(r.path.endswith("State Attack Double Slash") for r in selector.refs[4:])
    entry = EF.named(selector, "obj_3")
    assert selector.body[entry.offset + entry.size - 5] == 1  # release on timer or leash


@needs_corpus
@needs_install
def test_summon_step_without_follow_starts_directly_in_fighting(tmp_path):
    """Non-following ``summon`` starts in ``Behaviour Fighting`` (uses
    ``Ally_Model``'s ``Fighting Target Traverser`` instead of ``NPC_Common``'s
    hero-flag ``Wandering Target Traverser``)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile

    files = _solo(
        tmp_path,
        abilities={"special": {
            "clip": _SOLO_CLIP, "duration": 0.6,
            "steps": [{"summon": "Enemies/Wolves/Standard_Wolf_Timber", "lifetime": 8,
                       "attack": "Bite", "attack_range": 1.8, "burst_on_hit": True,
                       "burst": "Heroes/Hero_Piper/Hero_Piper_Ghost_Note_Projectile"}],
        }},
    )
    model_raw = next(p for p in files
                     if p.name.endswith("_Model.entity.ot.EntitySettingsResource.gen")).read_bytes()
    assert b"Hero_Kintaro_Bear" not in model_raw
    parts = {c.name: c for c in EntityFile(model_raw, "Hero_Solo_Summon1_Model").graph().components}
    assert "Event Behaviour Default Fighting" in EF.named(
        parts["Spawning End Next Behaviour Tester"], "on_false").text
    assert "Kit Follow Scan" not in parts and "Kit Command Listener" not in parts
    assert EF.named(parts["Kit Life Timer"], "duration").text == "f32 8"
    assert "Kit Burst Timer" in EF.named(parts["Event Attack Bite Active Impact"], "activates").text
    assert "Kit Burst Spawner" in EF.named(parts["Child Behaviour Dying"], "activates").text
    variant = next(p for p in files
                   if p.name == "Hero_Solo_Summon1.entity.ot.EntitySettingsResource.gen")
    wolf = EntityFile(variant.read_bytes(), "Hero_Solo_Summon1")
    for key, distance in (("Max", "1.8"), ("Best", "1.2")):
        part = wolf.component(f"Fighting Seek {key} Attack Distance")
        assert EF.named(part, "value").text == f"f32 {distance}"
    assert "Fighting Can Exit Condition" in parts
    assert "Behaviour Fighting" in EF.named(parts["State Fighting Leashed"], "activates").text


@needs_corpus
@needs_install
def test_summon_step_follow_wires_autonomous_following_companion(tmp_path):
    """Row 34 (#674): ``summon`` with ``follow = true`` wires the same
    autonomous following loop on a summoned ally."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine.entity_graph_edit import EntityFile

    files = _solo(
        tmp_path,
        abilities={"special": {
            "clip": _SOLO_CLIP, "duration": 0.6,
            "steps": [{"summon": "Enemies/Wolves/Standard_Wolf_Timber",
                       "lifetime": 12, "follow": True}],
        }},
    )
    model_raw = next(p for p in files
                     if p.name.endswith("_Model.entity.ot.EntitySettingsResource.gen")).read_bytes()
    parts = {c.name: c for c in EntityFile(model_raw, "Hero_Solo_Summon1_Model").graph().components}
    assert "Event Behaviour Default Following" in EF.named(
        parts["Spawning End Next Behaviour Tester"], "on_false").text
    assert "Kit Follow Scan Tester" in EF.named(
        parts["Child Behaviour Following"], "while_active").text
    assert "Kit Follow To Fight Tester" in EF.named(
        parts["Kit Follow Scan"], "while_active").text


_KINTARO_POWER = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx"


@needs_corpus
@needs_install
def test_a_scratch_heros_stances(tmp_path):
    """`frame.stances`: Wukong's state machine over one state per stance, the
    first switched on as the hero starts; a `stance` step switches to a stance
    or the next one; `when.stance` gives a bonus only in that stance (#678)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={
        "frame": {
            "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
            "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
            "stances": {"names": ["Fire", "Ice", "Storm"]},
            "abilities": {
                "power": {"clip": _KINTARO_POWER, "duration": 0.9,
                          "steps": [{"wait": 0.2}, {"stance": "next"}]},
                "special": {"clip": _KINTARO_POWER, "duration": 0.9,
                            "steps": [{"stance": "ice"}]}},
            "talents": [
                {"name": "Cold Edge", "description": "• +{0}",
                 "add_stats": [{"stat": "Attack power", "values": 0.3,
                                "when": {"stance": "Ice"}}]}]}}),
        tmp_path / "assets")
    main = next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")
    raw = main.read_bytes()
    g = {c.name: c for c in EG.parse(raw, "Hero_Solo").components}

    def field(part, name):
        return next(f.text for f in EF.fields(g[part]) if f.name == name)
    m = g["Stance State Machine"]
    assert m.cls == "oCEntityCpntStateMachineSettings"
    run = field("Stance State Machine", "states")
    assert [s in run for s in ("State Stance Fire", "State Stance Ice", "State Stance Storm")] \
        == [True] * 3
    init = field("Child Event Initialize Hero Common", "activates")
    assert "Stance State Machine" in init and "State Stance Fire" in init
    # next: a tester per stance, each moving on and locking the rest out
    nxt = field("Event Stance Next", "activates")
    for n, to in (("Fire", "Ice"), ("Ice", "Storm"), ("Storm", "Fire")):
        assert f"Stance {n} Next Tester" in nxt
        assert f"Event Stance To {to}" in field(f"Event Stance {n} To Next", "activates")
    assert nxt.rsplit("|", 1)[-1].strip().endswith("Event Stance Next Done")
    assert "State Stance Switching" in field("Event Stance Next Done", "on_enter_deactivate")
    # the steps fire them: power's after 0.2 s, special's at once
    moves = [c.name for c in g.values() if "Event Stance Next" in "".join(
        f.text for f in EF.fields(c) if f.name == "activates")]
    assert any("Moment" in n for n in moves)
    to_ice = [c.name for c in g.values() if "Event Stance To Ice" in "".join(
        f.text for f in EF.fields(c) if f.name == "activates")]
    assert "Special Ability" in " ".join(to_ice)
    # the bonus reads Ice's state
    assert "In Ice" in raw.decode("latin-1")


def test_stances_are_checked():
    from rsmm.engine import hero_stance as HS
    assert HS.parse({"names": ["A", "B"]}) == ["A", "B"]
    for bad, msg in (({"names": ["A"]}, "2 to 8"), ({"names": ["A", "a"]}, "each name once"),
                     ({"names": ["A", "next"]}, "next"), ({"names": ["A", "1x"]}, "not a name"),
                     ({"names": ["A", "B"], "start": "B"}, "stances is"),
                     (["A", "B"], "stances is")):
        with pytest.raises(HS.StanceError, match=msg):
            HS.parse(bad)


def _stance_hero(tmp_path, talents, **frame):
    files = heros.emit("m", ContentDef(kind="hero", id="Solo", fields={"frame": {
        "rig": "Hero_Kintaro", "mesh": "Characters\\Heroes\\Kintaro\\Kintaro_GEO.fbx",
        "material": "Characters\\Heroes\\Kintaro\\Textures\\M_Kintaro.mat.ot",
        "stances": {"names": ["Fire", "Ice"]}, "talents": talents, **frame}}),
        tmp_path / "assets")
    return next(p for p in files if p.name == "Hero_Solo.entity.ot.EntitySettingsResource.gen")


def _cards(ice=1, both=2):
    return [*({"name": f"Trait Ice {n}", "when": {"stance": "ice"}} for n in range(ice)),
            *({"name": f"Trait Both {n}"} for n in range(both))]


@needs_corpus
@needs_install
def test_a_card_offered_only_in_one_stance(tmp_path):
    """`when.stance` on a talent: its controller starts off, the stance switches
    it on, and as the stance ends off again unless the talent is owned."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import hero_frame as HF
    from rsmm.engine import talent_writer as TW
    from rsmm.engine.entity_graph_edit import EntityFile
    ef = EntityFile(_stance_hero(tmp_path, _cards()).read_bytes(), "Hero_Solo")

    def starts_on(name):
        p, at = HF._header_flags(ef, f"Skill Controller {name}")
        return bool(int.from_bytes(p[at:at + 4], "little") & HF.STARTS_ACTIVE)
    assert not starts_on("Trait Ice 0")
    assert starts_on("Trait Both 0") and starts_on("Trait Both 1")
    ice, fire = ef.component("State Stance Ice"), ef.component("State Stance Fire")

    def field(part, name):
        return next(f.text for f in EF.fields(ef.component(part)) if f.name == name)
    assert "Skill Controller Trait Ice 0" in field("State Stance Ice", "activates")
    assert "Both" not in field("State Stance Ice", "activates")
    tester = "Trait Ice 0 Card Unowned Tester"
    assert tester in field("State Stance Ice", "on_exit_activate")
    owned = ef.component("Skill Trait Ice 0").guid
    assert any(owned in o and struct.pack("<I", TW.STATE_OFF) in o for o in map(bytes, ef.objects))
    assert "Card Withdrawn" in field(tester, "on_true")
    assert "Skill Controller Trait Ice 0" in field("Event Trait Ice 0 Card Withdrawn",
                                                   "on_enter_deactivate")
    assert not any("Skill Controller" in r.path for r in fire.refs)
    # the link names the herodef row's GUID, which the controller carries
    guid = ef.component("Skill Controller Trait Ice 0").guid
    assert guid == HF.guid("Hero_Solo", "talent:Trait Ice 0")
    assert guid in {r.guid for r in ice.refs}


@needs_corpus
@needs_install
@pytest.mark.parametrize(("talents", "msg"), [
    ([{"name": "Trait A", "when": {"stance": "Storm"}}], "no stance 'Storm'"),
    ([{"name": "Trait A", "when": {"during": "POWER"}}], "takes only stance"),
    ([{"name": "Trait A", "when": {"stance": "Ice"}, "starter": True}], "starter card"),
    (_cards(ice=1, both=1), "'Ice' has 2 level-up"),
])
def test_a_stance_card_is_checked(tmp_path, talents, msg):
    with pytest.raises(ContentError, match=msg):
        _stance_hero(tmp_path, talents)


def test_stances_that_run_short_of_cards():
    from rsmm.engine import hero_stance as HS
    both = [("a", None), ("b", None)]
    assert HS.check_cards(["Fire", "Ice"], both, 3) == []           # no card names a stance
    assert HS.check_cards(["Fire", "Ice"], [*both, ("c", "Ice")], 3) == ["Fire"]
    with pytest.raises(HS.StanceError, match="'Ice' has 1"):
        HS.check_cards(["Fire", "Ice"], [("c", "Ice")], 3)




def _variant_hero(tmp_path, power, talents=(), **frame):
    base = {"clip": _KINTARO_POWER, "duration": 0.9, "cooldown": 6, "name": "Slash",
            "hits": [{"at": 0.3}]}
    return _stance_hero(tmp_path, list(talents), abilities={"power": {**base, **power}}, **frame)


@needs_corpus
@needs_install
def test_a_button_plays_a_variant_in_a_stance(tmp_path):
    """`variants`: a controller of its own per stance, picked by the slot's
    selector while the stance is on, the button's own last (Aladdin's wishes)."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import talent_add_stat as TA
    from rsmm.engine.entity_graph_edit import EntityFile
    main = _variant_hero(tmp_path, {"variants": [
        {"when": {"stance": "Ice"}, "clip": _KINTARO_POWER, "duration": 0.7, "cooldown": 10,
         "hits": [{"at": 0.2, "radius": 6}], "steps": [{"fire": _SPIKE}]}]},
        talents=[{"name": "Edge", "description": "• +{0}", "add_stats": [
            {"stat": "Attack power", "values": 0.3, "when": {"during": "POWER"}}]}])
    ef = EntityFile(main.read_bytes(), "Hero_Solo")

    def fields(part):
        return {f.name: f for f in EF.fields(ef.component(part))}
    sel = fields("Primary Ability Controller Selector")
    first, last = sel["obj_2"].text, sel["obj_3"].text
    assert "Primary Ability Controller Ice" in first and "State Stance Ice" in first
    assert last.rstrip().endswith("Primary Ability Controller") and "Stance" not in last
    assert ef.component("Primary Ability Controller Selector").override
    ice = ef.component("Primary Ability Controller Ice")
    assert ice.override is None and ice.group == "Hero Controller"
    for ctl, state, cooldown in (("Primary Ability Controller", "State Power Ability", "6"),
                                 (ice.name, "State Power Ice Ability", "10")):
        f = fields(ctl)
        assert f["ref_2"].text.endswith(state) and f["value_4"].text == f"f32 {cooldown}"
        # talents read one state that both hold
        assert "State Power Any Variant" in fields(state)["while_active"].text
    assert TA.ability_state(ef.graph(), "POWER").name == "State Power Any Variant"
    # every hit counts as POWER's, the variant's too
    kinds = {c.name: ef.get_value(c.name, "value_35") for c in ef.graph().components
             if c.cls == "oCDtEntityCpntDamageSettings" and "Power Ice" in c.name}
    assert kinds and set(kinds.values()) == {1}


@needs_corpus
@needs_install
@pytest.mark.parametrize(("power", "msg"), [
    ({"variants": [{"clip": _KINTARO_POWER}]}, "needs when"),
    ({"variants": [{"when": {"stance": "Storm"}, "clip": _KINTARO_POWER}]}, "no stance 'Storm'"),
    ({"variants": [{"when": {"stance": "Ice"}, "clip": _KINTARO_POWER}] * 2}, "one variant per"),
    ({"variants": [{"when": {"stance": "Ice"}, "clip": _KINTARO_POWER, "charges": 2}]},
     "Ice variant takes no charges"),
    ({"variants": []}, "list of tables"),
    ({"variant": [{"when": {"stance": "Ice"}}]}, "`variants`"),
])
def test_a_buttons_variants_are_checked(tmp_path, power, msg):
    with pytest.raises(ContentError, match=msg):
        _variant_hero(tmp_path, power)


@needs_corpus
@needs_install
def test_a_combo_varies_by_stance(tmp_path):
    """Both combos link the controller they run on: the slot's by the base's
    GUID, the variant's by its own."""
    from rsmm.engine.entity_graph_edit import EntityFile
    combo = [{"clip": _KINTARO_POWER, "hits": [{"at": 0.3}]}] * 2
    main = _stance_hero(tmp_path, [], abilities={"attack": {"combo": combo, "variants": [
        {"when": {"stance": "Ice"}, "combo": combo}]}})
    ef = EntityFile(main.read_bytes(), "Hero_Solo")
    ice = ef.component("Basic Attack Controller Ice").guid
    assert ice in {r.guid for r in ef.component("Attack Ice Ability Combo").refs}
    base = ef.component("Basic Attack Controller").override.guid
    assert base in {r.guid for r in ef.component("Attack Ability Combo").refs}
