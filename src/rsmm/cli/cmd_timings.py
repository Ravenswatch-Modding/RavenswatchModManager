"""`rsmm timings <Hero>` — when things happen in a shipped hero's moves.

For each animation part: the clip, its length, when its hit goes live,
COMBO_LINK (the next press chains), ABILITY_EXIT (the hero may move) and
every other moment on its timeline. Copy these into `at`, `hit_at`,
`link_at`, `exit_at` and `duration` instead of guessing.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict


def _num(x: float | None) -> str:
    return "-" if x is None else f"{x:g}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rsmm timings", description=__doc__.split("\n\n")[0])
    ap.add_argument("hero", help="a shipped hero: Kintaro, Piper, Snow_Queen ...")
    ap.add_argument("--match", default="", help="only parts or clips matching this regex")
    ap.add_argument("--all", action="store_true",
                    help="every moment, not only the ones after 0 s")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    from rsmm.engine import clip_timeline as CT
    rx = re.compile(args.match, re.I)
    rows = [t for t in CT.hero_timelines(args.hero)
            if not args.match or rx.search(t.part) or rx.search(t.clip)]
    if not rows:
        print(f"no timelines for {args.hero!r}"
              + (f" matching {args.match!r}" if args.match else "")
              + " (a shipped hero's name, as `rsmm templates` lists them)", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps([{**asdict(t), "active_at": t.active_at, "link_at": t.link_at,
                           "exit_at": t.exit_at} for t in rows], indent=1))
        return 0
    for t in rows:
        print(f"{t.part}\n  clip {t.clip}  length {t.length:g} s  hit {_num(t.active_at)}  "
              f"link {_num(t.link_at)}  exit {_num(t.exit_at)}")
        for m in t.moments:
            if args.all or m.at > 0:
                print(f"    {m.at:>6.3f}  {m.what}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
