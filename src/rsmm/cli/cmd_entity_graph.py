"""`rsmm entity-graph` — read an entity's components and their links.

    rsmm entity-graph Piper                          groups and their sizes
    rsmm entity-graph Piper --group "Ability Primary"      one group, with links
    rsmm entity-graph Piper --closure "Ability Primary"    everything it pulls in
    rsmm entity-graph Piper --show "Ability Secondary Active Timer"   one component's fields
    rsmm entity-graph Piper --show "..." --tokens    the same body as raw typed tokens
    rsmm entity-graph Piper --json piper.json              the whole graph
    rsmm entity-graph --mod my-hero                  the entities a mod built (after apply)
    rsmm entity-graph --mod my-hero Hero_My_Pet --group "Ability Defensive"

An argument is a hero name (Piper, Juliet, ...) or an entity reference
(``Heroes\\Hero_Piper\\Hero_Piper_Projectile.entity.ot``). This is the reader
the ability editor is built on (engine/entity_graph.py).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _entity_rel(arg: str) -> tuple[str, str] | None:
    from rsmm.engine import corpus
    if arg.endswith(".entity.ot"):
        rel = "EntitySettings/" + arg.replace("\\", "/") + ".EntitySettingsResource.gen"
        return rel, arg.rsplit("\\", 1)[-1][:-len(".entity.ot")]
    for folder in sorted({r.split("/")[2] for r in corpus.rels("EntitySettings/Heroes/Hero_")}):
        if folder.replace("_", "").lower() == ("hero" + arg).replace("_", "").lower():
            rel = f"EntitySettings/Heroes/{folder}/{folder}.entity.ot.EntitySettingsResource.gen"
            return rel, folder
    return None


_GEN = ".entity.ot.EntitySettingsResource.gen"


def _mod_entities(mod: str) -> dict[str, Path]:
    """The entities a mod built, stem -> file: what ``apply`` emitted under
    ``mods/<id>/assets``, so an author can check the output, not the donor."""
    from rsmm.engine import paths
    assets = paths.mods_dir() / mod / "assets"
    return {p.name[:-len(_GEN)]: p for p in sorted(assets.rglob("*" + _GEN))}


def _describe(c, index) -> list[str]:
    lines = [f"  {c.name}  ({c.cls.removeprefix('oCEntityCpnt').removesuffix('Settings')})"]
    if c.override:
        lines.append(f"      overrides {c.override.path}")
    for r in c.refs:
        where = "" if r.guid in index else "  [outside]"
        lines.append(f"      -> {r.path}{where}")
    for lit in c.literals[:6]:
        lines.append(f"      = {lit}")
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rsmm entity-graph", description=__doc__.split("\n\n")[0])
    ap.add_argument("entity", nargs="?", help="hero name or entity reference "
                    "(with --mod: the entity's file stem, or its hero's name)")
    ap.add_argument("--mod", help="read the entities this mod built (run apply first); "
                    "no entity lists them")
    ap.add_argument("--group", help="list one group's components with their links")
    ap.add_argument("--closure", help="list everything a group transitively pulls in")
    ap.add_argument("--show", help="one component's fields (named where the class is known)")
    ap.add_argument("--tokens", action="store_true",
                    help="with --show: the body as raw typed tokens instead of fields")
    ap.add_argument("--json", type=Path, help="write the whole graph as JSON")
    args = ap.parse_args(argv)

    from rsmm.engine import corpus
    from rsmm.engine import entity_graph as EG

    if args.mod:
        built = _mod_entities(args.mod)
        if not built:
            print(f"mod {args.mod!r} has no built entities; run `rsmm apply` first",
                  file=sys.stderr)
            return 1
        if not args.entity:
            print("\n".join(built))
            return 0
        stem = next((k for k in (args.entity, f"Hero_{args.entity}") if k in built), None)
        if stem is None:
            print(f"mod {args.mod!r} built no {args.entity!r}; have: {', '.join(built)}",
                  file=sys.stderr)
            return 1
        raw, name = built[stem].read_bytes(), stem
    else:
        if not args.entity:
            ap.error("entity is required (or --mod <id>)")
        found = _entity_rel(args.entity)
        raw = corpus.read(found[0]) if found else None
        if raw is None:
            print(f"no entity {args.entity!r} in the corpus or the game install", file=sys.stderr)
            return 1
        name = found[1]
    g = EG.parse(raw, name)
    index = g.by_guid()
    groups = g.groups()

    if args.json:
        args.json.write_text(json.dumps({"entity": g.name, "components": [
            {"index": c.index, "class": c.cls, "group": c.group, "name": c.name,
             "guid": c.guid.hex(),
             "override": c.override.path if c.override else None,
             "refs": [{"path": r.path, "guid": r.guid.hex(), "internal": r.guid in index}
                      for r in c.refs],
             "literals": c.literals} for c in g.components]}, indent=1), encoding="utf-8")
        print(f"{args.json}: {len(g.components)} components")
        return 0

    if args.show:
        hits = [c for c in g.components if c.name == args.show]
        if not hits:
            print(f"no component named {args.show!r}", file=sys.stderr)
            return 1
        from rsmm.engine import entity_fields as EF
        for c in hits:
            print(f"{c.group}\\{c.name}  ({c.cls})")
            if args.tokens:
                for t in EG.tokens(c):
                    print(f"  +{t.offset:<5} {t.kind:7} {t.text}")
                continue
            for f in EF.fields(c):
                r = EF.readable(c.cls, f.name)
                name = f"{r} ({f.name})" if r != f.name else f.name
                print(f"  {name:<28} {f.kind:7} {f.text}")
        return 0

    for flag in (args.group, args.closure):
        if flag and flag not in groups:
            print(f"no group {flag!r}; have: {', '.join(sorted(groups))}", file=sys.stderr)
            return 1
    if args.group:
        for c in groups[args.group]:
            print("\n".join(_describe(c, index)))
        return 0
    if args.closure:
        got = g.closure(groups[args.closure])
        by: dict[str, int] = {}
        for c in got:
            by[c.group] = by.get(c.group, 0) + 1
        print(f"{args.closure}: pulls in {len(got)} components across {len(by)} groups")
        for grp, n in sorted(by.items(), key=lambda kv: -kv[1]):
            print(f"  {n:4}  {grp}")
        return 0

    edges = sum(len(c.refs) for c in g.components)
    print(f"{g.name}: {len(g.components)} components, {edges} links, {len(groups)} groups")
    for grp, cs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        print(f"  {len(cs):4}  {grp}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
