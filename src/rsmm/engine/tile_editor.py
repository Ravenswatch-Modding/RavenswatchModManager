"""The 3D tile editor: a shipped tile's objects one by one, and the mod that
adds objects to it.

A chapter map is generated from tiles, so an object stands inside a TILE and
appears wherever that tile spawns. This reads a tile's level as separate
objects (entity + transform each), so the page can draw, select and outline
them, and writes what the author adds as a ``poi`` def in ``replace_base``
mode with ``places``: the path proven in game, which edits the shipped level
in place and extends the tile's and chapters' resource caches for whatever it
stands there.

In OWN-COPY mode the def is an ``own_level`` clone instead: a second tile in
the chapters' pools (``copies`` entries) with a level of its own, so the
game's objects in it can be removed (``clear``) and moved (``move``) without
touching the shipped tile. One placement is named by entity + ``at`` (where
it stands), since an entity is often placed many times.

Every save is proven by running the real ``poi`` emit before anything is
written, so the editor can only produce a mod ``rsmm apply`` will accept.
"""

from __future__ import annotations

import math
import re
import tempfile
import tomllib
from pathlib import Path

from . import corpus
from . import level_placements as LP
from . import map_pool as MP

#: First line of every manifest this editor writes; it reopens only those.
TILE_MARK = "# Made by the rsmm 3D tile editor."
_TILE_RE = re.compile(r"^Tiles\\([A-Za-z0-9_]+)\\([A-Za-z0-9_.-]+)\.tiledef\.ot$")
_ENTITY_RE = re.compile(r"^[A-Za-z0-9_ .\\-]+\.entity\.ot$")
#: A place's numbers stay inside what a tile can hold: tiles are at most
#: 40x40 units, and a prop scaled past this is no longer the prop.
_POS_LIMIT = 200.0
_SCALE_RANGE = (0.05, 20.0)


class TileEditError(ValueError):
    pass


def _poi():
    from ..sdk.kinds import poi
    return poi


def base_of(tile: str) -> str:
    """``Tiles\\Dark_Hills\\X.tiledef.ot`` -> ``Dark_Hills/X`` (a poi ``base``)."""
    m = _TILE_RE.match(tile or "")
    if not m:
        raise TileEditError(f"{tile!r} is not a tile path (Tiles\\<Biome>\\<Name>.tiledef.ot)")
    return f"{m[1]}/{m[2]}"


def chapters_of(tile: str) -> list[str]:
    """The chapters whose pool draws ``tile``: their caches must list what it
    stands, so the edit extends each of them."""
    poi = _poi()
    out = []
    for chapter, stem in sorted(poi.CHAPTERS.items()):
        gen = corpus.read(f"{poi._MAPS_DIR}/{stem}{MP.GEN_SUFFIX}")
        if gen is not None and tile in (MP.read_pool(gen) or []):
            out.append(chapter)
    return out


def _level(tile: str) -> tuple[str, bytes]:
    from . import prop_cook as PC

    poi = _poi()
    base = base_of(tile)
    if not poi._tile_path(base).is_file():
        raise TileEditError(f"{tile} is not a shipped tile")
    try:
        ref = poi._level_ref_of(poi._prefab_ref_of(base, "editor"), "editor")
    except Exception as e:  # the SDK's own reason, shown as it is
        raise TileEditError(str(e)) from e
    raw = corpus.read(PC.level_cooked_path(ref))
    if raw is None:
        raise TileEditError(f"{tile}: its level {ref} is not readable")
    return ref, raw


def _anchor_tol() -> float:
    from .scenery_edit import ANCHOR_TOL
    return ANCHOR_TOL


def _name(ref: str) -> str:
    return ref.rsplit("\\", 1)[-1].removesuffix(".entity.ot")


def has_own_ground(tile: str) -> bool:
    """Does the tile's level carry a terrain of its own (big tiles, rooms)?
    Small tiles stand on the chapter's ground instead."""
    from . import terrain as TT

    try:
        TT.read(_level(tile)[1])
    except (TT.TerrainError, TileEditError):
        return False
    return True


def objects_json(tile: str) -> dict:
    """Every object the tile's level stands, in the level's own space (the
    space ``places`` positions are written in)."""
    ref, raw = _level(tile)
    try:
        placements = LP.decode(raw)
    except LP.LevelPlacementError as e:
        raise TileEditError(f"{tile}: its level cannot be read object by object ({e})") from e
    return {
        "tile": tile, "base": base_of(tile), "level": ref, "chapters": chapters_of(tile),
        "clear_keep": list(_poi().CLEAR_KEEP),
        "at_tolerance": _anchor_tol(),
        "objects": [{"entity": p.ref, "name": _name(p.ref), "pos": list(p.pos),
                     "quat": list(p.quat), "scale": list(p.scale)} for p in placements],
    }


def entity_json(ref: str) -> dict:
    """What one entity draws, in its own space (the page instances it at each
    object's transform)."""
    from . import map_scene as MS

    if not _ENTITY_RE.match(ref or ""):
        raise TileEditError(f"{ref!r} is not an entity reference")
    return MS.to_json(list(MS.entity_parts(ref)))


def props_json() -> list[dict]:
    """What may be added: every entity some shipped level stands on its own,
    the same rule ``places`` is validated against."""
    return [{"entity": e, "name": _name(e),
             "group": e.split("\\", 1)[0] if "\\" in e else ""}
            for e in sorted(_poi()._placeable_entities(), key=str.lower)]


# --------------------------------------------------------------------------
# saving
# --------------------------------------------------------------------------

def _num(v, what: str, lo: float, hi: float) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise TileEditError(f"{what}: expected a number")
    if not lo <= v <= hi:
        raise TileEditError(f"{what}: {v} is outside {lo}..{hi}")
    return float(v)


def _xf(p: dict, what: str, *, default_scale: bool = True) -> dict:
    """``yaw`` or ``quat = [x, y, z, w]``, and ``scale`` (one number or
    ``[x, y, z]``), as the poi kind's ``places`` / ``move`` read them.
    ``default_scale``: a rotation without a scale gets 1.0 (a new place).
    Off for a move, where a missing scale means "keep the object's own":
    filling in 1.0 there shrank a turned 1.3x object to 1.0."""
    out = {}
    if "quat" in p:
        q = p["quat"]
        if not isinstance(q, list) or len(q) != 4:
            raise TileEditError(f"{what}: quat needs four numbers")
        q = [_num(v, f"{what} quat", -1.0001, 1.0001) for v in q]
        n = sum(v * v for v in q) ** 0.5
        if n < 1e-6:
            raise TileEditError(f"{what}: quat is not a rotation")
        out["quat"] = [round(v / n, 6) for v in q]
    elif "yaw" in p:
        out["yaw"] = round(_num(p.get("yaw", 0.0), f"{what} yaw", -360.0, 360.0), 3)
    sc = p.get("scale", 1.0)
    if isinstance(sc, list):
        if len(sc) != 3:
            raise TileEditError(f"{what}: scale is one number or three")
        out["scale"] = [round(_num(v, f"{what} scale", *_SCALE_RANGE), 4) for v in sc]
    elif "scale" in p or (default_scale and ("yaw" in out or "quat" in out)):
        out["scale"] = round(_num(sc, f"{what} scale", *_SCALE_RANGE), 4)
    return out


def clean_places(places) -> list[dict]:
    """Check what the page sent: ``[{entity, pos: [x, y, z], yaw | quat, scale}]``."""
    if not isinstance(places, list) or not places:
        raise TileEditError("add at least one object")
    if len(places) > 256:
        raise TileEditError("at most 256 added objects per tile")
    out = []
    for i, p in enumerate(places):
        if not isinstance(p, dict):
            raise TileEditError(f"object {i + 1}: expected an object")
        ent = p.get("entity")
        if not isinstance(ent, str) or not _ENTITY_RE.match(ent):
            raise TileEditError(f"object {i + 1}: not an entity reference")
        pos = p.get("pos")
        if not isinstance(pos, list) or len(pos) != 3:
            raise TileEditError(f"object {i + 1}: pos needs three numbers")
        xf = _xf({"yaw": 0.0, **p} if "quat" not in p else p, f"object {i + 1}")
        out.append({
            "entity": ent,
            "pos": [round(_num(v, f"object {i + 1} pos", -_POS_LIMIT, _POS_LIMIT), 4) for v in pos],
            **xf,
        })
    return out


def _xyz(v, what: str) -> list[float]:
    if not isinstance(v, list) or len(v) != 3:
        raise TileEditError(f"{what}: needs three numbers")
    return [round(_num(x, what, -_POS_LIMIT, _POS_LIMIT), 4) for x in v]


def _anchor(item, what: str) -> dict:
    """``{entity, at}``: one placement of a game object, by where it stands."""
    if not isinstance(item, dict):
        raise TileEditError(f"{what}: expected an object")
    ent = item.get("entity")
    if not isinstance(ent, str) or not _ENTITY_RE.match(ent):
        raise TileEditError(f"{what}: not an entity reference")
    return {"entity": ent, "at": _xyz(item.get("at"), f"{what} at")}


def clean_edit(edit) -> dict:
    """Check a whole tile edit: ``{places, own, copies, clear, remove, move}``.

    ``remove`` is ``[{entity, at}]`` and ``move`` ``[{entity, at, pos}]``;
    both, and ``clear`` (sink everything but :data:`poi.CLEAR_KEEP`), need
    ``own`` — they would otherwise edit every spawn of the shipped tile.
    """
    if not isinstance(edit, dict):
        raise TileEditError("expected an edit")
    raw = edit.get("places") or []
    places = clean_places(raw) if raw else []
    out = {"own": bool(edit.get("own")), "places": places}
    if not out["own"]:
        if edit.get("clear") or edit.get("remove") or edit.get("move"):
            raise TileEditError("removing or moving the game's objects needs an own copy "
                                "of the tile")
        if not places:
            raise TileEditError("add at least one object")
        return out
    out["copies"] = int(_num(edit.get("copies", 1), "copies", 1, 16))
    blank = edit.get("blank")
    if blank is not None:
        # A blank tile: nothing of the donor's content, kind or ground shape.
        if not isinstance(blank, dict) or set(blank) - {"kinds", "height"}:
            raise TileEditError("blank is {kinds, height}")
        kinds = blank.get("kinds")
        if not isinstance(kinds, list) or not kinds or not all(
                isinstance(k, str) and re.fullmatch(r"[A-Za-z0-9_]+", k) for k in kinds):
            raise TileEditError("a blank tile needs its kinds (where the run may spawn it)")
        height = _num(blank.get("height", 0.0), "blank height", -50.0, 50.0)
        out["blank"] = {"kinds": list(kinds), "height": round(height, 3)}
        out["clear"] = False                     # blank sinks everything itself
        edit = {**edit, "clear": False, "remove": []}
    out["clear"] = bool(edit.get("clear"))
    out["remove"] = [] if out["clear"] else [
        _anchor(r, f"removed object {i + 1}") for i, r in enumerate(edit.get("remove") or [])]
    out["move"] = [{**_anchor(m, f"moved object {i + 1}"),
                    "pos": _xyz(m.get("pos") if isinstance(m, dict) else None,
                                f"moved object {i + 1} pos"),
                    # A turned or resized object also carries its rotation / scale.
                    **_xf({k: m[k] for k in ("quat", "scale") if k in m}, f"moved object {i + 1}",
                          default_scale=False)}
                   for i, m in enumerate(edit.get("move") or [])]
    if len(out["remove"]) + len(out["move"]) > 512:
        raise TileEditError("at most 512 removed or moved objects per tile")
    if not (places or out["clear"] or out["remove"] or out["move"] or out.get("blank")):
        raise TileEditError("nothing to save: add, remove or move an object")
    return out


def _fields(tile: str, edit: dict) -> dict:
    chapters = chapters_of(tile)
    if not chapters:
        raise TileEditError(f"{tile} is not drawn by any chapter this editor can extend "
                            f"({', '.join(sorted(_poi().CHAPTERS))})")
    f = {"base": base_of(tile), "chapters": chapters}
    if edit["own"]:
        f.update(own_level=True, copies=edit["copies"])
        if edit.get("blank"):
            # Every placement and invisible wall sunk, its own kinds, flat ground.
            b = edit["blank"]
            f["clear"] = {"keep": [], "walls": True}
            f["kinds"] = b["kinds"]
            # Small tiles sit on the map's ground: only a tile with its own is flattened.
            if has_own_ground(tile):
                f["terrain"] = [{"op": "set", "layer": "Terrain Height", "x": 0.0, "z": 0.0,
                                 "radius": 400.0, "amount": b["height"], "falloff": "constant"}]
        elif edit["clear"]:
            f["clear"] = True
        elif edit["remove"]:
            f["clear"] = {"remove": edit["remove"]}
        if edit["move"]:
            f["move"] = edit["move"]
    else:
        f["replace_base"] = True
    if edit["places"]:
        f["places"] = edit["places"]
    return f


def check(tile: str, edit) -> list[str]:
    """Run the real poi emit on this edit; the files it would write."""
    from ..sdk.content import ContentDef, ContentError

    fields = _fields(tile, clean_edit(edit))
    with tempfile.TemporaryDirectory() as tmp:
        try:
            files = _poi().emit("editor", ContentDef(kind="poi", id=poi_id(tile),
                                                     fields=fields), Path(tmp))
        except (ContentError, ValueError) as e:
            raise TileEditError(str(e)) from e
        return sorted(f.relative_to(tmp).as_posix() for f in files)


def poi_id(tile: str) -> str:
    """The poi folder name for a tile: its file name, lower-cased."""
    return re.sub(r"[^a-z0-9_]", "_", base_of(tile).split("/", 1)[1].lower())


def _q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _v(xyz) -> str:
    return "[" + ", ".join(f"{v:g}" for v in xyz) + "]"


def poi_toml(tile: str, edit) -> str:
    edit = clean_edit(edit)
    f = _fields(tile, edit)
    if edit["own"]:
        head = [
            "# The rsmm 3D tile editor's OWN COPY of a shipped tile: a second tile in",
            "# the chapters' pools with a level of its own. The shipped tile is untouched",
            "# and still spawns; `copies` is how many pool entries the copy gets.",
            f"base      = {_q(f['base'])}",
            "chapters  = [" + ", ".join(_q(c) for c in f["chapters"]) + "]",
            "own_level = true",
            f"copies    = {edit['copies']}",
        ]
        if edit["clear"]:
            head.append("clear     = true   # every game object but spawners, reward, terrain")
        if edit.get("blank"):
            b = edit["blank"]
            head += ["kinds     = [" + ", ".join(_q(k) for k in b["kinds"]) + "]",
                     "# A blank tile: every object and invisible wall of the base sunk,",
                     "# flat ground. Only the base's file structure is reused.",
                     "", "[clear]", "keep  = []", "walls = true"]
            if "terrain" in f:
                head += ["", "[[terrain]]", 'op      = "set"', 'layer   = "Terrain Height"',
                         "x       = 0", "z       = 0", "radius  = 400",
                         f"amount  = {b['height']:g}", 'falloff = "constant"']
    else:
        head = [
            "# Objects added to a shipped tile by the rsmm 3D tile editor.",
            "# replace_base edits the tile in place: what is added here stands in",
            "# EVERY spawn of this tile. `rsmm restore` puts the tile back.",
            f"base         = {_q(f['base'])}",
            "chapters     = [" + ", ".join(_q(c) for c in f["chapters"]) + "]",
            "replace_base = true",
        ]
    lines = [*head, ""]
    if edit.get("remove"):
        lines += ["[clear]", "remove = ["] + [
            f"  {{ entity = {_q(r['entity'])}, at = {_v(r['at'])} }}," for r in edit["remove"]
        ] + ["]", ""]
    for m in edit.get("move") or []:
        lines += ["[[move]]", f"entity = {_q(m['entity'])}", f"at     = {_v(m['at'])}",
                  f"pos    = {_v(m['pos'])}"]
        if "quat" in m:
            lines.append(f"quat   = {_v(m['quat'])}")
        if "scale" in m:
            lines.append(f"scale  = {_n(m['scale'])}")
        lines.append("")
    for p in edit["places"]:
        lines += ["[[places]]", f"entity = {_q(p['entity'])}",
                  f"pos    = {_v(p['pos'])}",
                  f"quat   = {_v(p['quat'])}" if "quat" in p else f"yaw    = {p['yaw']:g}",
                  f"scale  = {_n(p['scale'])}", ""]
    return "\n".join(lines)


def _n(v) -> str:
    """One number, or ``[x, y, z]``."""
    return _v(v) if isinstance(v, list) else f"{v:g}"


def manifest_toml(mod_id: str, name: str, tiles: list[str]) -> str:
    title = name or mod_id
    names = ", ".join(t.rsplit("\\", 1)[-1].removesuffix(".tiledef.ot") for t in tiles)
    return "\n".join([
        TILE_MARK,
        "[mod]",
        f"id          = {_q(mod_id)}",
        f"name        = {_q(title)}",
        'version     = "1.0.0"',
        'author      = "rsmm tile editor"',
        f"description = {_q('Objects added to ' + names)}",
        'sdk_version = ">=3.0,<4"',
        "enabled     = false",
        'tags        = ["world", "map", "decoration"]',
        "# The tile is part of the seeded map: every player needs the same version.",
        'multiplayer_scope = "deterministic-shared"',
        "",
    ])


def read_edit(text: str) -> tuple[str, dict]:
    """``(tile, edit)`` back from a poi.toml this editor wrote."""
    data = tomllib.loads(text)
    base = data.get("base", "")
    own = bool(data.get("own_level"))
    if "/" not in base or not (own or data.get("replace_base")):
        raise TileEditError("not a tile-editor poi.toml")
    biome, stem = base.split("/", 1)
    tile = f"Tiles\\{biome}\\{stem}.tiledef.ot"
    clear = data.get("clear")
    blank = None
    if isinstance(clear, dict) and clear.get("walls") is True and clear.get("keep") == []:
        terrain = data.get("terrain") or [{}]
        blank = {"kinds": data.get("kinds") or [], "height": terrain[0].get("amount", 0.0)}
    return tile, clean_edit({
        "own": own, "places": data.get("places") or [], "copies": data.get("copies", 1),
        "clear": clear is True,
        "remove": clear.get("remove", []) if isinstance(clear, dict) and not blank else [],
        "move": data.get("move") or [],
        **({"blank": blank} if blank else {})})


# --------------------------------------------------------------------------
# a poi.toml written by hand (or by another tool): opened and edited in place
# --------------------------------------------------------------------------

def tile_of(data: dict) -> str:
    """The tile a poi.toml's ``base`` names, as a pool path."""
    base = data.get("base")
    if not isinstance(base, str) or "/" not in base:
        raise TileEditError("poi.toml has no base = \"<Biome>/<Name>\" to open")
    biome, stem = base.split("/", 1)
    return f"Tiles\\{biome}\\{stem}.tiledef.ot"


def _hits(objs: list[dict], entity: str, at=None) -> list[int]:
    """Indexes of the objects a poi entry names (``poi._is_placement``'s rule)."""
    want = str(entity).lower()
    return [i for i, o in enumerate(objs)
            if want in (o["entity"].lower(), o["entity"].rsplit("\\", 1)[-1].lower())
            and (at is None or math.dist(o["pos"], at) <= _anchor_tol())]


def _editable(p) -> bool:
    """A place the editor can draw and move: a shipped entity at a position.
    Anything else (the mod's own ``@prop``, an ``ingredient:`` pile) stays as written."""
    return (isinstance(p, dict) and isinstance(p.get("entity"), str)
            and bool(_ENTITY_RE.match(p["entity"])) and isinstance(p.get("pos"), list))


def _removed(data: dict, objs: list[dict]) -> list[int]:
    """What the file's ``clear`` sinks, as ``poi._clear_level`` decides it."""
    spec = data.get("clear")
    if not spec:
        return []
    remove = spec.get("remove") or [] if isinstance(spec, dict) else []
    if remove:
        out = set()
        for r in remove:
            ent, at = (r, None) if isinstance(r, str) else (r.get("entity"), r.get("at"))
            out |= set(_hits(objs, ent, at))
        return sorted(out)
    keep = spec.get("keep", _poi().CLEAR_KEEP) if isinstance(spec, dict) else _poi().CLEAR_KEEP
    return [i for i, o in enumerate(objs)
            if not any(k.lower() in o["entity"].lower() for k in keep)]


def _moves(data: dict, objs: list[dict]) -> dict[int, dict]:
    out = {}
    for m in data.get("move") or []:
        if not isinstance(m, dict):
            continue
        for i in _hits(objs, m.get("entity"), m.get("at")):
            out[i] = {k: m[k] for k in ("pos", "quat", "scale") if k in m}
    return out


def open_poi(data: dict) -> dict:
    """A poi.toml as the native editor opens it: the tile, the places it can
    edit, and the tile's objects it removes or moves, by index into
    :func:`objects_json`'s list."""
    tile = tile_of(data)
    objs = objects_json(tile)["objects"]
    places = [p for p in data.get("places") or [] if _editable(p)]
    return {"tile": tile,
            "places": clean_places(places) if places else [],
            "removed": _removed(data, objs),
            "moves": [{"index": i, **m} for i, m in sorted(_moves(data, objs).items())],
            "locked": len(data.get("places") or []) - len(places)}


def _key(m: dict) -> tuple:
    r = lambda v, n: tuple(round(x, n) for x in v) if isinstance(v, list) else v  # noqa: E731
    return r(m.get("pos"), 3), r(m.get("quat"), 4), r(m.get("scale"), 3)


def merge_poi(data: dict, body: dict) -> dict:
    """``data`` (a parsed poi.toml) with the editor's places, removes and moves
    in place of its own; every other key as it was. A key whose meaning the
    editor did not change is kept exactly as written."""
    tile = tile_of(data)
    objs = objects_json(tile)["objects"]
    now = open_poi(data)
    new = dict(data)
    raw = body.get("places") or []
    places = clean_places(raw) if raw else []
    if places != now["places"]:
        # Each place the editor still has stays as written, where it was; the
        # ones it dropped go, the new ones go last.
        left = list(places)
        mine = []
        for p in data.get("places") or []:
            if not _editable(p):
                mine.append(p)
            elif (c := clean_places([p])[0]) in left:
                left.remove(c)
                mine.append(p)
        mine += left
        if mine:
            new["places"] = mine
        else:
            new.pop("places", None)

    def one(item, what: str) -> int:
        a = _anchor(item, what)
        hit = _hits(objs, a["entity"], a["at"])
        if len(hit) != 1:
            raise TileEditError(f"{what}: no single {a['entity']} stands at {a['at']}")
        return hit[0]

    own = bool(data.get("own_level"))
    rm = {one(r, f"removed object {n + 1}") for n, r in enumerate(body.get("remove") or [])}
    if rm != set(now["removed"]):
        spec = data.get("clear")
        if not own:
            raise TileEditError("removing the game's objects needs own_level = true in poi.toml")
        if spec and not (isinstance(spec, dict) and spec.get("remove")):
            raise TileEditError("this poi.toml's `clear` sinks everything but its keep list: "
                                "change which objects stay there by hand")
        spec = dict(spec) if isinstance(spec, dict) else {}
        entries = []
        # A name that removes every one of its placements stays a name.
        for r in spec.get("remove") or []:
            if isinstance(r, str) and (got := set(_hits(objs, r))) and got <= rm:
                entries.append(r)
                rm -= got
        entries += [{"entity": _name(objs[i]["entity"]) + ".entity.ot",
                     "at": [round(v, 4) for v in objs[i]["pos"]]} for i in sorted(rm)]
        spec.pop("remove", None)
        if entries:
            spec["remove"] = entries
        if spec:
            new["clear"] = spec
        else:
            new.pop("clear", None)

    mv = {}
    for n, m in enumerate(body.get("move") or []):
        what = f"moved object {n + 1}"
        i = one(m, what)
        mv[i] = {"pos": _xyz(m.get("pos"), f"{what} pos"),
                 **_xf({k: m[k] for k in ("quat", "scale") if k in m}, what, default_scale=False)}
    old = {i: _key(m) for i, m in _moves(data, objs).items()}
    if {i: _key(m) for i, m in mv.items()} != old:
        if not own:
            raise TileEditError("moving the game's objects needs own_level = true in poi.toml")
        moves = [{"entity": _name(objs[i]["entity"]) + ".entity.ot",
                  "at": [round(v, 4) for v in objs[i]["pos"]], **m} for i, m in sorted(mv.items())]
        if moves:
            new["move"] = moves
        else:
            new.pop("move", None)
    return new
