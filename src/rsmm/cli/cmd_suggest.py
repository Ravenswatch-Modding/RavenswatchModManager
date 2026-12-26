"""`rsmm suggest <mod>` — hand-built patterns a frame hero key replaces.

Mods written before a key existed keep the long form: a debuff copied onto a
hit part by part, a talent rebuilt from cloned counters and timers, the same
fix repeated on every bomb. This reads the manifest (and its includes) and
points at each pattern it recognises, with the key that covers it and the
lines it appears on. It only prints; it never rewrites the manifest.

    rsmm suggest BloodWolf
    rsmm suggest BloodWolf --json

Each edit is read one line at a time, the way manifests write them
(``{ clone = [...], ... },``). An edit spread over several lines is skipped.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

_ISSUES = "https://github.com/Ravenswatch-Modding/RavenswatchModManager/issues/"
_POSITIONAL = re.compile(r"\.(?:value|ref|bytes|obj)_\d+\b|\baccessor\s*=\s*\d+")
_DOT_PART = re.compile(r"Remote Damage Owner|(?:Bleed|Burn|Poison) Modifier$")
_ENTITY_HEADER = re.compile(r'^\[content\.frame\.entities\.(?:"([^"]+)"|([^\]\s]+))\]')


@dataclass
class Rule:
    id: str
    title: str
    key: str
    # The docs section once the key ships; the issue that adds it until then.
    link: str
    matches: list[tuple[str, int, str]] = field(default_factory=list)


def _has_key(rule_id: str) -> bool:
    """Whether this build has the key the rule points at. The frame hero keys
    land on the milestone branch first: a build without one must not send a
    mod to a key its own build rejects."""
    import importlib
    try:
        if rule_id == "status-on-hit":
            return "status_damage" in importlib.import_module("rsmm.engine.hero_ability")._HIT_KEYS
        if rule_id in ("quest", "proc"):
            return hasattr(importlib.import_module("rsmm.engine.talent_quest"), "parse_quest")
        if rule_id == "shared-edit":
            return hasattr(importlib.import_module("rsmm.engine.ability_edit"), "_expand_entities")
    except ImportError:
        return False
    return True


def _rules() -> dict[str, Rule]:
    return {r.id: r for r in (
        Rule("status-on-hit", "a debuff copied onto a hit",
             'hits = [{ ..., bleed = 30 }]  (or status = "Bleed", status_damage, status_duration)',
             _ISSUES + "626"),
        Rule("quest", "a cloned quest counter / tester / state",
             "quest = { count = ..., times = N, reward = { add_stats = [...] } }", _ISSUES + "627"),
        Rule("proc", "a cloned cooldown timer",
             "proc = { on = ..., when = { chance = ..., every = N }, cooldown = N, hits = [...] }",
             _ISSUES + "627"),
        Rule("shared-edit", "the same edit on several own entities",
             'one edit with entities = ["Bomb", "SpreadBomb", ...]', _ISSUES + "629"),
        Rule("positional-field",
             "a positional field name (value_N, ref_N, bytes_N, obj_N, accessor = N)",
             "the field's readable name", _ISSUES + "628"),
    )}


def _edit(line: str) -> dict | None:
    s = line.strip().rstrip(",")
    if not (s.startswith("{") and s.endswith("}")):
        return None
    try:
        return tomllib.loads("e = " + s)["e"]
    except tomllib.TOMLDecodeError:
        return None


def _files(manifest: Path) -> list[Path]:
    """The manifest and the files it includes, resolved as the manifest loader
    does (``include_paths``: inside the mod, exact case, no symlinks; only the
    manifest itself includes). A manifest whose includes do not resolve
    gives itself alone: lint's manifest check reports the include."""
    from rsmm.sdk.manifest import include_paths
    if not manifest.is_file():
        return []
    try:
        doc = tomllib.loads(manifest.read_text(encoding="utf-8"))
        return [manifest.resolve(), *include_paths(manifest, doc)]
    except (OSError, UnicodeDecodeError, ValueError):   # TOMLDecodeError is a ValueError
        return [manifest.resolve()]


def scan(mod_dir: Path) -> list[Rule]:
    """The rules with at least one match in the mod, in rule order."""
    rules = _rules()
    shared: dict[str, list[tuple[str, tuple[str, int, str]]]] = {}
    for f in _files(mod_dir / "manifest.toml"):
        name = f.relative_to(mod_dir.resolve()).as_posix()
        section_entity = None
        try:
            text_lines = f.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue                     # lint's manifest check reports it
        for n, line in enumerate(text_lines, 1):
            text = line.strip()
            if text.startswith("["):
                m = _ENTITY_HEADER.match(text)
                section_entity = (m.group(1) or m.group(2)) if m else None
                continue
            if text.startswith("#"):
                continue
            hit = (name, n, text)
            if _POSITIONAL.search(text):
                rules["positional-field"].matches.append(hit)
            e = _edit(text)
            if e is None:
                continue
            # A debuff copied into a damage record's debuff list, or the parts
            # behind one: its modifier, and a Remote Damage Owner cloned onto
            # an own entity (the #625 co-op crash).
            cloned = [c for c in e.get("clone") or [] if isinstance(c, str)]
            sub = e.get("add_subobject") or e.get("replace_subobject")
            if (isinstance(sub, str) and re.search(r"\.bytes_36(\[|$)", sub)) or any(
                    _DOT_PART.search(c) for c in cloned):
                rules["status-on-hit"].matches.append(hit)
            if any(re.search(r"quest|counter", c, re.I) for c in cloned):
                rules["quest"].matches.append(hit)
            if any("Cooldown Timer" in c for c in cloned):
                rules["proc"].matches.append(hit)
            entity = e.pop("entity", None) or section_entity
            if isinstance(entity, str):
                shared.setdefault(json.dumps(e, sort_keys=True), []).append((entity, hit))
    for hits in shared.values():
        if len({ent for ent, _ in hits}) > 1:
            rules["shared-edit"].matches += [h for _, h in hits]
    rules["shared-edit"].matches.sort()
    return [r for r in rules.values() if r.matches and _has_key(r.id)]


def _lines(matches: list[tuple[str, int, str]]) -> str:
    """`manifest.toml: 12-14, 40` per file, runs collapsed."""
    by_file: dict[str, list[int]] = {}
    for f, n, _ in matches:
        by_file.setdefault(f, []).append(n)
    parts = []
    for f, ns in by_file.items():
        runs, start = [], ns[0]
        for a, b in zip(ns, [*ns[1:], None], strict=True):
            if b != a + 1:
                runs.append(str(start) if start == a else f"{start}-{a}")
                start = b
        parts.append(f"{f}: {', '.join(runs)}")
    return "; ".join(parts)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rsmm suggest", description=__doc__.split("\n\n")[0])
    ap.add_argument("mod", help="a mod folder under mods/")
    ap.add_argument("--json", action="store_true", help="the matches as JSON")
    args = ap.parse_args(argv)

    from rsmm.cli._suggest import UnknownMod, resolve_mod
    from rsmm.engine.paths import MODS_DIR
    try:
        mod_dir = MODS_DIR / resolve_mod(args.mod, MODS_DIR)
    except UnknownMod as e:
        print(e, file=sys.stderr)
        return 1
    if not (mod_dir / "manifest.toml").is_file():
        print(f"{mod_dir.name}: no manifest.toml", file=sys.stderr)
        return 1

    found = scan(mod_dir)
    if args.json:
        print(json.dumps([{"rule": r.id, "pattern": r.title, "key": r.key, "link": r.link,
                           "matches": [{"file": f, "line": n} for f, n, _ in r.matches]}
                          for r in found], indent=2))
        return 0
    if not found:
        print(f"{mod_dir.name}: no hand-built pattern with a shorter key")
        return 0
    for r in found:
        print(f"{r.title}: {len(r.matches)} line(s)")
        print(f"  key:   {r.key}")
        print(f"  see:   {r.link}")
        print(f"  lines: {_lines(r.matches)}")
        for _, n, text in r.matches[:3]:
            print(f"    {n:>5}  {text[:110]}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
