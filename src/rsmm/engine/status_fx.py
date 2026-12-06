"""What a mod's own status DOES on whoever has it: stats it changes and an
effect drawn on the body, for as long as it lasts.

A status is a modifier on a stat whose id is the status's (Weak's listener key
0x16ede068 is the stat "Weak", which the damage formula reads). A mod's status
id (``named_id.of("<mod id>:<Name>")``) is a stat nothing reads, so on its own
it shows an icon and does nothing.

Every character inherits ``Character_Common``, and there each shipped status
that shows on the body has a chain (docs/_re/kinds/status-effects.md)::

    Modifier Listener (bytes_3 = status id) --ref_6 holds--> State
    State.while_active: Fx (a .vfx.ot on Locator Torso), Modifier (a stat)

Merlin's damage zone is exactly this for a status no native code reads
(0x4cb43c93): its state holds an ``Attack power`` modifier whose amount READS
the listener (the status's own value) and a glow. ``add_chain`` copies that
chain from Character_Common itself (same class versions), keyed to the mod's
status, its modifier on each stat of ``effects`` and its effect swapped.
``sync_status_fx`` puts every enabled mod's chains into the installed
Character_Common at apply, rebuilt from the pristine ``.rsmm.bak`` each time.
"""

from __future__ import annotations

import struct

from . import entity_graph_edit as GE

DECODED = "EntitySettings/Character_Common/Character_Common.entity.ot.EntitySettingsResource.gen"
SCOPE = "Character_Common"
#: The template chain in Character_Common (Merlin's damage zone buff).
LISTENER = "Buff Merlin DMG Zone Modifier Listener"
STATE = "State Buff Merlin DMG Zone Active"
MODIFIER = "Buff Merlin DMG Zone DMG Bonus Modifier"
FX = "Fx Buff Merlin DMG Zone"
#: Its sounds (in / out), not copied: the state's links to them are dropped.
_SOUND_LISTS = ("activates", "disables_while_active?")


class StatusFxError(ValueError):
    """The chain cannot be built; the message says why."""


def _template_vfx(ef: GE.EntityFile) -> str:
    import re

    from . import entity_fields as EF
    c = ef.component(FX)
    f = next(x for x in EF.fields(c) if x.name == "bytes_1")
    (n,) = struct.unpack_from("<I", c.body, f.offset)
    for i in struct.unpack_from(f"<{n}I", c.body, f.offset + 4):
        m = re.search(rb"[ -~]+\.vfx\.ot", bytes(ef.objects[i]))
        if m:
            return m.group(0).decode("latin-1")
    raise StatusFxError(f"{FX} draws no .vfx.ot")


def _refs(ef: GE.EntityFile, comp: str, field: str) -> list:
    from . import entity_fields as EF
    return next(x for x in EF.fields(ef.component(comp)) if x.name == field).items


def _drop(ef: GE.EntityFile, state: str, part: str) -> None:
    """Take ``part`` off ``state``'s while_active list (the part stays, unused)."""
    items = _refs(ef, state, "while_active")
    at = next(i for i, it in enumerate(items) if it.text.endswith("\\" + part))
    ef.remove_ref(state, "while_active", at)


def add_chain(ef: GE.EntityFile, *, sid: int, name: str, effects: list[int], fx: str,
              seed: str) -> None:
    """Character_Common ``ef`` gets status ``sid``'s chain: while a character
    has the status, it holds a modifier on each stat key of ``effects`` (its
    amount the status's value) and draws ``fx`` (a .vfx.ot; "" for none)."""
    from .hero_ability import AbilityError, set_fx
    if not effects and not fx:
        return
    pre = f"Status {sid:08x}"
    if any(c.name == f"{pre} Listener" for c in ef.graph().components):
        raise StatusFxError(f"status {name!r} ({sid:#010x}) has a chain already")
    vfx = _template_vfx(ef)
    names = {LISTENER: f"{pre} Listener", STATE: f"{pre} State",
             MODIFIER: f"{pre} Effect 1", FX: f"{pre} Fx"}
    src = {c.name: c.group for c in ef.graph().components}
    groups = {src[old]: f"Status {name}" for old in names}
    state = names[STATE]
    try:
        ef.clone(list(names), rename=names, group=groups, seed=f"{seed}:{sid:08x}")
        for lst in _SOUND_LISTS:        # Merlin's zone sounds stay his
            while _refs(ef, state, lst):
                ef.remove_ref(state, lst, 0)
        c, f, at = ef._field(names[LISTENER], "bytes_3")
        struct.pack_into("<I", ef.objects[c.index - 1], at + f.offset, sid)
        if effects:
            mod = names[MODIFIER]
            ef.set_value(mod, "modifier_id", effects[0])
            for n, key in enumerate(effects[1:], 2):
                # a copy of the first: its amount still reads this listener
                more = f"{pre} Effect {n}"
                ef.clone([mod], rename={mod: more}, seed=f"{seed}:{sid:08x}:{n}")
                ef.set_value(more, "modifier_id", key)
                ef.add_ref(state, "while_active", more)
        else:
            _drop(ef, state, names[MODIFIER])
        if fx:
            set_fx(ef, names[FX], fx, old=vfx)
        else:
            _drop(ef, state, names[FX])
    except (GE.EntityEditError, AbilityError) as e:
        raise StatusFxError(f"status {name!r}: {e}") from e


def collect(mods) -> list[tuple[str, dict]]:
    """``(mod id, row)`` for every enabled mod's staged status with an effect
    or a look (``effects`` / ``fx``), in mod load order."""
    import json
    import sys

    from .status_table import ROWS_FILE, STAGING
    out = []
    for m in mods:
        path = m.assets_dir / STAGING / ROWS_FILE
        if not m.enabled or not path.is_file():
            continue
        try:
            rows = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as ex:
            print(f"  [warn] {m.id}: unreadable status rows: {ex}", file=sys.stderr)
            continue
        out += [(m.id, r) for r in rows if r.get("effects") or r.get("fx")]
    return out


def patch(raw: bytes, rows: list[tuple[str, dict]]) -> bytes:
    """Character_Common ``raw`` with a chain per row."""
    ef = GE.EntityFile(raw, SCOPE)
    for mod_id, r in rows:
        add_chain(ef, sid=int(r["id"]), name=str(r["name"]),
                  effects=[int(k) for k in r.get("effects") or []],
                  fx=str(r.get("fx") or ""), seed=f"rsmm-status:{mod_id}")
    return ef.to_bytes()


def sync_status_fx(entity, dry_run: bool, mods, owner: str | None = None) -> int:
    """Put every enabled mod's status chains into ``entity``, the installed
    Character_Common file; with none, put the vanilla file back. Rebuilt from
    the pristine ``.rsmm.bak`` each apply, as ``status_table.sync_status_table``
    is. ``owner`` names a mod that replaces the whole file: left alone."""
    import shutil
    import sys

    from .paths import BACKUP_SUFFIX

    rows = collect(mods)
    if entity is None or not entity.exists():
        return 0
    if owner:
        if rows:
            print(f"  [warn] {owner} replaces Character_Common; the status effects of "
                  f"{len({m for m, _r in rows})} mod(s) are not added to it", file=sys.stderr)
        return 0
    bak = entity.with_name(entity.name + BACKUP_SUFFIX)
    if not rows:
        if bak.exists():
            if not dry_run:
                shutil.copy2(bak, entity)
                bak.unlink()
            print("  [status] restored the vanilla Character_Common")
            return 1
        return 0
    pristine = (bak if bak.exists() else entity).read_bytes()
    try:
        patched = patch(pristine, rows)
    except StatusFxError as e:
        print(f"  [warn] status effects not added: {e}", file=sys.stderr)
        return 0
    if patched == entity.read_bytes():
        return 0
    print(f"  [status] {'would add' if dry_run else 'adding'} the effects of "
          f"{len(rows)} status(es) to Character_Common")
    if not dry_run:
        if not bak.exists():
            shutil.copy2(entity, bak)
        entity.write_bytes(patched)
    return 1
