"""`rsmm numbers [<Hero>]` — a shipped hero's cooldowns, damage and radii.

With a hero: each button's cooldown, damage multipliers and radii with the
part each comes from. Without: one table of every shipped hero, to balance
a new hero against. A multiplier of 9 is `damage = 900` in a manifest.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict


def _cd(n) -> str:
    if n is None:
        return "-"
    if n.cooldown is not None:
        return f"{n.cooldown:g}"
    if n.cooldown_text:          # every number it can be, short: "6|45", "25-75"
        vals = list(dict.fromkeys(v.split(" s")[0] for v in n.cooldown_text.split(", ")))
        if len(vals) > 3:
            nums = [float(x) for v in vals for x in v.split("-")]
            return f"{min(nums):g}-{max(nums):g}"
        return "|".join(vals)
    return "computed" if n.cooldown_from else "-"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rsmm numbers", description=__doc__.split("\n\n")[0])
    ap.add_argument("hero", nargs="?", help="a shipped hero: Kintaro, Piper ... (none: all)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    from rsmm.engine import hero_numbers as HN
    slots = [s for s, _rx in HN.SLOTS]
    slots = slots[2:] + slots[1::-1]          # attack .. trait, ultimate, ultimate2
    if args.hero:
        nums = HN.hero_numbers(args.hero)
        if not nums:
            print(f"no shipped hero {args.hero!r}: one of "
                  f"{', '.join(h.removeprefix('Hero_') for h in HN.heroes())}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps({s: asdict(n) for s, n in nums.items()}, indent=1))
            return 0
        for s in slots:
            n = nums.get(s)
            if n is None:
                continue
            if n.cooldown_text:
                cd = f"{n.cooldown_text} (set by {n.cooldown_from})"
            elif n.cooldown_from:
                cd = f"computed, set by {n.cooldown_from}: {n.cooldown_why}"
            else:
                cd = _cd(n) + " s"
            print(f"{s.upper()}: cooldown {cd}")
            for part, v in n.damage:
                print(f"  damage x{v:g} (damage = {v * 100:g})  {part}")
            for part, v in n.radius:
                print(f"  radius {v:g} m  {part}")
        return 0
    rows = {h.removeprefix("Hero_"): HN.hero_numbers(h) for h in HN.heroes()}
    if args.json:
        print(json.dumps({h: {s: asdict(n) for s, n in r.items()} for h, r in rows.items()},
                         indent=1))
        return 0
    print("cooldown s / strongest damage multiplier, per button "
          "(x9 = damage 900; `rsmm numbers <Hero>` for every part)")
    print(f"{'':<12}" + "".join(f"{s:>16}" for s in slots))
    for h, r in rows.items():
        cells = []
        for s in slots:
            n = r.get(s)
            dmg = f"x{max(v for _p, v in n.damage):g}" if n and n.damage else "-"
            cells.append(f"{_cd(n) + ' / ' + dmg:>16}")
        print(f"{h:<12}" + "".join(cells))
    return 0


if __name__ == "__main__":
    sys.exit(main())
