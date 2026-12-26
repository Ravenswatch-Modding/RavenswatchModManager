"""The Map tab: a chapter's map-generation recipe, on its own terrain.

Shows every tile slot of a chapter on a 3D (or top-down) view of the chapter's
terrain, read from the install at request time, and lets you change how many
of each kind of tile the generator places, how far apart, which footprints
each kind fits, the per-flag quotas, which footprint groups fill their
leftover spots, and which kinds a slot may hold. Saving writes a normal mod
(``mods/<id>/manifest.toml``): either one ``tilegen`` declaration that changes
the chapter itself, or one ``map`` declaration — a clone of the chapter's map
with its own recipe and tile pool, which the chapter then plays. Pool edits
only exist on a clone. The page is ``pages/map.html``.
"""

from __future__ import annotations

import atexit
import base64
import functools
import hashlib
import re
import secrets
import shutil
import tempfile
import tomllib
from pathlib import Path

from rsmm.cli.editor import tiles as _tiles  # the 3D tile mode's routes
from rsmm.cli.editor.app import Fail, Raw, Request, asset_dir
from rsmm.engine import map_editor as ME
from rsmm.engine import map_scene as MS
from rsmm.engine import render_look as RL
from rsmm.engine import scenery_edit as SE
from rsmm.engine import terrain_look as TL

MOUNT = "map"
#: No page: the map editor is the native app (`apps/map-editor`), which drives
#: these routes over `rsmm editor --stdio`.

#: three.js, vendored for the Hero tab's 3D preview (here and in the web editor).
STATIC_FILES = {"three.module.min.js": "text/javascript; charset=utf-8"}
#: What /api/file serves: meshes and textures under 3D/, effect sprites under FX/.
FILE_ROOTS = ("3D", "FX")
FILE_TYPES = {".glb": "model/gltf-binary", ".png": "image/png"}
NEXT_STEP = "rsmm restore --all && rsmm apply"
#: Brush dabs one save may carry; a long painting session is a few thousand.
MAX_STROKES = 20000


def _editor_mods(root: Path) -> list[dict]:
    """Mods this editor wrote, with the chapter each one edits."""
    out = []
    if not root.is_dir():
        return out
    for man in sorted(root.glob("*/manifest.toml")):
        try:
            text = man.read_text(encoding="utf-8")
            if not text.startswith(ME.EDITOR_MARK):
                continue
            got = ME.read_manifest(text)
        except (OSError, ValueError):
            continue
        if got:
            out.append({"id": man.parent.name, "chapter": got["chapter"],
                        "map": bool(got["map"])})
    return out


def _chapter(name: str) -> ME.Chapter:
    return ME.find_chapter(name)


def _state(req: Request) -> dict:
    # And every mod with POIs (File > Open opens each in a tile tab).
    pois = [{"id": m["id"], "poi": True} for m in _tiles._tile_mods(req.ctx.mods_dir)]
    return {"chapters": [{"key": c.key, "label": c.label} for c in ME.chapters()],
            "mods": _editor_mods(req.ctx.mods_dir) + pois}


def _recipe(req: Request) -> dict:
    ch = _chapter(req.arg("chapter"))
    return {"chapter": {"key": ch.key, "label": ch.label}, "recipe": ME.to_json(ME.load(ch))}


def _static(req: Request) -> Raw:
    name = req.path.removeprefix("/static/")
    f = asset_dir("static") / name
    if name not in STATIC_FILES or not f.is_file():
        raise Fail(404, "not found")
    return Raw(f.read_bytes(), STATIC_FILES[name], cache=True)


def _file(req: Request) -> Raw:
    """A mesh (``.glb``) or texture (``.png``) under ``3D/``, or 404.

    Served from the dev mirror when a checkout has one, else converted from the
    cooked file in the user's own install (:func:`map_scene.asset_bytes`) —
    which is the only source on a player's machine and in the web editor.
    """
    rel = req.arg("path")
    parts = rel.split("/")
    ctype = FILE_TYPES.get(Path(rel).suffix.lower())
    if (not ctype or parts[0] not in FILE_ROOTS or len(parts) < 2 or "\\" in rel
            or any(s in ("", ".", "..") for s in parts)):
        raise Fail(404, "not found")
    # Kept on disk across launches: without the dev mirror (every player's
    # machine) each one is a cooked-file decode, ~550 of them per chapter.
    # Not through app's one-at-a-time gate: these load in parallel.
    from rsmm.cli.editor import diskcache
    key = f"map/api/file?{rel}"
    data = diskcache.get(key) if req.ctx.disk_cache else None
    if data is None:
        data = MS.asset_bytes(rel)
        if data is None:
            raise Fail(404, "not found")
        if req.ctx.disk_cache:
            diskcache.put(key, data)
    return Raw(data, ctype, cache=True)


def _drawn(what):
    """Read from the user's own install or local mirror on request. A 404
    just means the page draws less."""
    def route(req: Request):
        ch = _chapter(req.arg("chapter"))
        try:
            return what(req, ch)
        except ME.MapEditError as e:
            raise Fail(404, str(e)) from e
    return route


def _terrain(req: Request, ch: ME.Chapter) -> dict:
    g = req.arg("grid")
    grid = int(g) if g.isdigit() else ME.TERRAIN_GRID
    if grid not in ME.TERRAIN_GRIDS:
        raise Fail(400, "bad grid")
    return ME.terrain_json(ch, grid)


def _look(req: Request, ch: ME.Chapter) -> dict:
    """The ground's material and blend weights (the native editor draws it)."""
    try:
        # The rectangle the in-game minimap picture covers, for File > Export minimap.
        return {**TL.look_json(ch), "minimap_rect": ME.minimap_rect(ch)}
    except TL.LookError as e:
        raise Fail(404, str(e)) from e


def _environment(req: Request, ch: ME.Chapter) -> dict:
    """Sun, ambient and fog by day (the native editor lights the scene with it)."""
    try:
        return RL.environment_json(ch)
    except RL.RenderLookError as e:
        raise Fail(404, str(e)) from e


def _mod(req: Request) -> dict:
    mod_id = req.arg("id")
    if not ME.valid_mod_id(mod_id):
        raise Fail(400, "bad mod id")
    man = req.ctx.mods_dir / mod_id / "manifest.toml"
    text = man.read_text(encoding="utf-8") if man.is_file() else ""
    got = ME.read_manifest(text) if text.startswith(ME.EDITOR_MARK) else None
    if not got:
        raise Fail(404, f"{mod_id} is not a map-editor mod")
    name = tomllib.loads(text).get("mod", {}).get("name", "")
    # The folder, so the editor can preview the mod's own models from disk.
    root = req.ctx.mods_dir / mod_id
    # Every folder under art/, empty ones included: the Project panel's Assets tree.
    dirs = sorted(d.relative_to(root).as_posix() for d in (root / "art").rglob("*")
                  if d.is_dir() and ART_DIR.match(d.relative_to(root).as_posix()))
    return {**got, "name": name, "folder": str(root.resolve()), "art_dirs": dirs}


# --------------------------------------------------------------------------
# the mod's own art (models and textures the editor imported)
# --------------------------------------------------------------------------

@functools.cache
def _staging() -> Path:
    """Where an imported file waits until a save copies it into
    ``mods/<id>/art``: a folder of this process's own (``mkdtemp`` makes it
    0700), never a fixed name in the shared temp dir another local user could
    create first and swap files in. Removed when the backend exits."""
    d = Path(tempfile.mkdtemp(prefix="rsmm-map-editor-"))
    atexit.register(shutil.rmtree, d, True)
    return d


#: A staged file's id: content hash + extension.
_STAGED_ID = re.compile(r"^[0-9a-f]{32}\.(glb|png)$")
#: Where a model or texture lives in a mod: ``art/[<folder>/...]<name>.glb|png``
#: (the Project panel's folders, up to 6 deep; every part starts alphanumeric,
#: so none is ``..``).
_ART_SEG = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,80}"
ART_PATH = re.compile(rf"^art/(?:{_ART_SEG}/){{0,6}}{_ART_SEG}\.(glb|png)$")
ART_DIR = re.compile(rf"^art(?:/{_ART_SEG}){{1,7}}$")
_MAGIC = {"glb": b"glTF", "png": b"\x89PNG"}


def _upload(req: Request) -> dict:
    """Stage one imported ``.glb`` / ``.png`` (``{name, data: base64}``)."""
    ext = Path(str(req.body.get("name", ""))).suffix.lower().lstrip(".")
    if ext not in _MAGIC:
        raise Fail(400, "only .glb models and .png textures can be imported")
    try:
        data = base64.b64decode(str(req.body.get("data", "")), validate=True)
    except ValueError:
        raise Fail(400, "data: expected base64") from None
    if not data.startswith(_MAGIC[ext]):
        raise Fail(400, f"that is not a .{ext} file")
    sid = f"{hashlib.sha256(data).hexdigest()[:32]}.{ext}"
    (_staging() / sid).write_bytes(data)
    return {"id": sid}


def _as_art(body: dict) -> dict[str, Path]:
    """``{"art/<name>": staged id}`` -> ``{"art/<name>": staged file}``."""
    art = body.get("art") or {}
    if not isinstance(art, dict):
        raise Fail(400, "art: expected {path: staged id}")
    out = {}
    for rel, sid in art.items():
        if not isinstance(rel, str) or not ART_PATH.match(rel):
            raise Fail(400, f"art: {rel!r} is not art/[folder/]<name>.glb or .png")
        staged = _staging() / sid if isinstance(sid, str) and _STAGED_ID.match(sid) else None
        if staged is None or not staged.is_file():
            raise Fail(400, f"art: {rel} was not imported in this session; import it again")
        # The id is the content's hash: the file is still what was imported.
        if hashlib.sha256(staged.read_bytes()).hexdigest()[:32] != sid.split(".")[0]:
            raise Fail(400, f"art: {rel} changed since it was imported; import it again")
        out[rel] = staged
    return out


def _dropped_art(body: dict, art: dict[str, Path]) -> list[str]:
    """``drop_art``: the mod's own files the author removed in the Project panel."""
    drop = body.get("drop_art") or []
    ok = isinstance(drop, list) and all(isinstance(r, str) and ART_PATH.match(r) for r in drop)
    if not ok:
        raise Fail(400, "drop_art: expected a list of art/[folder/]<name>.glb or .png")
    return [r for r in drop if r not in art]


def _art_dirs(body: dict) -> list[str]:
    """``art_dirs``: the Project panel's folders, kept even while empty."""
    dirs = body.get("art_dirs") or []
    if not isinstance(dirs, list) or not all(isinstance(d, str) and ART_DIR.match(d) for d in dirs):
        raise Fail(400, "art_dirs: expected a list of art/<folder>[/<folder>...]")
    return dirs


def _put_art(art: dict[str, Path], root: Path) -> None:
    for rel, src in art.items():
        dest = root / Path(*rel.split("/"))
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)


def _as_map(body: dict) -> dict | None:
    m = body.get("map")
    if m is None:
        return None
    if not isinstance(m, dict):
        raise Fail(400, "map: expected an object")
    pool = m.get("pool") or {}
    if not isinstance(pool, dict) or not all(
            isinstance(pool.get(k, []), list) and all(isinstance(p, str) for p in pool.get(k, []))
            for k in ("add", "remove")):
        raise Fail(400, "map.pool: expected {add: [paths], remove: [paths]}")
    place = m.get("place") or {}
    if not isinstance(place, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in place.items()):
        raise Fail(400, "map.place: expected {slot: \"<Biome>/<Tile>\"}")
    terrain = m.get("terrain") or []
    if not isinstance(terrain, list) or len(terrain) > MAX_STROKES or not all(
            isinstance(st, dict) for st in terrain):
        raise Fail(400, f"map.terrain: expected at most {MAX_STROKES} brush strokes")
    objects = m.get("objects") or []
    if not isinstance(objects, list) or not all(isinstance(o, dict) for o in objects):
        raise Fail(400, "map.objects: expected a list of objects")
    from rsmm.sdk.kinds.maps import _OBJECT_KEYS
    for n, o in enumerate(objects):
        if set(o) - _OBJECT_KEYS:
            raise Fail(400, f"map.objects[{n}]: unknown key(s) {sorted(set(o) - _OBJECT_KEYS)}")
        _no_null(o, f"map.objects[{n}]")
    surfaces = m.get("surfaces") or {}
    if not isinstance(surfaces, dict) or not all(
            k in ("base", "R", "G", "B", "A") and isinstance(v, str) and ART_PATH.match(v)
            and v.endswith(".png") for k, v in surfaces.items()):
        raise Fail(400, "map.surfaces: expected {layer: \"art/<name>.png\"}")
    minimap = m.get("minimap")
    if minimap is not None and not (isinstance(minimap, str) and ART_PATH.match(minimap)
                                    and minimap.endswith(".png")):
        raise Fail(400, "map.minimap: expected \"art/<name>.png\"")
    tiling = m.get("tiling") or {}
    if not isinstance(tiling, dict) or not all(
            k in ("base", "R", "G", "B", "A") and isinstance(v, (int, float))
            and not isinstance(v, bool) and 0.005 <= v <= 2.0 for k, v in tiling.items()):
        raise Fail(400, "map.tiling: expected {layer: repeats per metre, 0.005 .. 2}")
    links = m.get("place_links", "all")
    if links not in ("all", "underground", "none"):
        raise Fail(400, "map.place_links: expected all, underground or none")
    blank = m.get("blank")
    if blank is not None and (isinstance(blank, bool) or not isinstance(blank, (int, float))):
        raise Fail(400, "map.blank: expected the flat ground's height in metres")
    _no_null(terrain, "map.terrain")
    sc = _as_scenery({"scenery": m.get("scenery")}) if m.get("scenery") else {}
    # The manifest writes a clone's scenery as moves / removes only: an add
    # there would be lost (and failed the read-back check as a 500).
    if any("adds" in e for e in sc.values()):
        raise Fail(400, "map.scenery: a map's added objects go in map.objects, not scenery adds")
    return {"id": str(m.get("id", "")).strip(), "play": bool(m.get("play")),
            "pool": {k: list(pool.get(k) or []) for k in ("add", "remove")},
            "place": place, "terrain": terrain,
            **({"place_links": links} if links != "all" else {}),
            **({"blank": float(blank)} if blank is not None else {}),
            **({"objects": objects} if objects else {}),
            **({"surfaces": dict(surfaces)} if surfaces else {}),
            **({"tiling": {k: float(v) for k, v in tiling.items()}} if tiling else {}),
            **({"minimap": minimap} if minimap else {}),
            **({"scenery": sc} if sc else {})}


def _no_null(v, what: str) -> None:
    """Refuse a null anywhere in ``v``: TOML has none, so the manifest
    writer would fail on it as an internal error."""
    if v is None:
        raise Fail(400, f"{what}: null is not a value")
    if isinstance(v, dict):
        for k, x in v.items():
            _no_null(x, f"{what}.{k}")
    elif isinstance(v, list):
        for i, x in enumerate(v):
            _no_null(x, f"{what}[{i}]")


def _as_scenery(body: dict) -> dict:
    """``{level: {moves, removes, adds}}`` from the page, shape-checked; the
    edits themselves are proven by the scenery kind (see `_scenery_changes`)."""
    sc = body.get("scenery") or {}
    if not isinstance(sc, dict) or not all(
            isinstance(k, str) and isinstance(v, dict) for k, v in sc.items()):
        raise Fail(400, "scenery: expected {level: {moves, removes, adds}}")
    _no_null(sc, "scenery")
    return {lv: {k: e[k] for k in ("moves", "removes", "adds") if e.get(k)}
            for lv, e in sc.items() if any(e.get(k) for k in ("moves", "removes", "adds"))}


def _scenery_changes(ch: ME.Chapter, scenery: dict) -> list[str]:
    """Run the scenery kind on each edited level, as ``rsmm apply`` will."""
    from rsmm.sdk.content import ContentDef, ContentError
    from rsmm.sdk.kinds import scenery as scenery_kind

    out: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        for level, e in sorted(scenery.items()):
            try:
                scenery_kind.emit("map-check", ContentDef("scenery", "check", {
                    "chapter": ch.key, "level": level, **e}), Path(tmp))
            except ContentError as err:
                raise Fail(400, str(err)) from err
            _data, notes = SE.apply(ch, level, e)
            out += [f"scenery: {n}" for n in notes]
    return out


def _changes(ch: ME.Chapter, edits: dict, as_map: dict | None,
             scenery: dict | None = None, art: dict[str, Path] | None = None,
             mod_root: Path | None = None) -> list[str]:
    """What saving would change, proven to cook before anything is written.

    A clone is proven by the `map` kind itself, on the very manifest text the
    save would write, so what the page checks is what ``rsmm apply`` builds.
    """
    _level, changes = ME.build_level(ch, edits)
    changes = changes + _scenery_changes(ch, scenery or {})
    if as_map is None:
        return changes
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import maps as map_kind

    text = ME.manifest_toml("map-check", "", ch, edits, as_map)
    block = tomllib.loads(text)["content"][0]
    fields = {k: v for k, v in block.items() if k not in ("kind", "id")}
    with tempfile.TemporaryDirectory() as out:
        # The mod's art, where the map kind looks for it: what this save brings,
        # over what an earlier save already put in the mod.
        if mod_root is not None and (mod_root / "art").is_dir():
            shutil.copytree(mod_root / "art", Path(out) / "art")
        _put_art(art or {}, Path(out))
        map_kind.emit("map-check", ContentDef("map", block["id"], fields), Path(out))
    pool = as_map["pool"]
    return (changes + [f"pool: + {p}" for p in pool["add"]]
            + [f"pool: - {p}" for p in pool["remove"]]
            + [f"place: {t} on slot {k}" for k, t in as_map["place"].items()]
            + ([f"blank: flat ground at {as_map['blank']:g} m, the base's scenery and "
                f"invisible walls cleared"] if as_map.get("blank") is not None else [])
            + ([f"terrain: {len(as_map['terrain'])} brush strokes"] if as_map["terrain"] else [])
            + ([f"objects: {len(as_map['objects'])} placed on the map"]
               if as_map.get("objects") else [])
            + ([f"minimap: {as_map['minimap']}"] if as_map.get("minimap") else [])
            + [f"surfaces: layer {k} drawn with {v}"
               for k, v in sorted((as_map.get("surfaces") or {}).items())]
            + [f"scenery: {len(e.get('moves') or {})} moved, {len(e.get('removes') or {})} "
               f"removed in the map's own {lv.rsplit('/', 1)[-1].split('.', 1)[0]}"
               for lv, e in sorted((as_map.get("scenery") or {}).items())])


def _check(req: Request) -> dict:
    ch = _chapter(str(req.body.get("chapter", "")))
    mod_id = str(req.body.get("mod_id", "")).strip().lower()
    root = req.ctx.mods_dir / mod_id if ME.valid_mod_id(mod_id) else None
    return {"changes": _changes(ch, req.body.get("edits") or {}, _as_map(req.body),
                                _as_scenery(req.body), _as_art(req.body), root)}


def _save(req: Request) -> dict:
    body = req.body
    ch = _chapter(str(body.get("chapter", "")))
    edits = body.get("edits") or {}
    mod_id = str(body.get("mod_id", "")).strip().lower()
    if not ME.valid_mod_id(mod_id):
        raise Fail(400, "mod id: use 2-64 lower-case letters, digits, '-' or '_'")
    as_map = _as_map(body)
    scenery = _as_scenery(body)
    art = _as_art(body)
    drop = _dropped_art(body, art)
    dirs = _art_dirs(body)
    folder = req.ctx.mods_dir / mod_id
    changes = _changes(ch, edits, as_map, scenery, art, folder)  # prove it cooks before writing
    if not changes:
        raise Fail(400, "nothing to save: every value matches the shipped recipe")
    name = str(body.get("name", "")).strip()[:80]
    text = ME.manifest_toml(mod_id, name, ch, edits, as_map, scenery)
    man = folder / "manifest.toml"
    if man.is_file() and not man.read_text(encoding="utf-8").startswith(ME.EDITOR_MARK):
        raise Fail(409, f"mods/{mod_id} already exists and was not made by the map "
                        f"editor; pick another id")
    folder.mkdir(parents=True, exist_ok=True)
    tmp = man.with_name(f"manifest.toml.{secrets.token_hex(4)}.tmp")
    _put_art(art, folder)
    for rel in drop:
        gone = folder / Path(*rel.split("/"))
        gone.unlink(missing_ok=True)
        # A folder the move or removal left empty goes too, unless the author keeps it.
        d = gone.parent
        while d != folder / "art" and d.is_dir() and not any(d.iterdir()) \
                and d.relative_to(folder).as_posix() not in dirs:
            d.rmdir()
            d = d.parent
    for d in dirs:
        (folder / Path(*d.split("/"))).mkdir(parents=True, exist_ok=True)
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(man)
    return {"path": f"mods/{mod_id}/manifest.toml", "changes": changes, "next": NEXT_STEP}


# --------------------------------------------------------------------------
# for scripts and agents: small edits to a saved mod, and what it builds into
# --------------------------------------------------------------------------

def _walk(doc, parts: list[str], make: bool):
    """The container ``parts`` leads to inside ``doc`` (dicts by key, lists by
    index); with ``make``, missing tables on the way are created."""
    for p in parts:
        if isinstance(doc, list):
            if not (p.isdigit() and int(p) < len(doc)):
                raise ValueError(f"no index {p!r} in a list of {len(doc)}")
            doc = doc[int(p)]
        elif isinstance(doc, dict):
            if p not in doc:
                if not make:
                    raise ValueError(f"no key {p!r}")
                doc[p] = {}
            doc = doc[p]
        else:
            raise ValueError(f"{p!r}: not inside a table or a list")
    return doc


def apply_ops(doc: dict, ops: list) -> list[str]:
    """Apply ``[{op, path, value}]`` to a save document in place.

    ``path`` is slash-separated keys and list indexes into the document
    ``/map/api/mod`` returns (``map/objects/3/pos``, ``edits/kinds/Camp/count``,
    ``map/place/new4``). ``set`` writes a value, ``add`` appends to a list (or
    inserts at an index) and ``remove`` drops a key or a list entry.
    """
    if not isinstance(ops, list) or not ops:
        raise ValueError("ops: expected a non-empty list of {op, path, value}")
    done = []
    for n, o in enumerate(ops):
        if not isinstance(o, dict) or o.get("op") not in ("set", "add", "remove") \
                or not isinstance(o.get("path"), str) or not o["path"].strip("/"):
            raise ValueError(f"ops[{n}]: expected {{op: set|add|remove, path, value}}")
        *head, last = o["path"].strip("/").split("/")
        if head[:1] == ["mod_id"] or last == "mod_id":
            raise ValueError(f"ops[{n}]: the mod id is not editable here")
        try:
            parent = _walk(doc, head, make=o["op"] != "remove")
            if o["op"] == "set":
                if "value" not in o:
                    raise ValueError("set needs a value")
                if isinstance(parent, list):
                    parent[int(last)] = o["value"]
                else:
                    parent[last] = o["value"]
            elif o["op"] == "add":
                if "value" not in o:
                    raise ValueError("add needs a value")
                target = parent[int(last)] if isinstance(parent, list) else \
                    parent.setdefault(last, [])
                if isinstance(target, list):
                    target.append(o["value"])
                elif isinstance(parent, list) and last.isdigit():
                    parent.insert(int(last), o["value"])
                else:
                    raise ValueError(f"{last!r} is not a list")
            elif isinstance(parent, list):
                parent.pop(int(last))
            else:
                if last not in parent:
                    raise ValueError(f"no key {last!r}")
                del parent[last]
        except (ValueError, IndexError, KeyError, TypeError) as e:
            raise ValueError(f"ops[{n}] {o['op']} {o['path']}: {e}") from None
        done.append(f"{o['op']} {o['path']}")
    return done


def _edit(req: Request) -> dict:
    """Read a saved mod, apply ``ops``, and save it (or only check it, with
    ``check: true``) through the same path as a full save."""
    mod_id = str(req.body.get("id", "")).strip().lower()
    doc = _mod(Request(req.ctx, "GET", "/api/mod", {"id": mod_id}, {}))
    doc.pop("folder", None)
    done = apply_ops(doc, req.body.get("ops"))
    doc["mod_id"] = mod_id
    inner = Request(req.ctx, "POST", "/api/save", {}, doc)
    if req.body.get("check"):
        return {"ops": done, "changes": _check(inner)["changes"]}
    return {"ops": done, **_save(inner)}


def _report(req: Request) -> dict:
    from rsmm.cli.editor import map_report
    mod_id = req.arg("id")
    if not ME.valid_mod_id(mod_id):
        raise Fail(400, "bad mod id")
    return map_report.report(req.ctx.mods_dir, mod_id)


#: What each route is for, as `GET /routes` lists it.
HELP = {
    ("GET", "/api/state"): "chapters, and the editor mods saved under mods/",
    ("GET", "/api/recipe"): "?chapter=<key>: a chapter's generation recipe (slots, kinds, fill)",
    ("GET", "/static/*"): "the page's vendored scripts",
    ("GET", "/api/file"): "?path=3D/...|FX/...: a mesh (.glb) or texture (.png) of the game",
    ("GET", "/api/terrain"): "?chapter=<key>: the ground's heights",
    ("GET", "/api/terrain/look"): "?chapter=<key>: the ground's material and blend weights",
    ("GET", "/api/environment"): "?chapter=<key>: sun, ambient and fog",
    ("GET", "/api/scene"): "?chapter=<key>: the chapter's objects, as drawn",
    ("GET", "/api/tiles"): "?chapter=<key>: the chapter's tile pool",
    ("GET", "/api/catalog"): "every shipped tile: path, name, biome, flags, width, height",
    ("GET", "/api/layers"): "?chapter=<key>: the terrain's paint layers",
    ("GET", "/api/layer"): "?chapter=<key>&name=<layer>: one paint layer",
    ("GET", "/api/tile"): "?chapter=<key>&path=<pool path>: one tile's contents",
    ("GET", "/api/mod"): "?id=<mod>: a saved editor mod, as the save body it came from",
    ("GET", "/api/report"): "?id=<mod>: build the mod and read it back: objects still "
                            "standing, ground height, slots and pins, generation warnings",
    ("POST", "/api/check"): "a save body: what saving it would change (it must cook)",
    ("POST", "/api/save"): "{chapter, mod_id, name, edits, map, scenery}: write "
                           "mods/<mod_id>/manifest.toml; refused if it does not cook",
    ("POST", "/api/edit"): "{id, ops: [{op: set|add|remove, path, value}], check?}: change "
                           "a saved mod in place; paths walk the /api/mod document "
                           "(map/objects/0/pos, edits/kinds/Camp/count)",
    ("POST", "/api/upload"): "{name, data: base64}: stage a .glb/.png for the next save",
    ("GET", "/api/scenery"): "?chapter=<key>: the chapter's scenery objects",
    ("GET", "/api/scenery/props"): "?chapter=<key>: props that chapter can place",
    **getattr(_tiles, "HELP", {}),
}


#: GET routes whose answer depends only on game data (see diskcache).
CACHED = frozenset({
    "/api/scene", "/api/tiles", "/api/catalog", "/api/layers", "/api/layer",
    "/api/tile", "/api/terrain", "/api/terrain/look", "/api/environment",
    "/api/scenery", "/api/scenery/props",
}) | _tiles.CACHED

ROUTES = {
    ("GET", "/api/state"): _state,
    ("GET", "/api/recipe"): _recipe,
    ("GET", "/static/*"): _static,
    ("GET", "/api/file"): _file,
    ("GET", "/api/terrain"): _drawn(_terrain),
    ("GET", "/api/terrain/look"): _drawn(_look),
    ("GET", "/api/environment"): _drawn(_environment),
    ("GET", "/api/scene"): _drawn(lambda req, ch: ME.scene_json(ch)),
    ("GET", "/api/tiles"): _drawn(lambda req, ch: {"tiles": ME.tile_pool_json(ch)}),
    ("GET", "/api/catalog"): lambda req: {"tiles": ME.tile_catalog_json()},
    ("GET", "/api/layers"): _drawn(lambda req, ch: ME.terrain_layers_json(ch)),
    ("GET", "/api/layer"): _drawn(lambda req, ch: ME.terrain_layer_json(ch, req.arg("name"))),
    ("GET", "/api/tile"): _drawn(lambda req, ch: ME.tile_json(ch, req.arg("path"))),
    ("GET", "/api/mod"): _mod,
    ("GET", "/api/report"): _report,
    ("POST", "/api/edit"): _edit,
    ("POST", "/api/check"): _check,
    ("POST", "/api/save"): _save,
    ("POST", "/api/upload"): _upload,
    ("GET", "/api/scenery"): _drawn(lambda req, ch: SE.scenery_json(ch)),
    ("GET", "/api/scenery/props"): _drawn(lambda req, ch: {"props": SE.chapter_props(ch)}),
    **_tiles.ROUTES,
}
