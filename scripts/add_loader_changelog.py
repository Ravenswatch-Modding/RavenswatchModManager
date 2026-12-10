#!/usr/bin/env python3
"""Record a loader-channel publish in the release-notes feed.

The loader DLL and Lua SDK ship out of band (`scripts/publish_loader.sh`), so a
scripting fix reaches every user with no app release in between — and until now
it reached them silently. Release notes were keyed by APP version, and the
desktop dialog clamps those to the version the user is running, so a note about
a loader build either had to be filed under a release it was not part of, or go
unread.

This writes a CHANNEL note instead: an entry carrying `loader_version` (and no
app `version`), which clients show based on the loader the user has planted.
`data/changelog.json` stays the single source — the same file the sidecar
bundles and `publish_changelog.sh` uploads — so the note cannot drift from what
the app ships with.

Idempotent: re-running for a loader version that already has an entry replaces
it rather than stacking duplicates, which is what a re-publish of the same
version should mean.

Usage:
    python scripts/add_loader_changelog.py --loader-version 8 \
        --summary "..." --highlight "..." [--highlight "..."] [--date YYYY-MM-DD]

A PR that breaks the Lua SDK cannot know which loader version it will ship in,
so it appends to `data/changelog_pending.json` instead. Publishing a channel
version moves that channel's pending items into the new entry (highlights after
the --highlight ones, breaking items concatenated) and removes them from the
pending file. App-version entries leave it untouched.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date as _date
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FEED = REPO / "data" / "changelog.json"
PENDING = REPO / "data" / "changelog_pending.json"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument("--loader-version", type=int)
    which.add_argument("--cli-version", type=int,
                       help="a CLI-channel note (scripts/publish_cli.py) instead")
    which.add_argument("--app-version",
                       help="an app release's note (after scripts/bump-version.py)")
    ap.add_argument("--summary", required=True, help="one sentence, shown as the subtitle")
    ap.add_argument("--highlight", action="append", default=[],
                    help="a bullet; repeat for more (required unless pending items supply some)")
    ap.add_argument("--date", default=_date.today().isoformat())
    ap.add_argument("--feed", default=str(FEED))
    ap.add_argument("--pending", default=str(PENDING))
    a = ap.parse_args(argv)

    channel = ("loader" if a.loader_version is not None
               else "cli" if a.cli_version is not None else None)
    pending_path = Path(a.pending)
    pending_doc: dict = {"entries": []}
    taken: list[dict] = []
    left: list = []
    if channel:
        if pending_path.exists():
            pending_doc = json.loads(pending_path.read_text(encoding="utf-8"))
        pending_entries = pending_doc.get("entries")
        if not isinstance(pending_entries, list):
            print(f"{pending_path} has no 'entries' list", file=sys.stderr)
            return 1
        for item in pending_entries:
            if isinstance(item, dict) and item.get("channel") == channel:
                taken.append(item)
            else:
                left.append(item)
    highlights = list(a.highlight)
    breaking: list = []
    for item in taken:
        highlights.extend(h for h in item.get("highlights", []) if isinstance(h, str))
        breaking.extend(item.get("breaking", []))

    if not highlights:
        print("at least one --highlight is required (an entry with nothing to "
              "say is dropped by the client parser)", file=sys.stderr)
        return 2

    path = Path(a.feed)
    doc = json.loads(path.read_text(encoding="utf-8"))
    entries = doc.get("entries")
    if not isinstance(entries, list):
        print(f"{path} has no 'entries' list", file=sys.stderr)
        return 1

    entry = {
        # Explicitly empty rather than absent. The client parser normalises a
        # missing version to "" anyway, but the desktop imports this file
        # DIRECTLY as typed data — an absent key makes the entry a different
        # shape from every other one and fails the build.
        "version": a.app_version or "",
        "date": a.date,
        "summary": a.summary,
        "highlights": highlights,
    }
    if breaking:
        entry["breaking"] = breaking
    if a.cli_version is not None:
        entry["cli_version"] = a.cli_version
    else:
        # An app release names the loader it bundles, like every release note.
        entry["loader_version"] = (a.loader_version if a.loader_version is not None else
                                   json.loads((REPO / "data/loader_version.json")
                                              .read_text(encoding="utf-8"))["loader_version"])
    sys.path.insert(0, str(REPO / "src"))
    from rsmm.engine.changelog_feed import entry_key
    key = entry_key(entry)
    # Replace an existing note for this loader version; otherwise it goes on
    # top, because the feed is newest-first and a channel publish is the most
    # recent thing that happened.
    kept = [e for e in entries
            if not (isinstance(e, dict) and entry_key(e) == key)]
    replaced = len(kept) != len(entries)
    # The client reads at most MAX_ENTRIES and silently drops the rest, and
    # publish_changelog.sh refuses a feed it would truncate -- so a full feed
    # (50 entries on 2026-10-08) failed the loader v29 publish AFTER the
    # loader itself had shipped. Retire the OLDEST notes here instead: the
    # feed is newest-first, so the tail is what no client would show anyway.
    from rsmm.engine.changelog_feed import MAX_ENTRIES
    doc["entries"] = [entry, *kept][:MAX_ENTRIES]
    retired = len(kept) + 1 - len(doc["entries"])
    doc["generated"] = a.date

    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if taken:
        pending_doc["entries"] = left
        pending_path.write_text(
            json.dumps(pending_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Validate through the client parser, so a note that would be dropped on a
    # user's machine fails here instead of shipping.
    from rsmm.engine.changelog_feed import ChangelogError, parse

    try:
        feed = parse(path.read_bytes())
    except ChangelogError as e:
        print(f"the feed no longer parses: {e}", file=sys.stderr)
        return 1
    if not any(entry_key(e) == key for e in feed["entries"]):
        print("the new entry was dropped by the parser (too long? empty?)", file=sys.stderr)
        return 1
    parsed = next(e for e in feed["entries"] if entry_key(e) == key)
    kept_breaking = len(parsed.get("breaking", []))
    if kept_breaking != len(breaking):
        print(f"the parser dropped {len(breaking) - kept_breaking} of {len(breaking)} "
              "breaking item(s) (bad kind/effect, empty field, or more than the cap?)",
              file=sys.stderr)
        return 1

    print(f"{'replaced' if replaced else 'added'} {key} note in {path}")
    if retired:
        print(f"  retired the {retired} oldest note(s): the client shows {MAX_ENTRIES} at most")
    print(f"  {a.summary}")
    for h in highlights:
        print(f"  - {h[:96]}{'…' if len(h) > 96 else ''}")
    print("\nNow publish it:  scripts/publish_changelog.sh")
    return 0


if __name__ == "__main__":
    sys.exit(main())
