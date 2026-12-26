"""Map (biome) content builder: clone a shipped mapdef and point a chapter at it.

A map clone is a REMIX of a shipped chapter: it keeps the base's terrain,
scenery and navmesh, and gets its own root and tile-generation levels so that
it generates from ITS OWN tile pool (the mapdef's), not the base's.
It cannot author a new terrain (that stays the hard wall, see
docs/_re/kinds/maps-chapters.md).

Fields:
    ``base``     (str, required)  a shipped map: ``Dark_Hills``, ``Storm_Island``,
                                  ``Avalon`` or ``Baba_Yaga``.
    ``tribe``    (str, optional)  repoint the mapdef's ``tribe_ref``, e.g. ``Gnolls``.
                                  The tribe must ship a resource cache; its whole
                                  preload closure is merged into the map's.
                                  ⚠ NO VISIBLE EFFECT observed: a Dark Hills clone
                                  with ``Knights`` played in chapter 1 showed no
                                  knights (2026-09-19). Camp enemies come from
                                  the camp/tile data, not this field.
    ``chapter``  (int, optional)  make chapter object N of ``All_Chapters`` play
                                  this map (0 Dark Hills, 1 Storm Island,
                                  2 Avalon, 3 Baba Yaga). Without it the map is
                                  emitted and registered but nothing plays it.
    ``pool``     (table, optional) ``{ add = [...], remove = [...] }`` — tiles
                                  the clone may draw, edited on the CLONE's own
                                  pool (the base map is untouched). A tile is
                                  ``"<Name>"`` (looked up in the base's biome
                                  first) or ``"<Biome>/<Name>"``, e.g.
                                  ``"Avalon/6x6_Fountain_01"``, or
                                  ``"@<poi id>"``: a ``poi`` block of this mod,
                                  above this one, with ``chapters = []`` (its
                                  own copy of a tile, e.g. a cleared start
                                  tile). An added tile
                                  brings its whole resource cache along; every
                                  recipe kind with a count must keep at least
                                  one pool tile carrying its flag.
    ``place``    (table, optional) hand-placed tiles: ``{ "<slot>" =
                                  "<Biome>/<Tile>" }``. ``<slot>`` is a shipped
                                  slot id or ``new<N>``, the N-th entry of
                                  ``tilegen.add_slots``. The tile lands on
                                  exactly that slot in every run (see
                                  `_place_tiles`).
    ``place_links`` (str, optional) which of a placed tile's own constraints
                                  its copy keeps: ``"all"`` (default),
                                  ``"underground"`` (only the off-map rooms an
                                  entrance pulls in) or ``"none"``. A pinned
                                  Start still asks for a Story tile and a pig
                                  house for 15 material tiles, and those land on
                                  the map; a showcase of pins wants only the pins.
    ``terrain``  (array, optional) brush strokes painted onto the clone's own
                                  terrain: ``[{ op = "raise", x, z, radius,
                                  amount, falloff, layer }]`` — see
                                  `rsmm.engine.terrain.apply_strokes`. Mesh,
                                  collision and navmesh follow at load.
    ``blank``    (true or ``{ height = <m> }``, optional) start from an EMPTY
                                  map instead of the base's landscape: the
                                  ground flat at ``height`` metres (default 0;
                                  the shipped chapters build in 4 m terraces),
                                  no water, ``LD Block`` cleared, and every
                                  scenery object, ramp stamp, invisible wall
                                  and collision volume of the base sunk under
                                  the map (`level_placements.sink_all`) on
                                  levels of the clone's own. The chapter's
                                  fixed enemy camps are sunk too; other
                                  gameplay objects (day/night manager,
                                  teleporters, boss spawner) that stood on
                                  the old ground are re-seated on the new one. The
                                  recipe's slots stay (a run needs its start
                                  and boss) and sit on the flat ground;
                                  ``terrain`` strokes paint on top of it.
                                  ⚠ Unplaytested.
    ``objects``  (array, optional) things to stand on the map, in a scenery
                                  level of the clone's own (the base chapter
                                  never sees them): ``[[content.objects]]``
                                  with ``pos = [x, y, z]``, ``yaw`` (degrees)
                                  or ``quat = [x, y, z, w]`` (any rotation),
                                  ``scale`` (one number or ``[x, y, z]``)
                                  and EITHER ``entity`` (a shipped
                                  prop, e.g.
                                  ``"DarkHills\\SceneryObjects_DarkHills\\Rock_A.entity.ot"``)
                                  OR ``model`` (a ``.glb`` in the mod, metres,
                                  Y up, drawn exactly as authored) with an
                                  optional ``texture`` (a ``.png`` in the mod)
                                  and ``collision`` (boxes, as the ``poi``
                                  kind's; without them a model is walked
                                  through). Each distinct model becomes one
                                  prop entity of the mod's own, cloned from a
                                  plain ruin block. OR ``collider = true``
                                  with ``collision``: an invisible wall or
                                  walkable floor (boxes only, cloned from the
                                  collision-only ``Pontoon_8x7``). An enemy
                                  camp the base map places (its Gameplay
                                  level's ``*_Enemy_Camp_Wandering``) can be
                                  placed too: the base map's cache preloads
                                  it. ⚠ Unplaytested.
    ``scenery``  (table, optional) moves and removes of the base's own
                                  objects, ``{ "<level decoded path>" = { moves,
                                  removes } }`` as the ``scenery`` kind takes
                                  them, applied to the CLONE's copy of that
                                  level, so the base chapter is untouched.
    ``tilegen``  (table, optional) the clone's generation recipe, same
                                  vocabulary as the ``tilegen`` kind (``kinds``,
                                  ``quotas``, ``slots``, ``fill``) but applied
                                  to the clone's own tile-generation level, so
                                  the base chapter keeps its vanilla recipe.

Emits the clone ``Definitions/Maps/<id>.mapdef.ot...gen`` and its own
``<id>.mapdef.UsedRscCache.ot`` (a mapdef whose name has no cache preloads none
of its tiles, so nothing is placed). With ``chapter``, also overrides
``All_Chapters`` in place (the proven route for game-mode edits) and adds the
clone to its cache. ``rsmm apply`` merges every mod's All_Chapters record by
record (`content_merge.merge_game_mode`), so maps on different chapters and a
``game_mode`` reorder all survive; two mods on the SAME chapter: the later wins.

PROVEN IN GAME 2026-09-19: chapter 0 took the resref branch and resolved to the
clone (a fifth oCDtMapDefinition, not the vanilla pointer), and the run started
in it. ⚠ The TILE POOL still comes from the base: generation follows the reused
tile-generation level's own backref to the ORIGINAL mapdef (a POI added to the
vanilla pool still appeared). So a clone now carries its own
tilegen level with that backref repointed (``_clone_levels``). PROVEN IN GAME
2026-09-24: with runestone-shrine in the vanilla Dark Hills pool, the clone
chapter generated 140 tiles and none of them the shrine (was 6).
"""
from __future__ import annotations

import json
import math
import re
import struct
from dataclasses import dataclass
from pathlib import Path

from ...engine import corpus
from ...engine import enemy_pools as EP
from ...engine import level_placements as LP
from ...engine import map_cook as MC
from ...engine import map_editor as ME
from ...engine import map_pool as MP
from ...engine import prop_cook as PC
from ...engine import rsc_cache as RC
from ...engine import scenery_edit as SE
from ...engine import terrain as TR
from ...engine import tile_cook as TC
from ...engine import tilegen as TG
from ..content import ContentDef, ContentError, SchemaNotMined, written_this_run

_ID_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*$")

#: Shipped maps by the name a mod uses, in versiondef (= biome index) order.
BASES: dict[str, str] = {
    "Dark_Hills": "Dark_Hills_LiveOps_Update5",
    "Storm_Island": "Storm_Island_LiveOps_Update5",
    "Avalon": "Avalon_LiveOps_Update5",
    "Baba_Yaga": "Baba_Yaga_Map_Update3",
}

_MAPS = "Definitions/Maps"
_MODE_STEM = "All_Chapters"
_MODE_REL = f"Definitions/GameModes/{_MODE_STEM}{MC.MODE_GEN_SUFFIX}"
_MODE_CLASS = "GameModeDefaultDefinition"


def _read(rel: str, what: str) -> bytes:
    blob = EP.corpus_read(rel)
    if blob is None:
        raise SchemaNotMined(
            f"map: {what} ({rel}) is not in the corpus or the game install.")
    return blob


def _map_line(stem: str) -> str:
    return f"Definitions|Maps\\{stem}.mapdef.ot|{MC.MAP_CLASS}"


def _level_line(ref: str) -> str:
    return f"Ot|{ref}|oCGameStream"


_TILES = "Definitions/Tiles"
_TILE_SUFFIX = ".tiledef.ot.DtTileDefinition.gen"


def _tile_rel(pool_path: str) -> str:
    """``Tiles\\Avalon\\X.tiledef.ot`` -> its decoded cooked path."""
    stem = pool_path.replace("\\", "/").removesuffix(".tiledef.ot")
    return f"Definitions/{stem}{_TILE_SUFFIX}"


def _resolve_tile(map_id: str, name, biome: str) -> str:
    """A mod's tile name -> the pool path. Names repeat across biomes
    (``3x3_Crystal_01`` ships three times), so a bare name means the base's
    biome first and anywhere else only when that is unambiguous."""
    if not isinstance(name, str) or not name:
        raise ContentError(f"map {map_id}: pool tiles are names, got {name!r}")
    if "/" in name:
        where, stem = name.split("/", 1)
        cands = [f"{_TILES}/{where}/{stem}{_TILE_SUFFIX}"]
    else:
        cands = [f"{_TILES}/{biome}/{name}{_TILE_SUFFIX}"]
        if not corpus.exists(cands[0]):
            cands = [r for r in corpus.rels(f"{_TILES}/", _TILE_SUFFIX)
                     if r.rsplit("/", 1)[-1] == f"{name}{_TILE_SUFFIX}"]
    cands = [c for c in cands if corpus.exists(c)]
    if len(cands) != 1:
        raise ContentError(
            f"map {map_id}: pool tile {name!r} "
            + ("is not a shipped tile" if not cands else
               "ships in several biomes; write it as <Biome>/<Name>"))
    rel = cands[0][len(_TILES) + 1:-len(_TILE_SUFFIX)]
    return "Tiles\\" + rel.replace("/", "\\") + ".tiledef.ot"


def _own_tiles(map_id: str, mod_id: str, names, out_dir: Path) -> dict[str, Path]:
    """``"@<poi id>"`` pool entries -> ``{pool path: emitted tiledef}``: a ``poi``
    of this mod, listed before the map, whose tile this run emitted (a poi with
    ``chapters = []`` is a tile for this mod's own maps)."""
    out: dict[str, Path] = {}
    for name in names:
        if not (isinstance(name, str) and name.startswith("@")):
            continue
        stem = f"{mod_id}_{name[1:]}".replace("-", "_")
        found = [f for f in sorted((out_dir / _TILES).glob(f"*/{stem}{_TILE_SUFFIX}"))
                 if written_this_run(f)]
        if len(found) != 1:
            raise ContentError(
                f"map {map_id}: pool tile {name!r} names a poi of this mod, and no "
                f"poi {name[1:]!r} emitted a tile before this map. List the poi "
                f"block above the map block.")
        biome = found[0].parent.name
        out[f"Tiles\\{biome}\\{stem}.tiledef.ot"] = found[0]
    return out


def _own_ref(poi_id: str, own: dict[str, Path] | None) -> str:
    """The pool path `_own_tiles` resolved for ``"@<poi_id>"``."""
    for ref in own or {}:
        if ref.endswith(f"_{poi_id.replace('-', '_')}.tiledef.ot"):
            return ref
    raise ContentError(f"pool tile '@{poi_id}': not resolved")  # _own_tiles ran first


def _tile_flags(pool_path: str, own: dict[str, Path] | None = None) -> list[str]:
    if own and pool_path in own:
        try:
            return list(TC.read(own[pool_path].read_bytes()).kinds)
        except (TC.TileCookError, ValueError):
            return []
    data = corpus.read(_tile_rel(pool_path))
    try:
        return list(TC.read(data).kinds) if data else []
    except (TC.TileCookError, ValueError):
        return []


def _edit_pool(map_id: str, pool: list[str], edit, biome: str,
               recipe: TG.TileGen | None, placed_flags: set[str] = frozenset(),
               own: dict[str, Path] | None = None
               ) -> tuple[list[str], list[str], list[str]]:
    """``(new pool, added, removed)``. Fails closed when the edit would leave a
    kind the recipe still counts with no tile to place: the kind pass loops
    until its count is met, and nobody has seen what it does with nothing."""
    if not isinstance(edit, dict) or set(edit) - {"add", "remove"}:
        raise ContentError(f"map {map_id}: 'pool' is {{ add = [...], remove = [...] }}")
    lists = {}
    for key in ("add", "remove"):
        v = edit.get(key, [])
        if not isinstance(v, list):
            raise ContentError(f"map {map_id}: pool.{key} must be a list of tile names")
        if key == "remove" and any(isinstance(n, str) and n.startswith("@") for n in v):
            raise ContentError(f"map {map_id}: pool.remove takes shipped tiles, not '@' ones")
        lists[key] = [_own_ref(n[1:], own) if isinstance(n, str) and n.startswith("@")
                      else _resolve_tile(map_id, n, biome) for n in v]
    removed = lists["remove"]
    missing = [p for p in removed if p not in pool]
    if missing:
        raise ContentError(f"map {map_id}: cannot remove {', '.join(missing)}: "
                           f"not in the base map's pool")
    added = [p for p in dict.fromkeys(lists["add"]) if p not in pool]
    if not added and not removed:
        raise ContentError(f"map {map_id}: the pool edit changes nothing")
    new = [p for p in pool if p not in removed] + added
    if not new:
        raise ContentError(f"map {map_id}: the pool would be empty")
    if recipe is not None and removed:
        have = {f for p in new for f in _tile_flags(p, own)} | placed_flags
        bare = [k.name for k in recipe.kinds.values() if k.count and k.name not in have]
        if bare:
            raise ContentError(f"map {map_id}: after the removals no pool tile carries "
                               f"{', '.join(sorted(bare))}, which the recipe still places")
    return new, added, removed


@dataclass
class _Placed:
    src_rel: str      # the shipped tiledef it copies
    rel: str          # the copy's decoded cooked path
    pool_path: str    # the copy's pool entry
    flag: str         # the flag only the copy carries


def _place_tiles(map_id: str, recipe: TG.TileGen, place, before: set[int],
                 biome: str) -> list[_Placed]:
    """Pin each placed tile to one slot, by data alone.

    The generator never places a NAMED tile; it places a kind, and a kind
    matches pool tiles by flag. So each placement gets a flag no shipped tile
    carries, on a copy of the tile (its own flags kept, so quotas and other
    tiles' constraints still count it), and a kind of its own: count 1,
    allowed by that slot's mask and forced on in every scenario (compatibility
    1), allowed nowhere else. Every other kind and every footprint group's fill
    EXCLUDES the flag, so neither the kind pass nor the fill pass can put the
    copy anywhere else.
    """
    if not isinstance(place, dict) or not place:
        raise ContentError(f"map {map_id}: 'place' is {{ \"<slot>\" = \"<Biome>/<Tile>\" }}")
    new_ids = sorted(set(recipe.slots) - before)
    groups = {i: n for n, sid in zip(recipe.size_names, recipe.spawner.size_ids, strict=True)
              for i in recipe.sizes[sid].slots}
    out: list[_Placed] = []
    taken: set[int] = set()
    for n, (ref, tile) in enumerate(place.items(), 1):
        ref = str(ref)
        if ref.startswith("new") and ref[3:].isdigit() and int(ref[3:]) < len(new_ids):
            sid = new_ids[int(ref[3:])]
        elif ref.isdigit() and int(ref) in recipe.slots and int(ref) in before:
            sid = int(ref)
        else:
            raise ContentError(f"map {map_id}: place: no slot {ref!r} (a shipped id, or "
                               f"new0..new{max(len(new_ids) - 1, 0)} for added slots)")
        if sid in taken:
            raise ContentError(f"map {map_id}: place: slot {ref} is placed twice")
        taken.add(sid)
        if sid not in groups:
            raise ContentError(f"map {map_id}: place: slot {ref} is a whole-map slot")
        pool_path = _resolve_tile(map_id, tile, biome)
        src_rel = _tile_rel(pool_path)
        td = TC.read(corpus.read(src_rel))
        if f"{td.width}x{td.height}" != groups[sid]:
            raise ContentError(f"map {map_id}: place: {tile} is {td.width}x{td.height}, "
                               f"slot {ref} is a {groups[sid]} slot")
        flag = f"RSMM_{map_id}_P{n}"
        TG.add_kind(recipe, flag, count=1, footprints={groups[sid]: True})
        k = len(recipe.kind_names) - 1
        s = recipe.slots[sid]
        s.kinds = [0] * k + [1]
        s.compat = [[2] * k + [1] for _ in s.compat]
        for kid in recipe.spawner.kind_ids[:-1]:
            recipe.kinds[kid].filter.excluded.append(flag)
        for gid in recipe.spawner.size_ids:
            recipe.sizes[gid].filter.excluded.append(flag)
        where, stem = pool_path.split("\\")[1], pool_path.split("\\")[2].removesuffix(".tiledef.ot")
        name = f"{map_id}_P{n}_{stem}"
        out.append(_Placed(src_rel=src_rel, rel=f"{_TILES}/{where}/{name}{_TILE_SUFFIX}",
                           pool_path=f"Tiles\\{where}\\{name}.tiledef.ot", flag=flag))
    # Placed kinds come after every shipped one, so the shipped kinds still
    # place in their own order and the pinned slots are simply theirs.
    return out


#: ``place_links`` value -> which constraint blocks a placed copy keeps.
PLACE_LINKS = ("all", "underground", "none")


def _place_links(map_id: str, value):
    """A filter over a tile's constraint blocks (hex) for ``place_links``."""
    if value not in PLACE_LINKS:
        raise ContentError(f"map {map_id}: place_links is one of {', '.join(PLACE_LINKS)}")
    if value == "all":
        return lambda hx: True
    if value == "none":
        return lambda hx: False
    return lambda hx: TC.parse_constraint(bytes.fromhex(hx)).flag == 1


def _copy_cache(src_cache: bytes, p: _Placed) -> set[str]:
    """A placed copy's cache: the original's closure, its own line instead of
    the original's (which is not in the pool and needs no preload)."""
    return (set(RC.parse(src_cache)) - {RC.entry_for(p.src_rel)}) | {RC.entry_for(p.rel)}


#: A scenery or collision sublevel a blank map empties, by the part of its
#: stem it keeps in the clone's name (``Map_Dark_Hills_Scenery_NorthEast`` ->
#: ``Scenery_NorthEast``). The scenery PARENT (``..._Scenery``) is cloned anyway.
_EMPTIED = re.compile(r"_((?:Scenery_.+)|Collisions)$")
_GAMEPLAY = re.compile(r"_(Gameplay(?:_.+)?)$")
#: How close (metres) to the old ground a gameplay object must stand to be
#: re-seated on the new ground; anything else is left where it was.
_ON_GROUND = 1.0


def _stem(ref: str) -> str:
    return ref.rsplit("\\", 1)[-1].removesuffix(".level.ot")


def _blank_height(map_id: str, blank) -> float | None:
    if blank is None or blank is False:
        return None
    if blank is True:
        return 0.0
    if isinstance(blank, dict) and set(blank) <= {"height"}:
        h = blank.get("height", 0.0)
        if isinstance(h, (int, float)) and not isinstance(h, bool) and math.isfinite(h):
            return float(h)
    raise ContentError(f"map {map_id}: 'blank' is true or {{ height = <metres> }}")


#: Layers a blank map zeroes: no water (0 = the box floor) and nothing marked
#: blocked. Each may be missing from a terrain; Storm Island and Avalon carry
#: water twice (`terrain.fill`).
_BLANK_ZERO = ("Base Water Height", "LD Block")


def _unpaint(level: bytes) -> bytes:
    """No painted surfaces (every surface layer 0 = the base material, which
    also leaves the terrain's grass and pebble scatter nothing to spawn on) and
    a white vertex colour (a plain multiply). Height-like layers are left to
    `_blank_ground` / `_BLANK_ZERO`."""
    t = TR.read(level)
    names = [n for n, ly in t.layers.items() if n not in TR.METRE_LAYERS
             and n not in _BLANK_ZERO and ly.kind in ("float", "rgba")]
    t = TR.read(level, set(names))
    for ly in t.layers.values():
        if ly.kind == "rgba":
            ly.cells = b"\xff" * len(ly.cells)
        else:
            for i in range(len(ly.cells)):
                ly.cells[i] = 0.0
    return TR.write(level, t) if t.layers else level


def _blank_ground(map_id: str, t: TR.Terrain, height: float) -> None:
    """Flat ground at `height`."""
    lo, hi = t.box_min[1], t.box_max[1]
    if not lo < height < hi:
        raise ContentError(f"map {map_id}: blank height {height:g} m is outside the "
                           f"terrain's {lo:g}..{hi:g} m")
    cells = t.layers[TR.HEIGHT].cells
    v = (height - lo) / (hi - lo)
    for i in range(len(cells)):
        cells[i] = v


#: The chapter's fixed enemy camps (Gameplay level, 61-105 per chapter): a
#: blank map has none. The day/night manager, teleporters and the boss
#: spawner in the same level stay.
_ENEMY_CAMP = re.compile(r"_Enemy_Camp[^\\]*\.entity\.ot$", re.I)


def _reseat(raw: bytes, old: TR.Terrain, new: TR.Terrain,
            sink: re.Pattern | None = None) -> bytes | None:
    """`raw` with every object that stood on `old` ground standing on `new`,
    and every object whose entity matches `sink` sunk under the map."""
    moves = {}
    for oid, pl in LP.objects(raw):
        x, y, z = pl.pos
        if sink is not None and sink.search(pl.ref):
            moves[oid] = ((x, y - SE.SINK, z), pl.quat, pl.scale)
            continue
        if abs(y - old.height_at(x, z)) <= _ON_GROUND:
            ny = new.height_at(x, z)
            if abs(ny - y) > 0.01:
                moves[oid] = ((x, ny, z), pl.quat, pl.scale)
    return LP.set_transforms(raw, moves) if moves else None


#: The prop a mod's own model is cloned from: a plain, static, one-mesh,
#: one-material ruin block (the `poi` kind's proven donor).
_MODEL_DONOR = "DarkHills\\SceneryObjects_DarkHills\\Wall_Ruins_Block_Small_A.entity.ot"
_MODEL_MATERIAL = "Scenery\\DarkHills\\M_Walls_Ruins.mat.ot"
_OBJECT_KEYS = {"entity", "model", "collider", "texture", "collision", "pos", "yaw", "quat",
                "scale", "name", "camp", "light", "prefab"}
#: A light prop's tunable numbers (``light = {radius, intensity}``): value
#: components on the entity, or the ancestor, that carries its omni light.
#: ``intensity`` is the omni light's intensity factor (the point light ships
#: 6, lanterns 10 .. 40), spelled two ways in the game data.
_LIGHT_VALUES = {"radius": ("Omni Light Radius",),
                 "intensity": ("Omni Light Intensity Factor Value",
                               "Omni Light Itensity Factor Value")}
#: An enemy camp's spawn settings (``camp = {difficulty, power}``): the
#: component that rolls its group, and the difficulty definitions it can name.
_CAMP_SELECTOR = "Enemy camp entity selector to spawn"
CAMP_DIFFICULTIES = ("Very_Easy", "Easy", "Medium", "Advanced", "Hard", "Very_Hard")
#: What a collider (`collider = true`: collision boxes, nothing drawn) is
#: cloned from: a shipped collision-only entity.
_COLLIDER_DONOR = "DarkHills\\Objects_DarkHills\\Pontoon_8x7.entity.ot"
_MAX_OBJECTS = 4000


@dataclass
class _Object:
    ref: str                                   # the placed entity
    pos: tuple[float, float, float]
    quat: tuple[float, float, float, float]
    scale: tuple[float, float, float]


def _objects(map_id: str, objects, out_dir: Path, written: list[Path],
             base_cache: list[str] = ()) -> tuple[list[_Object], set[str]]:
    """Validate `objects`, emit an entity per distinct own model, and return
    the placements plus the cache lines everything placed reaches."""
    from . import poi as P

    if not isinstance(objects, list) or len(objects) > _MAX_OBJECTS:
        raise ContentError(f"map {map_id}: 'objects' is a list of at most "
                           f"{_MAX_OBJECTS} tables")
    out: list[_Object] = []
    seeds: set[str] = set()
    borrow: set[str] = set()
    own: dict[str, str] = {}                   # model key -> entity ref
    camp_lines: list[str] = []                 # difficulty definitions a camp names
    for n, o in enumerate(objects):
        what = f"map {map_id}: objects[{n}]"
        if not isinstance(o, dict) or set(o) - _OBJECT_KEYS:
            raise ContentError(f"{what}: keys are {sorted(_OBJECT_KEYS)}")
        if [k in o for k in ("entity", "model", "collider")].count(True) != 1:
            raise ContentError(f"{what}: give exactly one of 'entity', 'model' or 'collider'")
        if "collider" in o and (o["collider"] is not True or not o.get("collision")
                                or "texture" in o):
            raise ContentError(f"{what}: a collider is `collider = true` with a non-empty "
                               "'collision' list (and no texture)")
        if "yaw" in o and "quat" in o:
            raise ContentError(f"{what}: give 'yaw' or 'quat', not both")
        try:
            pos = tuple(float(v) for v in o["pos"])
            yaw = math.radians(float(o.get("yaw", 0.0)))
            quat = (tuple(float(v) for v in o["quat"]) if "quat" in o
                    else (0.0, math.sin(yaw / 2), 0.0, math.cos(yaw / 2)))
            sc = o.get("scale", 1.0)
            scale = ((float(sc),) * 3 if isinstance(sc, (int, float))
                     else tuple(float(v) for v in sc))
        except (KeyError, TypeError, ValueError):
            raise ContentError(f"{what}: pos = [x, y, z], yaw a number, quat = [x, y, z, w], "
                               "scale a number or [x, y, z]") from None
        norm = math.sqrt(sum(v * v for v in quat)) if len(quat) == 4 else 0.0
        finite = all(math.isfinite(v) for v in (*pos, yaw, *scale, norm))
        if len(pos) != 3 or len(scale) != 3 or not finite or norm < 1e-6 \
                or not all(0.01 <= k <= 100 for k in scale):
            raise ContentError(f"{what}: pos = [x, y, z], quat a rotation, scale 0.01..100")
        quat = tuple(v / norm for v in quat)
        # The map editor's link to the prefab this object was placed from
        # (`prefab = {name, instance}`): editor bookkeeping, never cooked.
        pf = o.get("prefab")
        if pf is not None and not (isinstance(pf, dict) and isinstance(pf.get("name"), str)
                                   and isinstance(pf.get("instance"), int)
                                   and not isinstance(pf.get("instance"), bool)):
            raise ContentError(f"{what}: prefab = {{name = \"...\", instance = <int>}}")
        if ("camp" in o or "light" in o) and "entity" not in o:
            raise ContentError(f"{what}: 'camp' / 'light' settings go on a shipped 'entity'")
        if "entity" in o:
            ref = str(o["entity"])
            if not ref.endswith(".entity.ot") or not corpus.exists(PC.entity_cooked_path(ref)):
                raise ContentError(f"{what}: {ref!r} is not a shipped entity")
            if any(k in o for k in ("texture", "collision")):
                raise ContentError(f"{what}: texture and collision belong to a 'model'")
            borrow.add(ref)
            if o.get("light"):
                key = json.dumps(["light", ref, o["light"]], sort_keys=True)
                if key not in own:
                    own[key] = _own_light(map_id, len(own), ref, o["light"], what, out_dir, written)
                ref = own[key]
            elif o.get("camp"):
                key = json.dumps(["camp", ref, o["camp"]], sort_keys=True)
                if key not in own:
                    own[key], lines_extra = _own_camp(map_id, len(own), ref, o["camp"], what,
                                                      out_dir, written)
                    camp_lines.extend(lines_extra)
                ref = own[key]
        elif "collider" in o:
            key = json.dumps(["collider", o["collision"]], sort_keys=True)
            ref = own.get(key)
            if ref is None:
                ref = own[key] = _own_collider(map_id, len(own), o, what, out_dir, written)
        else:
            key = json.dumps([o["model"], o.get("texture"), o.get("collision")], sort_keys=True)
            ref = own.get(key)
            if ref is None:
                ref = own[key] = _own_prop(map_id, len(own), o, what, out_dir, written)
            borrow.add(_MODEL_DONOR)
        seeds.add(ref)
        out.append(_Object(ref, pos, quat, scale))
    if not out:
        return out, set()
    # Index lines for the walk: the caches of tiles that already place each
    # shipped entity (or the donor), plus this mod's own files.
    by_entity = P._tile_cache_by_placed_entity()
    # The base map's own cache preloads what its levels place (the Gameplay
    # level's wandering enemy camps, which no tile places); the clone keeps it.
    lines: list[str] = list(base_cache)
    in_base = {ln.split("|")[1] for ln in base_cache if ln.count("|") == 2}
    for ent in sorted(borrow):
        cache = by_entity.get(ent)
        blob = corpus.read(cache) if cache else None
        if blob is None:
            if ent in in_base:
                continue
            raise ContentError(f"map {map_id}: no shipped tile places {ent}, so its "
                               f"preload closure is unknown; pick a prop a tile uses")
        lines += RC.parse(blob)
    lines += [RC.entry_for(p.relative_to(out_dir).as_posix()) for p in written
              if p.relative_to(out_dir).as_posix().startswith(("EntitySettings/", "3D/"))]
    index = {ln.split("|")[1]: ln for ln in lines if ln.count("|") == 2}
    seen, extra = P._reachable(sorted(seeds), lines, out_dir)
    missing = sorted(seeds - seen - {r for r in seeds if PC.entity_cooked_path(r) in extra})
    if missing:
        raise ContentError(f"map {map_id}: cannot preload {missing}")
    return out, ({index[p] for p in seen if p in index} | {RC.entry_for(c) for c in extra}
                 | set(camp_lines))


def _own_prop(map_id: str, k: int, o: dict, what: str, out_dir: Path,
              written: list[Path]) -> str:
    """Cook one model (+ texture, + collision) into a prop entity of the mod's."""
    from ...engine import collision_volumes as CV
    from ...engine import entity_strings as ES
    from . import poi as P

    def write(decoded: str, data: bytes) -> None:
        dest = out_dir / Path(*decoded.split("/"))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        written.append(dest)

    tag = f"{map_id}_Obj{k}"
    donor_ent = _read(PC.entity_cooked_path(_MODEL_DONOR), "the model donor prop")
    donor_meshes = sorted(s for _sec, _off, s in ES.list_strings(donor_ent)
                          if s.lower().endswith(".fbx"))
    src = P._mod_source(out_dir, o["model"], map_id, f"{what}.model")
    mesh_ref = f"{P._asset_dir(donor_meshes[0])}/{tag}.fbx".replace("/", "\\")
    write(PC.art_cooked_path(mesh_ref),
          PC.cook_model(src.read_bytes(), P._donor_geometry(donor_meshes[0], map_id),
                        # Exactly as authored, bound whole to the donor's one bone
                        # (a scenery prop never bends; nearest-vertex weights would
                        # only warn about a pose it does not have).
                        transform={"fit": "rig", "skin": "rigid"}))
    swaps = dict.fromkeys(donor_meshes, mesh_ref)
    if o.get("texture"):
        mat = _read(PC.art_cooked_path(_MODEL_MATERIAL), "the model donor material")
        alb = [r for r in P._material_refs(mat) if r.lower().rsplit(".", 1)[0].endswith("_alb")]
        if len(alb) != 1:
            raise ContentError(f"map {map_id}: the donor material has {len(alb)} albedo maps")
        art = P._asset_dir(_MODEL_MATERIAL)
        tex_ref = f"{art}/T_{tag}_ALB.tga".replace("/", "\\")
        tsrc = P._mod_source(out_dir, o["texture"], map_id, f"{what}.texture")
        write(PC.art_cooked_path(tex_ref), PC.cook_texture(tsrc.read_bytes()))
        mat_ref = f"{art}/M_{tag}.mat.ot".replace("/", "\\")
        write(PC.art_cooked_path(mat_ref), PC.clone_material(mat, {alb[0]: tex_ref}))
        swaps[_MODEL_MATERIAL] = mat_ref
    ent_ref = f"{P._asset_dir(_MODEL_DONOR)}/{tag}.entity.ot".replace("/", "\\")
    ent = PC.clone_prop_entity(donor_ent, swaps, ent_ref)
    if o.get("collision"):
        try:
            ent = CV.add_volumes(ent, CV.parse(o["collision"], f"{what}.collision"),
                                 name=tag, seed=tag)
        except CV.CollisionError as e:
            raise ContentError(str(e)) from e
    write(PC.entity_cooked_path(ent_ref), ent)
    return ent_ref


def _own_light(map_id: str, k: int, ref: str, light, what: str, out_dir: Path,
               written: list[Path]) -> str:
    """A copy of light prop `ref` with its own ``radius`` (m) / ``intensity``.

    Each number is set where it is nearest to `ref` (a lantern overrides its
    model's radius; its intensity lives on the model): the entities from
    `ref` up to the farthest one touched are copied, each parent link
    repointed to the copy, so only this map's copies change."""
    from ...engine import entity_strings as ES
    from ...engine.entity_graph_edit import EntityEditError, EntityFile

    if not isinstance(light, dict) or not light or set(light) - set(_LIGHT_VALUES):
        raise ContentError(f"{what}.light: keys are {sorted(_LIGHT_VALUES)}")
    for key, v in light.items():
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not 0 < v <= 200:
            raise ContentError(f"{what}.light.{key}: a number, 0 .. 200")
    vals: dict[str, float] = {}                 # component -> value
    chain, at = [ref], {}                       # component -> nearest chain index
    while True:
        raw = _read(PC.entity_cooked_path(chain[-1]), f"light prop {chain[-1]}")
        names = {c.name for c in EntityFile(raw, chain[-1]).graph().components}
        for key, v in light.items():
            if key in at:
                continue
            hit = next((c for c in _LIGHT_VALUES[key] if c in names), None)
            if hit:
                at[key] = hit, len(chain) - 1
                vals[hit] = float(v)
        if len(at) == len(light):
            break
        parents = [s for *_x, s in ES.list_strings(raw) if s.endswith(".entity.ot")]
        if len(parents) != 1 or parents[0] in chain or len(chain) > 6:
            raise ContentError(f"{what}: {ref} carries no tunable light "
                               f"{sorted(set(light) - set(at))}")
        chain.append(parents[0])
    at = dict(at.values())
    chain = chain[:max(at.values()) + 1]
    tag = f"{map_id}_Light{k}"
    new = {r: f"{r.rsplit(chr(92), 1)[0]}\\{tag}_{i}.entity.ot" for i, r in enumerate(chain)}
    for i, r in enumerate(chain):
        raw = _read(PC.entity_cooked_path(r), f"light prop {r}")
        if i + 1 < len(chain):
            raw = ES.replace_strings(raw, {chain[i + 1]: new[chain[i + 1]]})
        here = {c: v for c, v in vals.items() if at[c] == i}
        if here:
            ef = EntityFile(raw, r)
            try:
                for comp, v in here.items():
                    ef.set_value(comp, "value", v)
            except EntityEditError as e:
                raise ContentError(f"{what}.light: {e}") from e
            raw = ef.to_bytes()
        dest = out_dir / Path(*PC.entity_cooked_path(new[r]).split("/"))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(PC.restamp_entity_guids(raw, new[r]))
        written.append(dest)
    return new[ref]


def _own_camp(map_id: str, k: int, ref: str, camp, what: str, out_dir: Path,
              written: list[Path]) -> tuple[str, list[str]]:
    """A copy of enemy camp `ref` with its own spawn settings:
    ``difficulty`` (one of :data:`CAMP_DIFFICULTIES`) and ``power = [min, max]``
    (the selector's two power numbers; Dark Hills' wandering camps ship
    100..200, a Ghouls camp 10..20). The copy is the camp's own file, or, for
    a chapter camp that only names a shared parent, that parent's.
    Returns the copy's ref and the cache lines its difficulty needs."""
    from ...engine import entity_strings as ES
    from ...engine.entity_graph_edit import EntityEditError, EntityFile

    if not isinstance(camp, dict) or set(camp) - {"difficulty", "power"}:
        raise ContentError(f"{what}.camp: keys are difficulty and power")
    src = ref
    for _ in range(4):
        ef = EntityFile(_read(PC.entity_cooked_path(src), f"enemy camp {src}"), src)
        if any(c.name == _CAMP_SELECTOR for c in ef.graph().components):
            break
        parents = [s for *_x, s in ES.list_strings(ef.to_bytes()) if s.endswith(".entity.ot")]
        if len(ef.graph().components) or len(parents) != 1:
            raise ContentError(f"{what}: {ref} is not an enemy camp whose spawn settings "
                               "can be changed")
        src = parents[0]
    else:
        raise ContentError(f"{what}: {ref} is not an enemy camp")
    lines: list[str] = []
    try:
        if "power" in camp:
            lo, hi = (float(v) for v in camp["power"])
            if not 0 < lo <= hi <= 10000:
                raise ContentError(f"{what}.camp.power: [min, max] with 0 < min <= max")
            ef.set_value(_CAMP_SELECTOR, "value_4", lo)
            ef.set_value(_CAMP_SELECTOR, "value_5", hi)
        if "difficulty" in camp:
            d = camp["difficulty"]
            if d not in CAMP_DIFFICULTIES:
                raise ContentError(f"{what}.camp.difficulty: one of {list(CAMP_DIFFICULTIES)}")
            path = f"EnemyCampDifficulties\\{d}.enemycampdifficultydef.ot"
            c, f, at = ef._field(_CAMP_SELECTOR, "bytes_3")
            # A definition reference: u32 + "Definitions", u32 + path, u32 0.
            new = b"".join(struct.pack("<I", len(x)) + x
                           for x in (b"Definitions", path.encode())) + b"\0" * 4
            ef._splice(c, at + f.offset, at + f.offset + f.size, new)
            rel = f"Definitions/{path.replace(chr(92), '/')}.DtEnemyCampDifficultyDefinition.gen"
            lines.append(RC.entry_for(rel))
            cache = corpus.read(RC.cache_path_for(rel))
            lines += RC.parse(cache) if cache else []
        ent = ef.to_bytes()
    except (EntityEditError, TypeError, ValueError) as e:
        raise ContentError(f"{what}.camp: {e}") from e
    tag = f"{map_id}_Camp{k}"
    ent_ref = f"{src.rsplit(chr(92), 1)[0]}\\{tag}.entity.ot"
    ent = PC.clone_prop_entity(ent, {}, ent_ref)
    dest = out_dir / Path(*PC.entity_cooked_path(ent_ref).split("/"))
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(ent)
    written.append(dest)
    return ent_ref, lines


def _own_collider(map_id: str, k: int, o: dict, what: str, out_dir: Path,
                  written: list[Path]) -> str:
    """A collision-only entity of the mod's: the collider donor with exactly
    the object's boxes (walls block, ground can be stood on)."""
    from ...engine import collision_volumes as CV
    from . import poi as P

    tag = f"{map_id}_Obj{k}"
    donor = _read(PC.entity_cooked_path(_COLLIDER_DONOR), "the collider donor")
    ent_ref = f"{P._asset_dir(_COLLIDER_DONOR)}/{tag}.entity.ot".replace("/", "\\")
    ent = PC.clone_prop_entity(donor, {}, ent_ref)
    try:
        ent = CV.set_volumes(ent, CV.parse(o["collision"], f"{what}.collision"),
                             name=tag, seed=tag)
    except CV.CollisionError as e:
        raise ContentError(str(e)) from e
    dest = out_dir / Path(*PC.entity_cooked_path(ent_ref).split("/"))
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(ent)
    written.append(dest)
    return ent_ref


def _chapter_of(base: str):
    """``Dark_Hills`` -> the map editor's chapter (``DarkHills``)."""
    for key, (b, _i) in ME.MAP_BASES.items():
        if b == base:
            return ME.find_chapter(key)
    raise ContentError(f"map: {base} has no editable scenery")


#: A scenery sublevel objects can be added to (it holds plain placements to
#: copy a block from): ``Map_Dark_Hills_Scenery_NorthEast``, ``..._East``,
#: Avalon's ``..._Scenery_01_Floor``.
_OBJECT_LEVEL = re.compile(r"_Scenery_.+$")


def _painted(map_id: str, raw: bytes, blank: float | None, strokes: list) -> bytes:
    """The base terrain level `raw`, flattened first for a `blank` map, with
    `strokes` laid on it. A pure function of its inputs, so it goes through
    the cook memo: the editor's save proves it and Play's apply, or a later
    save that left the ground alone, reads it back instead of replaying
    every brush stroke cell by cell again."""
    from ...engine import cook_memo

    def build() -> bytes:
        names = {st.get("layer", TR.HEIGHT) for st in strokes if isinstance(st, dict)} | {TR.HEIGHT}
        try:
            src = raw
            if blank is not None:
                # Blank the ground first so the strokes paint on top of it.
                t = TR.read(raw, {TR.HEIGHT})
                _blank_ground(map_id, t, blank)
                src = TR.write(raw, t)
                have = set(TR.read(raw, set(_BLANK_ZERO)).layers)
                for name in _BLANK_ZERO:
                    if name in have:
                        src = TR.fill(src, name, 0.0)
                src = _unpaint(src)
            t = TR.read(src, names)
            if strokes:
                TR.apply_strokes(t, strokes)
            return TR.write(src, t)
        except TR.TerrainError as e:
            raise ContentError(f"map {map_id}: {e}") from e

    spec = json.dumps({"blank": blank, "strokes": strokes}, sort_keys=True, default=repr)
    return cook_memo.cached("map-terrain", (raw, spec), build)


def _paint(map_id: str, tg: bytes, root: bytes, recipe: TG.TileGen, strokes,
           folder: str, swaps: dict[str, str], blank: float | None = None,
           objects: list[_Object] | None = None, scenery_edits: dict | None = None,
           chapter=None, own_material: bool = False, own_gameplay: bool = False) -> dict:
    """Lay `strokes` on the base terrain (flattened first for a `blank` map);
    re-seat the recipe's slots on it.

    Adds the terrain and scenery clones to `swaps` and returns their bytes. A
    blank map also returns ``extra``: ``{old ref: (bytes, parent)}`` for each
    emptied scenery / collision sublevel and re-seated gameplay level, where
    ``parent`` names the level that lists it (``"scenery"`` or ``"root"``)."""
    other = blank is not None or bool(objects) or bool(scenery_edits)
    strokes = [] if strokes is None and other else strokes
    if not isinstance(strokes, list) or not (strokes or other or own_material):
        raise ContentError(f"map {map_id}: 'terrain' is a list of brush strokes")
    terrain_refs = [r for r in PC._refs_doc("oCGameStream", tg)[1]["asset_refs"]
                    if r.endswith("_Terrain.level.ot")]
    scenery_refs = [r for r in PC._refs_doc("oCGameStream", root)[1]["asset_refs"]
                    if r.endswith("_Scenery.level.ot")]
    if len(terrain_refs) != 1 or len(scenery_refs) != 1:
        raise ContentError(f"map {map_id}: expected one terrain and one scenery level, "
                           f"found {terrain_refs} and {scenery_refs}")
    terrain_ref, scenery_ref = terrain_refs[0], scenery_refs[0]
    scenery = shipped_scenery = _read(PC.level_cooked_path(scenery_ref),
                                      "the base map's scenery level")
    if terrain_ref not in PC._refs_doc("oCGameStream", scenery)[1]["asset_refs"]:
        raise ContentError(f"map {map_id}: {scenery_ref} does not name {terrain_ref}; "
                           f"the clone's layout assumption no longer holds")
    raw = _read(PC.level_cooked_path(terrain_ref), "the base map's terrain level")
    painted = _painted(map_id, raw, blank, strokes)
    t = TR.read(painted, {TR.HEIGHT})
    for s in recipe.slots.values():
        if s.kinds:
            y = t.height_at(s.pos[0], s.pos[2])
            if abs(y - s.pos[1]) > 0.01:
                s.pos = (s.pos[0], y, s.pos[2])
    extra: dict[str, tuple[bytes, str]] = {}
    if blank is not None:
        old = TR.read(raw, {TR.HEIGHT})
        try:
            scenery = LP.sink_all(scenery)[0]
            for parent, level in (("scenery", scenery), ("root", root)):
                for r in PC._refs_doc("oCGameStream", level)[1]["asset_refs"]:
                    if not r.endswith(".level.ot") or r in extra:
                        continue
                    if _EMPTIED.search(_stem(r)):
                        child = _read(PC.level_cooked_path(r), f"the base map's {_stem(r)}")
                        extra[r] = (LP.sink_all(child)[0], parent)
                    elif parent == "root" and _GAMEPLAY.search(_stem(r)):
                        child = _read(PC.level_cooked_path(r), f"the base map's {_stem(r)}")
                        moved = _reseat(child, old, t, _ENEMY_CAMP)
                        if moved is not None:
                            extra[r] = (moved, parent)
        except LP.LevelPlacementError as e:
            raise ContentError(f"map {map_id}: blank: {e}") from e
    if own_gameplay:
        # The minimap's pictures are named by the chapter's gameplay level.
        gp = [r for r in PC._refs_doc("oCGameStream", root)[1]["asset_refs"]
              if r.endswith(".level.ot") and _GAMEPLAY.search(_stem(r))]
        if len(gp) != 1:
            raise ContentError(f"map {map_id}: minimap: expected one gameplay level, found {gp}")
        if gp[0] not in extra:
            extra[gp[0]] = (_read(PC.level_cooked_path(gp[0]), "the base map's gameplay level"),
                            "root")
    if scenery_edits:
        # The base's own objects, moved or sunk on the clone's copy of their level.
        by_path = {}
        for parent, level in (("scenery", scenery), ("root", root)):
            for r in PC._refs_doc("oCGameStream", level)[1]["asset_refs"]:
                if r.endswith(".level.ot"):
                    by_path.setdefault(PC.level_cooked_path(r), (r, parent))
        scenery_dec = PC.level_cooked_path(scenery_ref)
        for dec, e in sorted(scenery_edits.items()):
            if not isinstance(e, dict) or set(e) - {"moves", "removes"}:
                raise ContentError(f"map {map_id}: scenery.{dec}: moves and removes only "
                                   f"(new objects go in 'objects')")
            try:
                if dec == scenery_dec:
                    scenery = SE.apply(chapter, dec, e, scenery, anchor=shipped_scenery)[0]
                    continue
                if dec not in by_path:
                    raise ContentError(f"map {map_id}: scenery: {dec} is not a level this "
                                       f"map loads")
                r, parent = by_path[dec]
                # Checked against the shipped level: a blank map has already
                # re-seated (or sunk) its objects in the clone's copy.
                shipped = _read(dec, f"the base map's {_stem(r)}")
                blob = extra[r][0] if r in extra else shipped
                extra[r] = (SE.apply(chapter, dec, e, blob, anchor=shipped)[0], parent)
            except (SE.SceneryEditError, LP.LevelPlacementError) as err:
                raise ContentError(f"map {map_id}: scenery {_stem(dec)}: {err}") from err
    if objects:
        target = None
        for parent, level in (("scenery", scenery), ("root", root)):
            for r in PC._refs_doc("oCGameStream", level)[1]["asset_refs"]:
                if target is None and r.endswith(".level.ot") and _OBJECT_LEVEL.search(_stem(r)):
                    target = (r, parent)
        if target is None:
            raise ContentError(f"map {map_id}: the base has no scenery level to stand objects in")
        r, parent = target
        blob = extra[r][0] if r in extra else _read(PC.level_cooked_path(r),
                                                     f"the base map's {_stem(r)}")
        try:
            blob = LP.add_placements(blob, [(ob.ref, ob.pos, ob.quat, ob.scale)
                                             for ob in objects])
        except LP.LevelPlacementError as e:
            raise ContentError(f"map {map_id}: objects: {e}") from e
        extra[r] = (blob, parent)
    tags = [(terrain_ref, "Terrain"), (scenery_ref, "Scenery")]
    tags += [(r, (_EMPTIED.search(_stem(r)) or _GAMEPLAY.search(_stem(r))
                  or _OBJECT_LEVEL.search(_stem(r))
                  or re.search(r"_[^_]+$", _stem(r))).group(0).lstrip("_")) for r in extra]
    # Two levels whose stems end alike (two `_Collisions`) would swap to one
    # file and one would overwrite the other: number the repeats, the first
    # keeps its name.
    seen: dict[str, int] = {}
    for i, (old_ref, tag) in enumerate(tags):
        seen[tag] = seen.get(tag, 0) + 1
        if seen[tag] > 1:
            tags[i] = (old_ref, f"{tag}_{seen[tag]}")
    for old_ref, tag in tags:
        swaps[old_ref] = f"{folder}\\Map_{map_id}_{tag}.level.ot"
        if corpus.exists(PC.level_cooked_path(swaps[old_ref])):
            raise ContentError(f"map {map_id}: the clone's level {swaps[old_ref]} collides "
                               f"with a shipped level; pick another id.")
    return {"refs": (terrain_ref, scenery_ref), "terrain": painted, "scenery": scenery,
            "extra": extra}


def _minimap(map_id: str, gameplay: bytes, src_rel: str, out_dir: Path,
             written: list[Path]) -> dict[str, str]:
    """``minimap = "art/minimap.png"``: the mod's picture as the chapter's
    minimap, both the corner map and the full-screen one (their masks stay).
    The picture covers `level_placements.minimap_rect` of the gameplay level."""
    from . import poi as P

    refs = PC._refs_doc("oCGameStream", gameplay)[1]["asset_refs"]
    pics = [r for r in refs if r.startswith("MiniMap\\")
            and r.endswith(("_Mini_Map.png", "_Map_High.png"))]
    if not pics:
        raise ContentError(f"map {map_id}: minimap: the gameplay level names no minimap picture")
    src = P._mod_source(out_dir, src_rel, map_id, "minimap")
    if not src.name.lower().endswith(".png"):
        raise ContentError(f"map {map_id}: minimap: give a .png")
    cooked = PC.cook_texture(src.read_bytes())
    swaps = {}
    for old in pics:
        kind = "Mini_Map" if old.endswith("_Mini_Map.png") else "Map_High"
        new = f"MiniMap\\{map_id}_{kind}.png"
        dest = out_dir / "Ui" / "MiniMap" / f"{map_id}_{kind}.png.Texture.dxt"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(cooked)
        written.append(dest)
        swaps[old] = new
    return swaps


_SURFACE_SLOTS = ("base", "R", "G", "B", "A")


def _minimap_field(map_id: str, v) -> str | None:
    if v is None:
        return None
    if not isinstance(v, str) or not v.lower().endswith(".png"):
        raise ContentError(f"map {map_id}: 'minimap' is a .png in the mod, "
                           f"e.g. \"art/minimap.png\"")
    return v


def _surfaces_field(map_id: str, v) -> dict[str, str] | None:
    if v is None:
        return None
    if not isinstance(v, dict) or not v or not all(
            k in _SURFACE_SLOTS and isinstance(p, str) and p for k, p in v.items()):
        raise ContentError(f"map {map_id}: 'surfaces' maps a layer ({', '.join(_SURFACE_SLOTS)}) "
                           f"to a .png in the mod, e.g. {{ R = \"art/moss.png\" }}")
    return dict(v)


def _tiling_field(map_id: str, v) -> dict[str, float] | None:
    """``tiling = { base = 0.09, R = 0.2 }``: how often a terrain layer's
    texture repeats per metre (the material's ``u_UV_<layer>_scale``; Dark
    Hills ships 0.09 .. 0.14). Smaller = bigger, less repetitive ground."""
    if v is None:
        return None
    if not isinstance(v, dict) or not v or not all(
            k in _SURFACE_SLOTS and isinstance(x, (int, float)) and not isinstance(x, bool)
            and 0.005 <= x <= 2.0 for k, x in v.items()):
        raise ContentError(f"map {map_id}: 'tiling' maps a layer ({', '.join(_SURFACE_SLOTS)}) "
                           f"to repeats per metre, 0.005 .. 2, e.g. {{ base = 0.06 }}")
    return {k: float(x) for k, x in v.items()}


def _surfaces(map_id: str, terrain: bytes, surfaces: dict[str, str], out_dir: Path,
              written: list[Path], tiling: dict[str, float] | None = None) -> dict[str, str]:
    """``surfaces = { R = "art/moss.png" }``: the mod's own picture as the
    albedo of a terrain paint layer (``base`` = the unpainted ground, ``R`` ..
    ``A`` = the four painted surfaces). The clone's terrain gets its own copy
    of the chapter's terrain material with those textures repointed; returns
    ``{old material: new}`` for the terrain level."""
    from ...engine import terrain_look as TL
    from . import poi as P

    mat_ref = TL.terrain_material_ref(terrain)
    if mat_ref is None:
        raise ContentError(f"map {map_id}: surfaces: the terrain names no M_Terrain_ material")
    mat = _read(PC.art_cooked_path(mat_ref), "the base map's terrain material")
    have = TL.slot_albedos(mat)
    art = P._asset_dir(mat_ref)
    repoint: dict[str, str] = {}
    for slot, src_rel in sorted(surfaces.items()):
        if slot not in have:
            raise ContentError(f"map {map_id}: surfaces.{slot}: the terrain has layers "
                               f"{sorted(have)}")
        tex_ref = f"{art}/T_{map_id}_{slot}_ALB.tga".replace("/", "\\")
        src = P._mod_source(out_dir, src_rel, map_id, f"surfaces.{slot}")
        if not src.name.lower().endswith(".png"):
            raise ContentError(f"map {map_id}: surfaces.{slot}: give a .png")
        dest = out_dir / Path(*PC.art_cooked_path(tex_ref).split("/"))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(PC.cook_texture(src.read_bytes()))
        written.append(dest)
        repoint[have[slot]] = tex_ref
    new_mat = f"{art}/M_Terrain_{map_id}.mat.ot".replace("/", "\\")
    dest = out_dir / Path(*PC.art_cooked_path(new_mat).split("/"))
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        mat = TL.set_float_params(mat, {f"u_UV_{k}_scale": v for k, v in (tiling or {}).items()})
    except TL.LookError as e:
        raise ContentError(f"map {map_id}: tiling: {e}") from e
    dest.write_bytes(PC.clone_material(mat, repoint))
    written.append(dest)
    return {mat_ref: new_mat}


def _clone_levels(map_id: str, base_stem: str, root_ref: str, out_dir: Path,
                  written: list[Path], edits: dict | None = None, place=None,
                  biome: str = "", strokes=None, blank: float | None = None,
                  objects: list[_Object] | None = None, scenery_edits: dict | None = None,
                  surfaces: dict[str, str] | None = None, minimap: str | None = None,
                  tiling: dict[str, float] | None = None,
                  ) -> tuple[dict[str, str], TG.TileGen | None, list[_Placed]]:
    """Give the clone its own root + tile-generation levels.

    Returns the ``{old: new}`` refs and the clone's recipe, with ``edits`` (the
    ``tilegen`` kind's vocabulary) applied to it.

    Generation does not follow the mapdef that started the chapter: the
    ``oCDtEntityCpntTileSpawnerSettings`` in ``<Map>_TileGeneration.level``
    names its mapdef by path, and that is where the pool is read. Measured
    2026-09-19: a clone reusing the base's levels still placed the base pool.
    So the tilegen level is cloned with that backref pointed at the clone, and
    the root level is cloned to list the new tilegen level as its sub-level.
    Every other sub-level (terrain, scenery, navmesh) is shared unchanged —
    unless ``strokes`` paint the terrain. Then the terrain level is cloned with
    the strokes laid on, and so is the scenery level, which names the terrain
    too: left alone it would load the vanilla terrain beside the clone's. The
    navmesh is not cloned; the game rebuilds all of it at load from the live
    collision (`rsmm.engine.terrain`). Every slot is re-seated on the painted
    ground, since a slot's recorded height IS the ground under it.

    A map with no tile-generation level (Baba Yaga) has no pool to own; its
    levels are reused as before.
    """
    root = _read(PC.level_cooked_path(root_ref), "the base map's root level")
    _h, doc = PC._refs_doc("oCGameStream", root)
    tilegen = [r for r in doc["asset_refs"] if r.endswith("_TileGeneration.level.ot")]
    if not tilegen:
        if (edits or place or strokes or blank is not None or objects or scenery_edits
                or surfaces or minimap or tiling):
            raise ContentError(f"map {map_id}: the base is not tile-generated, "
                               f"so there is no recipe or terrain to edit")
        return {}, None, []
    if len(tilegen) != 1:
        raise ContentError(f"map {map_id}: base root level lists {len(tilegen)} "
                           f"tile-generation levels; expected one")
    tg_ref = tilegen[0]
    folder = root_ref.rsplit("\\", 1)[0]
    swaps = {root_ref: f"{folder}\\Map_{map_id}.level.ot",
             tg_ref: f"{folder}\\Map_{map_id}_TileGeneration.level.ot"}
    for new in swaps.values():
        if corpus.exists(PC.level_cooked_path(new)):
            raise ContentError(f"map {map_id}: the clone's level {new} collides "
                               f"with a shipped level; pick another id.")

    base_mapdef = MC.mapdef_asset_path(base_stem)
    tg = _read(PC.level_cooked_path(tg_ref), "the base map's tile-generation level")
    if base_mapdef not in PC._refs_doc("oCGameStream", tg)[1]["asset_refs"]:
        raise ContentError(f"map {map_id}: {tg_ref} does not name {base_mapdef}, "
                           f"so there is no pool backref to repoint")
    recipe = TG.read(tg)
    before = set(recipe.slots)
    placed: list[_Placed] = []
    try:
        if edits and not ME.apply_edits(recipe, edits):
            raise ContentError(f"map {map_id}: every tilegen edit already "
                               f"matches the base recipe")
        if place is not None:
            placed = _place_tiles(map_id, recipe, place, before, biome)
        if (surfaces or minimap or tiling) and strokes is None:
            strokes = []                 # the terrain is cloned for its own material
        painted = (_paint(map_id, tg, root, recipe, strokes, folder, swaps, blank, objects,
                          scenery_edits, _chapter_of(biome) if scenery_edits else None,
                          own_material=bool(surfaces or minimap or tiling),
                          own_gameplay=bool(minimap))
                   if strokes or blank is not None or objects or scenery_edits or surfaces
                   or minimap or tiling
                   else {})
        if edits or placed or painted:
            tg = TG.write(tg, recipe)
    except (ME.MapEditError, TG.TileGenError) as e:
        raise ContentError(f"map {map_id}: tilegen: {e}") from e
    tg_swaps = {base_mapdef: MC.mapdef_asset_path(map_id)}
    root_swaps = {tg_ref: swaps[tg_ref]}
    out = {}
    if painted:
        terrain_ref, scenery_ref = painted["refs"]
        tg_swaps[terrain_ref] = swaps[terrain_ref]
        # Avalon's tile-generation level lists the scenery level too: left on
        # the vanilla one it would load the vanilla terrain beside the clone's.
        if scenery_ref in PC._refs_doc("oCGameStream", tg)[1]["asset_refs"]:
            tg_swaps[scenery_ref] = swaps[scenery_ref]
        root_swaps[scenery_ref] = swaps[scenery_ref]
        scenery_swaps = {terrain_ref: swaps[terrain_ref]}
        for old, (blob, parent) in painted["extra"].items():
            (scenery_swaps if parent == "scenery" else root_swaps)[old] = swaps[old]
            pics = (_minimap(map_id, blob, minimap, out_dir, written)
                    if minimap and _GAMEPLAY.search(_stem(old)) else {})
            out[old] = PC.clone_tile_level(blob, old, swaps[old], pics)
        mat_swaps = (_surfaces(map_id, painted["terrain"], surfaces or {}, out_dir, written,
                               tiling)
                     if surfaces or tiling else {})
        out[terrain_ref] = PC.clone_tile_level(painted["terrain"], terrain_ref,
                                               swaps[terrain_ref], mat_swaps)
        out[scenery_ref] = PC.clone_tile_level(painted["scenery"], scenery_ref,
                                               swaps[scenery_ref], scenery_swaps)
    out[tg_ref] = PC.clone_tile_level(tg, tg_ref, swaps[tg_ref], tg_swaps)
    out[root_ref] = PC.clone_tile_level(root, root_ref, swaps[root_ref], root_swaps)
    for old, blob in out.items():
        dest = out_dir / Path(*PC.level_cooked_path(swaps[old]).split("/"))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(blob)
        written.append(dest)
    return swaps, recipe, placed


def emit(mod_id: str, defn: ContentDef, out_dir: Path) -> list[Path]:
    if not _ID_RE.match(defn.id):
        raise ContentError(
            f"invalid map id {defn.id!r}: letters, digits and underscores, "
            f"starting with a letter (it becomes the mapdef's file name).")
    if defn.id in BASES.values() or defn.id in BASES:
        raise ContentError(f"map {defn.id}: the id collides with a shipped map.")
    base = defn.fields.get("base")
    if base not in BASES:
        raise ContentError(
            f"map {defn.id}: 'base' must be one of {', '.join(BASES)} (got {base!r}).")
    base_stem = BASES[base]

    tribe = defn.fields.get("tribe")
    if tribe is not None and not (isinstance(tribe, str) and _ID_RE.match(tribe)):
        raise ContentError(f"map {defn.id}: 'tribe' must be a tribe name, e.g. \"Gnolls\".")
    chapter = defn.fields.get("chapter")
    if chapter is not None and (not isinstance(chapter, int) or isinstance(chapter, bool)):
        raise ContentError(f"map {defn.id}: 'chapter' must be an integer 0..3.")
    edits = defn.fields.get("tilegen")
    if edits is not None and not isinstance(edits, dict):
        raise ContentError(f"map {defn.id}: 'tilegen' must be a table.")

    written: list[Path] = []

    # 1. The clone, on levels of its own so it generates from its own pool.
    base_rel = f"{_MAPS}/{base_stem}{MC.MAP_GEN_SUFFIX}"
    base_bytes = _read(base_rel, f"base map {base!r}")
    root_ref = MC.read_mapdef(base_bytes)["level_ref"][1]
    blank = _blank_height(defn.id, defn.fields.get("blank"))
    objects, object_lines = _objects(
        defn.id, defn.fields.get("objects") or [], out_dir, written,
        RC.parse(_read(RC.cache_path_for(base_rel), f"{base!r}'s resource cache")))
    levels, recipe, placed = _clone_levels(defn.id, base_stem, root_ref, out_dir, written,
                                           edits, defn.fields.get("place"), base,
                                           defn.fields.get("terrain"), blank, objects,
                                           defn.fields.get("scenery"),
                                           _surfaces_field(defn.id, defn.fields.get("surfaces")),
                                           _minimap_field(defn.id, defn.fields.get("minimap")),
                                           _tiling_field(defn.id, defn.fields.get("tiling")))
    clone = MC.clone_mapdef(base_bytes, tribe=tribe, level=levels.get(root_ref))
    added: list[str] = []
    own_tiles: dict[str, Path] = {}
    removed: list[str] = []
    if "pool" in defn.fields:
        pool = MP.read_pool(clone)
        if pool is None or recipe is None:
            raise ContentError(f"map {defn.id}: {base} is not tile-generated, "
                               f"so it has no pool to edit")
        edit = defn.fields["pool"]
        own_tiles = _own_tiles(defn.id, mod_id, (edit.get("add") or [])
                               if isinstance(edit, dict) else [], out_dir)
        new_pool, added, removed = _edit_pool(defn.id, pool, edit, base, recipe,
                                              {p.flag for p in placed}, own_tiles)
        clone = MP.set_pool(clone, new_pool)
    if placed:
        clone = MP.add_to_pool(clone, [p.pool_path for p in placed])
        links = _place_links(defn.id, defn.fields.get("place_links", "all"))
        for p in placed:
            # The copy keeps the original's bytes but for one more flag, so its
            # cache is the original's plus its own line.
            td = TC.read(corpus.read(p.src_rel))
            td.kinds = [*td.kinds, p.flag]
            td.children = [c for c in td.children if links(c)]
            dest = out_dir / Path(*p.rel.split("/"))
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(TC.write(td))
            written.append(dest)
            src_cache = corpus.read(RC.cache_path_for(p.src_rel))
            if src_cache is None:
                raise ContentError(f"map {defn.id}: placed tile {p.src_rel} ships no "
                                   f"resource cache, so it could never be placed")
            cache_lines = sorted(_copy_cache(src_cache, p))
            cdest = out_dir / Path(*RC.cache_path_for(p.rel).split("/"))
            cdest.write_bytes(RC.render(cache_lines))
            written.append(cdest)
    clone_rel = f"{_MAPS}/{defn.id}{MC.MAP_GEN_SUFFIX}"
    dest = out_dir / Path(*clone_rel.split("/"))
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(clone)
    written.append(dest)

    # 2. Its own resource cache: the base's closure, the base's own line renamed,
    # plus the new tribe's whole closure. A cache that misses something the map
    # reaches is a null slot the level teardown destroys unchecked.
    lines = set(RC.parse(_read(RC.cache_path_for(base_rel), f"{base!r}'s resource cache")))
    lines.discard(_map_line(base_stem))
    lines.add(_map_line(defn.id))
    for old, new in levels.items():
        lines.discard(_level_line(old))
        lines.add(_level_line(new))
    if tribe is not None:
        tribe_rel = f"Definitions/EnemyTribes/{tribe}.enemytribedef.ot.DtEnemyTribeDefinition.gen"
        tribe_cache = EP.corpus_read(RC.cache_path_for(tribe_rel))
        if tribe_cache is None:
            raise ContentError(
                f"map {defn.id}: tribe {tribe!r} has no resource cache (or does not "
                f"exist), so its enemies cannot be preloaded with the map. Pick a "
                f"tribe that ships one, e.g. Gnolls, Wolves or Knights.")
        lines |= set(RC.parse(tribe_cache))
    # The map cache lists its pool's tiledefs one for one: a pooled tile with
    # no line is never loaded, so never placed. An added tile's own cache
    # carries that line plus everything the tile reaches.
    lines |= object_lines
    # The mod's own terrain material and textures: preloaded with the map.
    lines |= {RC.entry_for(p.relative_to(out_dir).as_posix()) for p in written
              if p.relative_to(out_dir).as_posix().startswith("3D/")
              and (f"M_Terrain_{defn.id}." in p.name or f"T_{defn.id}_" in p.name)}
    lines |= {RC.entry_for(p.relative_to(out_dir).as_posix()) for p in written
              if p.relative_to(out_dir).as_posix().startswith(f"Ui/MiniMap/{defn.id}_")}
    for p in removed:
        lines.discard(RC.entry_for(_tile_rel(p)))
    for p in placed:
        lines |= _copy_cache(corpus.read(RC.cache_path_for(p.src_rel)), p)
    for p in added:
        if p in own_tiles:          # a poi of this mod: its cache is in this run's output
            rel = own_tiles[p].relative_to(out_dir).as_posix()
            emitted = out_dir / Path(*RC.cache_path_for(rel).split("/"))
            tile_cache = emitted.read_bytes() if emitted.is_file() else None
        else:
            tile_cache = corpus.read(RC.cache_path_for(_tile_rel(p)))
        if tile_cache is None:
            raise ContentError(f"map {defn.id}: pool tile {p} ships no resource "
                               f"cache, so it could never be placed")
        lines |= set(RC.parse(tile_cache))
    cache = out_dir / Path(*RC.cache_path_for(clone_rel).split("/"))
    cache.write_bytes(RC.render(sorted(lines)))
    written.append(cache)

    # 3. Point a chapter at it, overriding All_Chapters in place.
    if chapter is not None:
        # Build on an earlier map def's All_Chapters from this emit: rebuilding
        # from vanilla each time kept only the last def's chapter.
        mdest = out_dir / Path(*_MODE_REL.split("/"))
        mcache = out_dir / Path(*RC.cache_path_for(_MODE_REL).split("/"))
        mode = (mdest.read_bytes() if written_this_run(mdest)
                else _read(_MODE_REL, "the All_Chapters game mode"))
        try:
            new_mode = MC.set_chapter_map(mode, chapter, defn.id)
        except MC.MapCookError as e:
            raise ContentError(f"map {defn.id}: {e}") from e
        mdest.parent.mkdir(parents=True, exist_ok=True)
        mdest.write_bytes(new_mode)
        written.append(mdest)
        mode_cache = set(RC.parse(
            mcache.read_bytes() if written_this_run(mcache)
            else _read(RC.cache_path_for(_MODE_REL), "All_Chapters' resource cache")))
        mode_cache.add(_map_line(defn.id))
        mcache.write_bytes(RC.render(sorted(mode_cache)))
        written.append(mcache)

    return written
