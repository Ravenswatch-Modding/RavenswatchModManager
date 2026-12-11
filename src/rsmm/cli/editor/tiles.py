"""The map editor's 3D tile mode: walk around a shipped tile, add objects to
it, save a mod.

Its routes live under the map mount as ``/api/t3/...`` (the map already has
``catalog``, ``mod``, ``check`` and ``save`` routes of its own); the page side
is ``pages/tilemode.js`` and the engine side :mod:`rsmm.engine.tile_editor`.
Models and textures come from the map's own file route.
"""

from __future__ import annotations

import re
import secrets
import shutil
import tomllib
from pathlib import Path

from rsmm.cli.editor.app import Fail, Request
from rsmm.engine import map_editor as ME
from rsmm.engine import tile_editor as TE

NEXT_STEP = "Enable the mod, then run: rsmm apply (or apply it in the desktop app)."


def _wrap(fn):
    def route(req: Request):
        try:
            return fn(req)
        except TE.TileEditError as e:
            raise Fail(400, str(e)) from e
    return route


def _made_here(man: Path) -> bool:
    try:
        return man.read_text(encoding="utf-8").startswith(TE.TILE_MARK)
    except OSError:
        return False


def _poi_tomls(folder: Path) -> list[Path]:
    return sorted((folder / "pois").glob("*/poi.toml"))


def _tile_mods(root: Path) -> list[dict]:
    """Mods with POIs to open: this editor's, with the tiles each one edits,
    and any other mod's ``pois/*/poi.toml`` (``"own": False``)."""
    out = []
    if not root.is_dir():
        return out
    for man in sorted(root.glob("*/manifest.toml")):
        mine = _made_here(man)
        tiles = []
        for poi in _poi_tomls(man.parent):
            try:
                text = poi.read_text(encoding="utf-8")
                tiles.append(TE.read_edit(text)[0] if mine else TE.tile_of(tomllib.loads(text)))
            except (OSError, ValueError):
                continue
        if mine:
            out.append({"id": man.parent.name, "tiles": tiles})
        elif tiles:
            out.append({"id": man.parent.name, "tiles": tiles, "own": False})
    return out


def _mod(req: Request) -> dict:
    """A mod's POIs: ``tiles`` (this editor's mods: tile -> edit) and ``pois``,
    each as the native editor opens it (:func:`tile_editor.open_poi`)."""
    mod_id = req.arg("id")
    if not ME.valid_mod_id(mod_id):
        raise Fail(400, "bad mod id")
    folder = req.ctx.mods_dir / mod_id
    man = folder / "manifest.toml"
    mine = _made_here(man)
    if not man.is_file() or not (mine or _poi_tomls(folder)):
        raise Fail(404, f"{mod_id} has no pois/*/poi.toml to open")
    name = tomllib.loads(man.read_text(encoding="utf-8")).get("mod", {}).get("name", "")
    tiles, pois = {}, []
    for poi in _poi_tomls(folder):
        text = poi.read_text(encoding="utf-8")
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError as e:
            raise Fail(400, f"pois/{poi.parent.name}/poi.toml: {e}") from e
        entry = {"poi": poi.parent.name, **TE.open_poi(data),
                 "art": _art(folder, poi.parent.name, data)}
        if mine:
            tile, edit = TE.read_edit(text)
            tiles[tile] = edit
            if edit.get("blank"):
                entry["blank"] = edit["blank"]
        pois.append(entry)
    return {"id": mod_id, "name": name, "tiles": tiles, "pois": pois, "own": mine,
            "folder": str(folder.resolve())}


def _art(folder: Path, poi: str, data: dict) -> list[dict]:
    """The POI's own models where its places stand them, for the editor to
    draw (read-only): ``@prop`` is ``pois/<poi>/model.glb``, a kit part
    ``@<name>`` is ``pois/<poi>/parts/<name>/model.glb``. Paths are relative
    to the mod folder; ``texture`` is the nearest ``albedo.png``."""
    out = []
    home = f"pois/{poi}"
    for p in data.get("places") or []:
        ent = p.get("entity") if isinstance(p, dict) else None
        if not (isinstance(ent, str) and ent.startswith("@") and isinstance(p.get("pos"), list)):
            continue
        d = home if ent == "@prop" else f"{home}/parts/{ent[1:]}"
        if not (folder / d / "model.glb").is_file():
            continue
        tex = next((f"{t}/albedo.png" for t in (d, home) if (folder / t / "albedo.png").is_file()),
                   None)
        out.append({"name": ent, "model": f"{d}/model.glb", "texture": tex,
                    **{k: p[k] for k in ("pos", "yaw", "quat", "scale") if k in p}})
    return out


def _hand_poi(req: Request) -> tuple[Path, str] | None:
    """``(poi.toml, its text)`` when the body edits a POI of a mod this editor
    did not write (``mod_id`` + ``poi``), else None."""
    body = req.body
    poi = str(body.get("poi") or "")
    mod_id = str(body.get("mod_id", "")).strip().lower()
    if not poi or not ME.valid_mod_id(mod_id):
        return None
    if _made_here(req.ctx.mods_dir / mod_id / "manifest.toml"):
        return None
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", poi) or poi.startswith("."):
        raise Fail(400, "bad poi folder")
    f = req.ctx.mods_dir / mod_id / "pois" / poi / "poi.toml"
    if not f.is_file():
        raise Fail(404, f"mods/{mod_id}/pois/{poi}/poi.toml not found")
    return f, f.read_text(encoding="utf-8")


def _merged(text: str, body: dict) -> str:
    from rsmm.cli.editor import tomlblock as TB
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise TE.TileEditError(f"poi.toml does not parse: {e}") from e
    new = TE.merge_poi(data, body)
    if new == data:
        return text
    try:
        return TB.set_doc(text, new)
    except TB.BlockError as e:
        raise TE.TileEditError(str(e)) from e


def _check(req: Request) -> dict:
    # The body is the edit itself (places, own, copies, clear, remove, move).
    if hand := _hand_poi(req):
        f, text = hand
        _merged(text, req.body)
        return {"files": [f"pois/{f.parent.name}/poi.toml"]}
    return {"files": TE.check(str(req.body.get("tile", "")), req.body)}


def _atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{secrets.token_hex(4)}.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _save(req: Request) -> dict:
    body = req.body
    if hand := _hand_poi(req):
        # Another mod's POI: only its places / removes / moves change, every
        # other line of the file (comments too) stays as its author wrote it.
        f, text = hand
        new = _merged(text, body)
        if new != text:
            _atomic(f, new)
        mod_id = f.parents[2].name
        return {"path": f"mods/{mod_id}/manifest.toml", "tiles": [TE.tile_of(tomllib.loads(new))],
                "next": NEXT_STEP}
    tile = str(body.get("tile", ""))
    # nothing added, removed or moved: the tile's poi comes back out. A blank
    # tile is an edit even with nothing placed yet: it sinks the whole base.
    empty = not any(body.get(k) for k in ("places", "clear", "remove", "move", "blank"))
    mod_id = str(body.get("mod_id", "")).strip().lower()
    if not ME.valid_mod_id(mod_id):
        raise Fail(400, "mod id: use 2-64 lower-case letters, digits, '-' or '_'")
    folder = req.ctx.mods_dir / mod_id
    man = folder / "manifest.toml"
    if man.is_file() and not man.read_text(encoding="utf-8").startswith(TE.TILE_MARK):
        raise Fail(409, f"mods/{mod_id} already exists and was not made by the tile "
                        f"editor; pick another id")
    poi_dir = folder / "pois" / TE.poi_id(tile)
    if not empty:
        TE.check(tile, body)                       # prove it cooks before writing
        _atomic(poi_dir / "poi.toml", TE.poi_toml(tile, body))
    elif poi_dir.is_dir():
        shutil.rmtree(poi_dir)                     # every change taken back
    tiles = [t["tiles"] for t in _tile_mods(req.ctx.mods_dir) if t["id"] == mod_id]
    edited = (tiles[0] if tiles else []) or ([] if empty else [tile])
    name = str(body.get("name", "")).strip()[:80]
    _atomic(man, TE.manifest_toml(mod_id, name, edited or [tile]))
    # The web editor zips and downloads a saved mod when the path names its
    # manifest, so it must (index.astro afterSave).
    return {"path": f"mods/{mod_id}/manifest.toml", "tiles": edited, "next": NEXT_STEP}


#: GET routes whose answer depends only on game data (see diskcache).
CACHED = frozenset({"/api/t3/objects", "/api/t3/entity", "/api/t3/props"})

#: What each route is for, as `GET /routes` lists it.
HELP = {
    ("GET", "/api/t3/objects"): "?tile=<pool path>: a tile's objects, for the POI editor",
    ("GET", "/api/t3/entity"): "?ref=<entity>: one entity's parts",
    ("GET", "/api/t3/props"): "props a tile can place",
    ("GET", "/api/t3/mods"): "mods with pois/*/poi.toml (tile-editor mods and hand-written ones)",
    ("GET", "/api/t3/mod"): "?id=<mod>: a mod's POIs, as the editor opens them",
    ("POST", "/api/t3/check"): "a tile save body: what saving it would change",
    ("POST", "/api/t3/save"): "write a tile mod (a poi declaration); with poi=<folder>, "
                              "edit that POI of another mod in place",
}

ROUTES = {
    ("GET", "/api/t3/objects"): _wrap(lambda req: TE.objects_json(req.arg("tile"))),
    ("GET", "/api/t3/entity"): _wrap(lambda req: TE.entity_json(req.arg("ref"))),
    ("GET", "/api/t3/props"): lambda req: {"props": TE.props_json()},
    ("GET", "/api/t3/mods"): lambda req: {"mods": _tile_mods(req.ctx.mods_dir)},
    ("GET", "/api/t3/mod"): _wrap(_mod),
    ("POST", "/api/t3/check"): _wrap(_check),
    ("POST", "/api/t3/save"): _wrap(_save),
}
