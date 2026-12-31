#!/usr/bin/env python3
"""Announce the breaking SDK changes waiting on `prerelease/breaking`.

Reads `data/changelog_pending.json` (the breaking PRs park their items there)
and posts one message to a Discord webhook: what breaks, the planned merge date
into `main`, and how to test the pre-release loader. Run by
`.github/workflows/announce-breaking.yml`.

Env:
  DISCORD_ANNOUNCE_WEBHOOK_URL  the announcements channel's webhook (not needed with --dry-run)

Usage:
  scripts/announce_breaking.py --merge-date 2026-12-17 [--thread-name "..."] [--dry-run]

Stdlib only: the workflow runs it without installing anything.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

PENDING = Path(__file__).resolve().parent.parent / "data" / "changelog_pending.json"
WEBHOOK_ENV = "DISCORD_ANNOUNCE_WEBHOOK_URL"
LIMIT = 2000  # Discord's cap on one message's content


def breaking_items(doc: dict) -> list[dict]:
    items = []
    for entry in doc.get("entries", []):
        if isinstance(entry, dict):
            items.extend(b for b in entry.get("breaking", []) if isinstance(b, dict))
    return items


def item_line(b: dict) -> str:
    # The wording `rsmm changelog` and `rsmm update-loader` print.
    effect = str(b.get("effect", "")).replace("_", " ")
    return f"- ! breaking: {b.get('target')} ({effect}) -> {b.get('replacement')}"


def build_messages(items: list[dict], merge_date: str) -> list[str]:
    """The announcement as one or more messages of at most LIMIT characters.

    Split on line boundaries so an item is never cut in two; a single line
    longer than the limit is split too, because dropping its tail would hide
    part of a breaking change.
    """
    lines = [
        f"**Breaking SDK changes land on main on {merge_date}**",
        "These are on `prerelease/breaking` now. Test your mods against them before that date:",
        "`rsmm update-loader --channel pre`",
        "(`rsmm update-loader` goes back to the normal loader.)",
        "",
        *(item_line(b) for b in items),
    ]
    pieces = []
    for line in lines:
        pieces.extend(line[i:i + LIMIT] for i in range(0, max(len(line), 1), LIMIT))
    messages, current = [], ""
    for line in pieces:
        candidate = f"{current}\n{line}" if current else line
        if len(candidate) > LIMIT:
            messages.append(current)
            current = line
        else:
            current = candidate
    messages.append(current)
    return messages


def post(url: str, payload: dict) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), method="POST",
        # Discord answers the default Python user agent with a 403.
        headers={"Content-Type": "application/json", "User-Agent": "rsmm-announce-breaking"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
    return json.loads(body) if body else {}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--merge-date", required=True,
                    help="YYYY-MM-DD, when prerelease/breaking merges into main")
    ap.add_argument("--thread-name", default="",
                    help="post as a new thread (forum channels); omitted for a plain channel")
    ap.add_argument("--pending", type=Path, default=PENDING)
    ap.add_argument("--dry-run", action="store_true", help="print the messages, post nothing")
    a = ap.parse_args(argv)

    try:
        datetime.date.fromisoformat(a.merge_date)
    except ValueError:
        print(f"--merge-date must be YYYY-MM-DD, got {a.merge_date!r}", file=sys.stderr)
        return 2
    try:
        items = breaking_items(json.loads(a.pending.read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:
        print(f"cannot read {a.pending}: {e}", file=sys.stderr)
        return 1
    if not items:
        print(f"no breaking items in {a.pending}: nothing to announce", file=sys.stderr)
        return 1

    messages = build_messages(items, a.merge_date)
    if a.dry_run:
        for n, m in enumerate(messages, 1):
            print(f"--- message {n}/{len(messages)} ({len(m)} chars) ---\n{m}")
        return 0

    url = os.environ.get(WEBHOOK_ENV, "").strip()
    if not url.startswith("https://"):
        print(f"{WEBHOOK_ENV} is not set to an https webhook URL", file=sys.stderr)
        return 2
    try:
        thread_id = ""
        for n, m in enumerate(messages):
            payload = {"username": "RSMM", "content": m,
                       # Mentions in a pending item's text must not ping anyone.
                       "allowed_mentions": {"parse": []}}
            target = url
            if n == 0 and a.thread_name:
                payload["thread_name"] = a.thread_name
            if n == 0:
                # wait=true returns the message; in a forum its channel_id is
                # the new thread, which the follow-up messages must join.
                target = f"{url}?wait=true"
            elif thread_id:
                target = f"{url}?thread_id={thread_id}"
            sent = post(target, payload)
            if n == 0 and a.thread_name:
                thread_id = str(sent.get("channel_id", ""))
    except (urllib.error.URLError, OSError, ValueError) as e:
        # The URL carries the webhook secret; say what failed, not where.
        print(f"posting to Discord failed: {type(e).__name__}", file=sys.stderr)
        return 1
    print(f"posted {len(messages)} message(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
