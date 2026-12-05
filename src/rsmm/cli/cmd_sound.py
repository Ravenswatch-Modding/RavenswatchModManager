"""`rsmm sound` — find the game's sound events, export them, check your .ogg.

    rsmm sound list [filter]           event paths (case-insensitive substring)
    rsmm sound show <event>            the bank sounds an event can play
    rsmm sound export <event> [-o D]   those sounds as .ogg files (no re-encode)
    rsmm sound check <file.ogg>        can the game's FMOD play this file?
    rsmm sound slots                   events free for a NEW sound (`adds`)

A `kind = "sound"` content block takes the event paths printed here. See
`rsmm.engine.fmod_bank` and `rsmm.sdk.kinds.sounds`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rsmm.cli import _term
from rsmm.engine import fmod_bank as F


def _event(path: str) -> bytes:
    guid = F.guid_of(path)
    if guid is None:
        raise F.FmodBankError(f"{path!r} is not a game event (try `rsmm sound list`)")
    return guid


def _list(args, st) -> int:
    needle = (args.filter or "").lower()
    rows = sorted(p for p in F.strings().values()
                  if p.startswith("event:/") and needle in p.lower())
    for p in rows:
        print(p)
    if sys.stdout.isatty():
        print(st.dim(f"{len(rows)} events"))
    return 0


def _show(args, st) -> int:
    refs = F.event_sounds(_event(args.event))
    if not refs:
        print("plays no bank sound (voice line, snapshot or programmer sound)")
        return 0
    fsbs: dict[tuple[str, int], list] = {}
    for r in refs:
        key = (r.bank, r.table)
        if key not in fsbs:
            fsbs[key] = F.fsb5_subsounds(F.bank_fsb(F.read_bank(r.bank), r.table))
        s, _ = fsbs[key][r.index]
        print(f"{r.bank:<16} #{r.index:<5} {s.samples / s.rate:6.2f}s "
              f"{s.rate}Hz {s.channels}ch  {st.dim(s.name)}")
    return 0


def _export(args, st) -> int:
    refs = F.event_sounds(_event(args.event))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    banks: dict[str, bytes] = {}
    for r in refs:
        bank = banks.setdefault(r.bank, F.read_bank(r.bank))
        dest = out / f"{r.bank}_{r.index}.ogg"
        dest.write_bytes(F.sound_ogg(r, bank))
        print(f"{st.ok('wrote')} {dest}")
    return 0


def _check(args, st) -> int:
    info = F.ogg_info(Path(args.file).read_bytes(), F.setup_headers())
    print(f"{info.rate} Hz, {info.channels} ch, {info.samples / info.rate:.2f}s")
    if not info.in_table:
        print(st.err(f"the game cannot play this encoding; {F.SUPPORTED_HINT}"))
        return 1
    print(st.ok("ok: fits the game's FMOD"))
    return 0


def _slots(args, st) -> int:
    for p in F.NEW_SOUND_SLOTS:
        print(p)
    if sys.stdout.isatty():
        print(st.dim(f"{len(F.NEW_SOUND_SLOTS)} slots in {F.NEW_SOUND_BANK}; "
                     'use one as a key of `adds`, then R.audio.play("<slot>")'))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rsmm sound",
                                 description="game sound events for a `sound` content block")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list", help="event paths")
    p.add_argument("filter", nargs="?")
    p = sub.add_parser("show", help="sounds an event can play")
    p.add_argument("event")
    p = sub.add_parser("export", help="an event's sounds as .ogg")
    p.add_argument("event")
    p.add_argument("-o", "--out", default=".")
    p = sub.add_parser("check", help="can the game play this .ogg?")
    p.add_argument("file")
    sub.add_parser("slots", help="events free for a new sound")
    args = ap.parse_args(argv)
    st = _term.Style()
    try:
        run = {"list": _list, "show": _show, "export": _export, "check": _check,
               "slots": _slots}[args.cmd]
        return run(args, st)
    except (F.FmodBankError, OSError) as e:
        print(f"rsmm sound: {e}", file=sys.stderr)
        return 1
