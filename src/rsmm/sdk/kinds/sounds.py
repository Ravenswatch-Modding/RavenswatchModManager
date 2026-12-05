"""**Sound** — replace a game sound with your own ``.ogg``, or add a new one.

The game's sounds live in FMOD banks (``Audio/<Name>.bank``). This kind
rebuilds the bank that holds each named event with your file spliced in
over every sound the event can play (all its random variants, nested events
included), and writes it into the mod at ``Audio/<Name>.bank`` so ``apply``
installs it like any other override and ``restore`` puts the original back.
Format work lives in :mod:`rsmm.engine.fmod_bank`.

Fields (at least one):
    ``sounds`` (table)  replace: ``{ "event:/…" = "sounds/file.ogg" }``.
                        Keys are FMOD event paths (``rsmm sound list
                        <filter>`` prints them); values are Ogg Vorbis files
                        relative to the mod root.
    ``adds``   (table)  new sounds: ``{ "<slot>" = "sounds/file.ogg" }``.
                        FMOD banks cannot gain events, so a new sound takes
                        one of the ``Master`` events the game never plays
                        (``rsmm sound slots`` lists them). The event is
                        switched to play only your file; play it from Lua
                        with ``R.audio.play("<slot>")``.

The ``.ogg`` must be encoded with settings the game's FMOD knows (libvorbis,
32 / 44.1 / 48 kHz, mono or stereo); anything else fails the build with the
ffmpeg command that fixes it. ``rsmm sound check <file>`` tests one.

Traps:
* A sound can be shared by several events; replacing it changes all of them.
* 911 sounds have a copy in more than one bank. If FMOD plays the other copy,
  the replacement stays silent; the build logs which banks also hold it.
* Two mods that change the same bank conflict like any two overrides of one
  file: the later one wins. Every mod that adds sounds changes ``Master``, so
  only one such mod works at a time.
* An added sound's HASH entry is the CRC32 of its data; what FMOD's own hash
  is, is unknown.

Confidence: ``experimental`` — every shipped sound round-trips byte-for-byte
through ogg and back and an unchanged bank rebuilds byte-identical, but no
replaced sound has been heard in game yet.
"""

from __future__ import annotations

import logging
from pathlib import Path

from ...engine import fmod_bank as F
from ..content import ContentDef, ContentError, written_this_run

_log = logging.getLogger(__name__)


def _source(out_dir: Path, rel, defn_id: str) -> Path:
    if not isinstance(rel, str) or not rel:
        raise ContentError(f"sound {defn_id}: each value must be a path to an .ogg, got {rel!r}")
    clean = rel.replace("\\", "/")
    if ".." in clean.split("/"):
        raise ContentError(f"sound {defn_id}: {rel!r} may not escape the mod")
    p = out_dir.parent / Path(*clean.split("/"))
    if not p.is_file():
        raise ContentError(f"sound {defn_id}: {rel!r} is not in this mod (expected {p})")
    return p


def _shared_elsewhere(ref: F.SoundRef) -> list[str]:
    """Other banks holding a copy of the same waveform (same WAV GUID)."""
    bm = F.bank_model(ref.bank)
    w = next((w for w in bm.waveforms.values()
              if (w.table, w.index) == (ref.table, ref.index)), None)
    if w is None:
        return []
    return [n for n in F.bank_names() if n not in (ref.bank, "Master.strings")
            and w.guid in F.bank_model(n).waveforms]


def emit(mod_id: str, defn: ContentDef, out_dir: Path) -> list[Path]:
    sounds = defn.fields.get("sounds", {})
    adds = defn.fields.get("adds", {})
    if not isinstance(sounds, dict) or not isinstance(adds, dict) or not (sounds or adds):
        raise ContentError(f"sound {defn.id}: needs `sounds` (replace) or `adds` (new) — a table "
                           '{ "event:/…" = "sounds/file.ogg" }')
    try:
        names = {p.lower(): g for g, p in F.strings().items()}
        index = F.event_index()
        setups = F.setup_headers()
        plan: dict[str, dict[tuple[int, int], bytes]] = {}
        for path, rel in sounds.items():
            guid = names.get(str(path).lower())
            if guid is None or not str(path).startswith("event:/"):
                raise ContentError(f"sound {defn.id}: {path!r} is not a game event "
                                   "(`rsmm sound list` prints them)")
            refs = F.event_sounds(guid, index=index)
            if not refs:
                raise ContentError(f"sound {defn.id}: {path} plays no sound from a bank "
                                   "(a voice line or a snapshot); nothing to replace")
            src = _source(out_dir, rel, defn.id)
            try:
                one = F.ogg_to_fsb5(src.read_bytes(), setups)
            except F.FmodBankError as e:
                raise ContentError(f"sound {defn.id}: {rel}: {e}") from e
            for r in refs:
                plan.setdefault(r.bank, {})[(r.table, r.index)] = one
                if also := _shared_elsewhere(r):
                    _log.warning("sound %s: %s sound %d is also in %s; if the game plays that "
                                 "copy the replacement will not be heard",
                                 defn.id, r.bank, r.index, ", ".join(also))
        new_events: list[tuple[bytes, bytes]] = []
        slots = {p.lower(): p for p in F.NEW_SOUND_SLOTS}
        for path, rel in adds.items():
            slot = slots.get(str(path).lower())
            if slot is None:
                raise ContentError(f"sound {defn.id}: {path!r} is not a free slot "
                                   "(`rsmm sound slots` lists them)")
            src = _source(out_dir, rel, defn.id)
            try:
                one = F.ogg_to_fsb5(src.read_bytes(), setups, name=src.stem)
            except F.FmodBankError as e:
                raise ContentError(f"sound {defn.id}: {rel}: {e}") from e
            new_events.append((names[slot.lower()], one))
        written = []
        for bank in sorted(set(plan) | ({F.NEW_SOUND_BANK} if new_events else set())):
            dest = out_dir / Path(*F.bank_rel(bank).split("/"))
            data = dest.read_bytes() if written_this_run(dest) else F.read_bank(bank)
            if bank in plan:
                data = F.replace_sounds(data, plan[bank])
            if bank == F.NEW_SOUND_BANK:
                for guid, one in new_events:
                    data = F.bank_add_sound_event(data, guid, one)[0]
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            written.append(dest)
        return written
    except F.FmodBankError as e:
        raise ContentError(f"sound {mod_id}/{defn.id}: {e}") from e
