"""Hero content builder: clone a shipped hero into a new roster entry.

How the roster works (static RE, 2026-09-24):

* The hero-select screen (``oCDtEntityCpntPlayBookPageUiController``, vftable
  ``0x140f35820``) fills its hero vector at ``controller+0x210`` through
  ``FUN_140209b00``: clear it, then copy **every registered instance** of the
  hero-definition class out of the definition registry (``Registry_EnumInstances``
  with the class key at ``0x141475f50``). No filter, no sort, no count: a
  hero's index is its position in that list.
* Unlike enemies, a herodef is NOT loaded by the boot directory scan: a clone
  registered in ``UsedRscList.ot`` alone never loaded (12 defs live, measured
  in game 2026-09-24). Heroes load through the LiveOps versiondef's hero
  vector, so ``apply`` appends each new herodef there
  (``engine/versiondef._patch_versiondef_heroes``), the same way new magic items join
  the versiondef's MO vector.

So a new hero is a new ``.herodef`` file, its resource cache and one
versiondef entry: no library singleton to find, no roster table to patch. A herodef never
names itself (its strings are memoir text keys, codex art, entity refs), so a
byte copy under a new file name is a distinct definition, the same identity
rule as an enemy or map clone.

PROVEN IN GAME 2026-09-24: a Piper clone appeared as a 13th hero, was picked,
and a run started as it with no crash; the save the game wrote checks out. A
clone takes the next index, which no save has unlocked, so it may need
``R.hero.unlock_progression()`` (the ``unlock-heroes`` mod) to be selectable.

Fields:
    ``base``  (str, required)  a shipped hero to clone, e.g. ``Piper``. A paid
                               DLC hero (Merlin) is refused: a clone would play
                               for anyone who installs the mod, owner or not.

With ``base`` alone the clone is its base in every respect (the proven path).
Everything below makes it a hero of its own; see
``docs/_re/kinds/heroes.md`` ("How a hero is assembled from data") for why
each piece is wired the way it is. NOT YET PROVEN IN GAME.

    ``name`` / ``description`` (str)
        Shown on the select screen. Appended to the base's text bank as
        ``Hero_<id>_Name`` / ``Hero_<id>_Desc`` and the herodef re-pointed at
        them.
    ``model`` (str)  a ``.glb`` rigged to the base's skeleton (start from
        ``rsmm export-character <Base>``). Cooked as the hero's body, weights
        bound by bone name (``transform`` defaults to ``{skin = "gltf", submeshes = "map"}``).
        Every skin slot shows it.
    ``albedo`` / ``mra`` / ``normal`` (str)  PNGs for the body material; a
        slot left out keeps the base's map.
    ``portrait`` (str)  PNG for the select-screen and in-run portraits. ⚠ A UI
        texture under a new name hung level load once (a POI minimap icon), so
        this is the riskiest field.
    ``weapons`` (table)  ``{"<graphic object label>" = {model, albedo, mra,
        normal}}``: a weapon of the hero's own, in its entities only. A
        material label with no attachment (a companion's, e.g. Beowulf's
        ``"Chatacter Mesh Wyrm"``) takes maps only.
    ``frame`` (true | table)  the hero WRITTEN FROM SCRATCH (engine/hero_frame.py):
        its main, FX and skin entities hold only its own parts on the shared
        hero base (Hero_Common by alias, Character_Common), not a copy of
        ``base``'s. ``base`` then lends the herodef, alias and preload lists,
        and ``rig`` (default the base's folder, e.g. ``Hero_Kintaro``) lends
        only a skeleton and its on-foot clips (``hero_frame.rig_slots``) until
        the hero has animations of its own. ``mesh`` / ``material`` name its
        body (a ``materials`` repaint applies); ``slots`` overrides any slot's
        fill. Talent rows become empty cards of its own (text from ``skills``).
        Not with ``kit``, ``abilities``, ``attacks`` or ``talents`` on a
        clone. Without ``base`` they live in ``frame``: ``kit`` as
        ``frame.abilities`` (per button), ``frame.pets`` and ``frame.hooks``;
        ``abilities`` as ``frame.edits`` and ``frame.entities``; ``attacks``
        as ``frame.projectiles``; ``talents`` as ``frame.talents``.
        WITHOUT ``base`` (``_emit_scratch``): nothing of any hero is copied;
        its herodef (engine/herodef_frame.py), alias, text and preload lists
        are its own, and ``rig`` lends assets only. Then ``frame`` also takes
        ``albedo`` (its body repainted), ``abilities`` (engine/hero_ability.py;
        each button may take an ``icon``: a mod PNG or a shipped UI path),
        ``talents`` (``[{name, title, description, icon, add_stats,
        actions}]``: its own talent list, the name's first word its book
        column) and ``animations`` (``{name = {source, clip, template}}``:
        a glb on the rig's skeleton cooked by anim_cook into a NEW clip of its
        own; ``clip = "anim:<name>"`` in a slot or a button uses it).
        ``skeleton`` (``{fallback, split, sockets}``, with ``model``): the
        model's OWN armature replaces the rig's, so the model need not be
        rigged to any shipped skeleton. Every clip is then its own (an
        animation's ``template`` lends only the clip's tail fields), every
        slot the rig would fill plays ``fallback`` (``"anim:<name>"``) unless
        ``slots`` says otherwise, ``split`` names the bone the upper body
        turns from, and ``sockets`` (``{"DEF.Head" = "<bone>" | {bone,
        offset}}``) adds the bones the shared hero parts hang on. Unproven
        in game.
    ``materials`` (table)  ``{"<material>" = {albedo, mra, normal}}``: any
        material the hero's own entities use, by file stem (``M_KintaroBear``)
        or full ref, retextured in this hero's files only (its ``_LowRes``
        twin follows). For a body ``albedo`` cannot pick: Kintaro's boy is his
        ``M_Kintaro`` (the "Alt Form" mesh), his main mesh the bear.
    ``animations`` (table)  ``{"<base clip>" = "file.glb" | {source, clip,
        strict}}``: the clip is cooked under ``<id>_<clip>`` and only this
        hero's entities point at it (the ``animation`` kind changes the clip
        for everyone).
    ``outfits`` (list)  ``[{name, model, albedo, mra, normal}]``: more skins,
        the Default look with their own body maps (and, with ``model``, a body
        of their own), in the skin slots after Default.
    ``values`` (table)  ``{"<label>" | "<Entity>/<label>" = number}``: the
        hero's numbers (``rsmm export-character <Base> --list-values``).
    ``abilities`` (list)  ``[[content.abilities]]`` steps that copy, set and
        rewire the base's ability parts (``clone`` / ``set`` / ``link`` /
        ``add_link`` / ``remove_link``; see ``engine/ability_edit.py`` and
        ``rsmm entity-graph <Base>``). Checked before apply: an edit that
        leaves a link bound to nothing is refused.
    ``skills`` (table)  ``{"<card>" = {name, description}}``: talent and
        ability cards of the hero's own: a talent as its skill controller
        names it (``"Dash Trap"`` for ``Skill Controller Dash Trap``) or an
        ability slot (``"Ability Power"``, ``"Ability Ultimate 1"``). The base
        keeps its cards. The count of talents is fixed, so
        this relabels a slot; change what the talent DOES with ``abilities``
        (its parts are the ``Skill <talent>`` group). Keep the card's ``{N}``
        placeholders: the numbers come from the talent's String Format.
    ``placeholder`` (str)  one PNG (a flat pink is the convention) painted over
        every piece of art the hero still borrows from the base: each
        character material's albedo (body, gear, companion, every skin), every
        ability/talent icon and HUD image, and the book's portraits, skin icons
        and codex pictures, each under a name of the hero's own. Whatever is
        still pink in game is what is left to replace (story pages the
        ``memoirs`` field leaves out, and skin slots no outfit takes, read as
        still to write/design); ``albedo``,
        ``weapons`` and ``portrait`` take precedence. ⚠ Many UI images under
        new names: a new-name UI texture hung level load once (a POI icon).
    ``memoirs`` (list)  ``[{title, text}]``: the book's story pages, in
        order (Beowulf has 7). A page left out keeps the base's story, or
        reads as a page still to write when ``placeholder`` is set. Once any
        page is the hero's own, the pages lose the base's voice-over (the
        recordings are named after the base) and are silent.
        A hero written from scratch (``frame``) also takes ``unlock_rank``
        (0..9, 0 = open) per page; by default its 7 pages open at ranks
        2, 4, 6, 8, 9, 9, 9 as every shipped hero's do.
    ``kit`` (table)  the hero builder's blocks: ``form`` (``"wolf"`` /
        ``"human"`` for Scarlet-type heroes), and per slot (``attack``,
        ``power``, ``special``, ``defense``, ``ultimate``, ``ultimate2``,
        ``trait``, ``dash``) ``"none"``, ``{ fire = <entity>, when = <state> }``, or
        a built ability ``{ replace = true, steps = [...] }`` (blocks ``fire`` with
        ``angles``, ``wait``, ``repeat`` with ``every`` and ``steps``, ``anim``).
        Expanded into ``abilities`` steps, run before the hand-written ones;
        see ``engine/hero_kit.py``.
    ``attacks`` (list)  ``[[content.attacks]]``: attacks of the hero's own,
        each replacing an ability slot: a projectile entity of its own
        (``Hero_<id>_<attack>``, on the engine's generic hero projectile) with
        the mod's mesh and maps, fired at ``beats`` of angles ``delay`` apart,
        with the slot's animation replaced. Fields and how it is built:
        ``engine/attack_build.py``.
    ``effects`` (table)  ``{"<effect>" | "*" = {tint = "#RRGGBB"}}``: particle
        effects of the hero's own. Every effect in the base's own FX folder
        (Beowulf: 99) is copied under ``<id>_<name>`` with its own materials and
        textures, recoloured to the tint at their own brightness (shapes and
        transparency kept): colour textures (never masks, noise or surface
        data), the materials' colour uniforms, and the effect's own colour
        ramps and constants, which are what make fire orange. ``"*"`` tints
        them all; an effect named by itself (``Beowulf_Shockwave_Front_01``)
        wins. With ``placeholder``,
        effects given no tint are pink. Effects shared with other heroes
        (``Common_FX``) are never touched.
    ``hide`` (list)  meshes the hero does not have, by name (``"Wyrm_GEO"``,
        Beowulf's dragon) or full path: each is replaced, in this hero's
        entities only, by an invisible copy (the same mesh and skeleton shrunk
        to nothing), so everything attached to its bones (a breath's origin at
        the head) still works. The logic stays: the dragon's fire still comes.
        Every vertex rides ONE bone: a skinned mesh merely shrunk toward the
        origin scatters back out once its bones move.
    ``references`` (table)  ``{"<old>" = "<new>"}``: any string the hero's
        entities name (a VFX, a sound, a mesh), swapped in them only; a new
        resource's preloads are borrowed from a shipped cache.
    ``own_entity`` (bool)  give the hero its own gameplay entity. Implied by
        every field above except ``name``, ``description`` and ``portrait``.
        The base's whole ``Hero_<Base>*``
        entity family (gameplay entity, FX, pets, projectiles, skins) is cloned
        under ``Hero_<id>*`` with every path and scope renamed, because a pet or
        projectile reads its owner's values by template and scope; and an alias
        with a fresh GUID is added to ``ApplicationSettings.ot`` for the skins
        to reach it. After that the hero's entities are its own to edit.
"""

from __future__ import annotations

import dataclasses
import logging
import math
import re
import sys
from pathlib import Path
from typing import Final

from ...engine import enemy_pools as EP
from ...engine import herodefs as HD
from ...engine import rsc_cache as RC
from ..content import ContentDef, ContentError, SchemaNotMined
from . import _common as C

_HEROES_DIR = "Definitions/Heroes"
_GEN_SUFFIX = ".herodef.ot.DtHeroDefinition.gen"
_HERO_CLASS = "oCDtHeroDefinition"

#: Paid DLC heroes. A clone of one, or a hero that borrows its art, would play
#: for a player who has not bought it, so both are refused outright. There is no
#: opt-out: ownership is checked by the game, which nothing here can see.
DLC_HEROES: Final[frozenset[str]] = frozenset({"Merlin"})
_PAID_REF = re.compile(
    r"(?:^|[\\/_])(?:" + "|".join(sorted(DLC_HEROES)) + r")(?:[\\/_.]|$)", re.IGNORECASE)

#: The component class that owns damage over time on a character. Every
#: character inherits one from Character_Common; a hero's spawned entity
#: (bomb, zone, thrown thing) must not get one of its own (see the warning).
_DAMAGE_OWNER = b"oCDtEntityCpntRemoteDamageOwnerSettings"


def _refuse_paid(hid: str, refs) -> None:
    """Fail when any resource in ``refs`` belongs to a paid DLC hero."""
    paid = sorted({r for r in refs if _PAID_REF.search(str(r))})
    if paid:
        raise ContentError(
            f"hero {hid}: {paid[0]} belongs to a paid DLC hero; a mod can't hand paid "
            f"content to players who haven't bought it")


_FIELDS = frozenset({"base", "name", "description", "model", "transform", "albedo",
                     "mra", "normal", "portrait", "own_entity", "weapons",
                     "animations", "outfits", "values", "references", "abilities",
                     "skills", "placeholder", "memoirs", "effects", "hide", "attacks",
                     "kit", "borrow", "materials",
                     "talents", "frame"})
_TEXTURE_FIELDS = {"albedo": "ALB", "mra": "MRA", "normal": "NRM"}
#: The engine's shared neutral character maps (Character_Grey.mat.ot):
#: rig-map suffix -> (cooked root, reference). A frame hero with a model of
#: its own wears these in place of the rig's UV-bound maps.
_NEUTRAL_MAPS = {"_MRA.TGA": ("samples", "Dielectric_Rough.tga"),
                 "_NRM.TGA": ("samples", "Textures\\NoNormal.png"),
                 "_EMI.TGA": ("FX", "Textures\\Shapes\\Square_Black.png")}
def _append_bank(out_dir: Path, game: Path, bank: str, pairs: dict[str, str],
                 put) -> dict[str, int]:
    """Append ``pairs`` to text bank ``bank`` and write it; the rows they take.

    The bank is the game's own plus every key this mod's build appended to it
    so far, in the same order, so the earlier keys keep their rows. Started
    from the game's own every time, a mod's second hero wrote the bank over
    the first's, and the first hero's name and texts were gone (2026-12-12)."""
    from ...engine import text_patches as TP
    install = _install_bank(game, bank)
    dec = f"Text/{bank}.LocalText.gen"
    done = out_dir / Path(*dec.split("/"))
    so_far: dict[str, str] = {}
    if done.is_file():
        n = len(TP.parse_text_file(TP._pristine(install)).entries)
        keys = TP.parse_text_file(done).entries[n:]
        en = out_dir / Path(*(dec + ".LangEN").split("/"))
        vals = TP.parse_text_file(en).entries[n:] if en.is_file() else [""] * len(keys)
        so_far = dict(zip(keys, vals, strict=True))
    pairs = {**so_far, **pairs}
    for tok, blob in TP.append_bank_keys(install, pairs).items():
        put(dec if tok == "__base__" else dec + tok, blob)
    return TP.appended_rows(install, pairs)


def _app_so_far(out_dir: Path, pristine: str) -> str:
    """The ApplicationSettings.ot this mod's build has written so far, else the
    game's own. Each hero adds its alias to it: started from the game's own
    every time, a mod's second hero wrote the file over the first's, and the
    first lost its alias (its select-screen model, which inherits the hero
    through it, came up empty)."""
    from ...engine import hero_cook as H
    done = out_dir / Path(*H.APP_SETTINGS_DECODED.split("/"))
    if done.is_file():
        return done.read_bytes().decode("utf-8", errors="surrogateescape")
    return pristine


#: Shipped alias names (ApplicationSettings.ot) that are not heroes: a hero of
#: that name would still collide with the alias. (Kintaro was one until he
#: shipped in Update 6; the shipped-hero check covers him now.)
_RESERVED_IDS = frozenset({"Common", "Kintaro", "Alice"})


#: Shipped book defaults for ultimate rows and story pages. The last two
#: story pages also wait on campaign progress, which a scratch hero does not copy.
_ULTIMATE_RANKS = {"Ultimate Power 2": 6, "Ultimate 2 Upgrade 1": 6,
                   "Ultimate 1 Upgrade 2": 9, "Ultimate 2 Upgrade 2": 9}
_PAGE_RANKS = (2, 4, 6, 8, 9, 9, 9)
#: the highest rank a shipped book lock names (13/13 heroes)
_MAX_RANK = 9


def _unlock_rank(spec: dict, where: str, hid: str, default: int | None = None) -> int | None:
    """A row's or page's ``unlock_rank``: the hero rank it opens at in the
    book; 0 opens it from the start."""
    if "unlock_rank" not in spec:
        return default
    v = spec["unlock_rank"]
    if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= _MAX_RANK:
        raise ContentError(f"hero {hid}: {where}.unlock_rank is a hero rank 0..{_MAX_RANK} "
                           "(0 = open)")
    if v and spec.get("starter"):
        raise ContentError(f"hero {hid}: {where} is a starter: a locked one is never dealt "
                           "at the start of a run")
    return v or None


def _rel(hero: str) -> str:
    return f"{_HEROES_DIR}/{hero}{_GEN_SUFFIX}"


def _self_line(hero: str) -> str:
    return f"Definitions|Heroes\\{hero}.herodef.ot|{_HERO_CLASS}"


def shipped_heroes() -> list[str]:
    """Hero names the game ships (``Piper``, not its ``Piper_Update6`` herodef)."""
    return HD.names()


def emit(mod_id: str, defn: ContentDef, out_dir: Path) -> list[Path]:
    """Write ``<id>.herodef`` (a copy of the base) and its resource cache."""
    C.validate_id("hero", defn.id)
    unknown = sorted(set(defn.fields) - _FIELDS)
    if unknown:
        raise ContentError(
            f"hero {defn.id}: unsupported field(s) {unknown}; known: {sorted(_FIELDS)}")
    base = defn.fields.get("base")
    if not base and defn.fields.get("frame"):
        # A hero of its own from the first byte: no shipped hero copied.
        return _emit_scratch(mod_id, defn, out_dir)
    if not isinstance(base, str) or not base:
        raise ContentError(f"hero {defn.id}: needs a 'base' (a shipped hero, e.g. Piper), "
                           "or a `frame` with a `rig` for a hero written from scratch")
    if base in DLC_HEROES:
        raise ContentError(
            f"hero {defn.id}: {base} is a paid DLC hero. A clone would play for anyone "
            f"who installs the mod, so paid heroes can't be a base.")
    shipped = shipped_heroes()
    if defn.id in shipped or HD.stem(defn.id):
        raise ContentError(f"hero {defn.id}: the id collides with a shipped hero")

    bstem = HD.stem(base) or base
    raw = EP.corpus_read(_rel(bstem))
    cache = EP.corpus_read(RC.cache_path_for(_rel(bstem)))
    if raw is None or cache is None:
        if shipped and base not in shipped:
            raise ContentError(
                f"hero {defn.id}: no shipped hero {base!r}; have {', '.join(shipped)}")
        raise SchemaNotMined(
            f"hero {defn.id}: {base}'s herodef or resource cache is not in the "
            f"corpus or the game install")

    if set(defn.fields) - {"base"}:
        return _emit_custom(mod_id, defn, out_dir, base, raw, cache)

    dest = out_dir / Path(*_rel(defn.id).split("/"))
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(raw)

    # 12 of 12 shipped herodefs carry a cache listing their own def line; a new
    # name has none unless it is written (the enemy/tile lesson).
    lines = set(RC.parse(cache)) - {_self_line(bstem)}
    lines.add(_self_line(defn.id))
    cache_dest = out_dir / Path(*RC.cache_path_for(_rel(defn.id)).split("/"))
    cache_dest.write_bytes(RC.render(sorted(lines)))
    return [dest, cache_dest]


# --------------------------------------------------------------------------
# a hero of its own
# --------------------------------------------------------------------------

def _game_dir() -> Path:
    from rsmm.cli.apply_mods import find_game_dir
    game = find_game_dir()
    if game is None:
        raise SchemaNotMined("a custom hero needs the game install (its alias table "
                             "and text banks are read from it)")
    return game


def _install_bank(game: Path, bank: str) -> Path:
    from rsmm.cli.apply_mods import load_asset_map
    from rsmm.engine.paths import COOKING_REL
    enc = load_asset_map().get(f"Text/{bank}.LocalText.gen")
    p = game / COOKING_REL / Path(*enc.split("\\")) if enc else None
    if p is None or not p.exists():
        raise SchemaNotMined(f"text bank {bank} is not in the game install")
    return p


def _body_refs(raw: bytes) -> tuple[str | None, str | None]:
    """The body mesh (.fbx) and material its "Character Mesh" draws, when the
    entity sets them itself (a dire wolf's variant does; its model's is the
    Timber wolf's, overridden)."""
    from ...engine import entity_graph as EG
    c = next((x for x in EG.parse(raw).components if x.name == "Character Mesh"
              and x.cls == "oCEntityCpnt3dGraphicObjectSettings"), None)
    if c is None:
        return None, None
    fbx = re.search(rb"Characters\\[^\x00\"]+?\.fbx", c.body)
    mat = re.search(rb"Characters\\[^\x00\"]+?\.mat\.ot", c.body)
    return (fbx.group(0).decode() if fbx else None, mat.group(0).decode() if mat else None)


def _emit_custom(mod_id: str, defn: ContentDef, out_dir: Path, base: str,
                 herodef: bytes, herodef_cache: bytes) -> list[Path]:
    from ...engine import character_export as CE
    from ...engine import cooked, corpus
    from ...engine import entity_strings as ES
    from ...engine import hero_cook as H
    from ...engine import prop_cook as PC
    from ...engine import text_patches as TP
    from .meshes import _mod_source

    hid = defn.id
    f = defn.fields
    if hid in _RESERVED_IDS or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", hid):
        raise ContentError(f"hero {hid}: a custom hero id must be letters and digits "
                           f"(it becomes the Hero_{hid} entity name) and not a reserved "
                           f"name ({', '.join(sorted(_RESERVED_IDS))})")
    game = _game_dir()
    app = H.pristine_app_settings(game)
    if app is None:
        raise SchemaNotMined("ApplicationSettings.ot is not in the game install")
    try:
        b = H.resolve_base(HD.stem(base) or base, app)
    except H.HeroCookError as e:
        raise ContentError(f"hero {hid}: {e}") from e

    written: list[Path] = []

    def put(decoded: str, blob: bytes) -> None:
        dest = out_dir / Path(*decoded.split("/"))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(blob)
        written.append(dest)

    textures = {k: v for k, v in _TEXTURE_FIELDS.items() if f.get(k)}
    weapons = _table(f.get("weapons"), "weapons", hid)
    materials = _table(f.get("materials"), "materials", hid)
    animations = _table(f.get("animations"), "animations", hid)
    outfits = f.get("outfits") or []
    if not isinstance(outfits, list) or not all(isinstance(o, dict) for o in outfits):
        raise ContentError(f"hero {hid}: 'outfits' is a list of tables")
    values = _table(f.get("values"), "values", hid)
    references = _table(f.get("references"), "references", hid)
    abilities = f.get("abilities") or []
    if not isinstance(abilities, list):
        raise ContentError(f"hero {hid}: 'abilities' is a list of tables")
    skills = _table(f.get("skills"), "skills", hid)
    attacks = f.get("attacks") or []
    if not isinstance(attacks, list) or not all(isinstance(a, dict) for a in attacks):
        raise ContentError(f"hero {hid}: 'attacks' is a list of tables")
    kit = f.get("kit")
    frame = f.get("frame")
    if frame is True:
        frame = {}
    if frame is not None:
        if not isinstance(frame, dict) or set(frame) - {"rig", "mesh", "material", "slots",
                                                        "abilities"}:
            raise ContentError(f"hero {hid}: frame is true or a table of rig, mesh, "
                               "material, slots, abilities")
        clash = [k for k in ("kit", "abilities", "attacks", "talents") if f.get(k)]
        if clash:
            raise ContentError(f"hero {hid}: a frame hero is written from scratch; "
                               f"{', '.join(clash)} edit a clone's files (not yet for a frame)")
    # Talents of the hero's own (the talent builder, on this hero's copy): each
    # slot's base logic cut and rebuilt from generated parts. Edits the base
    # family's bytes before the kit, which then hangs each action's timeline
    # on the trigger state written here.
    talent_bytes: dict[str, bytes] = {}
    talent_specs = _table(f.get("talents"), "talents", hid)
    if talent_specs:
        talent_bytes, hooks, cards = _build_talents(talent_specs, b, hid, mod_id)
        if hooks:
            kit = dict(kit or {})
            kit["talents"] = list(kit.get("talents") or []) + hooks
        skills = {**cards, **skills}
    kit_copies: list = []             # projectiles of the hero's own (hero_kit.Copy)
    if kit:
        # The hero builder's blocks, as steps run before the hand-written ones
        # (engine/hero_kit.py): so `abilities` can build on what they made.
        from ...engine import hero_kit as HK
        main_ref = next(r for r in b.family
                        if r.rsplit("\\", 1)[-1] == f"{b.stem}.entity.ot")
        try:
            main = talent_bytes.get(b.stem) or corpus.read(H.entity_rel(main_ref))
            abilities = HK.expand(kit, main, b.stem, hid=hid, copies=kit_copies) + list(abilities)
            # A hit's copy per ability is fired only once `lent_reads` points
            # its spawners at it, which a clone hero never runs: without this
            # the copy was written and preloaded, and nothing spawned it.
            kit_copies[:] = [c for c in kit_copies if c.damage_type is None]
            # `anim` blocks: the slot's clip swapped for another of the hero's
            # own, in this hero's files only (the `references` swap).
            references = {**HK.anim_swaps(kit, main, b.stem), **references}
        except HK.KitError as e:
            raise ContentError(f"hero {hid}: {e}") from e
    own = bool(f.get("own_entity") or f.get("model") or textures or weapons or materials
               or talent_specs or frame is not None
               or animations or outfits or values or references or abilities or skills
               or attacks or f.get("placeholder") or f.get("effects") or f.get("hide"))
    swaps: dict[str, str] = {}        # whole-string swaps inside the family
    art: list[str] = []               # preload-cache lines for the new art
    # Shipped resources to preload, borrowed from shipped caches in ONE pass
    # before the caches are written: each pass reads and walks every shipped
    # cache, and one per source made a hero build take minutes.
    borrow: list[str] = []
    # `borrow = ["Heroes/Hero_X/Thing.entity.ot", ...]`: shipped resources the
    # hero's edits reach that no build step records; each is preloaded with
    # its shipped closure (and refused if no shipped cache lists it).
    extra = f.get("borrow", [])
    if isinstance(extra, str):
        extra = [extra]
    if not isinstance(extra, list) or not all(isinstance(x, str) for x in extra):
        raise ContentError(f"hero {hid}: borrow is a list of resource paths")
    borrow.extend(x.replace("/", "\\") for x in extra)
    for c in kit_copies:
        if c.shipped:
            # Spawned as shipped: preloaded as the game preloads it.
            borrow.append(c.source)
            continue
        # A copy preloads as itself plus everything its source does.
        art.append(f"EntitySettings|{c.ref}|oCEntitySettingsResource")
        borrow.append(c.source)
        if c.burst:
            from ...engine import entity_check as CK
            if CK._corpus_reader(c.burst) is not None:
                borrow.append(c.burst)

    def material(donor: str | None, maps: dict, tag: str, what: str) -> str:
        """Clone ``donor`` with the mod's maps (``{"albedo": path, ...}``)."""
        slots = CE.material_slots(donor)
        # Beside the donor: a base whose main mesh is not its body (Kintaro's
        # is the bear) has no art_dir, and "\Textures\M_x.mat.ot" names
        # nothing, so the body drew invisible (select screen, 2026-11-06).
        folder = (donor.rsplit("\\Textures\\", 1)[0] if donor and "\\Textures\\" in donor
                  else b.art_dir)
        if not folder:
            raise ContentError(f"hero {hid}: {what}: cannot tell where {base}'s art lives")
        repoint = {}
        for field_name, slot in _TEXTURE_FIELDS.items():
            if not maps.get(field_name):
                continue
            if slot not in slots:
                raise ContentError(f"hero {hid}: {what}'s material has no {slot} map")
            ref = f"{folder}\\Textures\\T_{tag}_{slot}.tga"
            put(PC.art_cooked_path(ref), PC.cook_texture(
                _mod_source(out_dir, maps[field_name], hid, f"{what}.{field_name}")
                .read_bytes()))
            repoint[slots[slot]] = ref
            art.append(f"3D|{ref}|oCTexture")
        mat_ref = f"{folder}\\Textures\\M_{tag}.mat.ot"
        put(PC.art_cooked_path(mat_ref),
            PC.clone_material(corpus.read(PC.art_cooked_path(donor)), repoint))
        art.append(f"3D|{mat_ref}|oCMaterial")
        return mat_ref

    def mesh(donor_fbx: str, model: str, tag: str, what: str, transform) -> str:
        geo_ref = f"{b.art_dir}\\{tag}_GEO.fbx"
        put(PC.art_cooked_path(geo_ref), PC.cook_model(
            _mod_source(out_dir, model, hid, what).read_bytes(),
            corpus.read(PC.art_cooked_path(donor_fbx)), transform=transform))
        art.append(f"3D|{geo_ref}|oCGeometry")
        return geo_ref

    # 0. A summon's look of its own (kit `look`): its GLB cooked onto the
    # enemy's body mesh (skeleton, animations and bone weights kept; nearest-
    # vertex weights when the GLB has no skin) and its maps into a copy of the
    # enemy's material. Only this hero's copy points at them: the game's own
    # enemies keep their look.
    _looks: dict[int, dict[str, str]] = {}
    for c in kit_copies:
        if not c.look or c.data is None:
            continue
        # The variant's body wins (it overrides its model's: a dire wolf's model
        # names the Alpha wolf's mesh), so look there first.
        donor = next((k for k in sorted(kit_copies, key=lambda k: k.ref.endswith(
                      "_Model.entity.ot")) if k.look is c.look and k.data is not None
                      and _body_refs(k.data)[0]), None)
        if donor is None:
            raise ContentError(f"hero {hid}: look: {c.source} has no body mesh to replace")
        fbx, mat = _body_refs(donor.data)
        tag = donor.ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot").removeprefix("Hero_")
        if id(c.look) not in _looks:
            sw: dict[str, str] = {}
            if c.look.get("model"):
                sw[fbx] = mesh(fbx, c.look["model"], tag, "look.model", c.look.get("transform"))
            if any(c.look.get(k) for k in _TEXTURE_FIELDS):
                if not mat:
                    raise ContentError(f"hero {hid}: look: {c.source}'s material was not found")
                sw[mat] = material(mat, c.look, tag, "look")
            _looks[id(c.look)] = sw
        c.data = ES.replace_strings(c.data, _looks[id(c.look)], require_all=False)

    # 1. The look: a body of its own and a material of its own.
    if f.get("model"):
        if not b.body_fbx:
            raise ContentError(f"hero {hid}: {base}'s body mesh was not found")
        swaps[b.body_fbx] = mesh(b.body_fbx, f["model"], hid, "model",
                                 f.get("transform") or {"skin": "gltf", "submeshes": "map"})
    body_mat = b.body_mat
    if textures:
        body_mat = material(b.body_mat, f, hid, "body")
        swaps[b.body_mat] = body_mat
        swaps[b.body_mat.replace(".mat.ot", "_LowRes.mat.ot")] = body_mat

    # Weapons, keyed by the base's graphic-object label ("Weapon In Left Hand
    # Mesh"): a mesh and/or maps of their own, in THIS hero's entities only.
    if weapons:
        from rsmm.cli.cmd_export_character import _asset_paths, resolve_setup
        # resolve_setup keys on the ART folder (Wukong, RED, SnowQueen).
        setup = resolve_setup(b.art_dir.rsplit("\\", 1)[-1], None, _asset_paths())
        att, mats = setup.get("attachments") or {}, setup.get("mats") or {}
        for n, (label, spec) in enumerate(sorted(weapons.items()), 1):
            spec = spec if isinstance(spec, dict) else {"model": spec}
            # A material-only label (a companion: Beowulf's "Chatacter Mesh
            # Wyrm") takes maps but no model: it has no attachment to cook onto.
            if label not in att and not (label in mats and not spec.get("model")):
                have = sorted(att) + sorted(f"{m} (maps only)" for m in mats if m not in att)
                raise ContentError(f"hero {hid}: {base} has no weapon {label!r}; "
                                   f"have: {', '.join(have) or 'none'}")
            tag = f"{hid}_Weapon{n}"
            if spec.get("model"):
                swaps[att[label]["mesh"]] = mesh(att[label]["mesh"], spec["model"], tag,
                                                 f"weapons.{label}",
                                                 # A weapon keeps its authored shape: the
                                                 # prop fit's auto-upright turned the
                                                 # flute on end and squeezed it to a
                                                 # sliver (in game 2026-09-25).
                                                 spec.get("transform") or {"fit": "rig"})
            wmat = mats.get(label) or mats.get(label.removesuffix(" Mesh"))
            if any(spec.get(k) for k in _TEXTURE_FIELDS):
                if not wmat:
                    raise ContentError(f"hero {hid}: {label}'s material was not found")
                swaps[wmat] = material(wmat, spec, tag, f"weapons.{label}")

    # Materials by name: any material the hero's own entities use (a mount's,
    # a companion's, a second body: Kintaro's boy is his "Alt Form" mesh and
    # his main mesh the bear), retextured in this hero's files only.
    if materials:
        named = sorted({t for ref in b.family
                        for _s, _o, t in ES.list_strings(corpus.read(H.entity_rel(ref)))
                        if t.endswith(".mat.ot") and not t.endswith("_LowRes.mat.ot")})
        for n, (key, spec) in enumerate(sorted(materials.items()), 1):
            if not isinstance(spec, dict) or not spec or set(spec) - set(_TEXTURE_FIELDS):
                raise ContentError(f"hero {hid}: materials.{key} takes "
                                   f"{', '.join(sorted(_TEXTURE_FIELDS))}")
            stem = str(key).rsplit("\\", 1)[-1].removesuffix(".mat.ot")
            hits = [m for m in named if m == key
                    or m.rsplit("\\", 1)[-1].removesuffix(".mat.ot") == stem]
            if len(hits) != 1:
                raise ContentError(
                    f"hero {hid}: materials names {key!r}, which is "
                    f"{'ambiguous' if hits else 'not a material'} in {base}'s entities; have: "
                    f"{', '.join(m.rsplit(chr(92), 1)[-1][:-len('.mat.ot')] for m in named)}")
            new = material(hits[0], spec, f"{hid}_Mat{n}", f"materials.{key}")
            swaps[hits[0]] = new
            swaps[hits[0].replace(".mat.ot", "_LowRes.mat.ot")] = new

    # Attacks of the hero's own (engine/attack_build.py): each one a projectile
    # entity of its own, the steps that fire it, and its slot's animation.
    # Built here so its clip joins `animations` and its steps join
    # `abilities`; its entity is written with the family, once every swap
    # (its trail and impact are the hero's recoloured effects) is known.
    attack_entities: list = []
    if attacks:
        from ...engine import attack_build as AB
        main_ref = next(r for r in b.family
                        if r.rsplit("\\", 1)[-1] == f"{b.stem}.entity.ot")
        base_main = corpus.read(H.entity_rel(main_ref))
        abilities = list(abilities)
        animations = dict(animations)
        for spec in attacks:
            try:
                built = AB.build(spec, hero=hid, base=base, base_main=base_main,
                                 mesh=mesh, material=material)
            except AB.AttackError as e:
                raise ContentError(f"hero {hid}: attack: {e}") from e
            abilities += built.steps
            if built.animation:
                clip, anim = built.animation
                if clip in animations:
                    raise ContentError(f"hero {hid}: attack {spec.get('id')} and "
                                       f"'animations' both set clip {clip}")
                animations[clip] = anim
            art.append(f"EntitySettings|{built.entity_ref}|oCEntitySettingsResource")
            attack_entities.append(built)

    # Animations: a clip of this hero's own, under a new name, so the base
    # keeps its moves (the `animation` kind overrides a clip for everyone).
    if animations:
        from ...engine import anim_cook as AC
        for name, spec in sorted(animations.items()):
            spec = spec if isinstance(spec, dict) else {"source": spec}
            old = f"{b.art_dir}\\Animations\\{name}.fbx"
            tpl_raw = corpus.read(f"3D/{old.replace(chr(92), '/')}.Animation.gen")
            if tpl_raw is None:
                raise ContentError(f"hero {hid}: {base} has no clip {name!r} "
                                   f"(names as `rsmm export-character {base}` prints them)")
            cf = cooked.parse(tpl_raw)
            try:
                payload, _notes = AC.cook(
                    _mod_source(out_dir, spec["source"], hid, f"animations.{name}")
                    .read_bytes(),
                    b"".join(sec.payload for sec in cf.sections),
                    name=spec.get("clip") or name, strict=bool(spec.get("strict")))
            except AC.AnimCookError as e:
                raise ContentError(f"hero {hid}: animation {name}: {e}") from e
            head = len(cf.sections[0].payload)
            cf.sections[0] = cooked.Section(payload=payload[:head])
            cf.sections[1] = cooked.Section(payload=payload[head:])
            new = f"{b.art_dir}\\Animations\\{hid}_{name}.fbx"
            put(f"3D/{new.replace(chr(92), '/')}.Animation.gen", cooked.emit(cf))
            swaps[old] = new
            art.append(f"3D|{new}|oCAnimation")

    # Any other reference inside the hero's own entities: a VFX, a sound event,
    # a mesh or a clip of another hero. Checked against the base's strings, so
    # a typo fails here instead of shipping a no-op.
    if references:
        have = {t for ref in b.family
                for _s, _o, t in ES.list_strings(corpus.read(H.entity_rel(ref)))}
        unknown = sorted(k for k in references if k not in have)
        if unknown:
            raise ContentError(f"hero {hid}: 'references' names strings {base}'s entities "
                               f"never use: {', '.join(map(repr, unknown))}")
        swaps.update({str(k): str(v) for k, v in references.items()})
        # A swapped-in resource the preload caches do not list is a null in
        # the preloaded vector (the stale-cache crash), so borrow its closure
        # from a shipped cache that already loads it.
        borrow.extend(str(v) for v in references.values() if "\\" in str(v) and "." in str(v))

    # Talent cards of the hero's own. A card's text is read by the key its
    # skill controller names (the herodef row is not what is shown, 2026-09-12),
    # so the controller in THIS hero's entities is pointed at new keys and the
    # base keeps its cards. The keys are appended with the name (one append:
    # two would each write the whole bank).
    bank_pairs: dict[str, str] = {}
    # Cards format the hero's own name in ("{0} dash forward", "{0} can act at
    # the same time"): in this hero's entities that argument is its name.
    for fld, key in (("name", "Hero_Name"), ("description", "Hero_Desc")):
        if f.get(fld):
            swaps[key] = f"Hero_{hid}_{key.split('_')[1]}"
    if skills:
        keys = _skill_keys(b, H, corpus)
        for talent, spec in sorted(skills.items()):
            spec = spec if isinstance(spec, dict) else {"name": spec}
            want = str(talent)
            if not want.startswith("Ability "):
                want = want.removeprefix("Skill Controller ").removeprefix("Skill ")
            if want not in keys:
                raise ContentError(f"hero {hid}: {base} has no talent {talent!r}; have: "
                                   f"{', '.join(sorted(keys))}")
            bank, name_key, desc_key = keys[want]
            if bank != b.text_bank:
                raise ContentError(f"hero {hid}: talent {talent!r} reads its text from "
                                   f"{bank}, not {b.text_bank}")
            unknown = sorted(set(spec) - {"name", "description"})
            if unknown:
                raise ContentError(f"hero {hid}: talent {talent!r}: unsupported field(s) "
                                   f"{unknown}; known: ['description', 'name']")
            for fld, key in (("name", name_key), ("description", desc_key)):
                if spec.get(fld) and key:
                    swaps[key] = f"Hero_{hid}_{key}"
                    bank_pairs[swaps[key]] = str(spec[fld])
                elif spec.get(fld):
                    raise ContentError(f"hero {hid}: talent {talent!r} has no {fld} key")

    # A placeholder look: every piece of art the hero still borrows from the
    # base (character materials, ability/talent icons, HUD art; the book art
    # further down) painted with ONE image, so what is left to replace shows
    # at a glance. Anything given explicitly (albedo, weapons, portrait) wins.
    placeholder = f.get("placeholder")
    ph_png = None
    if placeholder:
        ph_png = PC.cook_texture(
            _mod_source(out_dir, placeholder, hid, "placeholder").read_bytes())
        mats: set[str] = set()
        ui: set[str] = set()
        for ref in b.family:
            for _s, _o, t in ES.list_strings(corpus.read(H.entity_rel(ref))):
                if t.endswith(".mat.ot") and t.startswith(b.art_dir + "\\"):
                    mats.add(t)
                elif t.lower().endswith(".png"):
                    ui.add(t)
        for m in sorted(mats - set(swaps)):
            tag = f"{hid}_PH_{m.rsplit(chr(92), 1)[-1][:-len('.mat.ot')]}"
            try:
                swaps[m] = material(m, {"albedo": placeholder}, tag, "placeholder")
            except ContentError:
                continue                    # a material with no albedo map
        for t in sorted(ui - set(swaps)):
            new = _placeholder_ref(t, hid)
            put(f"Ui/{new.replace(chr(92), '/')}.Texture.dxt", ph_png)
            art.append(f"Ui|{new}|oCTexture")
            swaps[t] = new

    # Meshes the hero does not have (a companion, a prop): an invisible copy,
    # the same mesh on the same skeleton shrunk to nothing, so every bone the
    # game logic attaches to (a breath's origin at the head) is still there.
    hide = f.get("hide") or []
    if not isinstance(hide, list) or not all(isinstance(x, str) for x in hide):
        raise ContentError(f"hero {hid}: 'hide' is a list of mesh names")
    if hide:
        meshes = sorted({t for ref in b.family
                         for _s, _o, t in ES.list_strings(corpus.read(H.entity_rel(ref)))
                         if t.lower().endswith(".fbx") and "\\Animations\\" not in t})
        for n, want in enumerate(hide, 1):
            stem = want.rsplit("\\", 1)[-1].removesuffix(".fbx").lower()
            hits = [t for t in meshes if t == want
                    or t.rsplit("\\", 1)[-1].removesuffix(".fbx").lower() == stem]
            if len(hits) != 1:
                raise ContentError(
                    f"hero {hid}: 'hide' names {want!r}, which is "
                    f"{'ambiguous' if hits else 'not a mesh'} in {base}'s entities; "
                    f"have: {', '.join(t.rsplit(chr(92), 1)[-1] for t in meshes)}")
            ref = hits[0]
            donor = corpus.read(PC.art_cooked_path(ref))
            if donor is None:
                raise ContentError(f"hero {hid}: mesh {ref} is not in the game files")
            new = f"{ref.rsplit(chr(92), 1)[0]}\\{hid}_Hidden{n}_GEO.fbx"
            put(PC.art_cooked_path(new), PC.cook_model(
                _shrunk_glb(CE.export(donor, textures=False)), donor,
                transform={"skin": "gltf", "submeshes": "map"}))
            art.append(f"3D|{new}|oCGeometry")
            swaps[ref] = new

    # Effects of the hero's own: every particle effect in the base's own FX
    # folder is copied under this hero's name with its own materials and
    # textures, recoloured by `effects` tints, or pink under a placeholder.
    effects = _table(f.get("effects"), "effects", hid)
    if placeholder or effects:
        fx_swaps, fx_art, fx_notes = _own_effects(b, hid, effects, bool(placeholder), put)
        for k, v in fx_swaps.items():
            swaps.setdefault(k, v)
        art.extend(fx_art)
        for n in fx_notes:
            print(f"warning: hero {hid}: {n}", file=sys.stderr)

    # 2. The gameplay family, renamed, reached through an alias of its own.
    R = H.Renamer(b, f"Hero_{hid}", swaps) if own else None
    default = R.entity_ref(b.default_skin) if R is not None else None
    if R is not None:
        guid = H.alias_guid(mod_id, hid)
        # Numbers first, on the base's bytes and names (as --list-values shows
        # them); the edit is in place, so renaming afterwards cannot move it.
        stem_of = {ref: ref.rsplit("\\", 1)[-1][:-len(".entity.ot")] for ref in b.family}
        base_bytes = {stem_of[ref]: talent_bytes.get(stem_of[ref]) or corpus.read(H.entity_rel(ref))
                      for ref in b.family}
        if values:
            try:
                base_bytes = H.set_values(base_bytes,
                                          {str(k): float(v) for k, v in values.items()})
            except (H.HeroCookError, TypeError, ValueError) as e:
                raise ContentError(f"hero {hid}: {e}") from e
        if abilities:
            # Wiring after numbers, on the same base names; checked before
            # anything is written (engine/ability_edit.py).
            from ...engine import ability_edit as AE
            from ...engine import entity_check as CK
            shipped = HK.reader(kit_copies) if kit_copies else CK._corpus_reader

            def read(ref: str):
                # An entity the mod ships in its own assets/ wins over the game's.
                own = _mod_file(out_dir, ref)
                return own.read_bytes() if own else shipped(ref)
            try:
                res = AE.apply(base_bytes, abilities, main=b.stem, seed=f"{mod_id}:{hid}",
                               read=read)
            except AE.AbilityEditError as e:
                raise ContentError(f"hero {hid}: {e}") from e
            base_bytes = res.files
            if kit:
                base_bytes[b.stem] = HK.finish_orders(base_bytes[b.stem], b.stem, kit)
            for w in res.warnings:
                print(f"warning: hero {hid}: {w}", file=sys.stderr)
            # An attack's own projectile is preloaded by the lines its build
            # recorded (the entity, its mesh, maps and effects); no shipped
            # cache can list it, so it is not borrowed.
            # Nor is an entity the mod ships itself: no shipped cache lists it.
            own_refs = ({a.entity_ref for a in attack_entities}
                        | {c.ref for c in kit_copies if not c.shipped}
                        | {r for r in res.resources if _mod_file(out_dir, r)})
            borrow.extend(res.resources - own_refs)
        art.extend(_borrow_closure(sorted(set(borrow)), out_dir, hid))
        family = {H.entity_rel(R.entity_ref(ref)):
                  R.cooked(base_bytes[stem_of[ref]], b.alias.guid, guid)
                  for ref in b.family}
        if frame is not None:
            # The hero written from scratch: its own main, FX and skins replace
            # the renamed copies (engine/hero_frame.py); the rest of the
            # pipeline (herodef, alias, caches, text) is the clone's.
            family.update(_frame_family(frame, b, R, H, app, herodef, guid, hid, mod_id,
                                        swaps, corpus, bank_pairs))
            _no_effect(family.values(), put, art)
        # Every renamed member preloads with the hero. The base's skin caches
        # do not list all of them: Update 6 members (Scarlet's Update 6
        # ultimate projectiles) are preloaded by LiveOps6.versiondef's cache,
        # which names the base's files, not these. A spawner whose template is
        # not loaded returns without spawning (EntitySpawner_SpawnOne reads the
        # settings' resolved template at +0x1a8, Ghidra b9c3 2026-11-03): the
        # ultimate fired nothing.
        art.extend(f"EntitySettings|{R.entity_ref(ref)}|oCEntitySettingsResource"
                   for ref in b.family)
        for ref in b.family:
            rel = H.entity_rel(ref)
            new_rel = H.entity_rel(R.entity_ref(ref))
            put(new_rel, family[new_rel])
            ecache = corpus.read(RC.cache_path_for(rel))
            if ecache is not None:
                put(RC.cache_path_for(new_rel), R.cache(ecache, tuple(art)))
        for ref in b.satellites:
            # Its UI (the life bar), reading this hero's names instead of the base's.
            put(H.entity_rel(R.entity_ref(ref)), R.cooked(corpus.read(H.entity_rel(ref))))
        for built in attack_entities:
            # Its trail/impact name the base's effects; the swaps turn them
            # into this hero's recoloured copies (and leave anything else).
            blob = ES.replace_strings(built.entity, swaps, require_all=False)
            # Fresh part ids: it must not share the template projectile's.
            put(built.entity_rel, PC.restamp_entity_guids(blob, built.entity_rel))
        for c in kit_copies:
            if c.shipped:
                continue
            if c.data is not None:
                # A summoned ally: built whole, its two files sharing ONE
                # identity mapping (a per-file restamp would cut the variant
                # off from the model parts it overrides). A pet's reads of its
                # owner (where an attack order sends it) aimed at this hero.
                blob = c.data
                if c.reads or c.flags:
                    mref = R.entity_ref(main_ref)
                    blob = HK.build_copy(c, family[H.entity_rel(mref)], mref)
                put(H.entity_rel(c.ref), blob)
                continue
            # Its reads of its owner aimed at this hero's final entity.
            mref = R.entity_ref(main_ref)
            blob = HK.build_copy(c, family[H.entity_rel(mref)], mref)
            put(H.entity_rel(c.ref), PC.restamp_entity_guids(blob, H.entity_rel(c.ref)))
        put(H.APP_SETTINGS_DECODED, H.add_alias(
            _app_so_far(out_dir, app),
            H.Alias(guid, f"Hero_{hid}", R.entity_ref(b.alias.stream))).encode(
                "utf-8", errors="surrogateescape"))

    # Outfits: more skins of this hero, each the Default skin wearing its own
    # body material. They take the base's skin slots in order.
    outfit_refs: list[tuple[str, str]] = []           # (entity ref, display name)
    if outfits:
        d_rel = H.entity_rel(default)
        d_bytes = (out_dir / Path(*d_rel.split("/"))).read_bytes()
        d_cache = corpus.read(RC.cache_path_for(H.entity_rel(b.default_skin)))
        for i, o in enumerate(outfits, 1):
            if not any(o.get(k) for k in (*_TEXTURE_FIELDS, "model")):
                raise ContentError(f"hero {hid}: outfit {i} needs a model or maps")
            # Donor = the shipped material (ours is not in the corpus); the swap
            # below still replaces whatever the Default skin wears now.
            omat = material(b.body_mat, o, f"{hid}_Outfit{i}", f"outfits[{i}]")
            oref = default.replace("_Default.entity.ot", f"_Outfit{i}.entity.ot")
            orel = H.entity_rel(oref)
            obytes = ES.replace_strings(d_bytes, {body_mat: omat})
            if o.get("model"):
                obytes = _outfit_body(b, R, obytes, o, i, hid, omat, mesh)
            put(orel, obytes)
            if d_cache is not None:
                oc = RC.parse(R.cache(d_cache, tuple(art)))
                self_ = f"EntitySettings|{default}|oCEntitySettingsResource"
                put(RC.cache_path_for(orel),
                    RC.render(sorted({ln for ln in oc if ln != self_}
                                     | {f"EntitySettings|{oref}|oCEntitySettingsResource"})))
            outfit_refs.append((oref, str(o.get("name") or f"Outfit {i}")))

    # 3. The herodef: its skins, its name, its portraits.
    hswap: dict[str, str] = {}
    pairs: dict[str, str] = dict(bank_pairs)
    for fld, key in (("name", "Hero_Name"), ("description", "Hero_Desc")):
        if f.get(fld):
            hswap[key] = f"Hero_{hid}_{key.split('_')[1]}"
            pairs[hswap[key]] = str(f[fld])
    # Rows the appended keys take, per bank: every reference to them is
    # re-pointed at its row once everything is written (repoint_text_rows).
    text_rows: dict[str, dict[str, int]] = {}
    if pairs:
        text_rows[b.text_bank] = _append_bank(out_dir, game, b.text_bank, pairs, put)

    # The book's story pages (memoirs): each page's title and text keys in the
    # base's memoirs bank, re-pointed at keys of the hero's own. A page the
    # manifest leaves out keeps the base's story, unless a placeholder is set:
    # then it reads as a page still to write, like the pink art.
    memoirs = f.get("memoirs") or []
    if not isinstance(memoirs, list) or not all(isinstance(m, dict) for m in memoirs):
        raise ContentError(f"hero {hid}: 'memoirs' is a list of tables ({{title, text}})")
    pages = _memoir_keys(herodef)
    if len(memoirs) > len(pages):
        raise ContentError(f"hero {hid}: {base} has {len(pages)} story pages; "
                           f"'memoirs' lists {len(memoirs)}")
    mem_pairs: dict[str, str] = {}
    mem_bank = None
    for n, (bank, title_key, desc_key) in enumerate(pages, 1):
        page = memoirs[n - 1] if n <= len(memoirs) else {}
        unknown = sorted(set(page) - {"title", "text"})
        if unknown:
            raise ContentError(f"hero {hid}: memoir {n}: unsupported field(s) {unknown}; "
                               f"known: ['text', 'title']")
        if not page and placeholder:
            page = {"title": f"[Story page {n}: to be written]",
                    "text": f"PLACEHOLDER: {f.get('name') or hid}'s story, page {n}, "
                            f"is still to be written."}
        for fld, key in (("title", title_key), ("text", desc_key)):
            if page.get(fld):
                hswap[key] = f"Hero_{hid}_Memoir{n}_{key.rsplit('_', 1)[1]}"
                mem_pairs[hswap[key]] = str(page[fld])
                mem_bank = bank
    if mem_pairs:
        # The pages' voice-over: `<Hero>/<Hero>_Memoir{}_Desc` names the
        # recordings in Voice_<lang>.bank (Beowulf_Memoir1_Desc ...), so the
        # base's pages would still be READ ALOUD over the new text. A name of
        # the hero's own has no recordings: its pages are silent.
        for t in (t for _s, _o, t in ES.list_strings(herodef)):
            if re.fullmatch(r"[^\\/]+/[^\\/]+_Memoir\{\}_Desc", t):
                hswap[t] = f"{hid}/{hid}_Memoir{{}}_Desc"
        text_rows[mem_bank] = _append_bank(out_dir, game, mem_bank, mem_pairs, put)
    portrait_lines: list[str] = []
    if f.get("portrait"):
        png = _mod_source(out_dir, f["portrait"], hid, "portrait").read_bytes()
        cooked_png = PC.cook_texture(png)
        for s in (t for _s, _o, t in ES.list_strings(herodef)):
            if s.lower().endswith(".png") and (
                    s.startswith("BookMenu\\Heroes\\UI_HeroPortrait_")
                    or s.rsplit("\\", 1)[-1].startswith("Portrait_")):
                new = _portrait_ref(s, hid)
                hswap[s] = new
                put(f"Ui/{new.replace(chr(92), '/')}.Texture.dxt", cooked_png)
                portrait_lines.append(f"Ui|{new}|oCTexture")
    if ph_png is not None:
        # The book's art: portraits, skin icons, codex pictures.
        for s in sorted({t for _s, _o, t in ES.list_strings(herodef)
                         if t.lower().endswith(".png")} - set(hswap)):
            new = _placeholder_ref(s, hid)
            hswap[s] = new
            put(f"Ui/{new.replace(chr(92), '/')}.Texture.dxt", ph_png)
            portrait_lines.append(f"Ui|{new}|oCTexture")

    # Skin slots in herodef order: slot 0 is Default, outfits take 1..n, and
    # with a body of its own every other slot shows Default too (the base's
    # skins would dress it in the base's meshes).
    slot_of: dict[str, str] = {}
    if R is not None:
        by_sec: dict[int, list[str]] = {}
        for sec, _o, t in ES.list_strings(herodef):
            by_sec.setdefault(sec, []).append(t)
        skin_secs = [ss for _sec, ss in sorted(by_sec.items())
                     if any(t.endswith(".entity.ot") and t in b.family
                            and "_LowRes" not in t for t in ss)]
        skins_bank_pairs: dict[str, str] = {}
        skins_bank = None
        for n, ss in enumerate(skin_secs):
            path = next(t for t in ss if t.endswith(".entity.ot") and t in b.family)
            if n == 0:
                slot_of[path] = default
            elif n <= len(outfit_refs):
                oref, oname = outfit_refs[n - 1]
                slot_of[path] = oref
                bank_i = next((k for k, t in enumerate(ss) if t.endswith("~GAM.xls")), None)
                if bank_i is not None and bank_i + 1 < len(ss):
                    skins_bank = skins_bank or ss[bank_i]
                    if ss[bank_i] == skins_bank:
                        key = f"Hero_{hid}_Outfit{n}_Title"
                        hswap[ss[bank_i + 1]] = key
                        skins_bank_pairs[key] = oname
            elif f.get("model"):
                slot_of[path] = default
            if n > len(outfit_refs) and placeholder:
                # A slot still showing the base's skin: its name and blurb read
                # as a skin still to design, like the pink art.
                for k in range(1, len(ss)):
                    t = ss[k]
                    if not ss[k - 1].endswith("~GAM.xls") or t in hswap:
                        continue
                    part = ("Title" if t.endswith("_Title") else
                            "Description" if t.endswith("_Description") else None)
                    if part is None:
                        continue
                    skins_bank = skins_bank or ss[k - 1]
                    if ss[k - 1] != skins_bank:
                        continue
                    key = f"Hero_{hid}_Skin{n}_{part}"
                    hswap[t] = key
                    skins_bank_pairs[key] = (
                        f"[Skin {n}: to be designed]" if part == "Title" else
                        f"PLACEHOLDER: {f.get('name') or hid}'s skin {n} is still "
                        f"to be designed.")
        if skins_bank_pairs:
            text_rows[skins_bank] = _append_bank(out_dir, game, skins_bank,
                                                 skins_bank_pairs, put)

    def herodef_string(s: str) -> str:
        if s in hswap:
            return hswap[s]
        if s in slot_of:
            return slot_of[s]
        return R.string(s) if R is not None else s

    new_def, _n = ES.rewrite_strings(herodef, herodef_string)
    cooked.parse(new_def)
    put(_rel(hid), new_def)
    extra = tuple(art + portrait_lines
                  + [f"EntitySettings|{r}|oCEntitySettingsResource" for r, _n in outfit_refs])
    lines = RC.parse(herodef_cache)
    own = _self_line(HD.stem(base) or base)     # once: it lists every herodef
    lines = [ln for ln in lines if ln != own] + [_self_line(hid)]
    base_cache = RC.render(sorted(set(lines)))
    put(RC.cache_path_for(_rel(hid)),
        R.cache(base_cache, extra) if R is not None
        else RC.render(sorted(set(lines) | set(extra))))

    # 4. Identities of its own. Last, so the family, the outfits' copied
    #    override record and the herodef all go through ONE mapping.
    if R is not None:
        mapping = H.family_guid_map([corpus.read(H.entity_rel(r))
                                     for r in (*b.family, *b.satellites)],
                                    f"{mod_id}:{hid}")
        outfit_files = {H.entity_rel(r) for r, _n in outfit_refs}
        for path in written:
            rel = path.relative_to(out_dir).as_posix()
            if rel.endswith(H.ENTITY_SUFFIX) or rel == _rel(hid):
                blob = H.apply_guid_map(path.read_bytes(), mapping)
                if rel in outfit_files:
                    # A copy of Default: without this it shares Default's.
                    blob = PC.restamp_entity_guids(blob, rel)
                path.write_bytes(blob)

    # 5. Text references to appended keys still carry the base key's cached
    #    row, which the book and the HUD read instead of the key.
    for path in written:
        rel = path.relative_to(out_dir).as_posix()
        if text_rows and (rel.endswith(H.ENTITY_SUFFIX) or rel == _rel(hid)):
            blob = path.read_bytes()
            for bank, rows in text_rows.items():
                blob = TP.repoint_text_rows(blob, bank, rows)
            path.write_bytes(blob)
    return written


def _skill_keys(b, H, corpus) -> dict[str, tuple[str, str, str]]:
    """Card -> ``(bank, name key, description key)``: each talent from its skill
    controller (``Skill Controller Dash Trap`` -> ``Dash Trap``; the name key
    sits in the controller, the description key in the String Format it links)
    and each ability slot from its ability controller (``Ability_Power_Name``
    -> ``Ability Power``, description ``Ability_Power_Desc``)."""
    from ...engine import entity_fields as EF
    from ...engine import entity_graph as EG
    from ...engine import entity_strings as ES

    text = re.compile(r"'([^']+~GAM\.xls)' '([^']+)'")
    out: dict[str, tuple[str, str, str]] = {}
    for ref in b.family:
        raw = corpus.read(H.entity_rel(ref))
        if raw is None:
            continue
        g = EG.parse(raw, ref)
        by_guid = {c.guid: c for c in g.components}
        by_name = {c.name: c for c in g.components}
        strings = {t for _s, _o, t in ES.list_strings(raw)}
        for c in g.components:
            if c.cls == "oCDtEntityCpntAbilityControllerSettings":
                for f in EF.fields(c):
                    for bk, k in (m.groups() for m in text.finditer(f.text)):
                        if k.startswith("Ability_") and k.endswith("_Name"):
                            d = k[:-5] + "_Desc"
                            out.setdefault("Ability " + k[8:-5].replace("_", " "),
                                           (bk, k, d if d in strings else ""))
                continue
            if not c.name.startswith("Skill Controller ") or c.name[17:] in out:
                continue
            found = [m.groups() for f in EF.fields(c) for m in text.finditer(f.text)]
            name = next(((bk, k) for bk, k in found if k.endswith("_Name")), None)
            desc = ""
            # A linked String Format's OWN key is its first text; later ones
            # are arguments (Special Sends Power formats Ability_Power_Name
            # in), never the card's. The ultimates name themselves this way.
            for _o, r in EG._pickers(c.body, c.classes.index("oCEntityCpntPicker")
                                     if "oCEntityCpntPicker" in c.classes else -1):
                # Override records carry another GUID than the one a picker
                # names, so fall back on the path the picker also carries.
                t = by_guid.get(r.guid) or by_name.get(r.path.rsplit("\\", 1)[-1])
                if t is None or t.cls != "oCEntityCpntStringFormatValueSettings":
                    continue
                own = next((m.groups() for f in EF.fields(t)
                            for m in text.finditer(f.text)), None)
                if own and own[1].endswith("_Name") and name is None:
                    name = own
                elif own and own[1].endswith("_Desc") and not desc:
                    desc = own[1]
            if name is None:
                continue
            out[c.name[17:]] = (name[0], name[1], desc)
    return out


def _outfit_body(b, R, outfit: bytes, o: dict, i: int, hid: str, omat: str, mesh) -> bytes:
    """Give an outfit a body of its own.

    The Default skin draws the gameplay entity's body; a skin with its own body
    OVERRIDES the ``<Base>\\Base\\Character Mesh`` graphic object. That override
    record is taken from one of the base's own body-swap skins (every base hero
    ships one), re-scoped to this hero and outfit, and pointed at the outfit's
    mesh and material.
    """
    from ...engine import character_export as CE
    from ...engine import cooked, corpus
    from ...engine import entity_components as EC
    from ...engine import hero_cook as H
    from ...engine import prop_cook as PC

    def bones(fbx: str) -> set[str]:
        raw = corpus.read(PC.art_cooked_path(fbx))
        return {x["name"] for x in CE.read_skeleton(cooked.parse(raw))} if raw else set()

    # The donor's body must carry the base skeleton the model is rigged to;
    # some skins (Albino) ship a body on a trimmed one.
    want = bones(b.body_fbx) if b.body_fbx else set()
    target = f"[3d graphic object] {b.stem}\\Base\\Character Mesh"
    donor = rec = None
    best = -1
    for ref in b.family:
        if ref == b.default_skin or "_LowRes" in ref:
            continue
        raw = corpus.read(H.entity_rel(ref))
        for sec in cooked.parse(raw).sections[1:-1]:
            ss = EC._record_strings(sec.payload)
            if ss and ss[0] == target and any(t.lower().endswith(".fbx") for t in ss):
                score = len(want & bones(next(t for t in ss if t.lower().endswith(".fbx"))))
                if score > best:
                    donor, rec, best = (ref, raw), ss, score
                break
    if donor is None:
        raise ContentError(f"hero {hid}: outfit {i}: {b.herodef} ships no skin with a "
                           f"body of its own to copy the override from")
    dstem = donor[0].rsplit("\\", 1)[-1][:-len(".entity.ot")]
    ostem = f"Hero_{hid}_Outfit{i}"
    fbx = next(t for t in rec if t.lower().endswith(".fbx"))
    # Cooked against the BASE body, not the donor skin's: each submesh carries
    # its own bone palette (Piper 42/63, Combat 38/63/35), and a model rigged
    # like the base body only fits the base body's split. The override record
    # then lists at least as many materials as there are submeshes, which
    # shipped skins do too (Wukong God: 5 for 3).
    geo = mesh(b.body_fbx or fbx, o["model"], ostem.removeprefix("Hero_"),
               f"outfits[{i}].model", o.get("transform") or {"skin": "gltf", "submeshes": "map"})

    def new(t: str) -> str:
        if t == fbx:
            return geo
        if t.endswith(".mat.ot"):
            return omat
        return R.string(t.replace(f"] {dstem}\\", f"] {ostem}\\"))
    swaps = {t: new(t) for t in set(rec) if new(t) != t}
    return EC.copy_overrides(outfit, donor[1], target.split("] ", 1)[1],
                             only=("\\Base\\Character Mesh",), string_swaps=swaps)


def _mod_file(out_dir: Path, ref: str) -> Path | None:
    """The mod's own copy of entity ``ref`` in its assets/, if it ships one:
    at its cooked name, or at the plain path the reference spells."""
    from ...engine import hero_cook as H
    for p in (out_dir / H.entity_rel(ref), out_dir / Path(*ref.split("\\"))):
        if p.is_file():
            return p
    return None


_TALENT_KEYS = frozenset({"rebuild", "add_stats", "actions", "name", "description"})


def _build_talents(specs: dict, b, hid: str, mod_id: str):
    """The ``talents`` field: per talent slot, its base logic cut (``rebuild``,
    default true), generated stat bonuses (``add_stats``, the talent kind's
    entries without ``talent``) and generated actions (``actions``: ``{ on =
    <game event>, steps = [...] }``, a kit timeline run each time the event
    fires while the talent is owned). Returns the edited base family bytes by
    file stem, the kit hooks for the actions, and the card relabels."""
    from ...engine import corpus
    from ...engine import hero_cook as H
    from ...engine import talent_add_stat as TA
    from .talents import _coerce_add_stats, _owns_talent
    files = {ref.rsplit("\\", 1)[-1][:-len(".entity.ot")]: corpus.read(H.entity_rel(ref))
             for ref in b.family}
    edited: dict[str, bytes] = {}
    hooks: list[dict] = []
    cards: dict[str, dict] = {}
    for talent, spec in specs.items():
        talent = str(talent).removeprefix("Skill Controller ")
        if not isinstance(spec, dict):
            raise ContentError(f"hero {hid}: talents.{talent} is a table")
        unknown = set(spec) - _TALENT_KEYS
        if unknown:
            raise ContentError(f"hero {hid}: talents.{talent} has no "
                               f"{', '.join(sorted(unknown))}; it takes "
                               f"{', '.join(sorted(_TALENT_KEYS))}")
        ctl = f"Skill Controller {talent}".encode()
        homes = [st for st, raw in files.items()
                 if ctl in (edited.get(st) or raw or b"")]
        if len(homes) > 1:
            homes = [st for st in homes if _owns_talent(edited.get(st) or files[st], talent)]
        if len(homes) != 1:
            raise ContentError(f"hero {hid}: {len(homes)} of {b.stem}'s files hold a "
                               f"talent {talent!r}")
        home = homes[0]
        raw = edited.get(home) or files[home]
        seed = f"{mod_id}:{hid}:{talent}"
        try:
            if spec.get("rebuild", True):
                raw, _cleared = TA.rebuild_talent(raw, talent=talent, seed=seed)
            for e in _coerce_add_stats([{**x, "talent": talent} if isinstance(x, dict) else x
                                        for x in (spec.get("add_stats") or [])]):
                raw, _added = TA.add_stat(
                    raw, talent=talent, stat=e["stat"], values=e["values"],
                    percent=e["percent"], seed=seed, during=e["during"], after=e["after"],
                    seconds=e["seconds"], cooldown=e["cooldown"], next_ability=e["next"],
                    on=e["on"], when=e["when"])
            actions = spec.get("actions") or []
            if not isinstance(actions, list) or not all(isinstance(a, dict) for a in actions):
                raise ContentError(f"hero {hid}: talents.{talent}.actions is a list of "
                                   "{ on = <game event>, steps = [...] }")
            for n, a in enumerate(actions, 1):
                if set(a) - {"on", "steps"} or not a.get("on") or not a.get("steps"):
                    raise ContentError(f"hero {hid}: talents.{talent}.actions[{n}] is "
                                       "{ on = <game event>, steps = [...] }")
                if home != b.stem:
                    raise ContentError(f"hero {hid}: talent {talent!r} lives in {home}, "
                                       f"not {b.stem}; its actions cannot be built yet")
                raw, state = TA.add_action_trigger(raw, talent=talent, on=str(a["on"]),
                                                   n=n, seed=seed)
                hooks.append({"when": state, "steps": a["steps"]})
        except TA.AddStatError as e:
            raise ContentError(f"hero {hid}: {e}") from e
        edited[home] = raw
        card = {k: spec[k] for k in ("name", "description") if spec.get(k)}
        if card:
            cards[talent] = card
    return edited, hooks, cards


#: Where a hero written from scratch keeps its files: the shared heroes'
#: folder (a new cooked path needs a folder the game ships), and the bank its
#: text is appended to.
_SCRATCH_FOLDER, _SCRATCH_BANK = "Hero_Common", "Common~GAM.xls"
_SCRATCH_SORT = 14000
#: Button keys this kind takes off a frame button before the ability parser
#: sees it (steps become a hook, name / description card keys, icons art),
#: so every button takes them, a ``template`` button too. ``rsmm lint`` checks
#: template buttons against ``HA.TEMPLATE_KEYS`` plus these. Not ``add_stats``:
#: it needs ``passive = true``, which a template button cannot set.
BUTTON_SDK_KEYS = frozenset({"steps", "name", "description", "icon", "icon_disabled"})
_SCRATCH_FIELDS = frozenset({"rig", "mesh", "material", "albedo", "materials", "slots",
                             "abilities", "level_up", "ultimates", "weapon",
                             "talents", "sort", "portrait", "animations", "model",
                             "projectiles", "book", "new_hero", "skin_icon", "codex",
                             "banner", "effects", "sounds", "entities", "pets", "edits",
                             "skeleton", "skins", "hooks", "resources", "stances"})
#: Where a clone's field lives on a hero written from scratch, for the error a
#: scratch hero gets when it passes one (anything missing has no counterpart).
_CLONE_TO_FRAME = {
    "kit": "frame.abilities (per button: clip, steps), frame.pets, frame.hooks",
    "abilities": "frame.edits and frame.entities",
    "attacks": "frame.projectiles, fired by a step `fire = \"own:<id>\"`",
    "talents": "frame.talents",
    "values": "`set` steps in frame.edits (no command lists a frame hero's part names "
              "before it is built)",
    "skills": "the name and description of each frame.abilities button and frame.talents entry",
    "effects": "has no frame counterpart yet for a tint (frame.effects defines new effects "
               "from `layers`)",
    "materials": "has no frame counterpart yet for retexturing a shipped material by stem "
                 "(frame.materials defines new named materials, `mat:<Name>`)",
    "model": "frame.model",
    "albedo": "frame.albedo",
    "mra": "frame.materials.<Name>.mra (a named material, not the body)",
    "normal": "frame.materials.<Name>.normal (a named material, not the body)",
    "portrait": "frame.portrait",
    "animations": "frame.animations (a new clip) and a button's `clip`",
    "weapons": "frame.weapon",
    "own_entity": "has no frame counterpart: a frame hero always has its own entities",
}
#: ``frame.skeleton``: the model's own armature in place of the rig's.
_SKELETON_FIELDS = frozenset({"sockets", "split", "fallback"})
#: Bones the shared hero parts name (their locators, the health bar, the
#: preview shadow); the root comes first, as on every shipped skeleton.
_ROOT_BONE = "DEF.RootMotion"
_SHARED_BONES = ("DEF.HealthBarAttach", "DEF.Head", "DEF.SpineMiddle")
#: An effect layer's particle material, written as the hero's own: the
#: engine's sprite shader (texture = the shape, its colours tinted by the
#: layer's `colors`, as most shipped billboard particles are drawn), in the
#: format of the generic shape library's material (soft: fades into the
#: ground). Its one texture is the layer's.
_FX_MATERIAL = {False: ("Materials\\Dot_Blurred_Square_01.mat.ot",
                        "Textures\\Shapes\\Dot_Blurred_Square_Alpha.png"),
                True: ("Materials\\Dot_Blurred_Square_01_SOFT.mat.ot",
                       "Textures\\Shapes\\Dot_Blurred_Square_Alpha.png")}
#: A mesh layer's material: the slash-rim shader shipped fans and flat rings
#: draw with (one texture, tinted by u_color), or for ``mesh = "decal"`` the
#: ground-impact decal's (projected onto the ground).
_FX_MESH_MATERIAL = ("Materials\\Slash_Rim_01.mat.ot", "Textures\\Slashes\\Slash_Rim_01.png")
_FX_DECAL_MATERIAL = ("Materials\\Explosion_Ground_Impact_01.mat.ot",
                      "Textures\\Impacts\\Impact_Ground_Explosion_01.png")
#: Where a hero's own effects are written: a shipped effects folder.
_FX_FOLDER = "Settings\\FX\\Common_FX"
_FX_PREFIX = "fx:"


def _fx_cooked(ref: str, suffix: str) -> str:
    return "FX/" + ref.replace("\\", "/") + suffix


def _no_effect(blobs, put, art: list[str]) -> None:
    """The effect of nothing (vfx_writer.NO_EFFECT), written and preloaded
    when a hero's files name it (a hit with ``shake = "none"``)."""
    from ...engine import vfx_writer as VW
    if not any(VW.NO_EFFECT.encode("latin-1") in b for b in blobs):
        return
    put(_fx_cooked(VW.NO_EFFECT, ".ScheduledVfxSettings.gen"), VW.build([], empty=True))
    line = f"FX|{VW.NO_EFFECT}|oCScheduledVfxSettings"
    if line not in art:
        art.append(line)
#: A talent card with no icon of its own; also the folder new card icons go in.
_DEFAULT_ICON = "Heroes\\Ultimate_Power_1_Default.png"
#: The book's four hero portraits, in herodef order.
_BOOK_STATES = ("standard", "active", "locked", "unavailable")
#: ``clip = "anim:<name>"`` in a slot or a button names one of the hero's own
#: clips (``frame.animations``).
_OWN_CLIP = "anim:"
#: ``"mat:<name>"`` in ``frame.edits`` names one of the hero's own materials
#: (``frame.materials``).
_OWN_MAT = "mat:"
#: A ``frame.animations`` / ``frame.materials`` name goes into a file name:
#: anything but these characters could leave the mod's folder (``../``).
_OWN_NAME = re.compile(r"[A-Za-z0-9_]+")


def _descends(skel, i: int, ancestor: int) -> bool:
    """Bone ``i`` sits below bone ``ancestor`` in ``skel``'s hierarchy."""
    p = skel.bones[i].parent
    while p >= 0:
        if p == ancestor:
            return True
        p = skel.bones[p].parent
    return False


def _check_frame_steps(hid: str, where: str, steps, *, hold: bool | None = False) -> None:
    """A kit `anim` step swaps a clone's slot clip. A hero written from scratch
    sets its button's clip with `clip`, so an `anim` step would be dropped."""
    from ...engine import hero_kit as HK
    try:
        plan = HK.timeline(steps)
    except HK.KitError as e:
        raise ContentError(f"hero {hid}: {where}: {e}") from e
    if any("anim" in b for _t, b in plan):
        raise ContentError(f"hero {hid}: {where}: an `anim` step does nothing on a hero "
                           "written from scratch; set the button's animation with "
                           "frame.abilities.<slot>.clip (or clip = \"anim:<name>\")")
    # A free hook can name any state, so we don't know its button.
    if hold is not None:
        ranged = sum("min_distance" in b.get("lob", {}) for _, b in plan)
        if ranged and not hold:
            raise ContentError(f"hero {hid}: {where}: a ranged lob needs hold = true "
                               "or a fixed distance")
        if ranged > 1:
            raise ContentError(f"hero {hid}: {where}: only one ranged lob per button, "
                               "since all would fire on release")


def _frame_actions(hid: str, card: str, spec: dict, where: str) -> list[dict]:
    """The kit hooks of a talent's or an ultimate card's ``actions``: the
    ``steps`` of each, on the state its ``on`` switches on. An action that does
    nothing, or that holds a step's key outside ``steps``, is refused: it would
    build a card with no effect."""
    from ...engine import hero_kit as HK
    from ...engine import talent_add_stat as TA
    actions = spec.get("actions") or []
    shape = "{ on = <game event>, hits = [...], steps = [...] }"
    if not isinstance(actions, list):
        raise ContentError(f"hero {hid}: {where}.actions is a list of {shape}")
    hooks = []
    for n, act in enumerate(actions):
        here = f"hero {hid}: {where}.actions[{n}]"
        if not isinstance(act, dict) or not act.get("on"):
            raise ContentError(f"{here} is {shape}")
        if extra := sorted(set(act) - {"on", "hits", "steps"}):
            step = next((k for k in HK.STEP_KEYS if k in extra), None)
            raise ContentError(f"{here} takes no {', '.join(extra)}; it is {shape}"
                               + (f" ({step} goes in steps)" if step else ""))
        if not act.get("hits") and not act.get("steps"):
            raise ContentError(f"{here} does nothing: it needs hits or steps")
        if act.get("steps"):
            _check_frame_steps(hid, f"{where}.actions[{n}].steps", act["steps"])
            # A talent action's kit timeline, on its own action state.
            hooks.append({"when": TA.action_state_name(card, n + 1), "steps": act["steps"],
                          "slot": str(act["on"])})
    return hooks


def _card_stance(t: dict, stances: list[str], where: str) -> str | None:
    """The stance talent ``t``'s card is offered in (``when = { stance }``)."""
    from ...engine import condition
    from ...engine import hero_stance as HS
    if t.get("when") is None:
        return None
    try:
        when = condition.parse(t["when"])
        if set(when) != {"stance"}:
            raise ContentError(f"{where}: a card's when takes only stance; put the others on "
                               "its add_stats")
        if t.get("starter"):
            raise ContentError(f"{where}: a starter card takes no when (the starting pick comes "
                               "before any stance can be chosen)")
        return HS.find({HS.state(s) for s in stances}, when["stance"])
    except (condition.ConditionError, HS.StanceError) as e:
        raise ContentError(f"{where}: {e}") from e


def _variants(raw, base: dict, stances: list[str], where: str) -> list[tuple[str, dict]]:
    """A button's ``variants``, each ``(stance, its table)``. A variant without
    a name, a description or an icon shows the button's."""
    from ...engine import hero_stance as HS
    if raw is None:
        return []
    if not isinstance(raw, list) or not raw or not all(isinstance(v, dict) for v in raw):
        raise ContentError(f"{where} is a list of tables, each a button with a when")
    shown = {k: base[k] for k in ("name", "description", "icon", "icon_disabled") if k in base}
    out = []
    for n, v in enumerate(raw):
        when = v.get("when")
        if not isinstance(when, dict) or set(when) != {"stance"}:
            raise ContentError(f"{where}[{n}] needs when = {{ stance = \"<Name>\" }}")
        try:
            stance = HS.find({HS.state(s) for s in stances}, str(when["stance"]))
        except HS.StanceError as e:
            raise ContentError(f"{where}[{n}]: {e}") from e
        # its own picture brings its own greyed one
        lent = {k: x for k, x in shown.items() if not (k == "icon_disabled" and "icon" in v)}
        out.append((stance, {**lent, **{k: x for k, x in v.items() if k != "when"}}))
    return out


def _hook_name(hid: str, n: int, h: dict) -> str:
    """What free hook ``n`` hangs on: its state, its named event, or for
    ``on`` the state of its own that a hit, a kill or a first hit switches on."""
    from ...engine import talent_quest as TQ
    key = next((k for k in ("on", "event") if k in h), "when")
    name = h.get(key)
    if (not isinstance(name, str) or not name.strip()
            or not isinstance(h.get("steps"), list) or not h["steps"]
            or set(h) - {key, "steps", *(["by"] if key == "on" else [])}):
        raise ContentError(f"hero {hid}: frame.hooks[{n}] is {{ when = <state>, "
                           "steps = [...] }, { event = <named event>, "
                           "steps = [...] } or { on = \"hit\" | \"kill\" | \"first_hit\", "
                           "by = <button>, "
                           "steps = [...] } (one name and a non-empty list)")
    if key != "on":
        return name
    try:
        TQ.parse_source(h, f"frame.hooks[{n}]")
    except TQ.QuestError as e:
        raise ContentError(f"hero {hid}: {e}") from e
    return f"Event Hook {n + 1}"


def _emit_scratch(mod_id: str, defn: ContentDef, out_dir: Path) -> list[Path]:
    """A hero written from scratch (no ``base``): its own gameplay entities
    (engine/hero_frame.py), its own buttons (engine/hero_ability.py), its own
    roster record (engine/herodef_frame.py), alias, text and preload lists.
    ``frame.rig`` lends ASSETS only (its skeleton, on-foot clips and UI art)."""
    from ...engine import cooked, corpus
    from ...engine import hero_ability as HA
    from ...engine import hero_cook as H
    from ...engine import hero_frame as HF
    from ...engine import herodef_frame as HDF
    from ...engine import prop_cook as PC
    from ...engine import text_patches as TP
    from ...engine.character_export import material_slots
    from .meshes import _mod_source
    from .skins import frame_materials, frame_sources, skin_guid
    hid, f = defn.id, defn.fields
    if hid in _RESERVED_IDS or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", hid):
        raise ContentError(f"hero {hid}: a hero id is letters and digits, not a reserved name")
    if hid in shipped_heroes() or HD.stem(hid):     # the clone path checks this too
        raise ContentError(f"hero {hid}: the id collides with a shipped hero")
    frame = f.get("frame")
    if not isinstance(frame, dict) or set(frame) - _SCRATCH_FIELDS:
        raise ContentError(f"hero {hid}: frame is a table of {', '.join(sorted(_SCRATCH_FIELDS))}")
    unknown = sorted(set(f) - {"frame", "name", "description", "memoirs"})
    if unknown:
        raise ContentError(
            f"hero {hid}: a hero written from scratch takes frame, name, description and "
            "memoirs. " + "; ".join(
                (f"{k} {_CLONE_TO_FRAME[k]}" if _CLONE_TO_FRAME[k].startswith("has no")
                 else f"{k} to {_CLONE_TO_FRAME[k]}") if k in _CLONE_TO_FRAME
                else f"{k} has no frame counterpart yet" for k in unknown))
    rig = str(frame.get("rig") or "")
    mesh, material = str(frame.get("mesh") or ""), str(frame.get("material") or "")
    if not (rig and mesh and material):
        raise ContentError(f"hero {hid}: frame needs rig, mesh and material (shipped assets)")
    game = _game_dir()
    app = H.pristine_app_settings(game)
    if app is None:
        raise SchemaNotMined("ApplicationSettings.ot is not in the game install")
    aliases = {a.name: a for a in H.aliases(app)}
    if "Hero_Common" not in aliases:
        raise ContentError(f"hero {hid}: no Hero_Common alias in ApplicationSettings.ot")
    rig_def = next((n for n, a in aliases.items() if n == rig), None)
    rig_herodef = EP.corpus_read(_rel(HD.stem(rig.removeprefix("Hero_")) or ""))
    if rig_def is None or rig_herodef is None:
        raise ContentError(f"hero {hid}: rig {rig!r} is not a shipped hero (e.g. Hero_Kintaro)")
    rig_rec = HDF.decode(rig_herodef)
    alternate_skins = []
    if "skins" in frame:
        _refuse_paid(hid, (rig,))
        entries = frame["skins"]
        if not isinstance(entries, list) or not entries:
            raise ContentError(f"hero {hid}: frame.skins is a non-empty list of tables")
        default_skin, alternate_skins = frame_sources(entries, rig_herodef, hid)
        default_raw = corpus.read(H.entity_rel(default_skin.entity))
        if default_raw is None:
            raise SchemaNotMined(f"hero {hid}: {default_skin.entity} is missing")
        slots_for_material = [slot for slot, ref in frame_materials(default_raw).items()
                              if " Mesh " in slot and slot.endswith(" Material Value")
                              and ref.casefold() == material.casefold()]
        if len(slots_for_material) != 1:
            raise ContentError(f"hero {hid}: frame.skins requires a material matching "
                               "one form of the rig's Default skin")
        source_slot, = slots_for_material

    written: list[Path] = []

    def put(decoded: str, blob: bytes) -> None:
        dest = out_dir / Path(*decoded.split("/"))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(blob)
        written.append(dest)

    def read(ref: str):
        return corpus.read(H.entity_rel(ref))

    scope = f"Hero_{hid}"
    folder = f"Heroes\\{_SCRATCH_FOLDER}"
    main_ref, fx_ref = f"{folder}\\{scope}.entity.ot", f"{folder}\\{scope}_FX.entity.ot"
    skin_ref, lowres_ref = (f"{folder}\\{scope}_Default.entity.ot",
                            f"{folder}\\{scope}_Default_LowRes.entity.ot")
    bank = _SCRATCH_BANK
    pairs: dict[str, str] = {}

    def key(name: str, text) -> str:
        k = f"{scope}_{name}"
        pairs[k] = str(text)
        return k

    art: list[str] = []

    def ui_art(value, sibling: str, name: str, what: str) -> tuple[str, str] | None:
        """``value`` as a UI picture. A PNG in the mod (``art/x.png``) is cooked
        as one of the hero's own, ``<scope>_<name>.png`` in ``sibling``'s
        folder (a new cooked path needs a folder the game ships), and listed
        in its preload caches (an icon or portrait loads through the herodef's
        cache). A ``\\``-separated value names a picture the game ships."""
        if not value:
            return None
        v = str(value)
        if "\\" in v:
            return ("Ui", v)
        if not v.lower().endswith(".png"):
            raise ContentError(f"hero {hid}: {what} is a .png in the mod or a shipped "
                               f"UI path, got {v!r}")
        new = f"{sibling.rsplit(chr(92), 1)[0]}\\{scope}_{re.sub(r'[^A-Za-z0-9]+', '_', name)}.png"
        if new not in cooked_ui:
            put(f"Ui/{new.replace(chr(92), '/')}.Texture.dxt",
                PC.cook_texture(_mod_source(out_dir, v, hid, what).read_bytes()))
            art.append(f"Ui|{new}|oCTexture")
            cooked_ui.add(new)
        return ("Ui", new)
    cooked_ui: set[str] = set()

    def button_icons(value, name: str, what: str) -> tuple[tuple[str, str], tuple[str, str]]:
        """A button's HUD picture and its cooled-down twin. A shipped picture
        keeps its shipped ``_Disabled`` twin; a PNG in the mod gets one of its
        own, greyed and darkened (shipped twins are the same picture dimmed)."""
        from ...engine import icon_decode
        from ...engine import image as IMG
        icon = ui_art(value, _DEFAULT_ICON, name, what)
        v = str(value)
        if "\\" in v:
            twin = re.sub(r"(?i)\.png$", "_Disabled.png", v)
            return icon, (("Ui", twin) if corpus.exists(f"Ui/{twin.replace(chr(92), '/')}")
                          else icon)
        w, h, px = IMG.decode_png(_mod_source(out_dir, v, hid, what).read_bytes())
        grey = bytearray(px)
        for i in range(0, len(grey), 4):
            y = int(0.3 * grey[i] + 0.59 * grey[i + 1] + 0.11 * grey[i + 2]) * 45 // 100
            grey[i:i + 3] = bytes((y, y, y))
        new = f"{icon[1][:-4]}_Disabled.png"
        if new not in cooked_ui:
            put(f"Ui/{new.replace(chr(92), '/')}.Texture.dxt",
                PC.cook_texture(icon_decode.rgba_to_png(bytes(grey), w, h)))
            art.append(f"Ui|{new}|oCTexture")
            cooked_ui.add(new)
        return icon, ("Ui", new)

    def own_art(value, rig_ref: tuple[str, str], name: str, what: str) -> tuple[str, str]:
        """Its own picture when the frame gives one, else the rig's."""
        return ui_art(value, rig_ref[1] or _DEFAULT_ICON, name, what) or rig_ref

    rr = rig_rec.root
    portrait = own_art(frame.get("portrait"), rr["portrait"], "Portrait", "frame.portrait")

    # Its own effects (engine/vfx_writer.py): each written from its layers,
    # no shipped effect copied; `fx:<name>` anywhere in the frame (a hit's fx,
    # a projectile's trail / impact, a talent action's hit) names one.
    own_fx: dict[str, str] = {}
    own_fx_assets: set[str] = set()       # its own effect files, materials, textures
    shipped_fx: set[str] = set()          # shipped materials its layers draw with
    effects = frame.get("effects") or {}
    if effects:
        from ...engine import vfx_writer as VW
        if not isinstance(effects, dict):
            raise ContentError(f"hero {hid}: effects is a table of named effects")
        for ename, espec in sorted(effects.items()):
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", str(ename)) or not isinstance(espec, dict):
                raise ContentError(f"hero {hid}: effects.{ename}: a letters-and-digits name "
                                   "with layers = [...]")
            layers = []
            for n, layer in enumerate(espec.get("layers") or [], 1):
                if not isinstance(layer, dict):
                    raise ContentError(f"hero {hid}: effects.{ename}.layers[{n}] is a table")
                layer = dict(layer)
                tex = layer.pop("texture", None)
                soft = bool(layer.pop("soft", False))
                if tex:
                    fx_mesh = layer.get("mesh")   # not `mesh`: that is the hero's body
                    donor_mat, donor_tex = (_FX_DECAL_MATERIAL if fx_mesh == "decal" else
                                            _FX_MESH_MATERIAL if fx_mesh else _FX_MATERIAL[soft])
                    tag = f"{scope}_{ename}_{n}"
                    tref = f"Textures\\Shapes\\{tag}.png"
                    put(_fx_cooked(tref, PC.TEXTURE_SUFFIX), PC.cook_texture(_mod_source(
                        out_dir, tex, hid, f"effects.{ename}.layers[{n}].texture").read_bytes()))
                    mref = f"Materials\\{tag}.mat.ot"
                    put(_fx_cooked(mref, ".Material.gen"), PC.clone_material(
                        corpus.read(_fx_cooked(donor_mat, ".Material.gen")), {donor_tex: tref}))
                    art += [f"FX|{tref}|oCTexture", f"FX|{mref}|oCMaterial"]
                    own_fx_assets.update((tref, mref))
                    if fx_mesh:                   # whatever its shader reaches, as shipped
                        shipped_fx.add(donor_mat)
                    layer["material"] = mref
                elif not layer.get("material"):
                    if not layer.get("light"):
                        raise ContentError(f"hero {hid}: effects.{ename}.layers[{n}] needs a "
                                           "texture (a .png in the mod), a shipped material "
                                           "or a light")
                else:
                    shipped_fx.add(str(layer["material"]))
                if layer.get("light"):            # the point lights' shipped material
                    shipped_fx.add(VW.LIGHT["material"])
                if layer.get("mesh"):             # the shipped shape it draws
                    try:
                        mroot, mpath = VW.mesh_ref(str(layer["mesh"]))
                    except VW.EffectError as e:
                        raise ContentError(f"hero {hid}: effects.{ename}.layers[{n}]: {e}") from e
                    if not corpus.exists(f"{mroot}/{mpath.replace(chr(92), '/')}"
                                         f"{PC.GEOMETRY_SUFFIX}"):
                        raise ContentError(f"hero {hid}: effects.{ename}.layers[{n}]: no "
                                           f"shipped mesh {layer['mesh']!r} (FX\\Meshes)")
                    shipped_fx.add(mpath)
                layer.setdefault("name", f"{ename} {n}")
                layers.append(layer)
            ref = f"{_FX_FOLDER}\\{scope}_{ename}.vfx.ot"
            try:
                blob = VW.build(layers, length=espec.get("length"))
            except VW.EffectError as e:
                raise ContentError(f"hero {hid}: effects.{ename}: {e}") from e
            put(_fx_cooked(ref, ".ScheduledVfxSettings.gen"), blob)
            art.append(f"FX|{ref}|oCScheduledVfxSettings")
            own_fx[str(ename)] = ref
            own_fx_assets.add(ref)

    def with_own_fx(v, where: str = "frame"):
        """Every ``fx:<name>`` string in ``v`` made that effect's path."""
        if isinstance(v, str) and v.startswith(_FX_PREFIX):
            name = v[len(_FX_PREFIX):]
            if name not in own_fx:
                raise ContentError(f"hero {hid}: {where}: no effects.{name}")
            return own_fx[name]
        if isinstance(v, dict):
            return {k: with_own_fx(x, f"{where}.{k}") for k, x in v.items()}
        if isinstance(v, list):
            return [with_own_fx(x, f"{where}[{i}]") for i, x in enumerate(v)]
        return v

    frame = with_own_fx({k: x for k, x in frame.items() if k != "effects"})

    # Its body material: the rig's, or a copy wearing the hero's own albedo.
    if frame.get("albedo"):
        slots = material_slots(material)
        if "ALB" not in slots:
            raise ContentError(f"hero {hid}: {material} has no albedo map")
        here = material.rsplit("\\Textures\\", 1)[0]
        tex = f"{here}\\Textures\\T_{scope}_ALB.tga"
        put(PC.art_cooked_path(tex), PC.cook_texture(
            _mod_source(out_dir, frame["albedo"], hid, "frame.albedo").read_bytes()))
        mat = f"{here}\\Textures\\M_{scope}.mat.ot"
        repoint, roots = {slots["ALB"]: tex}, {}
        if frame.get("model"):
            # Its own body has its own UV layout: the rig's normal, MRA and
            # glow maps were painted for the RIG's, and on these UVs they put
            # random bumps, shine and glow patches all over it (playtest
            # 2026-11-08: blotchy, hatched book portrait). The engine's
            # neutral ones instead, as Character_Grey.mat.ot uses them.
            donor_refs = PC._refs_doc("oCMaterial", corpus.read(PC.art_cooked_path(material)))[1][
                "asset_refs"]
            for suffix, (root, neutral) in _NEUTRAL_MAPS.items():
                old = next((r for r in donor_refs if r.upper().endswith(suffix)), None)
                if old is not None:
                    repoint[old], roots[old] = neutral, root
        put(PC.art_cooked_path(mat), PC.clone_material(
            corpus.read(PC.art_cooked_path(material)), repoint, roots))
        art += [f"3D|{tex}|oCTexture", f"3D|{mat}|oCMaterial"]
        body_mat = mat
    else:
        body_mat = material

    # Standalone custom materials (``frame.materials.<Name>``): each clones a
    # shipped template ``.mat.ot`` with its own texture maps so enemy/shared
    # assets are untouched. Referenced as ``"mat:<Name>"`` in ``frame.edits``.
    own_mats: dict[str, str] = {}
    own_mat_templates: set[str] = set()
    mats = frame.get("materials") or {}
    if mats:
        if not isinstance(mats, dict):
            raise ContentError(f"hero {hid}: frame.materials is a table of named materials")
        allowed_mat_keys = {"template", *_TEXTURE_FIELDS}
        for name, spec in sorted(mats.items()):
            if not _OWN_NAME.fullmatch(str(name)):
                raise ContentError(f"hero {hid}: materials.{name!r}: a name is letters, "
                                   "digits and _ only")
            if (not isinstance(spec, dict) or not spec.get("template")
                    or not any(spec.get(k) for k in _TEXTURE_FIELDS)
                    or set(spec) - allowed_mat_keys):
                raise ContentError(f"hero {hid}: materials.{name} needs template (a .mat.ot) "
                                   "and at least one of albedo, mra, normal")
            tpl_mat = str(spec["template"]).replace("/", "\\")
            if "\\Textures\\" not in tpl_mat:
                raise ContentError(f"hero {hid}: materials.{name}.template {tpl_mat!r} has no "
                                   "\\Textures\\ folder")
            tpl_raw = corpus.read(PC.art_cooked_path(tpl_mat))
            if tpl_raw is None:
                raise ContentError(f"hero {hid}: materials.{name}: the game has no {tpl_mat!r}")
            m_dir = tpl_mat.rsplit("\\Textures\\", 1)[0]
            m_slots = material_slots(tpl_mat)
            repoint: dict[str, str] = {}
            for fld, slot in _TEXTURE_FIELDS.items():
                if not spec.get(fld):
                    continue
                if slot not in m_slots:
                    raise ContentError(f"hero {hid}: materials.{name}: {tpl_mat} has no {slot} map")
                tref = f"{m_dir}\\Textures\\T_{scope}_{name}_{slot}.tga"
                put(PC.art_cooked_path(tref), PC.cook_texture(
                    _mod_source(out_dir, spec[fld], hid, f"materials.{name}.{fld}").read_bytes()))
                repoint[m_slots[slot]] = tref
                art.append(f"3D|{tref}|oCTexture")
            mref = f"{m_dir}\\Textures\\M_{scope}_{name}.mat.ot"
            put(PC.art_cooked_path(mref), PC.clone_material(tpl_raw, repoint))
            art.append(f"3D|{mref}|oCMaterial")
            own_mats[str(name)] = mref
            own_mat_templates.add(tpl_mat)

    # Its own body (step D): a glb with the rig's bones at proportions of its
    # own, cooked onto the rig's mesh as template, then its SKELETON rewritten
    # with the glb armature's rest pose (engine/skeleton_codec.py), so mesh,
    # skeleton and the clips retargeted onto that armature agree.
    retarget_rest = None
    own_submeshes: int | None = None
    # Its own skeleton (frame.skeleton): the model's armature replaces the
    # rig's outright, so none of the rig's clips or bone layers can play on it;
    # every clip is one of its own (frame.animations, cooked by
    # anim_cook.cook_own) and its layers are built for its bones.
    own_skel = None
    model_glb = None                # the model's bytes, for clips of other glbs
    skel_spec = frame.get("skeleton")
    if skel_spec is not None:
        if not isinstance(skel_spec, dict) or set(skel_spec) - _SKELETON_FIELDS:
            raise ContentError(f"hero {hid}: frame.skeleton is a table of "
                               f"{', '.join(sorted(_SKELETON_FIELDS))}")
        if not frame.get("model"):
            raise ContentError(f"hero {hid}: frame.skeleton needs frame.model (the "
                               "rigged glb whose armature it is)")
        if not str(skel_spec.get("fallback") or "").startswith(_OWN_CLIP):
            raise ContentError(f"hero {hid}: frame.skeleton.fallback names one of its own "
                               "clips (\"anim:<name>\"), played by every slot frame.slots "
                               "leaves empty: the rig's clips are for the rig's bones")
    if frame.get("model") and skel_spec is not None:
        from ...engine import skeleton_codec as SK
        glb = model_glb = _mod_source(out_dir, frame["model"], hid, "frame.model").read_bytes()
        template = corpus.read(PC.art_cooked_path(mesh))
        if template is None:
            raise ContentError(f"hero {hid}: the rig mesh {mesh!r} is not in the game files")
        sockets = {}
        for sname, sv in (skel_spec.get("sockets") or {}).items():
            if isinstance(sv, str):
                sockets[str(sname)] = (sv, (0.0, 0.0, 0.0))
            elif isinstance(sv, dict) and sv.get("bone") and set(sv) <= {"bone", "offset"} \
                    and len(sv.get("offset") or (0, 0, 0)) == 3:
                sockets[str(sname)] = (str(sv["bone"]), tuple(sv.get("offset") or (0, 0, 0)))
            else:
                raise ContentError(f"hero {hid}: frame.skeleton.sockets.{sname} is a bone "
                                   "of the model, or { bone = <name>, offset = [x, y, z] }")
        try:
            glb_bones = set(SK.locals_from_glb(glb))
            root = "" if _ROOT_BONE in glb_bones else _ROOT_BONE
            if "DEF.HealthBarAttach" not in glb_bones:   # Kintaro's: on the root, at 0
                sockets.setdefault("DEF.HealthBarAttach", (_ROOT_BONE, (0.0, 0.0, 0.0)))
            like = SK.decode(template)
            names = [b.name for b in SK.from_glb(glb, like, root=root, sockets=sockets).bones]
            geo = PC.cook_model(glb, template, transform={
                "skin": "gltf", "submeshes": "map", "palette": names})
            own_skel = SK.from_glb(glb, SK.decode(geo), root=root, sockets=sockets)
            geo = SK.encode(geo, own_skel)
        except SK.SkeletonError as e:
            raise ContentError(f"hero {hid}: frame.model: {e}") from e
        lacking = [b for b in _SHARED_BONES if b not in names]
        if lacking:
            print(f"warning: hero {hid}: the model has no {', '.join(lacking)}; the shared "
                  "parts that hang on them (head and torso locators) find no bone. Name a "
                  "bone so, or add frame.skeleton.sockets", file=sys.stderr)
        own_mesh = f"{mesh.rsplit(chr(92), 1)[0]}\\{scope}_GEO.fbx"
        put(PC.art_cooked_path(own_mesh), geo)
        art.append(f"3D|{own_mesh}|oCGeometry")
        mesh = own_mesh
        own_submeshes = HF.geometry_submeshes(geo)
    elif frame.get("model"):
        from ...engine import skeleton_codec as SK
        glb = _mod_source(out_dir, frame["model"], hid, "frame.model").read_bytes()
        template = corpus.read(PC.art_cooked_path(mesh))
        if template is None:
            raise ContentError(f"hero {hid}: the rig mesh {mesh!r} is not in the game files")
        try:
            geo = PC.cook_model(glb, template, transform={"skin": "gltf", "submeshes": "map"})
            skel = SK.decode(geo)
            rest = SK.locals_from_glb(glb)
            # A whole branch may be left out (Kintaro's DEF.Bear.* rig on a
            # hero with no bear): it keeps the rig's rest pose and drives
            # nothing. So a missing bone is refused only when it is the root
            # or some bone below it IS present (a hole inside the skeleton) --
            # a model rigged to some other skeleton (mixamo names) misses the
            # root itself.
            names = [b.name for b in skel.bones]
            present = [b.name in rest for b in skel.bones]

            def gap(i: int) -> bool:
                if present[i]:
                    return False
                p = skel.bones[i].parent
                if p < 0:
                    return True                     # the root must be there
                return any(present[j] and _descends(skel, j, i)
                           for j in range(len(names)))
            missing = [names[i] for i in range(len(names)) if gap(i)]
            if missing:
                raise ContentError(f"hero {hid}: frame.model has no bone(s) "
                                   f"{', '.join(missing[:6])} of the rig")
            own_skel = SK.with_rest(skel, rest)
            geo = SK.encode(geo, own_skel)
            # The rig's clips key bone translations at the RIG's lengths; every
            # rig clip the hero plays is re-proportioned for this body (fit()).
            retarget_rest = (SK.rest_translations(skel), SK.rest_translations(own_skel))
        except SK.SkeletonError as e:
            raise ContentError(f"hero {hid}: frame.model: {e}") from e
        own_mesh = f"{mesh.rsplit(chr(92), 1)[0]}\\{scope}_GEO.fbx"
        put(PC.art_cooked_path(own_mesh), geo)
        art.append(f"3D|{own_mesh}|oCGeometry")
        mesh = own_mesh
        own_submeshes = HF.geometry_submeshes(geo)

    rig_dir = mesh.rsplit("\\", 1)[0] + "\\Animations"
    retargeted: dict[str, str] = {}

    def fit(clip):
        """A clip of the rig's own, re-proportioned for the hero's own body
        (anim_cook.retarget) into a clip file of the hero's; anything else,
        or every clip when the hero has no body of its own, as it is. On a
        skeleton of its own no shipped clip can play: refused."""
        if skel_spec is not None and isinstance(clip, str):
            raise ContentError(f"hero {hid}: {clip!r} is a shipped clip, keyed for a shipped "
                               "skeleton; a hero with frame.skeleton plays its own "
                               "(\"anim:<name>\")")
        if not (retarget_rest and isinstance(clip, str)
                and clip.lower().startswith(rig_dir.lower() + "\\")):
            return clip
        if clip not in retargeted:
            from ...engine import anim_cook as AC
            raw = corpus.read(f"3D/{clip.replace(chr(92), '/')}.Animation.gen")
            if raw is None:
                return clip
            cf = cooked.parse(raw)
            payload = b"".join(x.payload for x in cf.sections)
            new = AC.retarget(payload, *retarget_rest)
            if new is payload:
                retargeted[clip] = clip
            else:
                head = len(cf.sections[0].payload)
                cf.sections[0] = cooked.Section(payload=new[:head])
                cf.sections[1] = cooked.Section(payload=new[head:])
                ref = f"{rig_dir}\\{scope}_{clip.rsplit(chr(92), 1)[-1]}"
                put(f"3D/{ref.replace(chr(92), '/')}.Animation.gen", cooked.emit(cf))
                art.append(f"3D|{ref}|oCAnimation")
                retargeted[clip] = ref
        return retargeted[clip]

    # Its own animations (step E): each a Blender clip on the rig's skeleton,
    # cooked by anim_cook onto a rig clip as template (bone order, tail
    # fields) into a NEW clip file of its own beside the rig's; the rig's
    # clips are untouched. `clip = "anim:<name>"` then names it.
    own_clips: dict[str, tuple[str, float]] = {}
    # clips cooked on another rig's bones (a `Characters\\...` template): for
    # the summon or pet of that rig, through frame.edits; never the hero's own
    cross_clips: set[str] = set()
    anims = frame.get("animations") or {}
    if anims:
        import json as _json

        from ...engine import anim_cook as AC
        # A clip cooked and preloaded that no slot or button names is dead
        # weight, and usually a slot left to the rig (Jack's spawn, teleport-in
        # and revive-out clips sat unused while those slots stayed empty).
        named = set(re.findall(r'"anim:([A-Za-z0-9_]+)"', _json.dumps(frame)))
        for unused in sorted(set(map(str, anims)) - named):
            print(f"warning: hero {hid}: animations.{unused} is cooked but no slot or "
                  f"ability uses it (clip = \"anim:{unused}\")", file=sys.stderr)
        for name, spec in sorted(anims.items()):
            if not _OWN_NAME.fullmatch(str(name)):
                raise ContentError(f"hero {hid}: animations.{name!r}: a name is letters, "
                                   "digits and _ only")
            spec = spec if isinstance(spec, dict) else {"source": spec}
            if not spec.get("source") or not spec.get("template"):
                raise ContentError(f"hero {hid}: animations.{name} needs source (a .glb) "
                                   "and template (a rig clip, e.g. Kintaro_FightingIdle_Loop)")
            tpl_spec = str(spec["template"]).replace("/", "\\")
            cross_rig = tpl_spec.lower().startswith("characters\\")
            tpl_ref = (
                tpl_spec if tpl_spec.lower().endswith(".fbx") else f"{tpl_spec}.fbx"
            ) if cross_rig else f"{rig_dir}\\{tpl_spec}.fbx"
            tpl_raw = corpus.read(f"3D/{tpl_ref.replace(chr(92), '/')}.Animation.gen")
            if tpl_raw is None:
                raise ContentError(f"hero {hid}: animations.{name}: the game has no clip "
                                   f"{tpl_ref!r}" if cross_rig else
                                   f"hero {hid}: animations.{name}: the rig has no clip "
                                   f"{spec['template']!r}")
            tcf = cooked.parse(tpl_raw)
            glb = _mod_source(out_dir, spec["source"], hid, f"animations.{name}").read_bytes()
            tpl_payload = b"".join(x.payload for x in tcf.sections)
            if retarget_rest and not cross_rig:
                # bones the glb leaves alone keep the template's keys
                tpl_payload = AC.retarget(tpl_payload, *retarget_rest)
            try:
                if skel_spec is not None and not cross_rig:
                    # Its own bones: the template lends only the clip's tail
                    # fields, so pick one that loops (or not) as this does.
                    # A clip from another glb (an animation library on the
                    # same bone names, other lengths) keys translations at
                    # that glb's lengths: re-proportioned for the model's, and
                    # bones the library lacks hold the model's rest.
                    foreign = glb != model_glb
                    payload = AC.cook_own(glb, [b.name for b in own_skel.bones],
                                          tpl_payload, name=spec.get("clip"),
                                          rest=AC.glb_rest(model_glb) if foreign else None)
                    if foreign:
                        payload = AC.retarget(payload, AC.glb_rest_translations(glb),
                                              AC.glb_rest_translations(model_glb))
                else:
                    payload, _notes = AC.cook(glb, tpl_payload, name=spec.get("clip"),
                                              strict=bool(spec.get("strict")))
                # `travel`: metres the clip carries the hero forward (root
                # motion), done by `travel_until` s; a clip authored in place
                # (no root keys) otherwise attacks standing still.
                if spec.get("travel") is not None:
                    tv, tu = spec["travel"], spec.get("travel_until")
                    if isinstance(tv, bool) or not isinstance(tv, (int, float)) or (
                            tu is not None and (isinstance(tu, bool)
                                                or not isinstance(tu, (int, float)))):
                        raise ContentError(f"hero {hid}: animations.{name}: travel is metres "
                                           "forward, travel_until seconds")
                    payload = AC.with_travel(payload, float(tv),
                                             None if tu is None else float(tu))
            except AC.AnimCookError as e:
                raise ContentError(f"hero {hid}: animation {name}: {e}") from e
            head = len(tcf.sections[0].payload)
            tcf.sections[0] = cooked.Section(payload=payload[:head])
            tcf.sections[1] = cooked.Section(payload=payload[head:])
            # Beside its template: a template in a sub-folder of the rig's
            # clips (`Communs\RED_Wolf_Spawning`) puts the clip there too.
            ref = f"{tpl_ref.rsplit(chr(92), 1)[0]}\\{scope}_{name}.fbx"
            put(f"3D/{ref.replace(chr(92), '/')}.Animation.gen", cooked.emit(tcf))
            art.append(f"3D|{ref}|oCAnimation")
            from ...engine.cooked_schemas import animation as A
            own_clips[str(name)] = (ref, A.parse_payload(payload).duration)
            if cross_rig:
                cross_clips.add(str(name))

    def own(fill: dict, what: str) -> dict:
        """``anim:<name>`` resolved to the hero's own clip (and its length)."""
        fill = dict(fill)
        clip = fill.get("clip")
        clips = clip if isinstance(clip, list) else [clip]
        out = []
        for c in clips:
            if isinstance(c, str) and c.startswith(_OWN_CLIP):
                n = c[len(_OWN_CLIP):]
                if n not in own_clips:
                    raise ContentError(f"hero {hid}: {what}: no animations.{n}")
                if n in cross_clips:
                    raise ContentError(f"hero {hid}: {what}: animations.{n} is keyed for "
                                       "another rig's bones (its template is a "
                                       "Characters\\ path); name it in frame.edits for "
                                       "that rig's summon, not on the hero")
                out.append(own_clips[n][0])
                if not isinstance(clip, list) and "duration" not in fill:
                    fill["duration"] = own_clips[n][1]
            else:
                out.append(fit(c))
                # A rig clip re-proportioned for the hero's body is a new file
                # (Hero_<id>_<clip>) the game does not ship yet, so the ability
                # builder could not look its length up and refused it; the
                # copy is exactly as long as the shipped clip.
                if out[-1] != c and not isinstance(clip, list) and "duration" not in fill:
                    fill["duration"] = HF.clip_length(c)
        if clip is not None:
            fill["clip"] = out if isinstance(clip, list) else out[0]
        if isinstance(fill.get("texture"), str):
            # A picture slot: a PNG in the mod, or a shipped UI path.
            fill["texture"] = ui_art(fill["texture"], _DEFAULT_ICON,
                                     what.rsplit(".", 1)[-1], f"{what}.texture")
        return fill

    from ...engine import hero_stance as HS
    try:
        stances = HS.parse(frame.get("stances"))
    except HS.StanceError as e:
        raise ContentError(f"hero {hid}: frame.{e}") from e
    # Its talents: its own controllers (rows of its own herodef), and the 6
    # ultimate rows on Hero_Common's own controllers, as every hero's are.
    talents, rows = [], []
    effects: dict[str, dict] = {}
    hooks: list[dict] = []            # kit timelines (engine/hero_kit.py) on its own states
    sources: list[tuple] = []         # what a quest / proc hears (talent_quest.source_steps)
    for n, t in enumerate(frame.get("talents") or []):
        if not isinstance(t, dict) or not t.get("name"):
            raise ContentError(f"hero {hid}: frame.talents[{n}] is {{ name, title, description }}")
        name = str(t["name"])
        word = re.sub(r"\W+", "_", name)
        g = HF.guid(scope, f"talent:{name}")
        fx_spec = {k: t[k] for k in ("add_stats", "actions") if t.get(k)}
        from ...engine import talent_quest as TQ
        try:
            if t.get("quest") is not None:
                fx_spec["quest"] = TQ.parse_quest(t["quest"], f"frame.talents[{n}].quest")
            if t.get("proc") is not None:
                if isinstance(t["proc"], dict) and t["proc"].get("steps"):
                    _check_frame_steps(hid, f"frame.talents[{n}].proc.steps", t["proc"]["steps"])
                fx_spec["proc"] = TQ.parse_proc(t["proc"], f"frame.talents[{n}].proc")
        except TQ.QuestError as e:
            raise ContentError(f"hero {hid}: {e}") from e
        for kind in ("quest", "proc"):
            if kind in fx_spec:
                sources.append((f"{name} {kind.title()}", fx_spec[kind].get("count")
                                or fx_spec[kind]["on"], fx_spec[kind]["by"],
                                TQ.trigger_name(name, kind, fx_spec[kind])))
        if fx_spec:
            effects[name] = fx_spec
        hooks += _frame_actions(hid, name, t, f"frame.talents[{n}]")
        talents.append((name, g, {
            "bank": bank, "name_key": key(f"Skill_{word}_Name", t.get("title", name)),
            "desc_key": key(f"Skill_{word}_Desc", t.get("description", "")),
            "icon": ui_art(t.get("icon") or _DEFAULT_ICON, _DEFAULT_ICON, f"Skill_{word}",
                           f"frame.talents[{n}].icon")[1],
            # starting-pick cards (pool 0); the rest are dealt at level-up
            "pool": HF.POOL_STARTER if t.get("starter") else HF.POOL_LEVEL_UP,
            # offered only in this stance (hero_stance.gate_card)
            "stance": _card_stance(t, stances, f"hero {hid}: frame.talents[{n}]"),
            # the number badge quest / stack talents show on their card
            "show_counter": bool(t.get("show_counter", t.get("quest") is not None))}))
        rows.append(HDF.Talent(f"Skill Controller {name}", g,
                               rank=_unlock_rank(t, f"frame.talents[{n}]", hid)))
    from ...engine.talent_bans import MIN_LEFT
    try:
        short = HS.check_cards(stances, [(name, card["stance"]) for name, _, card in talents
                                         if card["pool"] == HF.POOL_LEVEL_UP],
                               MIN_LEFT[HF.POOL_LEVEL_UP])
    except HS.StanceError as e:
        raise ContentError(f"hero {hid}: {e}") from e
    if short:
        logging.getLogger("rsmm.hero").warning(
            "hero %s: too few level-up talents to offer in stance %s; a level-up there "
            "closes at once and blocks every later pick", hid, ", ".join(short))
    hc = HF.common(read)
    for c in hc.graph().components:
        if c.name.startswith("Skill Controller Ultimate"):
            rows.append(HDF.Talent(c.name, c.guid, ultimate=True,
                                   rank=_ULTIMATE_RANKS.get(c.name.removeprefix(
                                       "Skill Controller "))))
    # Its ultimate cards, on Hero_Common's own six controllers (left alone they
    # are blank cards); an upgrade's effects hang off a state of its own.
    ultimates = []
    for uname, u in (frame.get("ultimates") or {}).items():
        if not isinstance(u, dict):
            raise ContentError(f"hero {hid}: ultimates.{uname} is {{ title, description, icon }}")
        word = re.sub(r"\W+", "_", str(uname))
        ultimates.append((str(uname), {
            "bank": bank, "name_key": key(f"Skill_{word}_Name", u.get("title", uname)),
            "desc_key": key(f"Skill_{word}_Desc", u.get("description", "")),
            "icon": (ui_art(u.get("icon"), _DEFAULT_ICON, f"Skill_{word}",
                            f"frame.ultimates.{uname}.icon") or ("", ""))[1]}))
        fx_spec = {k: u[k] for k in ("add_stats", "actions") if u.get(k)}
        if fx_spec:
            effects[str(uname)] = fx_spec
        hooks += _frame_actions(hid, str(uname), u, f"frame.ultimates.{uname}")
    # Its hand weapon: a shipped hero's, hung on its own body's weapon bone.
    weapon = None
    wspec = frame.get("weapon")
    if wspec is not None:
        if not isinstance(wspec, dict) or not wspec.get("from") or \
                set(wspec) - {"from", "mesh", "material", "model", "albedo", "parts"}:
            raise ContentError(f"hero {hid}: weapon is {{ from = <shipped hero>, mesh = <fbx>, "
                               "material = <mat.ot>, model = <glb>, albedo = <png>, "
                               "parts = [<donor weapon part>, ...] }")
        w_parts = wspec.get("parts") or []
        if not isinstance(w_parts, list) or not all(isinstance(x, str) for x in w_parts):
            raise ContentError(f"hero {hid}: weapon.parts is a list of part names")
        from ...engine.entity_graph_edit import EntityFile as _WEF
        wref = f"Heroes\\Hero_{wspec['from']}\\Hero_{wspec['from']}.entity.ot"
        wraw = read(wref)
        if wraw is None:
            raise ContentError(f"hero {hid}: weapon.from = {wspec['from']!r} is not a shipped hero")
        donor_ef = _WEF(wraw, f"Hero_{wspec['from']}")
        w_mesh, w_mat = str(wspec.get("mesh") or ""), str(wspec.get("material") or "")
        if wspec.get("model"):
            # Its OWN weapon: the donor lends only the hand-weapon layout (its
            # bone, its hide state); the mesh is the hero's glb, authored in
            # the weapon bone's space (handle along +Y, grip at the origin, as
            # every shipped hand weapon is), placed as authored.
            try:
                d_body = donor_ef.component(HF.WEAPON_SLOT).body
            except Exception as e:
                raise ContentError(f"hero {hid}: {wspec['from']} has no hand weapon: {e}") from e
            found = re.search(rb"Characters\\[ -~]*?\.fbx", d_body)
            donor_geo = corpus.read(PC.art_cooked_path(found.group(0).decode())) if found else None
            if donor_geo is None:
                raise ContentError(f"hero {hid}: {wspec['from']}'s hand weapon mesh "
                                   "is not readable")
            w_here = mesh.rsplit("\\", 1)[0]
            w_mesh = f"{w_here}\\{scope}_Weapon_GEO.fbx"
            put(PC.art_cooked_path(w_mesh), PC.cook_model(
                _mod_source(out_dir, wspec["model"], hid, "frame.weapon.model").read_bytes(),
                donor_geo, transform={"skin": "rigid", "fit": "rig"}))
            art.append(f"3D|{w_mesh}|oCGeometry")
            if wspec.get("albedo"):
                donor_mat = w_mat or HF._donor_weapon_material(donor_ef)
                wslots = material_slots(donor_mat)
                if "ALB" not in wslots:
                    raise ContentError(f"hero {hid}: {donor_mat or 'the donor weapon'} "
                                       "has no albedo map")
                w_tex = f"{w_here}\\Textures\\T_{scope}_Weapon_ALB.tga"
                put(PC.art_cooked_path(w_tex), PC.cook_texture(_mod_source(
                    out_dir, wspec["albedo"], hid, "frame.weapon.albedo").read_bytes()))
                donor_mat_raw = corpus.read(PC.art_cooked_path(donor_mat))
                repoint, roots = {wslots["ALB"]: w_tex}, {}
                # its own UVs: the donor's other maps would paint over it
                for r in PC._refs_doc("oCMaterial", donor_mat_raw)[1]["asset_refs"]:
                    for suffix, (root, neutral) in _NEUTRAL_MAPS.items():
                        if r.upper().endswith(suffix):
                            repoint[r], roots[r] = neutral, root
                w_mat = f"{w_here}\\Textures\\M_{scope}_Weapon.mat.ot"
                put(PC.art_cooked_path(w_mat), PC.clone_material(donor_mat_raw, repoint, roots))
                art += [f"3D|{w_tex}|oCTexture", f"3D|{w_mat}|oCMaterial"]
        weapon = (donor_ef, w_mesh, w_mat, tuple(w_parts))

    rig_ef: list = []

    def rig_icon(slot: str):
        """The rig hero's HUD picture pair for button ``slot`` (its last step's)."""
        from ...engine.entity_graph_edit import EntityEditError, EntityFile
        if slot not in HA.CONTROLLERS:
            return None
        if not rig_ef:
            raw_rig = read(aliases[rig].stream)
            rig_ef.append(EntityFile(raw_rig, rig) if raw_rig else None)
        if rig_ef[0] is None:
            return None
        try:
            pairs = HA.icons_of(rig_ef[0], HA.CONTROLLERS[slot])
        except EntityEditError:
            return None
        return pairs[-1] if pairs else None

    abilities = []
    off: list[str] = []                 # buttons set to "none"
    buttons: list[tuple[str, dict, str, str]] = []   # slot, table, a variant's stance, where
    for slot, raw in (frame.get("abilities") or {}).items():
        if raw == "none":
            if slot not in HA.CONTROLLERS:
                raise ContentError(f"hero {hid}: frame.abilities.{slot}: a button is one of "
                                   f"{', '.join(HA.CONTROLLERS)}")
            off.append(str(slot))
            continue
        if not isinstance(raw, dict):
            raise ContentError(f"hero {hid}: frame.abilities.{slot}: a button is a table "
                               f"or \"none\", not {raw!r}")
        raw = dict(raw)
        variants = _variants(raw.pop("variants", None), raw, stances,
                             f"hero {hid}: frame.abilities.{slot}.variants")
        buttons += [(str(slot), raw, "", f"abilities.{slot}"), *(
            (str(slot), v, stance, f"abilities.{slot}.variants[{n}]")
            for n, (stance, v) in enumerate(variants))]
    for slot, raw, stance, at in buttons:
        word = " ".join(x for x in (HA.slot_word(slot), stance) if x)
        text = word.replace(" ", "_") if stance else word
        if raw.get("steps"):
            _check_frame_steps(hid, f"frame.{at}.steps", raw["steps"],
                               hold=raw.get("hold") is True)
            state = f"State {word} Ability"
            hook = {"when": state, "steps": raw["steps"], "slot": slot}
            if raw.get("channel") not in (None, False):
                from ...engine import hero_kit as HK
                hook["when"] = f"Event {word} Ability Shoot"
                hook[HK._CHANNEL_STATE] = state
            hooks.append(hook)
        steps = raw.pop("steps", None)
        if raw.get("add_stats"):
            if not raw.get("passive"):
                raise ContentError(
                    f"hero {hid}: {at}: add_stats requires passive = true")
            effects[f"{word} Passive"] = {
                "add_stats": raw.pop("add_stats"),
                "state": f"State {word} Ability Passive",
            }
        else:
            raw.pop("add_stats", None)
        card = {}
        if "name" in raw:
            card["name_key"] = key(f"Ability_{text}_Name", raw.pop("name"))
        if "description" in raw:
            card["desc_key"] = key(f"Ability_{text}_Desc", raw.pop("description"))
        # `icon_disabled`: the greyed picture, when it is not the icon's
        # "_Disabled" twin by name (Scarlet's wolf: Ability_Wolf_Attack.png but
        # Ability_WOLF_Attack_Disabled.png). It used to be read and dropped.
        greyed = raw.pop("icon_disabled", None)
        if raw.get("icon"):
            card["icon"], card["icon_disabled"] = button_icons(
                raw.pop("icon"), f"Ability_{text}", f"frame.{at}.icon")
            if greyed:
                card["icon_disabled"] = ui_art(greyed, _DEFAULT_ICON, f"Ability_{text}_Disabled",
                                               f"frame.{at}.icon_disabled")
        elif (lent := rig_icon(slot)) is not None:
            # No picture given: the rig's own for that button, as the rig lends
            # its other art until the hero has its own (else the HUD is blank).
            card["icon"], card["icon_disabled"] = lent
        try:
            raw = own(raw, f"frame.{at}")
            if isinstance(raw.get("combo"), list):
                raw["combo"] = [own(st, f"frame.{at}.combo[{n}]")
                                if isinstance(st, dict) else st
                                for n, st in enumerate(raw["combo"])]
            if isinstance(raw.get("strike"), dict):
                raw["strike"] = own(raw["strike"], f"frame.{at}.strike")
            if raw.get("template") is not None and isinstance(raw.get("clips"), dict):
                raw["clips"] = {k: own({"clip": v}, f"frame.{at}.clips")["clip"]
                                for k, v in raw["clips"].items()}
            abilities.append(dataclasses.replace(
                HA.Ability.parse(slot, {**raw, "bank": bank, **card}), stance=stance))
        except HA.AbilityError as e:
            raise ContentError(f"hero {hid}: {e}") from e
        # A button's steps run on timers its state starts, and a timer only
        # advances while that state is on: a step timed after the button ends
        # never happens (Blood Seed's bomb at 1.75 s on a 0.8 s bite).
        if steps:
            from ...engine import hero_kit as _HK
            ab = abilities[-1]
            length = (None if ab.template is not None or ab.channel is not None else
                      ab.duration if ab.duration is not None else HF.clip_length(ab.clip))
            late = [t for t, _b in _HK.timeline(steps)] if length else []
            if late and max(late) > length:
                raise ContentError(
                    f"hero {hid}: {at}: a step at {max(late):.2f} s comes after "
                    f"the button ends ({length:.2f} s), so it never happens; shorten the "
                    "wait, lengthen `duration`, or give the delay to what it fires "
                    "(an entity of its own with its own timer)")
    for base in [ab for ab in abilities if not ab.stance]:
        variants = [ab for ab in abilities if ab.stance and ab.slot == base.slot]
        if variants:
            try:
                HA.check_variants(base, variants)
            except HA.AbilityError as e:
                raise ContentError(f"hero {hid}: {e}") from e

    from ...engine import hero_resource as HR
    try:
        resources = HR.parse(frame.get("resources"))
    except HR.ResourceError as e:
        raise ContentError(f"hero {hid}: frame.{e}") from e
    try:
        slots = HF.rig_slots(read, rig)
        if skel_spec is not None:
            # Every slot the rig would lend a clip to plays the fallback,
            # unless frame.slots fills it below.
            fallback = own({"clip": skel_spec["fallback"]}, "frame.skeleton.fallback")
            # a slot of several clips (walk and run) gets the fallback in each
            slots = {s: ({"clip": [fallback["clip"]] * len(sf["clip"])}
                         if isinstance(sf.get("clip"), list) else dict(fallback))
                     for s, sf in slots.items()}
        for fill in (slots.values() if skel_spec is None else ()):
            if isinstance(fill.get("clip"), list):
                fill["clip"] = [fit(c) for c in fill["clip"]]
            elif "clip" in fill:
                fill["clip"] = fit(fill["clip"])
        for slot, fill in (frame.get("slots") or {}).items():
            slots[str(slot)] = own(dict(fill), f"frame.slots.{slot}")
        # The HUD's portrait and ability banner: Hero_Common leaves the
        # portrait blank and shows RED's banner; every shipped hero fills both.
        slots.setdefault("Portrait Picture", {"texture": portrait})
        if frame.get("banner"):
            slots.setdefault("Abilities Banner Picture", {"texture": ui_art(
                frame["banner"], "Heroes\\Red\\HUD_Banner_RED.png", "HUD_Banner",
                "frame.banner")})
        # Its sounds: the rig lends its footsteps, hurt voice, death,
        # deathdoor, spawn, teleport and book sounds (as it lends its clips);
        # `frame.sounds` names another shipped sound per slot, or "none" to
        # keep the shared base's generic one.
        sounds = HF.rig_sounds(read, rig)
        # Its bone layers (the move split, fur/cloth physics) are the rig's
        # when its body has the rig's bones: the rig mesh, or a model of its
        # own on that armature.
        from ...engine import skeleton_codec as _SK
        try:
            body_geo = next((d.read_bytes() for d in written
                             if d.name == f"{scope}_GEO.fbx.Geometry.gen"), None) \
                or corpus.read(PC.art_cooked_path(mesh))
            n_bones = len(_SK.decode(body_geo).bones) if body_geo else 0
        except _SK.SkeletonError:
            n_bones = 0
        for slot, spec in _table(frame.get("sounds"), "frame.sounds", hid).items():
            if spec == "none":
                sounds.pop(str(slot), None)
            elif isinstance(spec, str):
                sounds[str(slot)] = spec
            else:
                raise ContentError(f"hero {hid}: frame.sounds.{slot} is \"<entity> | "
                                   "<FMod event part>\" or \"none\"")
        main, fx, skin_values = HF.build_hero(
            read, scope=scope, fx_ref=fx_ref, common_alias=aliases["Hero_Common"].guid,
            mesh=mesh, material=body_mat, slots=slots, talents=talents,
            abilities=abilities, effects=effects, seed=f"{mod_id}:{hid}", indicators=False,
            off=off, ultimates=ultimates, weapon=weapon, sounds=sounds, rig=rig, bones=n_bones,
            own_bones=([(b.name, b.parent) for b in own_skel.bones]
                       if skel_spec is not None else None),
            split=str((skel_spec or {}).get("split") or ""),
            level_up=_level_up(frame.get("level_up"), hid),
            submeshes=own_submeshes, resources=resources, stances=stances)
    except (HF.FrameError, HA.AbilityError) as e:
        raise ContentError(f"hero {hid}: {e}") from e

    # Projectiles of its own (engine/attack_build.py): the engine's generic
    # hero projectile wearing the mod's mesh and maps, its own lifetime, trail
    # and impact; fired by `steps` as fire = "own:<id>", each shot tuned there
    # (speed, damage, size, explode, knockback, root, burn ...).
    own_projectiles: dict[str, bytes] = {}
    own_ref: dict[str, str] = {}
    proj_args: dict[str, dict] = {}   # how each projectile of its own was built
    proj_gains: list[tuple[str, str, float]] = []   # (hero state, resource, amount)
    projectiles = frame.get("projectiles") or {}
    if projectiles:
        from ...engine import attack_build as AB
        here = mesh.rsplit("\\", 1)[0]

        def p_mesh(donor_fbx: str, model: str, tag: str, what: str, transform) -> str:
            geo_ref = f"{here}\\{tag}_GEO.fbx"
            # a thrown prop: one rigid piece, never weights borrowed from the
            # template's (they tear a shape that does not overlap it)
            put(PC.art_cooked_path(geo_ref), PC.cook_model(
                _mod_source(out_dir, model, hid, what).read_bytes(),
                corpus.read(PC.art_cooked_path(donor_fbx)),
                transform={**(transform or {}), "skin": "rigid"}))
            art.append(f"3D|{geo_ref}|oCGeometry")
            return geo_ref

        def p_material(donor: str, maps: dict, tag: str, what: str) -> str:
            mslots = material_slots(donor)
            repoint = {}
            for fld, slot in _TEXTURE_FIELDS.items():
                if not maps.get(fld):
                    continue
                if slot not in mslots:
                    raise ContentError(f"hero {hid}: {what}'s material has no {slot} map")
                tref = f"{here}\\Textures\\T_{tag}_{slot}.tga"
                put(PC.art_cooked_path(tref), PC.cook_texture(
                    _mod_source(out_dir, maps[fld], hid, f"{what}.{fld}").read_bytes()))
                repoint[mslots[slot]] = tref
                art.append(f"3D|{tref}|oCTexture")
            mref = f"{here}\\Textures\\M_{tag}.mat.ot"
            donor_raw = corpus.read(PC.art_cooked_path(donor))
            # A map the projectile does not bring stays the TEMPLATE's (the
            # dagger's MRA and normal), painted for the dagger's UVs and listed
            # by no preload cache of this hero: it would load as null. The
            # engine's neutral maps instead, as the body and the hand weapon.
            roots = {}
            for r in PC._refs_doc("oCMaterial", donor_raw)[1]["asset_refs"]:
                for suffix, (root, neutral) in _NEUTRAL_MAPS.items():
                    if r.upper().endswith(suffix) and r not in repoint:
                        repoint[r], roots[r] = neutral, root
                        art.append(f"{root}|{neutral}|oCTexture")
            put(PC.art_cooked_path(mref), PC.clone_material(donor_raw, repoint, roots))
            art.append(f"3D|{mref}|oCMaterial")
            return mref

        from ...engine import projectile_frame as PF
        for pid, spec in sorted(projectiles.items()):
            gain = spec.get("gain") if isinstance(spec, dict) else None
            if gain is not None and (not isinstance(gain, dict) or not gain or not all(
                    isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v <= 10000
                    for v in gain.values())):
                raise ContentError(f"hero {hid}: projectiles.{pid}.gain = {gain!r}: "
                                   "{ <resource> = <amount per landing, above 0> }")
            gain_on = spec.get("gain_on", "") if isinstance(spec, dict) else ""
            if gain_on not in ("", "first_hit") or (gain_on and not gain):
                raise ContentError(f"hero {hid}: projectiles.{pid}.gain_on = {gain_on!r}: "
                                   "\"first_hit\" (pay `gain` once per shot)")
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", str(pid)) or not isinstance(spec, dict) \
                    or set(spec) - PF.FIELDS:
                raise ContentError(f"hero {hid}: projectiles.{pid}: a letters-and-digits id "
                                   f"with {', '.join(sorted(PF.FIELDS))}")
            if not spec.get("model"):
                raise ContentError(f"hero {hid}: projectiles.{pid} needs a `model` (its mesh)")
            stem, tag, what = f"{scope}_{pid}", f"{hid}_{pid}", f"projectiles.{pid}"
            ref = f"{folder}\\{stem}.entity.ot"
            # Written from data on the shared hero projectile (engine/
            # projectile_frame.py): no shipped projectile is copied. The dagger
            # mesh and material lend only their format (vertex layout, shader).
            p_geo = p_mesh(AB.TEMPLATE_MESH, spec["model"], tag, f"{what}.model",
                           {"fit": "none", "scale": float(spec.get("scale", 1.0))})
            maps = {k: spec[k] for k in ("albedo", "mra", "normal") if spec.get(k)}
            p_mat = p_material(AB.TEMPLATE_MAT, maps, tag, what) if maps else ""
            try:
                homing = PF.parse_homing(spec.get("homing"), f"projectiles.{pid}.homing")
                width = PF.parse_width(spec.get("width"), f"projectiles.{pid}.width")
                boomerang = PF.parse_boomerang(spec.get("boomerang"),
                                               f"projectiles.{pid}.boomerang")
            except PF.ProjectileError as e:
                raise ContentError(f"hero {hid}: {e}") from e
            proj_args[str(pid)] = {
                "mesh": p_geo, "material": p_mat, "lifetime": float(spec.get("lifetime", 1.0)),
                "trail": str(spec.get("trail") or ""), "impact": str(spec.get("impact") or ""),
                "pierce": bool(spec.get("pierce", True)),
                "size": float(spec.get("size", PF.SIZE)),
                "splash": float(spec.get("splash", 0.0)),
                "width": width,
                "pitch": math.radians(float(spec["pitch"])) if "pitch" in spec else PF.PITCH,
                "homing": homing, "follow": spec.get("follow", False),
                "return_after": spec.get("return_after"), "boomerang": boomerang}
            if gain:
                # Each landing tells the hero (a named event of this
                # projectile's own); the hero's listener state pays the gain.
                event = f"RSMM_{hid}_{pid}_HIT".upper()
                proj_args[str(pid)]["notify"] = event
                proj_args[str(pid)]["notify_once"] = gain_on == "first_hit"
                proj_gains += [(f"Event On {event}", str(r), float(a))
                               for r, a in sorted(gain.items())]
            try:
                own_projectiles[ref] = PF.build(read, stem=stem, **proj_args[str(pid)])
            except PF.ProjectileError as e:
                raise ContentError(f"hero {hid}: {e}") from e
            own_ref[str(pid)] = ref

    # Entities of its own made from a shipped one (`frame.entities.<Id>`): a
    # copy of `from` under the hero's name, with `edits` (the ability steps of
    # engine/ability_edit.py: clone, set, link, add_subobject ...) applied and
    # checked as any edit is. A bomb a summon bursts into, a zone, a thrown
    # thing with its own rules: named "own:<Id>" by a step's `fire` or a
    # summon's `burst`. Its identities are its own (restamped when written).
    extra_targets: set[str] = set()
    made_entities: list[bytes] = []
    # (id, source stem, source bytes, own ref): checked once `frame.edits`
    # has run, since its `entity = ...` steps may still re-point their links.
    unchecked: list[tuple[str, str, bytes, str]] = []
    # One built from another of its own ("own:Bomb") comes after that one.
    for eid, spec in sorted(_table(frame.get("entities"), "frame.entities", hid).items(),
                            key=lambda kv: (str((kv[1] or {}).get("from", "")
                                                if isinstance(kv[1], dict) else "")
                                            .startswith("own:"), kv[0])):
        from ...engine import ability_edit as AE
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", str(eid)) or not isinstance(spec, dict) \
                or set(spec) - {"from", "edits"} or not isinstance(spec.get("from"), str) \
                or not isinstance(spec.get("edits", []), list):
            raise ContentError(f"hero {hid}: entities.{eid}: a letters-and-digits id with "
                               "from = <a shipped entity>, edits = [ steps ]")
        if str(eid) in own_ref:
            raise ContentError(f"hero {hid}: entities.{eid}: a projectile has that id")
        if spec["from"].startswith("own:"):
            if spec["from"][4:] not in own_ref:
                raise ContentError(f"hero {hid}: entities.{eid}: from = {spec['from']!r}: "
                                   "no entity of its own by that id")
            src_ref = own_ref[spec["from"][4:]]
            src_raw = own_projectiles[src_ref]
        else:
            src_ref = AE.source_entity_ref(spec["from"])
            src_raw = read(src_ref)
        if src_raw is None:
            raise ContentError(f"hero {hid}: entities.{eid}: the game has no {src_ref}")
        src_stem = src_ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
        try:
            res = AE.apply({src_stem: src_raw}, [dict(st) for st in spec.get("edits") or []],
                           main=src_stem, seed=f"{mod_id}:{hid}:entity:{eid}",
                           own_cache=True, check=False, child=True)
        except AE.AbilityEditError as e:
            raise ContentError(f"hero {hid}: entities.{eid}: {e}") from e
        ref = f"{folder}\\{scope}_{eid}.entity.ot"
        # One made from another of its own is judged against the shipped entity
        # that one came from: the other's bytes are unchecked yet.
        root = next((u for u in unchecked if u[3] == src_ref), None)
        unchecked.append((str(eid), *(root[1:3] if root else (src_stem, src_raw)), ref))
        own_projectiles[ref] = res.files[src_stem]
        own_ref[str(eid)] = ref
        made_entities.append(res.files[src_stem])
        if _DAMAGE_OWNER in res.files[src_stem] and _DAMAGE_OWNER not in src_raw:
            # ponytail: a warning for one release (shipped mods carry it),
            # then a ContentError.
            logging.getLogger("rsmm.hero").warning(
                "hero %s: entities.%s gets a Remote Damage Owner of its own; when it "
                "despawns, enemies it hit with Bleed, Burn or Poison still point at "
                "it, and the next such hit on them crashes the game. Leave the "
                "damage over time to the hero's own Remote Damage Owner (no shipped "
                "bomb, projectile or zone has one)", hid, eid)
        # it preloads what its source does, and what its edits brought in
        extra_targets |= {*([] if spec["from"].startswith("own:") else [src_ref]),
                          *res.resources}

    def typed(pid: str, slot: str) -> str:
        """Projectile ``pid`` as fired by button ``slot``: a copy whose hits
        count as that button's damage (projectile_frame's modifier type), so
        its talents reach them; the base projectile counts as a basic attack."""
        if pid not in proj_args or slot not in HA.DAMAGE_TYPE or slot == "attack":
            return own_ref[pid]
        stem = f"{scope}_{pid}_{slot.title()}"
        ref = f"{folder}\\{stem}.entity.ot"
        if ref not in own_projectiles:
            try:
                own_projectiles[ref] = PF.build(read, stem=stem, **proj_args[pid],
                                                modifier_type=HA.DAMAGE_TYPE[slot])
            except PF.ProjectileError as e:
                raise ContentError(f"hero {hid}: {e}") from e
        return ref

    def own_fire(steps, slot: str = ""):
        """``fire = "own:<id>"`` / ``burst = "own:<id>"`` -> that entity of its
        own (a projectile: its copy typed as ``slot``'s damage)."""
        def resolve_own(val: str, key: str) -> str:
            if isinstance(val, str) and val.startswith("own:"):
                pid = val[4:]
                if pid not in own_ref:
                    raise ContentError(f"hero {hid}: {key} = {val!r}: no "
                                       f"projectiles.{pid} or entities.{pid}")
                return typed(pid, slot)
            return val

        out = []
        for st in steps or []:
            st = dict(st)
            for key in ("fire", "burst"):
                if isinstance(st.get(key), str) and st[key].startswith("own:"):
                    st[key] = resolve_own(st[key], key)
            if isinstance(st.get("select"), list):
                st["select"] = [
                    {**e, "entity": resolve_own(e["entity"], "select.entity")}
                    if isinstance(e, dict) and isinstance(e.get("entity"), str)
                    else e
                    for e in st["select"]
                ]
            if st.get("steps"):
                st["steps"] = own_fire(st["steps"], slot)
            out.append(st)
        return out
    free = frame.get("hooks")
    event_steps: list[dict] = [step for st, _, _ in dict.fromkeys(
        (st, None, None) for st, _r, _a in proj_gains)
        for step in ({"event": st}, {"listen": st.removeprefix("Event On "), "to": st})]
    if free is not None:
        if not isinstance(free, list) or not free or not all(isinstance(h, dict) for h in free):
            raise ContentError(f"hero {hid}: frame.hooks is a list of "
                               "{ when = <state>, steps = [...] }, "
                               "{ event = <named event>, steps = [...] } or "
                               "{ on = \"hit\" | \"kill\" | \"first_hit\", by = <button>, "
                               "steps = [...] }")
        for n, h in enumerate(free):
            name = _hook_name(hid, n, h)
            _check_frame_steps(hid, f"frame.hooks[{n}].steps", h["steps"], hold=None)
            if "on" in h:
                # A hit, a kill or a first hit of the named buttons, heard as
                # a proc's is.
                # Its steps count as no button's, so they can't set it off.
                from ...engine import talent_quest as TQ
                on, by = TQ.parse_source(h, f"frame.hooks[{n}]")
                event_steps.append({"event": name})
                sources.append((f"Hook {n + 1}", on, by, name))
                hooks.append({"when": name, "steps": h["steps"]})
            elif "event" in h:
                # The hero hears the named event through a listener of its own
                # that switches a new state of its own on; the steps hang on it.
                # Hooks on the same event share one state and one listener.
                state = f"Event On {name}"
                if not any(s.get("listen") == name for s in event_steps):
                    event_steps += [{"event": state}, {"listen": name, "to": state}]
                hooks.append({"when": state, "steps": h["steps"]})
            else:
                hooks.append({"when": h["when"], "steps": h["steps"]})
    # `counts_as`: the ability a hook's hits count as (its button, or a
    # talent action's `on`), so they count as that ability's damage.
    hooks = [{**{k: v for k, v in h.items() if k != "slot"},
              **({"counts_as": h["slot"]} if h.get("slot") else {}),
              "steps": own_fire(h["steps"], h.get("slot", ""))} for h in hooks]
    # Pets of its own (the kit's `pets`: Hero_Pet_Model, so they follow the
    # hero, take its attack orders and go for enemies; a plain `summon` step
    # is an ally with no master and stood idle, Blood Wolf 2026-11-13).
    # `when` defaults to the button's own state.
    pets = frame.get("pets")
    if pets is not None:
        if not isinstance(pets, dict):
            raise ContentError(f"hero {hid}: frame.pets is a table (the kit's pets block)")
        pets = own_fire([dict(pets)])[0]
        # The talent-switched variant names its own entities the same way
        # (`upgrade = { burst = "own:Bomb" }`). Left unresolved it reached the
        # kit as a path "Bomb.entity.ot" that exists nowhere, and the Rabid
        # wolf bit without ever exploding (Blood Wolf 0.3.0, 2026-11-14).
        if isinstance(pets.get("upgrade"), dict):
            pets["upgrade"] = own_fire([dict(pets["upgrade"])])[0]
        button = str(pets.get("button", "trait"))
        pets.setdefault("when", f"State {button.title()} Ability")

    # Kit timelines (projectiles, hit areas placed ahead, heals, summons): the
    # hero builder's kit, given donors of its own, run on its own states.
    kit_copies: list = []
    kit_resources: set[str] = set()
    # The buttons whose spawned hits a quest, a proc or a hook hears, and the
    # named event each tells the hero by (engine/hit_report.py).
    from ...engine import hit_report as HI
    reports: dict[str, dict[str, str]] = {}
    for _label, heard, by, _fires in sources:
        for b in by:
            if b != "bleed":
                reports.setdefault(b, {})[heard] = HI.event_name(hid, b, heard)
    reporting: set[str] = set()
    # A lent button's spawned entity that reads its donor's own parts fires
    # as a copy of the hero's own (hero_kit.lent_reads).
    from ...engine import hero_kit as HK
    try:
        main = HK.lent_reads(main, scope, hid=hid, folder=_SCRATCH_FOLDER,
                              copies=kit_copies, read=read, seed=f"{mod_id}:{hid}",
                              reports=reports, reporting=reporting)
    except HK.KitError as e:
        raise ContentError(f"hero {hid}: {e}") from e
    if hooks or pets is not None or event_steps:
        from ...engine import ability_edit as AE
        from ...engine import hero_kit as HK
        from ...engine import hero_resource as HR
        from ...engine.entity_graph_edit import EntityFile
        def shipped(ref: str):
            # its own FX file too: the parent through which it inherits the
            # shared bases (an override's ancestry check walks it)
            if ref == fx_ref:
                return fx
            return own_projectiles.get(ref) or HK.reader(kit_copies)(ref)
        kit_aliases = {a.guid: a.stream for a in H.aliases(app)}
        try:
            main = AE.apply({scope: main}, [*HF.KIT_DONORS, *event_steps], main=scope,
                            seed=f"{mod_id}:{hid}:kit-donors", read=shipped,
                            aliases=kit_aliases).files[scope]
            if proj_gains:
                # a projectile's landing, heard by the hero, pays its gain
                pef = EntityFile(main, scope)
                for state, r, amount in proj_gains:
                    HR.gain(pef, r, state, amount)
                main = pef.to_bytes()
            # its copies (summons, fired entities) beside its own files: a
            # folder of its own name is one the game does not ship, and apply
            # skipped every file in it (Blood Wolf's wolf never spawned).
            kit = {"talents": hooks}
            if pets is not None:
                kit["pets"] = pets
            res = None
            if hooks or pets is not None:
                steps = HK.expand(kit, main, scope, hid=hid, copies=kit_copies,
                                  own=own_projectiles, folder=_SCRATCH_FOLDER,
                                  reports=reports, reporting=reporting)
                res = AE.apply({scope: main}, steps, main=scope, seed=f"{mod_id}:{hid}:kit",
                               read=shipped, aliases=kit_aliases)
                # the kit's own spawners too (a `hit` step's Kintaro AOE)
                main = HK.finish_orders(res.files[scope], scope, kit)
                main = HK.lent_reads(main, scope, hid=hid, folder=_SCRATCH_FOLDER,
                                     copies=kit_copies, read=read, seed=f"{mod_id}:{hid}")
        except (HK.KitError, AE.AbilityEditError) as e:
            raise ContentError(f"hero {hid}: {e}") from e
        except HR.ResourceError as e:
            raise ContentError(f"hero {hid}: projectiles: {e}") from e
        if res is not None:
            kit_resources = set(res.resources)
            for w in res.warnings:
                print(f"warning: hero {hid}: {w}", file=sys.stderr)
    # Edits of its own (`frame.edits`): the ability steps a clone hero's
    # `abilities` take (clone, override, set, link, add_subobject ...), on its
    # main entity once it is built, checked as any edit. A string value or
    # target "own:<Id>" names one of its own entities.
    # Every entity of its own takes its final identities BEFORE the edits run:
    # an edit that links to another one's part (`owner_read` with `from`)
    # records that part's GUID, and restamping afterwards, one file at a time,
    # moved the owner's GUID and left the link on the old one.
    own_projectiles = {ref: PC.restamp_entity_guids(blob, H.entity_rel(ref))
                       for ref, blob in own_projectiles.items()}
    edits = frame.get("edits")
    if sources:
        # A quest's or proc's source hooks the hero's damage records, and
        # Bleed's is an override of Character_Common's: edit steps, run first.
        from ...engine import talent_quest as TQ
        try:
            edits = TQ.source_steps(main, scope, sources,
                                    {b: reports[b] for b in reporting}) + list(edits or [])
        except TQ.QuestError as e:
            raise ContentError(f"hero {hid}: {e}") from e
    if edits is not None:
        from ...engine import ability_edit as AE
        from ...engine import hero_kit as HK
        if not isinstance(edits, list) or not all(isinstance(e, dict) for e in edits):
            raise ContentError(f"hero {hid}: frame.edits is a list of edit steps")

        def own_values(v):
            if isinstance(v, str) and v.startswith("own:"):
                if v[4:] not in own_ref:
                    raise ContentError(f"hero {hid}: edits: {v!r}: no entity of its own by "
                                       "that id")
                return own_ref[v[4:]]
            if isinstance(v, str) and v.startswith(_OWN_CLIP):
                n = v[len(_OWN_CLIP):]
                if n not in own_clips:
                    raise ContentError(f"hero {hid}: edits: {v!r}: no animations.{n}")
                return own_clips[n][0]
            if isinstance(v, str) and v.startswith(_OWN_MAT):
                n = v[len(_OWN_MAT):]
                if n not in own_mats:
                    raise ContentError(f"hero {hid}: edits: {v!r}: no materials.{n}")
                return own_mats[n]
            if isinstance(v, list):
                return [own_values(x) for x in v]
            if isinstance(v, dict):
                return {k: own_values(x) for k, x in v.items()}
            return v

        def edit_read(ref: str):
            if ref == fx_ref:
                return fx
            return own_projectiles.get(ref) or HK.reader(kit_copies)(ref)
        copy_by_stem = {c.ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot"): c
                        for c in kit_copies if not c.shipped and c.data is not None}
        proj_by_stem = {r.rsplit("\\", 1)[-1].removesuffix(".entity.ot"): r
                        for r in own_projectiles}
        edit_files = {scope: main, **{s: c.data for s, c in copy_by_stem.items()},
                      **{s: own_projectiles[r] for s, r in proj_by_stem.items()}}
        edit_refs = {scope: main_ref, **{s: c.ref for s, c in copy_by_stem.items()},
                     **proj_by_stem}
        try:
            steps = [own_values(e) for e in AE.expand_numbered_steps(edits)]
            # A card's hero name, as shipped cards write it, is this hero's own
            # (its cards read the frame bank, which has no "Hero_Name").
            steps = [{**s, "talent_text": f"{scope}_Name"}
                     if s.get("talent_text") == "Hero_Name" and not s.get("bank") else s
                     for s in steps]
            res = AE.apply(edit_files, steps, main=scope,
                           seed=f"{mod_id}:{hid}:edits", read=edit_read,
                           lend_seed=f"{mod_id}:{hid}",
                           aliases={a.guid: a.stream for a in H.aliases(app)},
                           refs=edit_refs,
                           clip_lengths=dict(own_clips.values()), own_cache=True)
        except AE.AbilityEditError as e:
            raise ContentError(f"hero {hid}: edits: {e}") from e
        main = res.files[scope]
        for s, c in copy_by_stem.items():
            c.data = res.files[s]
        for s, r in proj_by_stem.items():
            own_projectiles[r] = res.files[s]
        kit_resources |= set(res.resources)
        for w in res.warnings:
            print(f"warning: hero {hid}: edits: {w}", file=sys.stderr)
        # A spawner a `lend` step brought in fires a copy of its own too; the
        # ones already pointed at a copy name no donor read, so are left.
        try:
            main = HK.lent_reads(main, scope, hid=hid, folder=_SCRATCH_FOLDER,
                                 copies=kit_copies, read=read, seed=f"{mod_id}:{hid}")
        except HK.KitError as e:
            raise ContentError(f"hero {hid}: {e}") from e
    # Each entity of its own against what it was made from, as finally written
    # (its source restamped as it was, so the parts it kept keep their GUIDs).
    if unchecked:
        from ...engine import entity_check as CK

        def own_read(ref: str):
            return own_projectiles.get(ref) or CK._corpus_reader(ref)
        for eid, stem, src_raw, ref in unchecked:
            src = PC.restamp_entity_guids(src_raw, H.entity_rel(ref))
            issues = CK.check(own_projectiles[ref], src, name=stem, read=own_read)
            errs = list(CK.errors(issues))
            if errs:
                raise ContentError(
                    f"hero {hid}: entities.{eid}: the ability edits to {stem} do not hold "
                    "together:\n  " + "\n  ".join(map(str, errs)))
            for i in issues:
                if not i.error and "no preload cache" not in i.message:
                    print(f"warning: hero {hid}: entities.{eid}: {stem}: {i}", file=sys.stderr)
    # Range discs last (hero_ability.add_indicator says why).
    if any(ab.indicator for ab in abilities):
        from ...engine.entity_graph_edit import EntityFile as _EF
        ief = _EF(main, scope)
        try:
            for ab in abilities:
                HA.add_indicator(ief, ab, seed=f"{mod_id}:{hid}")
        except HA.AbilityError as e:
            raise ContentError(f"hero {hid}: {e}") from e
        main = ief.to_bytes()
    from ...engine import talent_add_stat as _TA
    main, own_projectiles = _TA.scale_hero_bleeds(
        main, own_projectiles, main_ref.replace("/", "\\"),
        scope=scope, seed=f"{mod_id}:{hid}")
    # Last: every link to one of its overrides of a shared part names the
    # SHARED part's GUID, as shipped heroes write all 600+ such links (none
    # by the override's own id; linked that way, Blood Wolf 0.2's combo never
    # matched its button and Jack's talents never found their controller).
    try:
        main = HF.link_overrides_by_base(main, scope, read)
    except HF.FrameError as e:
        raise ContentError(f"hero {hid}: {e}") from e
    _check_card_slots(main, scope, pairs, hid)
    _no_effect([main, fx], put, art)
    if _indicator_materials([main, fx], put, art, own_fx_assets):
        # the copies draw with the ring's shipped textures and shader
        shipped_fx.add(HA.INDICATOR_MATERIAL)
    from ...engine import vfx_writer as _VW
    own_fx_assets.add(_VW.NO_EFFECT)
    from ...engine import entity_append as _EA
    alias = H.alias_guid(mod_id, hid)
    entities = {main_ref: main, fx_ref: fx}
    # its resource's gauge: a life bar of its own reading the hero's parts
    life_bar_refs: set[str] = set()
    for res, spec in resources.items():
        try:
            ref = HR.life_bar_ref(scope)
            entities[ref] = HR.life_bar(read, scope, main_ref, main, res,
                                        color=spec.color, show_value=spec.show_value)
        except HR.ResourceError as e:
            raise ContentError(f"hero {hid}: frame.resources.{res}: {e}") from e
        life_bar_refs.add(ref)
    for ref, blob in own_projectiles.items():
        put(H.entity_rel(ref), _EA.group_class_runs(blob))
        art.append(f"EntitySettings|{ref}|oCEntitySettingsResource")
    # A summon's look of its own (`look` on a summon step), as the clone path
    # writes it: its maps into a copy of the enemy's material, its GLB cooked
    # onto the enemy's body mesh, and only this hero's copy pointed at them.
    # (Left out, the step's `look` was accepted and silently did nothing.)
    _looks: dict[int, dict[str, str]] = {}
    for c in kit_copies:
        if not c.look or c.data is None:
            continue
        from ...engine import entity_strings as _ES
        donor = next((k for k in sorted(kit_copies, key=lambda k: k.ref.endswith(
                      "_Model.entity.ot")) if k.look is c.look and k.data is not None
                      and _body_refs(k.data)[0]), None)
        if donor is None:
            raise ContentError(f"hero {hid}: look: {c.source} has no body mesh to replace")
        l_fbx, l_mat = _body_refs(donor.data)
        tag = donor.ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot").removeprefix("Hero_")
        if id(c.look) not in _looks:
            sw: dict[str, str] = {}
            if c.look.get("model"):
                geo_ref = f"{l_fbx.rsplit(chr(92), 1)[0]}\\{tag}_GEO.fbx"
                put(PC.art_cooked_path(geo_ref), PC.cook_model(
                    _mod_source(out_dir, c.look["model"], hid, "look.model").read_bytes(),
                    corpus.read(PC.art_cooked_path(l_fbx)), transform=c.look.get("transform")))
                art.append(f"3D|{geo_ref}|oCGeometry")
                sw[l_fbx] = geo_ref
            if any(c.look.get(k) for k in _TEXTURE_FIELDS):
                if not l_mat or "\\Textures\\" not in l_mat:
                    raise ContentError(f"hero {hid}: look: {c.source}'s material was not found")
                l_dir = l_mat.rsplit("\\Textures\\", 1)[0]
                l_slots, repoint = material_slots(l_mat), {}
                for fld, slot in _TEXTURE_FIELDS.items():
                    if not c.look.get(fld):
                        continue
                    if slot not in l_slots:
                        raise ContentError(f"hero {hid}: look's material has no {slot} map")
                    tref = f"{l_dir}\\Textures\\T_{tag}_{slot}.tga"
                    put(PC.art_cooked_path(tref), PC.cook_texture(_mod_source(
                        out_dir, c.look[fld], hid, f"look.{fld}").read_bytes()))
                    repoint[l_slots[slot]] = tref
                    art.append(f"3D|{tref}|oCTexture")
                mref = f"{l_dir}\\Textures\\M_{tag}.mat.ot"
                put(PC.art_cooked_path(mref), PC.clone_material(
                    corpus.read(PC.art_cooked_path(l_mat)), repoint))
                art.append(f"3D|{mref}|oCMaterial")
                sw[l_mat] = mref
            _looks[id(c.look)] = sw
        c.data = _ES.replace_strings(c.data, _looks[id(c.look)], require_all=False)
    copy_blobs: dict[str, bytes] = {}
    copy_origins: dict[str, bytes] = {}
    for c in kit_copies:
        if c.shipped:
            continue
        # A copy of one of the hero's OWN entities (a fired `entities.<Id>`
        # that reads its owner): built from those bytes, not the game's files.
        src_own = own_projectiles.get(c.source) if c.data is None else None
        try:
            if src_own is not None:
                from dataclasses import replace as _replace
                blob = HK.build_copy(_replace(c, data=src_own), main, main_ref)
            else:
                blob = c.data if c.data is not None and not c.reads and not c.flags else \
                    HK.build_copy(c, main, main_ref)
        except HK.KitError as e:
            raise ContentError(f"hero {hid}: {e}") from e
        if c.data is None:
            blob = PC.restamp_entity_guids(blob, H.entity_rel(c.ref))
            orig = src_own if src_own is not None else read(c.source)
            if orig is not None:
                copy_origins[c.ref] = PC.restamp_entity_guids(orig, H.entity_rel(c.ref))
        copy_blobs[c.ref] = _EA.group_class_runs(blob)
        put(H.entity_rel(c.ref), copy_blobs[c.ref])
        art.append(f"EntitySettings|{c.ref}|oCEntitySettingsResource")
    for ref in (skin_ref, lowres_ref):
        entities[ref] = HF.skin_frame(alias, HF.guid(scope, ref), skin_values,
                                      seed=f"{mod_id}:{hid}:{ref}")

    rig_skin = next((d for c, d in rig_rec.objects if c == HDF.SKIN), None)
    skin_rows = [HDF.Skin(skin_ref, own_art(frame.get("skin_icon"),
                                          rig_skin["icon"] if rig_skin else ("", ""),
                                          "Skin_Default", "frame.skin_icon"))]
    alternate_refs: list[str] = []
    entity_paths = {H.entity_rel(ref).casefold() for ref in entities}
    entity_paths.update(p.relative_to(out_dir).as_posix().casefold() for p in written)
    for sid, source, entry, dlc in alternate_skins:
        ref = f"{folder}\\{scope}_{sid}.entity.ot"
        if H.entity_rel(ref).casefold() in entity_paths:
            raise ContentError(f"hero {hid}: skin id {sid!r} collides with another entity")
        raw = read(source.entity)
        if raw is None:
            raise SchemaNotMined(f"hero {hid}: {source.entity} is missing")
        donor_mat = frame_materials(raw).get(source_slot)
        if donor_mat is None:
            raise ContentError(f"hero {hid}: {source.entity} has no material for {source_slot}")
        values = [(name, group, guid, label, root, donor_mat)
                  for name, group, guid, label, root, _mat in skin_values]
        entities[ref] = HF.skin_frame(alias, HF.guid(scope, ref), values,
                                      seed=f"{mod_id}:{hid}:{ref}")
        alternate_refs.append(ref)
        donor = rig_rec.objects[source.obj_id][1]
        title, desc = donor["title"], donor["desc"]
        if "name" in entry:
            title = HDF.Text.of(bank, key(f"Skin_{sid}_Title", entry["name"]))
        if "description" in entry:
            desc = HDF.Text.of(bank, key(f"Skin_{sid}_Desc", entry["description"]))
        icon = own_art(entry.get("icon"), donor["icon"], f"Skin_{sid}", f"frame.skins.{sid}.icon")
        skin_rows.append(HDF.Skin(ref, icon, title, desc, skin_guid(mod_id, hid, sid),
                                  dlc_source=dlc))

    # Its roster record, every value its own; the rig lends only UI art.
    # Every shipped hero's record has 22 talents (+ 6 ultimate rows = 28) and
    # 7 story pages; a shorter hero builds, but its book has gaps theirs lack.
    n_talents, n_pages = len(frame.get("talents") or []), len(f.get("memoirs") or [])
    if n_talents != 22 or n_pages != 7:
        print(f"warning: hero {hid}: {n_talents} talent(s) and {n_pages} story page(s); "
              "every shipped hero has 22 and 7", file=sys.stderr)
    rr = rig_rec.root
    pages = []
    rig_pages = [d for c, d in rig_rec.objects if c == HDF.STORY]
    for n, m in enumerate(f.get("memoirs") or [], 1):
        if not isinstance(m, dict):
            raise ContentError(f"hero {hid}: memoirs[{n}] is {{ title, text }}")
        art_page = rig_pages[(n - 1) % len(rig_pages)] if rig_pages else None
        pages.append(HDF.Page(
            HDF.Text.of(bank, key(f"Memoir{n}_Title", m.get("title", ""))),
            HDF.Text.of(bank, key(f"Memoir{n}_Desc", m.get("text", ""))),
            art_page["footer"] if art_page else ("", ""),
            art_page["footer_selected"] if art_page else ("", ""),
            art_page["corner"] if art_page else ("", ""),
            _unlock_rank(m, f"memoirs[{n}]", hid,
                         _PAGE_RANKS[min(n, len(_PAGE_RANKS)) - 1])))
    # Its UI art: each picture its own when the frame gives one (a PNG in the
    # mod), else the rig's.
    book_spec = frame.get("book")
    if book_spec is not None and not isinstance(book_spec, str | dict):
        raise ContentError(f"hero {hid}: frame.book is a .png or "
                           f"{{ {', '.join(_BOOK_STATES)} }}")
    book = tuple(
        own_art(book_spec.get(s) if isinstance(book_spec, dict) else book_spec,
                rr[f"book_{s}"], f"Book_{s.title()}", f"frame.book.{s}")
        for s in _BOOK_STATES)
    codex = list(rr["codex"])
    if frame.get("codex"):
        pics = frame["codex"]
        if not isinstance(pics, list) or not pics:
            raise ContentError(f"hero {hid}: frame.codex is a list of .png")
        # The book has one slot per rig codex picture: fill each, cycling.
        codex = [own_art(pics[i % len(pics)], codex[i], f"Codex_{i % len(pics) + 1}",
                         f"frame.codex[{i % len(pics)}]") for i in range(len(codex))]
    record = HDF.Record(
        hid=hid, sort=int(frame.get("sort", _SCRATCH_SORT)),
        name=HDF.Text.of(bank, key("Name", f.get("name") or hid)),
        desc=HDF.Text.of(bank, key("Desc", f.get("description") or "")),
        portrait=portrait, book=book,
        # an unlocked hero shows no "new hero" picture (empty on the 4 always-
        # unlocked shipped heroes); only one the mod gives its own
        new_hero=(ui_art(frame.get("new_hero"), rr["new_hero"][1], "NewHero", "frame.new_hero")
                  if frame.get("new_hero") else ("", "")),
        codex=codex, talents=rows, pages=pages,
        skins=skin_rows,
        lowres=lowres_ref)
    herodef = HDF.build(record, rig_herodef)

    # Its text: appended to the bank; every reference re-pointed at its row.
    rows_of = _append_bank(out_dir, game, bank, pairs, put)
    for ref, blob in entities.items():
        # one contiguous run per component class, as every shipped entity
        # (entity_append.group_class_runs): built over many writes, the
        # scratch files came out with nearly every class split
        entities[ref] = _EA.group_class_runs(TP.repoint_text_rows(blob, bank, rows_of))
        put(H.entity_rel(ref), entities[ref])
    put(_rel(hid), TP.repoint_text_rows(herodef, bank, rows_of))

    # Its alias: what its skins inherit it through.
    put(H.APP_SETTINGS_DECODED, H.add_alias(
        _app_so_far(out_dir, app), H.Alias(alias, scope, main_ref)).encode(
            "utf-8", errors="surrogateescape"))

    # Its preload lists: its own files, and the closure of every shipped asset
    # its files name (the rig's mesh and clips, the shared hero base, UI art),
    # taken from the game's own caches.
    own = {main_ref, fx_ref, skin_ref, lowres_ref, *alternate_refs, *own_projectiles,
           *life_bar_refs} | \
        {c.ref for c in kit_copies if not c.shipped}
    # its own projectiles preload the shared hero projectile they are written
    # on (and what it preloads) and their trail and impact effects
    from ...engine import projectile_frame as _PF
    targets = {*(kit_resources - own),
               *(c.source for c in kit_copies if not c.shipped and c.source not in own),
               # the base a summon or pet copy is written on (Hero_Pet_Model)
               *(c.base for c in kit_copies if not c.shipped and c.base),
               # A summon can be the only spawner that names its burst.
               *(c.burst for c in kit_copies if c.burst and c.burst not in own),
               *(extra_targets - own),
               *own_mat_templates,
               *([_PF.MODEL, _PF.BASE] if own_projectiles else []),
               *(str(sp.get(k) or "") for sp in projectiles.values() for k in ("trail", "impact")
                 if sp.get(k)),
               "Heroes\\Hero_Common\\Hero_Common.entity.ot",
               "Heroes\\Hero_Common\\Hero_Common_Update5.entity.ot",
               "Character_Common\\Character_Common.entity.ot"}
    # (an entity made from a shipped one names shipped assets only, and its
    # edits may bring in more: an effect copied from another hero's entity)
    for blob in [*entities.values(), herodef, *made_entities]:
        for m in re.finditer(rb"[ -~]+?\.(?:fbx|png|mat\.ot|entity\.ot|vfx\.ot)", blob):
            t = m.group(0).decode()
            if t not in own and not t.startswith(("[", "Definitions")) and \
                    f"\\T_{scope}_" not in t and f"\\M_{scope}" not in t and \
                    f"\\{scope}_" not in t:      # its own clips: listed as art
                targets.add(t)
    # its own effects are listed as art; the shipped materials they draw with
    # preload what the game's caches list for them
    targets = (targets - own_fx_assets - {r for r, _ in own_clips.values()}
               - set(own_mats.values())) | shipped_fx
    # A mesh cooked on a shipped template keeps the template's texture name
    # inside it (the rig's albedo in the body, the dagger's in a projectile).
    # Every shipped cache that lists a mesh lists the textures it names (68 of
    # 68 across the hero caches), so these are listed too.
    for dest in written:
        if dest.name.endswith(PC.GEOMETRY_SUFFIX):
            for m in re.finditer(rb"[A-Za-z0-9_ \\.\-]{4,}\.(?:tga|png)", dest.read_bytes()):
                t = m.group(0).decode().strip()
                if corpus.exists(PC.art_cooked_path(t)):
                    art.append(f"3D|{t}|oCTexture")
    lines = set(_borrow_closure(sorted(targets), out_dir, hid)) | set(art)
    lines |= {f"EntitySettings|{r}|oCEntitySettingsResource" for r in own}
    lines.add(_self_line(hid))
    put(RC.cache_path_for(_rel(hid)), RC.render(sorted(lines)))
    for ref in (skin_ref, lowres_ref, *alternate_refs):
        put(RC.cache_path_for(H.entity_rel(ref)), RC.render(sorted(lines - {_self_line(hid)})))
    # Its own entities too (`frame.entities`, `projectiles`): a hero's spawner
    # value naming one of them binds in it, and a read in one names its owner.
    # Left out, links restamping moved passed unseen (#577).
    own_copies = {ref: _EA.group_class_runs(blob) for ref, blob in own_projectiles.items()}
    own_origins = {ref: PC.restamp_entity_guids(src, H.entity_rel(ref))
                   for _eid, _stem, src, ref in unchecked}
    _check_scratch(hid, entities, app, H.Alias(alias, scope, main_ref), lines,
                   {**copy_blobs, **own_copies}, {**copy_origins, **own_origins},
                   warn_reads=set(own_origins))
    return written


#: A card text's number or text placeholder (``{0}``, inside ``&{0}~`` markup).
_PLACEHOLDER = re.compile(r"\{(\d+)\}")


def _check_card_slots(main: bytes, scope: str, pairs: dict[str, str], hid: str) -> None:
    """Each card the manifest writes text for has a slot for every ``{N}`` it
    uses: the game shows nothing where the slot is missing (#577: a card copied
    from Beowulf's said ``{1}`` and had one slot). A slot no ``{N}`` shows is
    only warned about."""
    from ...engine import entity_fields as EF
    from ...engine.entity_graph_edit import EntityFile
    ef = EntityFile(main, scope)
    problems = []
    for c in ef.graph().components:
        if not c.cls.endswith("StringFormatValueSettings"):
            continue
        own = next((f.text for f in EF.fields(c) if f.name == "value_2"), "") or ""
        m = re.match(r"text 'Text' '[^']*' '([^']+)'", own)
        if m is None or m.group(1) not in pairs:
            continue
        used = {int(n) for n in _PLACEHOLDER.findall(pairs[m.group(1)])}
        have = len(ef._format_slots(c)[0])
        missing = sorted(n for n in used if n >= have)
        if missing:
            problems.append(f"{c.name}: its text uses {', '.join(f'{{{n}}}' for n in missing)} "
                            f"but it has {have} slot(s) ({{0}} to {{{have - 1}}})"
                            if have else
                            f"{c.name}: its text uses "
                            f"{', '.join(f'{{{n}}}' for n in missing)} but it has no slot")
        unused = [n for n in range(have) if n not in used]
        if unused:
            print(f"warning: hero {hid}: {c.name}: slot(s) "
                  f"{', '.join(f'{{{n}}}' for n in unused)} are not in its text",
                  file=sys.stderr)
    if problems:
        raise ContentError(f"hero {hid}: a card shows nothing where its text has no slot "
                           "(add one with talent_number or talent_text, or change the "
                           "text):\n  " + "\n  ".join(problems))


def _check_scratch(hid: str, entities: dict[str, bytes], app: str, own_alias,
                   lines: set[str], copies: dict[str, bytes] | None = None,
                   copy_origins: dict[str, bytes] | None = None,
                   warn_reads: set[str] | None = None) -> None:
    """Every file of a hero written from scratch, checked as a whole new file
    (engine/entity_check.py): it holds together, each link reaches a part it
    inherits (through parent paths AND aliases: its FX file reaches Hero_Common
    by alias) or one of its own files, each resource it names is preloaded.
    It has no original to vouch for its links, so nothing is waved through.
    Errors stop the build; warnings are printed. ``copies``: the entities of
    its own it spawns, also checked here (against their restamped donor
    baseline in ``copy_origins`` when present, plus unconditional preload and
    owner-read checks)."""
    from ...engine import entity_check as CK
    from ...engine import entity_graph as EG
    from ...engine import hero_cook as H
    aliases = {a.guid: a.stream for a in H.aliases(app)}
    aliases[own_alias.guid] = own_alias.stream
    all_files = {**entities, **(copies or {})}
    by_stem = {ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot"): blob
               for ref, blob in all_files.items()}

    def read(ref: str):
        own = by_stem.get(ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot"))
        return own if own is not None else CK._corpus_reader(ref)
    cache = RC.render(sorted(lines))
    own_guids: dict[str, set[bytes]] = {}

    def target_guids(ref: str) -> set[bytes]:
        if ref not in own_guids:
            b = all_files[ref]
            own_guids[ref] = ({c.guid for c in EG.parse(b).components}
                              | set(CK._ancestors(b, read, aliases)))
        return own_guids[ref]

    problems = []
    for ref, blob in all_files.items():
        stem = ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")
        orig = (copy_origins or {}).get(ref)
        issues = CK.check(blob, orig, name=stem, read=read, cache_text=cache, aliases=aliases)
        if orig is not None:
            issues += CK._resources(blob, None, read, cache, None)
        for i in issues:
            if i.error:
                problems.append(f"{stem}: {i.where}: {i.message}")
            else:
                print(f"warning: hero {hid}: {stem}: {i.where}: {i.message}", file=sys.stderr)
        for c in EG.parse(blob, stem).components:
            if c.cls != "oCEntityCpntGetValueSettings" or not c.refs:
                continue
            # A read of another hero's part in an entity of its own made from
            # that hero's spawn: it reads an owner this hero is not, so it reads
            # nothing. Right for a talent the hero lacks, wrong for a base
            # number (#577: Beowulf's Shockwave read its damage multiplier
            # that way and dealt none). Lent copies keep such reads on
            # purpose, so only the entities a manifest copies are named.
            foreign = [lit for lit in c.literals if lit.startswith("Heroes\\Hero_")
                       and lit.endswith(".entity.ot") and lit not in all_files
                       and "Hero_Common" not in lit]
            if foreign and ref in (warn_reads or ()) \
                    and any(r.guid != CK._UNBOUND for r in c.refs):
                print(f"warning: hero {hid}: {stem}: {c.name} reads {c.refs[0].path} from "
                      f"{foreign[0]}, which is not this hero, so it reads nothing; "
                      "if this hero should supply it, read it with an owner_read step",
                      file=sys.stderr)
                continue
            targets = [lit for lit in c.literals if lit in all_files]
            if not targets:
                continue
            valid = set().union(*(target_guids(t) for t in targets))
            for r in c.refs:
                if r.guid != CK._UNBOUND and r.guid not in valid:
                    problems.append(
                        f"{stem}: {c.name}: reads {r.path} from {targets[0]}, "
                        "which has no such part")
    if problems:
        raise ContentError(f"hero {hid}: {len(problems)} wiring problem(s), first: "
                           + "; ".join(problems[:3]))


def _frame_family(frame: dict, b, R, H, app: str, herodef: bytes, hero_alias: bytes,
                  hid: str, mod_id: str, swaps: dict, corpus,
                  bank_pairs: dict[str, str]) -> dict[str, bytes]:
    """``{cooked rel: bytes}`` of the from-scratch hero's own files: main, FX,
    and every skin of the base's (all wearing the hero's material). The
    talent controllers carry the base rows' GUIDs, so the herodef's rows reach
    them through the family mapping the pipeline applies to every file."""
    import re

    from ...engine import entity_components as EC
    from ...engine import entity_graph as EG
    from ...engine import hero_frame as HF

    def read(ref: str):
        return corpus.read(H.entity_rel(ref))

    main_ref = next(r for r in b.family if r.rsplit("\\", 1)[-1] == f"{b.stem}.entity.ot")
    main_raw = read(main_ref)
    fx_base = EC.parents(main_raw)[0]
    common_alias = next((a.guid for a in H.aliases(app) if a.name == "Hero_Common"), None)
    if common_alias is None:
        raise ContentError(f"hero {hid}: no Hero_Common alias in ApplicationSettings.ot")
    rig = str(frame.get("rig") or b.folder)
    mesh = str(frame.get("mesh") or b.body_fbx or "")
    material = str(frame.get("material") or b.body_mat or "")
    if not mesh or not material:
        raise ContentError(f"hero {hid}: frame needs mesh and material (the base names none)")
    material = swaps.get(material, material)       # a `materials` repaint applies
    _refuse_paid(hid, (rig, mesh, material))
    try:
        slots = HF.rig_slots(read, rig)
        for slot, fill in (frame.get("slots") or {}).items():
            slots[str(slot)] = dict(fill)
        # Talent rows: the base's controllers in herodef order, each card read
        # through the hero's own text keys (the `skills` relabels) and icon.
        keys = _skill_keys(b, H, corpus)
        ctls = {c.guid: c for ref in b.family for c in EG.parse(read(ref) or b"").components
                if c.name.startswith("Skill Controller ")}
        talents = []
        for g, c in sorted(((g, c) for g, c in ctls.items() if g in herodef),
                           key=lambda gc: herodef.find(gc[0])):
            talent = c.name.removeprefix("Skill Controller ")
            bank, name_key, desc_key = keys.get(talent, (b.text_bank, "", ""))
            icon = re.search(rb"[ -~]+?\.png", c.body)
            talents.append((talent, g, {
                "bank": bank, "name_key": swaps.get(name_key, name_key),
                "desc_key": swaps.get(desc_key, desc_key),
                "icon": icon.group(0).decode() if icon else ""}))
        # Buttons written from data (engine/hero_ability.py); their card text
        # appended to the base's bank as the hero's own keys.
        from ...engine import hero_ability as HA
        abilities, off = [], []
        for slot, raw in (frame.get("abilities") or {}).items():
            if raw == "none":
                if slot not in HA.CONTROLLERS:
                    raise ContentError(f"hero {hid}: frame.abilities.{slot}: a button is one "
                                       f"of {', '.join(HA.CONTROLLERS)}")
                off.append(str(slot))
                continue
            if not isinstance(raw, dict):
                raise ContentError(f"hero {hid}: frame.abilities.{slot}: a button is a table "
                                   f"or \"none\", not {raw!r}")
            raw = dict(raw)
            card = {k: raw.pop(k) for k in ("name", "description") if k in raw}
            word = HA.slot_word(str(slot))
            keys = {"name": f"Hero_{hid}_Ability_{word}_Name",
                    "description": f"Hero_{hid}_Ability_{word}_Desc"}
            for k, text in card.items():
                bank_pairs[keys[k]] = str(text)
            abilities.append(HA.Ability.parse(str(slot), {
                **raw, "bank": b.text_bank,
                **({"name_key": keys["name"]} if "name" in card else {}),
                **({"desc_key": keys["description"]} if "description" in card else {})}))
        main, fx, skin = HF.build_hero(
            read, scope=f"Hero_{hid}", fx_ref=R.entity_ref(fx_base), common_alias=common_alias,
            mesh=mesh, material=material, slots=slots, talents=talents,
            abilities=abilities, off=off, seed=f"{mod_id}:{hid}")
    except HA.AbilityError as e:
        raise ContentError(f"hero {hid}: {e}") from e
    except HF.FrameError as e:
        raise ContentError(f"hero {hid}: frame: {e}") from e
    out = {H.entity_rel(R.entity_ref(main_ref)): main, H.entity_rel(R.entity_ref(fx_base)): fx}
    for ref in b.family:
        raw = read(ref) or b""
        if ref not in (main_ref, fx_base) and b.alias.guid in raw:
            # A skin of the base (it inherits the hero by alias): the hero's own.
            name = R.entity_ref(ref)
            out[H.entity_rel(name)] = HF.skin_frame(hero_alias, HF.guid(f"Hero_{hid}", name),
                                                    skin, seed=f"{mod_id}:{hid}:{name}")
    # what the lent buttons brought in, as a scratch hero's closure is checked
    _refuse_paid(hid, {m.group(0).decode() for blob in out.values() for m in
                       re.finditer(rb"[ -~]+?\.(?:fbx|png|mat\.ot|entity\.ot|vfx\.ot)", blob)})
    return out


def _preload_index() -> tuple[list[str], dict[str, int]]:
    """Every shipped preload cache, in the order `_borrow_closure` takes them,
    and for each resource a cache line names, the index of the first cache that
    names it. One sweep of ~11k caches, kept on disk: a hero build re-read
    them all for each borrow (~8 s of a cold build, 2026-12-10)."""
    from ...engine import corpus, corpus_cache
    doc = corpus_cache.load_or_build("preload_index", corpus.root(), _preload_sweep,
                                     code=(sys.modules[__name__], RC, corpus))
    return doc["caches"], doc["first"]


def _preload_sweep() -> dict:
    """:func:`_preload_index`, uncached."""
    import itertools

    from ...engine import corpus
    caches: list[str] = []
    first: dict[str, int] = {}
    # Definitions first; then entities, whose caches are the only ones naming
    # some art (a skin's full-resolution material: a herodef lists _LowRes).
    for def_rel in itertools.chain(corpus.rels("Definitions/", ".gen"),
                                   corpus.rels("EntitySettings/", ".gen")):
        rel = RC.cache_path_for(def_rel)
        raw = corpus.read(rel)
        if raw is None:
            continue
        for ln in RC.parse(raw):
            if ln.count("|") == 2:
                first.setdefault(ln.split("|")[1], len(caches))
        caches.append(rel)
    return {"caches": caches, "first": first}


def _preloading_lines(targets: list[str]) -> tuple[list[str], set[str]]:
    """The lines of the first shipped cache listing each of ``targets``, in
    cache order, and the targets some cache lists."""
    from ...engine import corpus
    caches, first = _preload_index()
    found = {t for t in targets if t in first}
    lines: list[str] = []
    for i in sorted({first[t] for t in found}):
        lines.extend(RC.parse(corpus.read(caches[i]) or b""))
    return lines, found


def _borrow_closure(targets: list[str], out_dir: Path, hid: str) -> list[str]:
    """Cache lines for ``targets`` and everything they reach, taken from the
    shipped caches that already preload them (the way `poi` swaps do it)."""
    if not targets:
        return []
    _refuse_paid(hid, targets)
    from .poi import _reachable
    lines, found = _preloading_lines(targets)
    missing = sorted(set(targets) - found)
    if missing:
        raise ContentError(f"{hid}: no shipped preload cache lists "
                           f"{', '.join(map(repr, missing))}, so it cannot be referenced "
                           f"safely (a resource the caches miss is a crash at load)")
    seen, extra = _reachable(targets, lines, out_dir)
    kept = {ln for ln in lines if ln.count("|") == 2 and ln.split("|")[1] in seen}
    # A shader is listed twice in every shipped cache (``X.graph.osl|oCShader2``
    # beside ``X.px.ot|oCShader``); nothing NAMES the .graph.osl, so the reach
    # walk kept only half of each pair (audit 2026-11-16).
    shaders = {ln.split("|")[1].removesuffix(".px.ot") for ln in kept
               if ln.endswith("|oCShader")}
    kept |= {ln for ln in lines if ln.endswith("|oCShader2")
             and ln.split("|")[1].removesuffix(".graph.osl") in shaders}
    # ``extra`` is cooked paths: each as its cache line, as poi does (59 raw
    # paths per hero cache were written as lines no shipped cache has)
    return sorted(kept | {RC.entry_for(c) for c in extra})


def _level_up(v, hid: str) -> str:
    """``frame.level_up``: the effect of the hero's own played on level up (an
    ``fx:<name>`` of its effects, resolved by now, or a shipped .vfx.ot)."""
    if not v:
        return ""
    if not isinstance(v, str) or not v.endswith(".vfx.ot"):
        raise ContentError(f"hero {hid}: frame.level_up is an effect: \"fx:<name>\" of its "
                           "own effects, or a shipped Settings\\...\\<name>.vfx.ot")
    return v


def _table(v, what: str, hid: str) -> dict:
    if v is None:
        return {}
    if not isinstance(v, dict):
        raise ContentError(f"hero {hid}: {what!r} is a table (name = file or {{...}})")
    return v


def _shrunk_glb(glb: bytes, factor: float = 1e-3) -> bytes:
    """``glb`` made invisible: every vertex bound rigidly to ONE joint (the
    one carrying the most weight in the mesh, so it is in the mesh's own bone
    palette; the root often is not) and shrunk by ``factor`` onto that joint's
    rest position. The skeleton is untouched, so every bone the game attaches to (a
    breath's origin at the head) still moves.

    Shrinking toward the model's origin alone is NOT enough on a skinned mesh
    (in game 2026-09-26: the dragon still showed): each vertex follows its own
    bone, so once the bones move the collapsed points scatter back out along
    them. One bone for every vertex keeps it a speck in any pose. 1e-3, not
    0: the cooker drops zero-area triangles; at 1e-4 it dropped 168."""
    import struct

    from ...engine.gltf import read_glb, write_glb
    gltf, raw_bin = read_glb(glb)
    binary = bytearray(raw_bin)

    def view_of(acc: dict, size: int) -> tuple[int, int]:
        v = gltf["bufferViews"][acc["bufferView"]]
        return v.get("byteOffset", 0) + acc.get("byteOffset", 0), v.get("byteStride", size)

    def rest_position(skin: dict, joint: int) -> tuple[float, float, float]:
        """A joint's rest position: the translation of its inverse bind matrix
        inverted (column-major 4x4, affine)."""
        acc = gltf["accessors"][skin["inverseBindMatrices"]]
        at, stride = view_of(acc, 64)
        m = struct.unpack_from("<16f", binary, at + joint * stride)
        r = [[m[0], m[4], m[8]], [m[1], m[5], m[9]], [m[2], m[6], m[10]]]
        t = (m[12], m[13], m[14])
        det = (r[0][0] * (r[1][1] * r[2][2] - r[1][2] * r[2][1])
               - r[0][1] * (r[1][0] * r[2][2] - r[1][2] * r[2][0])
               + r[0][2] * (r[1][0] * r[2][1] - r[1][1] * r[2][0]))
        if abs(det) < 1e-12:
            return (0.0, 0.0, 0.0)
        inv = [[(r[(j + 1) % 3][(i + 1) % 3] * r[(j + 2) % 3][(i + 2) % 3]
                 - r[(j + 1) % 3][(i + 2) % 3] * r[(j + 2) % 3][(i + 1) % 3]) / det
                for j in range(3)] for i in range(3)]
        return tuple(-sum(inv[i][k] * t[k] for k in range(3)) for i in range(3))

    def skin_views(attrs: dict):
        ja = gltf["accessors"][attrs["JOINTS_0"]]
        wa = gltf["accessors"][attrs["WEIGHTS_0"]]
        jfmt = {5121: "<4B", 5123: "<4H"}[ja["componentType"]]
        jat, jstride = view_of(ja, struct.calcsize(jfmt))
        wat, wstride = view_of(wa, 16)
        return ja["count"], jfmt, jat, jstride, wat, wstride

    skin = (gltf.get("skins") or [None])[0]
    prims = [p for m in gltf.get("meshes", []) for p in m.get("primitives", [])]
    anchor, origin = 0, (0.0, 0.0, 0.0)
    if skin and "inverseBindMatrices" in skin:
        load: dict[int, float] = {}
        for prim in prims:
            if "JOINTS_0" in prim["attributes"] and "WEIGHTS_0" in prim["attributes"]:
                count, jfmt, jat, jstride, wat, wstride = skin_views(prim["attributes"])
                for i in range(count):
                    js = struct.unpack_from(jfmt, binary, jat + i * jstride)
                    ws = struct.unpack_from("<4f", binary, wat + i * wstride)
                    for jj, ww in zip(js, ws, strict=True):
                        load[jj] = load.get(jj, 0.0) + ww
        if load:
            anchor = max(load, key=load.get)
        origin = rest_position(skin, anchor)
    for prim in prims:
        attrs = prim["attributes"]
        acc = gltf["accessors"][attrs["POSITION"]]
        at, stride = view_of(acc, 12)
        lo, hi = [1e30] * 3, [-1e30] * 3
        for i in range(acc["count"]):
            v = struct.unpack_from("<3f", binary, at + i * stride)
            w = [origin[k] + v[k] * factor for k in range(3)]
            struct.pack_into("<3f", binary, at + i * stride, *w)
            lo = [min(lo[k], w[k]) for k in range(3)]
            hi = [max(hi[k], w[k]) for k in range(3)]
        if acc["count"]:
            acc["min"], acc["max"] = lo, hi
        if skin and "JOINTS_0" in attrs and "WEIGHTS_0" in attrs:
            count, jfmt, jat, jstride, wat, wstride = skin_views(attrs)
            for i in range(count):
                struct.pack_into(jfmt, binary, jat + i * jstride, anchor, anchor, anchor, anchor)
                struct.pack_into("<4f", binary, wat + i * wstride, 1.0, 0.0, 0.0, 0.0)
    return write_glb(gltf, bytes(binary))


#: The placeholder colour: an effect still showing the base's look is pink.
PLACEHOLDER_TINT = (1.0, 0.0, 1.0)


def _tint(value, hid: str, what: str) -> tuple[float, float, float]:
    """``"#7ad0ff"`` or ``[0.48, 0.82, 1.0]`` -> an (r, g, b) in 0..1."""
    if isinstance(value, str) and re.fullmatch(r"#?[0-9A-Fa-f]{6}", value):
        h = value.lstrip("#")
        return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    if isinstance(value, (list, tuple)) and len(value) in (3, 4) and all(
            isinstance(x, (int, float)) and 0 <= x <= 1 for x in value[:3]):
        return tuple(float(x) for x in value[:3])
    raise ContentError(f"hero {hid}: {what}: tint is \"#RRGGBB\" or [r, g, b] in 0..1")


def _tinted_texture(cooked_raw: bytes, rgb, max_edge: int = 512) -> bytes | None:
    """A recoloured copy of a cooked texture: every pixel becomes ``rgb`` at
    its own brightness, alpha untouched, so an effect keeps its shapes (rings,
    sparks, masks) in the new colour. None when the format cannot be decoded."""
    from ...engine import cooked, icon_decode
    from ...engine import prop_cook as PC
    from ...engine.cooked_schemas.texture import TextureHandler
    try:
        sch = TextureHandler.parse_payload(cooked.parse(cooked_raw).sections[-1].payload)
        px = icon_decode.decode_to_rgba(sch.pixels, sch.width, sch.height, sch.format_name)
    except (ValueError, KeyError, IndexError):
        return None
    px, w, h = icon_decode.resize_to_max(px, sch.width, sch.height, max_edge)
    r, g, b = rgb
    # One lookup table per channel (same float expression as per-pixel), then
    # strided slices: brightness is the per-pixel max of R, G, B.
    lum = bytes(map(max, px[0::4], px[1::4], px[2::4]))
    out = bytearray(len(px))
    for off, c in enumerate((r, g, b)):
        out[off::4] = lum.translate(bytes(int(c * (m / 255) * 255) for m in range(256)))
    out[3::4] = px[3::4]
    return PC.cook_texture(icon_decode.rgba_to_png(bytes(out), w, h))


#: Colour classes inside an effect, by the verified layout of their section
#: (all 6859 in the shipped game, 2026-09-26): u32 class, u32, u8, f32 t0,
#: f32 t1, u32 n, n x {f32 time, f32 r, g, b, a}, then an optional u32 tail.
_RAMP_TAILS = {"oC3dParticleEffectorColorRampSettings": (4,),
               "oC3dTrailEffectorColorRampSettings": (0, 4),
               "oC3dBeamEffectorColorRampSetting": (0, 4)}
#: Material texture slots that hold COLOUR. Masks, noise that distorts, and
#: surface data (MRA, normals) are data a shader reads channel by channel: a
#: recolour would break shapes or lighting, so they are never touched.
_COLOUR_SLOTS = frozenset({"u_texture", "u_Texture_A", "u_Texture_B", "u_ALB", "u_EMI"})
#: Material colour uniforms: lstr name, u32 hash, f32 r, g, b, a, MARK_END.
_COLOUR_UNIFORMS = ("u_color", "u_color_a", "u_color_b", "u_fresnel_color")


def _texture_slots(mat_raw: bytes) -> dict[str, str]:
    """Texture path -> the uniform it is bound to (``u_Texture_Mask``...): a
    material lists ``<uniform>, <root>, <path>``."""
    from ...engine import entity_strings as ES
    ss = [t for _s, _o, t in ES.list_strings(mat_raw)]
    return {t: ss[i - 2] for i, t in enumerate(ss)
            if i >= 2 and t.lower().endswith((".png", ".tga"))}


def _indicator_materials(blobs, put, art: list[str], own: set[str]) -> bool:
    """Each recoloured range-ring material the built files name
    (hero_ability.indicator_material), written and preloaded: a copy of the
    ring's material with its colour uniforms at the ring's colour."""
    import re

    from ...engine import corpus
    from ...engine import hero_ability as HA
    done = set()
    for blob in blobs:
        for m in re.finditer(HA.INDICATOR_MATERIAL_RE, blob):
            name = m.group(0).decode()
            if name in done:
                continue
            done.add(name)
            src = corpus.read(_fx_cooked(HA.INDICATOR_MATERIAL, ".Material.gen"))
            if src is None:
                raise ContentError(f"{HA.INDICATOR_MATERIAL} is not in the game files")
            rgb = [int(m.group(2)[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            put(_fx_cooked(name, ".Material.gen"), _recolour_uniforms(src, rgb))
            art.append(f"FX|{name}|oCMaterial")
            own.add(name)
    return bool(done)


def _recolour_uniforms(mat_raw: bytes, rgb) -> bytes:
    """Recolour a material's colour uniforms to ``rgb`` at their brightness,
    alpha kept. Only a uniform whose value is followed by the section end
    marker (a 4-float colour, as laid out in the shipped materials) is touched."""
    import struct
    out = bytearray(mat_raw)
    for name in _COLOUR_UNIFORMS:
        n = name.encode()
        tag = struct.pack("<I", len(n)) + n
        at = out.find(tag)
        while at != -1:
            v = at + len(tag) + 4
            if out[v + 16:v + 20] == b"\x22\x22\xbb\xaa":
                r0, g0, b0 = struct.unpack_from("<3f", out, v)
                m = max(r0, g0, b0)
                struct.pack_into("<3f", out, v, rgb[0] * m, rgb[1] * m, rgb[2] * m)
            at = out.find(tag, at + 1)
    return bytes(out)


#: A single colour: u32 class, u8, f32 r, g, b, a, u32 (25 bytes).
_COLOUR_CONST = "oC3dParticleEffectorColorConstantSettings"


def _recolour_effect(raw: bytes, rgb) -> tuple[bytes, int]:
    """Recolour an effect's own colour keys (particle, trail and beam colour
    ramps, constant colours) to ``rgb`` at each key's brightness. They are
    what makes fire orange whatever the texture: HDR multipliers (Beowulf's
    are up to ~4.0) on top of it. Alpha is kept. Section 0 is the file's
    class-index table and is never a colour. Returns the bytes and how many
    colour-class sections did not match the layout (left untouched)."""
    import struct

    from ...engine import cooked
    cf = cooked.parse(raw)
    names = [c.name for c in cf.classes]
    ids = {names.index(n): n for n in (*_RAMP_TAILS, _COLOUR_CONST) if n in names}
    skipped = 0

    def paint(p: bytearray, at: int) -> None:
        r0, g0, b0 = struct.unpack_from("<3f", p, at)
        m = max(r0, g0, b0)
        struct.pack_into("<3f", p, at, rgb[0] * m, rgb[1] * m, rgb[2] * m)

    for i, sec in enumerate(cf.sections):
        p = sec.payload
        if i == 0 or len(p) < 4 or struct.unpack_from("<I", p, 0)[0] not in ids:
            continue
        name = ids[struct.unpack_from("<I", p, 0)[0]]
        out = bytearray(p)
        if name == _COLOUR_CONST:
            if len(p) != 25:
                skipped += 1
                continue
            paint(out, 5)
        else:
            n = struct.unpack_from("<I", p, 17)[0] if len(p) >= 21 else -1
            if not (0 <= n < 64 and any(len(p) == 21 + 20 * n + t for t in _RAMP_TAILS[name])):
                skipped += 1
                continue
            for k in range(n):
                paint(out, 21 + 20 * k + 4)
        cf.sections[i] = cooked.Section(payload=bytes(out))
    return cooked.emit(cf), skipped


def _own_effects(b, hid: str, effects: dict, placeholder: bool, put):
    """``(swaps, preload lines, notes)`` giving the hero its own copies of the
    base's own particle effects (``Settings\\Heroes\\<Base>_FX\\*.vfx.ot``).

    An effect file names no path of its own and reaches its look only through
    its materials (``Materials\\X.mat.ot``), which reach textures; so each
    effect is copied under ``<id>_<name>`` in the same folder (a new cooked path
    needs a shipped sibling), its materials likewise, and each texture replaced
    by a copy recoloured by the effect's tint (``effects."<name>"`` or
    ``effects."*"``, else pink under a placeholder, else untouched). Shared
    effects (``Common_FX``, other heroes') are left alone: other heroes play
    them too.
    """
    from ...engine import corpus
    from ...engine import entity_strings as ES
    from ...engine import hero_cook as H

    folder = f"Settings\\Heroes\\{b.stem}_FX\\"
    own = sorted({t for ref in b.family
                  for _s, _o, t in ES.list_strings(corpus.read(H.entity_rel(ref)))
                  if t.startswith(folder) and t.endswith(".vfx.ot")})
    known = {v.rsplit("\\", 1)[-1][:-len(".vfx.ot")] for v in own}
    unknown = sorted(set(effects) - known - {"*"})
    if unknown:
        raise ContentError(f"hero {hid}: 'effects' names effects {b.stem} does not play: "
                           f"{', '.join(map(repr, unknown))}")

    def spec_of(name: str):
        spec = effects.get(name, effects.get("*"))
        if isinstance(spec, dict):
            bad = sorted(set(spec) - {"tint"})
            if bad:
                raise ContentError(f"hero {hid}: effect {name!r}: unsupported field(s) "
                                   f"{bad}; known: ['tint']")
            spec = spec.get("tint")
        if spec is not None:
            return _tint(spec, hid, f"effect {name!r}")
        return PLACEHOLDER_TINT if placeholder else None

    def cooked_path(root: str, ref: str, cls: str) -> str:
        return f"{root}/{ref.replace(chr(92), '/')}.{cls}"

    def roots(raw: bytes) -> dict[str, str]:
        """Every path in a cooked file -> the root written just before it
        (``FX``, ``3D``, ...). Effect textures are not all under FX: Volcanic
        Rage's rocks borrow a level's ``3D`` rock atlas (2026-09-26)."""
        ss = [t for _s, _o, t in ES.list_strings(raw)]
        return {t: ss[i - 1] for i, t in enumerate(ss) if i and "." in t}

    def renamed(ref: str, tag: str) -> str:
        folder_, _, name = ref.rpartition("\\")
        name = f"{hid}_{name}" if tag == "ff00ff" else f"{hid}_{tag}_{name}"
        return f"{folder_}\\{name}" if folder_ else name

    swaps: dict[str, str] = {}
    lines: list[str] = []
    notes: list[str] = []
    done_tex: dict[tuple, str | None] = {}
    done_mat: dict[tuple, str] = {}

    def texture(t: str, root: str, rgb, tag: str) -> str:
        if (t, tag) not in done_tex:
            traw = corpus.read(cooked_path(root, t, "Texture.dxt"))
            blob = _tinted_texture(traw, rgb) if traw else None
            if blob is None:
                notes.append(f"texture {root}\\{t} could not be recoloured; kept as is")
                done_tex[(t, tag)] = None
            else:
                new = renamed(t, tag)
                put(cooked_path(root, new, "Texture.dxt"), blob)
                lines.append(f"{root}|{new}|oCTexture")
                done_tex[(t, tag)] = new
        return done_tex[(t, tag)] or t

    def material(m: str, root: str, rgb, tag: str) -> str:
        if (m, tag) in done_mat:
            return done_mat[(m, tag)]
        mraw = corpus.read(cooked_path(root, m, "Material.gen"))
        if mraw is None:
            notes.append(f"material {root}\\{m} is not in the game files; kept as is")
            done_mat[(m, tag)] = m
            return m
        where = roots(mraw)
        slot = _texture_slots(mraw)
        new_raw, _n = ES.rewrite_strings(
            mraw, lambda s: texture(s, where.get(s, "FX"), rgb, tag)
            if s.lower().endswith((".png", ".tga")) and slot.get(s) in _COLOUR_SLOTS else s)
        new_raw = _recolour_uniforms(new_raw, rgb)
        new_m = renamed(m, tag)
        put(cooked_path(root, new_m, "Material.gen"), new_raw)
        lines.append(f"{root}|{new_m}|oCMaterial")
        done_mat[(m, tag)] = new_m
        return new_m

    for vfx in own:
        rgb = spec_of(vfx.rsplit("\\", 1)[-1][:-len(".vfx.ot")])
        if rgb is None:
            continue
        raw = corpus.read(cooked_path("FX", vfx, "ScheduledVfxSettings.gen"))
        if raw is None:
            notes.append(f"effect {vfx} is not in the game files; left as the base's")
            continue
        tag = "".join(f"{int(x * 255):02x}" for x in rgb)
        where = roots(raw)
        new_raw, _n = ES.rewrite_strings(
            raw, lambda s, rgb=rgb, tag=tag, where=where: material(s, where.get(s, "FX"), rgb, tag)
            if s.endswith(".mat.ot") else s)
        new_raw, skipped = _recolour_effect(new_raw, rgb)
        if skipped:
            notes.append(f"effect {vfx}: {skipped} colour section(s) of an unknown "
                         f"layout kept as is")
        new_vfx = f"{vfx.rsplit(chr(92), 1)[0]}\\{hid}_{vfx.rsplit(chr(92), 1)[1]}"
        put(cooked_path("FX", new_vfx, "ScheduledVfxSettings.gen"), new_raw)
        lines.append(f"FX|{new_vfx}|oCScheduledVfxSettings")
        swaps[vfx] = new_vfx
    return swaps, lines, notes


def _memoir_keys(herodef: bytes) -> list[tuple[str, str, str]]:
    """``(bank, title key, text key)`` for each story page of a herodef, in
    page order (``Beowulf_Memoir1_Title`` ... in ``Hero_<X>_Memoirs~GAM.xls``)."""
    from ...engine import entity_strings as ES
    ss = [t for _s, _o, t in ES.list_strings(herodef)]
    pages: dict[int, dict] = {}
    for i, t in enumerate(ss):
        m = re.fullmatch(r".+_Memoir(\d+)_(Title|Desc)", t)
        if m and i and ss[i - 1].endswith("Memoirs~GAM.xls"):
            pages.setdefault(int(m.group(1)), {"bank": ss[i - 1]})[m.group(2)] = t
    return [(p["bank"], p.get("Title", ""), p.get("Desc", ""))
            for _n, p in sorted(pages.items()) if p.get("Title") and p.get("Desc")]


def _placeholder_ref(ref: str, hid: str) -> str:
    """``Heroes\\Beowulf\\Skill Dash Attack.png`` ->
    ``Heroes\\Beowulf\\<id>_Skill Dash Attack.png`` (same folder: a new cooked
    path needs a shipped sibling)."""
    folder, name = ref.rsplit("\\", 1)
    return f"{folder}\\{hid}_{name}"


def _portrait_ref(ref: str, hid: str) -> str:
    """``BookMenu\\Heroes\\UI_HeroPortrait_Piper_Active.png`` ->
    ``BookMenu\\Heroes\\UI_HeroPortrait_<id>_Active.png`` (same folder: a new
    cooked path needs a shipped sibling)."""
    folder, name = ref.rsplit("\\", 1)
    stem, ext = name.rsplit(".", 1)
    parts = stem.split("_")
    # UI_HeroPortrait_<Hero>_<State> / Portrait_<Hero>_01
    i = 2 if stem.startswith("UI_HeroPortrait_") else 1
    parts[i] = hid
    return f"{folder}\\{'_'.join(parts)}.{ext}"
