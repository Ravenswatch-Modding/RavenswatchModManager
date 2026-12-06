"""Keep every record a profile ever had, and put back the ones the game dropped.

The game writes a profile record only for content it loaded that session: an
item's `oCDtMagicalObjectProfileData`, and a hero's `oCDtHeroProfileData` with
its talents, outfits and story pages. Content missing for one session (an item
ban, a disabled mod's item or custom hero) is therefore written out of the
profile on the next save, and bringing it back does not restore it: the item
shows as never seen, the hero starts again at rank 0 (#549). Measured
2026-10-22: banning items, playing once and restoring wiped 37 of 128 records.

So every apply and restore records each profile's top-level records here
(latest state wins) and appends any the save no longer has. A record is kept
whole, with the unlock-condition records its lock references by object id; on
the way back those take new ids and the lock is pointed at them, and every class
index is looked up again in the save's own registry. A record put back while
its content is still missing is dropped again by the next game save and put
back again by the next apply, which is harmless: loading a record for content
that is not registered is what the game already does on the first session after
a ban or a disabled mod.
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

from rsmm.engine import profile_data as PD
from rsmm.engine import savefile as SF

LEDGER_NAME = "save_record_ledger.json"
#: The items-only ledger this one replaced; read once to seed it.
OLD_LEDGER_NAME = "save_item_ledger.json"

# A ledger entry ("unit"): "b" the record's bytes (hex, markers included);
# "c" [offset, class name, schema version] of every class index in it, nested
# objects included; "r" [offset, i] of every object id, naming "d"[i], the
# record (itself a unit) that id pointed at.


def _data_dir() -> Path:
    from rsmm.engine.paths import user_data_dir
    return user_data_dir()


def _key(p: Path) -> str:
    return p.stem.removesuffix("_Temp")


def _unit(prof: PD.Profile, node: PD.Node) -> dict:
    base, cls, refs, deps = node.start, [], [], []
    versions = {c.name: c.version for c in prof.save.classes}

    def walk(n: PD.Node) -> None:
        cls.append([n.start + 4 - base, n.cls, versions[n.cls]])
        for f in n.fields.values():
            if f.type == "refs":
                for j, i in enumerate(f.value):
                    refs.append([f.offset + 4 + 4 * j - base, len(deps)])
                    deps.append(_unit(prof, prof.objects[i]))
        for c in n.children.values():
            walk(c)

    walk(node)
    return {"b": bytes(prof.save.data[node.start:node.end]).hex(), "c": cls, "r": refs, "d": deps}


def _item_unit(body_hex: str) -> dict:
    """An entry of the old items-only ledger (the record body alone)."""
    return {"b": (struct.pack("<II", SF.MARKER_OPEN, 0) + bytes.fromhex(body_hex)
                  + struct.pack("<I", SF.MARKER_CLOSE)).hex(),
            "c": [[4, SF.ITEM_CLASS, 5]], "r": [], "d": []}


def _emit(unit: dict, classes: dict[str, tuple[int, int]], first: int, out: list[bytes]) -> int:
    """Append `unit`'s records to `out`, dependencies first, as objects numbered
    from `first`; returns the unit's own id. Raises ValueError when the save does
    not register one of its classes at the schema version it was read at."""
    ids = [_emit(d, classes, first, out) for d in unit["d"]]
    b = bytearray.fromhex(unit["b"])
    for off, name, ver in unit["c"]:
        if classes.get(name, (0, None))[1] != ver:
            raise ValueError(f"{name} v{ver} is not in this save")
        struct.pack_into("<I", b, off, classes[name][0])
    for off, j in unit["r"]:
        struct.pack_into("<I", b, off, ids[j])
    out.append(bytes(b))
    return first + len(out) - 1


def _records(p: Path) -> dict[str, dict] | None:
    """Every top-level record of a profile, by GUID."""
    try:
        prof = PD.parse(SF.load(p))
        return {prof.objects[i].get("guid"): _unit(prof, prof.objects[i]) for i in prof.root_refs}
    except (OSError, SF.SaveFormatError, KeyError) as e:
        print(f"  [warn] save: {p.name} not read ({e}); its records are not protected",
              file=sys.stderr)
        return None


def _seed(ledger: dict[str, dict[str, dict]]) -> None:
    """A first ledger also takes the old items-only ledger and the Save tab's
    backups, oldest first, so a profile that already lost records before this
    existed can get them back."""
    old = _data_dir() / OLD_LEDGER_NAME
    try:
        for prof, recs in json.loads(old.read_text(encoding="utf-8")).items():
            ledger.setdefault(prof, {}).update({g: _item_unit(b) for g, b in recs.items()})
    except (OSError, ValueError, AttributeError):
        pass
    root = _data_dir() / "save_backups"
    if not root.is_dir():
        return
    for p in sorted(root.glob("*/Profile_*.ob"), key=lambda p: p.stat().st_mtime):
        if (recs := _records(p)) is not None:
            ledger.setdefault(_key(p), {}).update(recs)


def _put_back(p: Path, units: list[dict]) -> None:
    s = SF.load(p)
    classes = {c.name: (i, c.version) for i, c in enumerate(s.classes)}
    first = len(SF.object_table(s))
    out: list[bytes] = []
    listed: list[int] = []
    for u in units:
        recs: list[bytes] = []
        try:
            own = _emit(u, classes, first + len(out), recs)
        except ValueError as e:
            print(f"  [warn] save: {p.name}: a record not put back ({e})", file=sys.stderr)
            continue
        out += recs
        listed.append(own - first)
    if not out:
        return
    SF.append_records(s, out, listed)
    PD.parse(s)                          # refuses to write anything that does not decode
    SF.write(s)


def sync(game_dir: Path, dry_run: bool = False) -> int:
    """Record every profile's records and re-add any missing ones.
    Returns the number of records put back. Never raises for a bad save."""
    saves = sorted(SF.find_saves(game_dir), key=lambda p: (_key(p), p.stem == _key(p)))
    if not saves:
        return 0
    path = _data_dir() / LEDGER_NAME
    try:
        ledger = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    except (OSError, ValueError) as e:
        print(f"  [warn] save: unreadable {path.name} ({e}); starting a new one",
              file=sys.stderr)
        ledger = None
    if ledger is None:
        ledger = {}
        _seed(ledger)
    present: dict[Path, dict[str, dict]] = {}
    for p in saves:                     # each `_Temp` first, so the real profile wins
        if (recs := _records(p)) is not None:
            present[p] = recs
            ledger.setdefault(_key(p), {}).update(recs)
    added = 0
    for p, recs in present.items():
        missing = [u for g, u in ledger.get(_key(p), {}).items() if g not in recs]
        if not missing:
            continue
        print(f"  [save] {p.name}: putting back {len(missing)} record(s) the game dropped")
        added += len(missing)
        if dry_run:
            continue
        try:
            _put_back(p, missing)
        except (OSError, SF.SaveFormatError, ValueError, KeyError) as e:
            print(f"  [warn] save: {p.name} not repaired ({e})", file=sys.stderr)
    if not dry_run:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(ledger, sort_keys=True), encoding="utf-8")
        except OSError as e:
            print(f"  [warn] save: could not write {path} ({e})", file=sys.stderr)
    return added
