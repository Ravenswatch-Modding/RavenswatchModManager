"""**Sound** — replace what a game sound event plays with your own ``.ogg``.

The game's sounds live in FMOD banks (``Audio/<Name>.bank``). This kind
rebuilds the bank that holds each named event with your file spliced in
over every sound the event can play (all its random variants, nested events
included), and writes it into the mod at ``Audio/<Name>.bank`` so ``apply``
installs it like any other override and ``restore`` puts the original back.
Format work lives in :mod:`rsmm.engine.fmod_bank`.

Fields:
    ``sounds`` (table, required)  ``{ "event:/…" = "sounds/file.ogg" }``.
                                  Keys are FMOD event paths (``rsmm sound
                                  list <filter>`` prints them); values are
                                  Ogg Vorbis files relative to the mod root.

The ``.ogg`` must be encoded with settings the game's FMOD knows (libvorbis,
32 / 44.1 / 48 kHz, mono or stereo); anything else fails the build with the
ffmpeg command that fixes it. ``rsmm sound check <file>`` tests one.

Traps:
* A sound can be shared by several events; replacing it changes all of them.
* 911 sounds have a copy in more than one bank. If FMOD plays the other copy,
  the replacement stays silent; the build logs which banks also hold it.
* Two mods that change the same bank conflict like any two overrides of one
  file: the later one wins.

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
    sounds = defn.fields.get("sounds")
    if not isinstance(sounds, dict) or not sounds:
        raise ContentError(f"sound {defn.id}: needs a `sounds` table "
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
        written = []
        for bank, new in sorted(plan.items()):
            dest = out_dir / Path(*F.bank_rel(bank).split("/"))
            base = dest.read_bytes() if written_this_run(dest) else F.read_bank(bank)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(F.replace_sounds(base, new))
            written.append(dest)
        return written
    except F.FmodBankError as e:
        raise ContentError(f"sound {mod_id}/{defn.id}: {e}") from e
