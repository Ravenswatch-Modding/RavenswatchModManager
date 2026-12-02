"""What a saved map-editor mod builds into, read back from the built files.

``report(mods_dir, mod_id)`` emits the mod's ``map`` (or ``tilegen``) block the
way ``rsmm apply`` does, into a temporary folder, and answers the questions a
person otherwise checks by playing:

- ``standing``: every object still above the ground in the map's own levels
  (a blank map sinks the base's objects 1000 m down; whatever is left shows),
- ``ground``: the terrain's height range, so "a flat plane" is a number,
- ``slots``: every placeable slot, with the tile pinned to it,
- ``warnings``: what generation could still add or repeat: a kind with a count,
  a group that fills its empty slots, a tile pinned twice, a tile whose
  constraints ask for more tiles, and another enabled mod that also changes
  the chapter list.

It reads only what was built, so it says what the files say. Whether the game
then places a pinned tile is ``rsmm playtest``'s question.
"""

from __future__ import annotations

import shutil
import tempfile
import tomllib
from collections import defaultdict
from pathlib import Path

from rsmm.engine import corpus
from rsmm.engine import level_placements as LP
from rsmm.engine import terrain as TR
from rsmm.engine import tile_cook as TC
from rsmm.engine import tilegen as TG

#: A blank map sinks objects 1000 m under the map; anything above this stands.
_SUNK = -500.0
_TILES = "Definitions/Tiles"
_TILE_SUFFIX = ".tiledef.ot.DtTileDefinition.gen"


def _block(text: str) -> dict:
    data = tomllib.loads(text)
    for c in data.get("content") or []:
        if c.get("kind") in ("map", "tilegen"):
            return c
    raise ValueError("the mod has no map or tilegen declaration")


def _emit(mod_id: str, block: dict, mod_root: Path, out: Path) -> None:
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import maps as map_kind
    from rsmm.sdk.kinds import tilegen as tilegen_kind
    if (mod_root / "art").is_dir():
        shutil.copytree(mod_root / "art", out / "art")
    fields = {k: v for k, v in block.items() if k not in ("kind", "id")}
    kind = map_kind if block["kind"] == "map" else tilegen_kind
    kind.emit(mod_id, ContentDef(block["kind"], block["id"], fields), out)


def _tile(ref: str) -> TC.TileDef | None:
    """``"<Biome>/<Tile>"`` -> its definition, or None when it is not shipped."""
    rel = f"{_TILES}/{ref}{_TILE_SUFFIX}"
    return TC.read(corpus.read(rel)) if corpus.exists(rel) else None


def _constraints(td: TC.TileDef) -> list[TC.Constraint]:
    out = []
    for hx in td.children:
        try:
            out.append(TC.parse_constraint(bytes.fromhex(hx)))
        except Exception:  # noqa: BLE001 -- an unread block is skipped, not fatal
            continue
    return out


def _ground(level: bytes) -> dict:
    t = TR.read(level, {TR.HEIGHT})
    cells = t.layers[TR.HEIGHT].cells
    lo, hi = t.box_min[1], t.box_max[1]

    def to_m(c: float) -> float:
        return round(lo + c * (hi - lo), 3)
    return {"min_m": to_m(min(cells)), "max_m": to_m(max(cells)),
            "flat": min(cells) == max(cells),
            "box": [list(t.box_min), list(t.box_max)]}


def _standing(level: bytes) -> list[dict]:
    by_ref: dict[str, list] = defaultdict(list)
    for oid, p in LP.objects(level):
        if p.pos[1] > _SUNK:
            by_ref[p.ref].append({"id": oid, "pos": [round(v, 2) for v in p.pos]})
    return [{"entity": ref, "count": len(v), "at": v} for ref, v in sorted(by_ref.items())]


def _other_chapter_mods(mods_dir: Path, mod_id: str, chapter: int | None) -> list[str]:
    """Enabled mods besides this one that make the same chapter play a map, or
    reorder the chapters."""
    if chapter is None:
        return []
    out = []
    for man in sorted(mods_dir.glob("*/manifest.toml")):
        if man.parent.name == mod_id:
            continue
        try:
            data = tomllib.loads(man.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if data.get("mod", {}).get("enabled", True) is False:
            continue
        for c in data.get("content") or []:
            if (c.get("kind") == "map" and c.get("chapter") == chapter) or \
                    (c.get("kind") == "game_mode" and c.get("chapters")):
                out.append(man.parent.name)
                break
    return out


def recipe_report(tg: TG.TileGen, place: dict[str, str],
                  links: str = "all") -> tuple[list[dict], list[str]]:
    """``(slots, warnings)`` for a built recipe and the mod's ``place`` table."""
    warnings: list[str] = []
    names = tg.kind_names
    group_of = {i: n for n, sid in zip(tg.size_names, tg.spawner.size_ids, strict=True)
                for i in tg.sizes[sid].slots}
    fill_of = {n: tg.sizes[sid].filter.required
               for n, sid in zip(tg.size_names, tg.spawner.size_ids, strict=True)}
    # `maps._place_tiles` names the N-th placement's kind RSMM_<map>_P<N>.
    tiles = list(place.values())
    pinned_kind = {}
    for i, n in enumerate(names):
        tail = n.rsplit("_P", 1)
        if n.startswith("RSMM_") and len(tail) == 2 and tail[1].isdigit() \
                and 0 < int(tail[1]) <= len(tiles):
            pinned_kind[i] = tiles[int(tail[1]) - 1]
    counted = {i for i, kid in enumerate(tg.spawner.kind_ids)
               if tg.kinds[kid].count and i not in pinned_kind}

    slots, open_slots = [], defaultdict(int)
    for sid, s in sorted(tg.slots.items()):
        if sid not in group_of:
            continue
        on = [i for i, v in enumerate(s.kinds) if v]
        pin = next((pinned_kind[i] for i in on if i in pinned_kind), None)
        kinds = [names[i] for i in on if i in counted]
        slots.append({"id": sid, "group": group_of[sid],
                      "pos": [round(v, 2) for v in s.pos],
                      **({"tile": pin} if pin else {}),
                      **({"kinds": kinds} if kinds and not pin else {})})
        if not pin:
            open_slots[group_of[sid]] += 1

    for i in sorted(counted):
        kid = tg.spawner.kind_ids[i]
        allowed = sum(1 for s in slots if names[i] in s.get("kinds", ()))
        warnings.append(f"kind {names[i]} places up to {tg.kinds[kid].count} tile(s); "
                        f"{allowed} open slot(s) allow it")
    for g, flags in fill_of.items():
        if flags and open_slots.get(g):
            warnings.append(f"group {g} fills its {open_slots[g]} empty slot(s) with "
                            f"{'+'.join(flags)} tiles")
    seen: dict[str, int] = defaultdict(int)
    for t in tiles:
        seen[t] += 1
    warnings += [f"{t} is pinned {n} times" for t, n in sorted(seen.items()) if n > 1]

    whole = len(tg.spawner.whole_map.slots)
    free = sum(open_slots.values())
    rooms = 0
    for t in dict.fromkeys(tiles):
        td = _tile(t)
        if td is None:
            continue
        for c in _constraints(td):
            if links == "none" or (links == "underground" and c.flag != 1):
                continue   # the placed copy drops this block (maps.place_links)
            want = "+".join(c.required) or "any"
            if c.flag == 1:
                rooms += c.count
                warnings.append(f"{t} asks for {c.count} underground {want} tile(s) in an "
                                f"off-map slot ({whole} exist), on top of the pins")
            elif free:
                warnings.append(f"{t} asks for {c.count} {want} tile(s) on the map; "
                                f"{free} unpinned slot(s) could take them")
            else:
                warnings.append(f"{t} asks for {c.count} {want} tile(s) on the map; no "
                                f"unpinned slot is left, so none can land")
    if rooms > whole:
        warnings.append(f"the pins ask for {rooms} underground rooms but the map has "
                        f"{whole} off-map slots; {rooms - whole} entrance(s) lead nowhere")
    return slots, warnings


def report(mods_dir: Path, mod_id: str) -> dict:
    root = mods_dir / mod_id
    man = root / "manifest.toml"
    if not man.is_file():
        raise ValueError(f"no mod {mod_id!r} in {mods_dir}")
    block = _block(man.read_text(encoding="utf-8"))
    place = {str(k): str(v) for k, v in (block.get("place") or {}).items()}
    standing: dict[str, list] = {}
    ground, slots, warnings = None, [], []
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        _emit(mod_id, block, root, out)
        for f in sorted(out.rglob("*.level.ot.GameStream.gen")):
            raw = f.read_bytes()
            stem = f.name.split(".", 1)[0]
            if stem.endswith("_TileGeneration"):
                slots, warnings = recipe_report(TG.read(raw), place,
                                                 block.get("place_links", "all"))
            elif stem.endswith("_Terrain"):
                ground = _ground(raw)
            else:
                got = _standing(raw)
                if got:
                    standing[stem] = got
    others = _other_chapter_mods(mods_dir, mod_id, block.get("chapter"))
    if others:
        warnings.append(f"{', '.join(others)} also change(s) the chapter list; "
                        f"`rsmm apply` merges map swaps per chapter, but the same chapter "
                        f"can play only one map")
    pinned = sum(1 for s in slots if "tile" in s)
    return {"id": mod_id, "kind": block["kind"], "map": block.get("id"),
            "chapter": block.get("chapter"), "ground": ground,
            "standing": standing,
            "standing_count": sum(e["count"] for v in standing.values() for e in v),
            "slots": slots, "pinned": pinned, "unpinned": len(slots) - pinned,
            "warnings": warnings}
