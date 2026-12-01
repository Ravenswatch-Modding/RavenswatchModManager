"""Opt-in coverage checks for the mod text RSMM can actually translate.

Read-only: English metadata comes from the manifest/schema; Lua strings come
from EN.toml. Cooked assets, images and arbitrary Lua literals are outside this
check. Nothing here changes the runtime fallback or the publication gate.
"""
from __future__ import annotations

import re
import tomllib
from collections import Counter
from pathlib import Path

from rsmm.sdk.i18n import KEY_RE, SUPPORTED_LOCALES

# Tuple paths preserve literal dots in config field / choice names.
TextKey = tuple[str, ...]
_CATALOG = {
    "manifest": {"name": None, "summary": None, "description": None},
    "config": {"*": {"label": None, "choices": {"*": None}}},
    "overlay": {"title": None, "empty": None, "columns": {"*": None}},
    "strings": {"*": None},
}
# Named and positional brace tokens. Compare counts too: accidentally deleting
# one of two repeated tokens should not pass. Reordering tokens is allowed.
_PLACEHOLDER = re.compile(r"\{[A-Za-z0-9_]+\}")


def _key(path: TextKey) -> str:
    return ".".join(repr(p) if "." in p else p for p in path)


def _catalog(raw: dict, filename: str, issues: list[str]) -> dict[TextKey, str]:
    out: dict[TextKey, str] = {}

    def walk(value, spec, path: TextKey) -> None:
        where = f"{filename}: {_key(path)}"
        if spec is None:
            if isinstance(value, str):
                out[path] = value
            else:
                issues.append(f"{where} must be text")
            return
        if not isinstance(value, dict):
            issues.append(f"{where} must be a table")
            return
        for name, child in value.items():
            if name not in spec and "*" not in spec:
                issues.append(f"{where}: unsupported key {name!r}")
                continue
            if path == ("strings",) and not KEY_RE.fullmatch(name):
                issues.append(f"{filename}: strings key {name!r} must match {KEY_RE.pattern}")
            walk(child, spec.get(name, spec.get("*")), (*path, name))

    walk(raw, _CATALOG, ())
    return out


def translation_issues(entry: Path, manifest: dict) -> list[str]:
    """Check EN/ZH-S coverage and brace tokens, returning actionable messages."""
    issues: list[str] = []
    catalogs: dict[str, dict[TextKey, str]] = {}
    for file in sorted((entry / "lang").glob("*.toml")):
        filename = f"lang/{file.name}"
        if file.stem not in SUPPORTED_LOCALES:
            issues.append(f"{filename}: use a supported locale filename, e.g. EN.toml or ZH-S.toml")
            continue
        try:
            raw = tomllib.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            issues.append(f"{filename}: {exc}")
            continue
        catalogs[file.stem] = _catalog(raw, filename, issues)

    for locale in ("EN", "ZH-S"):
        if locale not in catalogs:
            issues.append(f"lang/{locale}.toml: missing or unreadable translation catalog")

    source: dict[TextKey, str] = {}
    metadata = manifest.get("mod", {})
    for key in ("name", "summary", "description"):
        value = metadata.get(key)
        if isinstance(value, str) and value.strip():
            source[("manifest", key)] = value

    schema_file = entry / "config_schema.toml"
    if schema_file.is_file():
        from rsmm.sdk.config import ConfigSchema
        try:
            schema = ConfigSchema.load(schema_file)
        except (OSError, ValueError) as exc:
            issues.append(f"config_schema.toml: cannot check translations: {exc}")
        else:
            for field in schema.fields.values():
                source[("config", field.name, "label")] = field.label or field.name
                # Provider labels belong to the game/RSMM, not this mod.
                if field.source is None:
                    for choice in field.choices:
                        source[("config", field.name, "choices", choice)] = choice

    overlay = manifest.get("overlay")
    if isinstance(overlay, dict):
        # Only author-declared text; runtime defaults belong to RSMM.
        for key in ("title", "empty"):
            value = overlay.get(key)
            if isinstance(value, str) and value.strip():
                source[("overlay", key)] = value
        columns = overlay.get("columns", [])
        if isinstance(columns, list):
            for column in columns:
                if isinstance(column, dict) and isinstance(column.get("key"), str):
                    label = column.get("label", column["key"])
                    if isinstance(label, str):
                        source[("overlay", "columns", column["key"])] = label

    english = catalogs.get("EN", {})
    for path, value in english.items():
        if path[0] == "strings":
            if not value.strip():
                issues.append(f"lang/EN.toml: {_key(path)} is empty")
            source[path] = value
        elif path in source and value != source[path]:
            issues.append(f"lang/EN.toml: {_key(path)} differs from the English manifest/schema")
        elif path not in source:
            issues.append(f"lang/EN.toml: {_key(path)} has no manifest/schema source")

    chinese = catalogs.get("ZH-S")
    if chinese is not None:
        for path, value in source.items():
            translated = chinese.get(path)
            if translated is None or not translated.strip():
                issues.append(f"lang/ZH-S.toml: missing translation for {_key(path)}")
            elif Counter(_PLACEHOLDER.findall(translated)) != Counter(_PLACEHOLDER.findall(value)):
                issues.append(f"lang/ZH-S.toml: {_key(path)} placeholders differ from English")
        for path in sorted(chinese.keys() - source.keys()):
            issues.append(f"lang/ZH-S.toml: {_key(path)} has no English source")

    return sorted(issues)
