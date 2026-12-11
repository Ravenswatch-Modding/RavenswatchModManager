"""`rsmm templates` — every shipped button a hero written from scratch can lend.

    rsmm templates                       every hero's buttons, one line each
    rsmm templates Red                   Scarlet's buttons
    rsmm templates Red --button "Wolf Primary"
                                         one button: what it copies, what it
                                         spawns, its clips and numbers (the knobs
                                         `clips` / `values` take)

A button names one as ``template = "<Hero>: <button>"`` in
``[content.frame.abilities.<slot>]`` (engine/ability_template.py).
"""

from __future__ import annotations

import argparse
import json
import sys


def _read(ref: str):
    from rsmm.engine import corpus
    return corpus.read("EntitySettings/" + ref.replace("\\", "/") + ".EntitySettingsResource.gen")


def _cut_groups(cuts: list[str]) -> list[tuple[str, int]]:
    """Cut links by the donor group they reached, worded for a modder:
    a ``Skill ...`` group is a donor talent, which won't change the lent
    button; anything else is donor-only behaviour the button loses."""
    by: dict[str, int] = {}
    for c in cuts:
        path = c.split(" -> ", 1)[-1].split("] ", 1)[-1]
        parts = path.split("\\")
        group = parts[1] if len(parts) > 2 else parts[-1]
        what = (f"{group}: a donor talent; it won't change this button"
                if group.startswith("Skill ") else f"{group}: donor-only, the button loses it")
        by[what] = by.get(what, 0) + 1
    return sorted(by.items(), key=lambda kv: -kv[1])


def trial_cuts(hero: str, button: str) -> list[str]:
    """Lend ``hero``'s ``button`` into a blank hero written from scratch and
    return the links the copy had to cut ("part -> what it named"): what the
    lent button will no longer do (a talent hook, a HUD read, a donor-only
    part). The same cut a real build makes."""
    from rsmm.engine import ability_template as AT
    from rsmm.engine import hero_frame as HF
    from rsmm.engine import talent_writer as TW
    from rsmm.engine.entity_graph_edit import EntityFile
    ef = EntityFile(HF.main_frame("Heroes\\Hero_T\\Hero_T_FX.entity.ot",
                                  HF.guid("Hero_T", "main")), "Hero_T")
    TW.TalentWriter(ef, "k", "Kit").state(HF.KIT_EVENT, flags=TW.EVENT)
    hc = HF.common(_read)
    slot = "Primary Ability Controller"
    HF.fill_slot(ef, hc, slot, seed="t")
    return AT.lend(ef, hc, _read, AT.Template(hero, button), slot_ctl=slot, seed="t",
                   sink=HF.KIT_EVENT).cut


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rsmm templates", description=__doc__.split("\n\n")[0])
    ap.add_argument("hero", nargs="?", help="a hero's folder name: Red, Kintaro, Geppetto ...")
    ap.add_argument("--button", help="one button: its clips and numbers")
    ap.add_argument("--cuts", action="store_true",
                    help="with --button: lend it into a blank hero and list the links the "
                         "copy cuts (what the lent button will no longer do)")
    ap.add_argument("--json", action="store_true", help="the catalog as JSON")
    args = ap.parse_args(argv)

    from rsmm.engine import ability_template as AT
    try:
        entries = AT.catalog(_read, [args.hero.removeprefix("Hero_")] if args.hero else None)
    except AT.TemplateError as e:
        print(e, file=sys.stderr)
        return 1
    if args.button:
        entries = [e for e in entries if args.button in e.names]
        if not entries:
            print(f"no button {args.button!r} (rsmm templates {args.hero or ''} lists them)",
                  file=sys.stderr)
            return 1
    if not entries:
        print("no hero buttons found (no game install or mirror?)", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps([e.__dict__ for e in entries], indent=1))
        return 0
    for e in entries:
        alias = f"  (also: {', '.join(n for n in e.names if n != e.button)})" \
            if len(e.names) > 1 else ""
        print(f'template = "{e.hero}: {e.button}"{alias}')
        if not args.button:
            continue
        print(f"  starts: {e.entry}")
        lay = ", ".join(f"{n} {k}" for k, n in e.layers.items() if n)
        print(f"  copies: {e.parts} parts" + (f" ({lay})" if lay else ""))
        if e.spawns:
            print("  spawns (separate entities; their own look and sound come with them):")
            for s in e.spawns:
                print(f"    {s}")
        from rsmm.sdk.kinds.heros import DLC_HEROES
        if e.hero in DLC_HEROES:
            print("  refused: a paid DLC hero; a mod can't lend its buttons")
        elif args.cuts:
            try:
                cuts = trial_cuts(e.hero, e.button)
            except AT.TemplateError as err:
                print(f"  cuts: the lend fails: {err}")
            else:
                print(f"  cuts: {len(cuts)} link(s) the copy drops, by what they reached"
                      if cuts else "  cuts: none")
                for what, n in _cut_groups(cuts):
                    print(f"    {n:3}  {what}")
        print("  clips (clips = { \"<clip>\" = \"<new clip>\" }):")
        for c in e.clips:
            print(f"    {c.rsplit(chr(92), 1)[-1]}    {c}")
        print("  numbers (values = { \"<part>\" = <number> }):")
        for k, v in sorted(e.values.items()):
            print(f"    {k} = {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
