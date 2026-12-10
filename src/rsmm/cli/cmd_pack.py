"""rsmm pack — bundle a mod for distribution."""

from __future__ import annotations

import re
import sys
import tomllib
import zipfile
from pathlib import Path

from rsmm.engine.asset_map import decoded_to_encoded
from rsmm.engine.hashing import sha256_file as sha256
from rsmm.engine.paths import (
    BACKUP_SUFFIX,
    COOKING_SUBDIR,
    DATA_DIR,
    DEFAULT_GAME_DIR,
    MODS_DIR,
    dist_out_dir,
)
from rsmm.sdk import archive
from rsmm.sdk.manifest import SPLIT_MANIFEST_MIN_CLI, include_paths, load_manifest
from rsmm.sdk.manifest_spec import SDK_RANGE

_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$")

_MOD_KEY = r"""(?:mod|"mod"|'mod')"""
_INLINE_MOD_RE = re.compile(rf"^[ \t]*{_MOD_KEY}[ \t]*=[ \t]*\{{[^\r\n]*\}}[ \t]*(?:#[^\r\n]*)?",
                            re.MULTILINE)


def _matching_manifest(text: str, expected: dict) -> bool:
    try:
        return tomllib.loads(text) == expected
    except tomllib.TOMLDecodeError:
        return False


def _rewrite_mod_field(text: str, key: str, value: str | None) -> str:
    """Edit one top-level mod field, preserving the rest of the TOML text."""
    from rsmm.sdk.config import ConfigStore

    try:
        parsed = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return text
    mod = parsed.get("mod")
    if not isinstance(mod, dict) or (key not in mod if value is None else mod.get(key) == value):
        return text
    updated = mod.copy()
    if value is None:
        del updated[key]
    else:
        updated[key] = value
    expected = {**parsed, "mod": updated}
    nl = "\r\n" if "\r\n" in text else "\n"
    field = re.compile(
        rf"""^(?P<lhs>[ \t]*(?:{_MOD_KEY}[ \t]*\.[ \t]*)?(?:{key}|"{key}"|'{key}')[ \t]*=[ \t]*)"""
        r"(?:\"\"\"[\s\S]*?\"\"\"|\x27\x27\x27[\s\S]*?\x27\x27\x27|[^\r\n]*)"
        r"[^\r\n]*(?P<nl>\r?\n|$)", re.MULTILINE)
    for match in field.finditer(text):
        replacement = ("" if value is None
                       else match["lhs"] + ConfigStore._toml_repr(value) + match["nl"])
        candidate = text[:match.start()] + replacement + text[match.end():]
        if _matching_manifest(candidate, expected):
            return candidate
    for match in _INLINE_MOD_RE.finditer(text):
        candidate = (text[:match.start()] + "mod = " + ConfigStore._toml_repr(updated)
                     + text[match.end():])
        if _matching_manifest(candidate, expected):
            return candidate
    if value is not None and key not in mod:
        line = f"{key} = {ConfigStore._toml_repr(value)}{nl}"
        header = re.compile(rf"^[ \t]*\[[ \t]*{_MOD_KEY}[ \t]*\][ \t]*(?:#[^\r\n]*)?"
                            r"(?:\r?\n|$)", re.MULTILINE)
        for match in header.finditer(text):
            separator = "" if match[0].endswith("\n") else nl
            candidate = text[:match.end()] + separator + line + text[match.end():]
            if _matching_manifest(candidate, expected):
                return candidate
        candidate = "mod." + line + text
        if _matching_manifest(candidate, expected):
            return candidate
    raise ValueError(f"could not update [mod].{key} in manifest.toml")


def _stamp_pack_defaults(text: str, *, client_only: bool) -> str:
    try:
        mod = tomllib.loads(text).get("mod")
    except tomllib.TOMLDecodeError:
        return text
    if not isinstance(mod, dict):
        return text
    text = _rewrite_mod_field(text, "sdk_version", SDK_RANGE)
    if mod.get("multiplayer_scope") != "host-authoritative":
        scope = "cosmetic" if client_only else "deterministic-shared"
        text = _rewrite_mod_field(text, "multiplayer_scope", scope)
    return text


def _is_local_only(rel: Path) -> bool:
    """True for files that belong to the installing user, not the mod.

    config.toml holds the packing user's edited values (config_schema.toml
    ships the defaults); .rsmm_state* is the runtime KV store the loader
    writes next to init.lua; .rsmm_emitted.json is apply-time bookkeeping
    for stale-asset GC and .rsmm_emit_cache.json the emit cache's key (.rsmm_fields.json
    lint's field-name hints), all
    regenerated on the installing machine.
    """
    if "__pycache__" in rel.parts:
        return True
    name = rel.name
    return (
        name == "config.toml"
        or name == ".rsmm_emitted.json"
        or name == ".rsmm_emit_cache.json"
        or name == ".rsmm_fields.json"
        or name.startswith(".rsmm_state")
        or name.endswith(".tmp")
    )

def _install_regenerated(mod_dir: Path) -> set[str]:
    """Emitted files the installing player's `apply` rebuilds, as mod-relative
    posix paths (``assets/...``). Left out of the archive.

    A content kind opts in with ``REGENERATES_FROM_INSTALL = True`` when it can
    rebuild its output from the player's own install and config. Only when
    EVERY content block in the mod is such a kind are the emitted files (listed
    in ``.rsmm_emitted.json``) dropped — the marker does not record which kind
    wrote which file, and a kind that still needs the developer mirror would
    publish a mod that installs as nothing.
    """
    marker = mod_dir / ".rsmm_emitted.json"
    if not marker.is_file():
        return set()
    try:
        import json

        emitted = json.loads(marker.read_text(encoding="utf-8"))
        from rsmm.cli.apply_mods import Mod
        from rsmm.sdk.content import _load_kind

        blocks = Mod(mod_dir).content_blocks
        if not blocks or not isinstance(emitted, list):
            return set()
        for block in blocks:
            module = _load_kind(str(block.get("kind")))
            if not getattr(module, "REGENERATES_FROM_INSTALL", False):
                return set()
    except Exception:                           # noqa: BLE001 - ship as before on any doubt
        return set()
    return {f"assets/{rel}" for rel in emitted if isinstance(rel, str)}


_USAGE = (
    "usage: rsmm pack <id> [--allow-vanilla]\n"
    "\n"
    "Bundle mods/<id>/ into dist/<id>.zip.\n"
    "\n"
    "  <id>              mod folder name under mods/\n"
    "  --allow-vanilla   skip the copyright safety check (personal backups only)\n"
)


def _vanilla_offenders(mod_dir: Path) -> list[tuple[str, str]]:
    """Return [(relpath, reason)] for mod files that are byte-identical to
    the original game asset they sit at.
    """
    cooking = DEFAULT_GAME_DIR / COOKING_SUBDIR
    uncooked = DATA_DIR / "uncooked"
    enc_map = decoded_to_encoded() if cooking.exists() else {}
    offenders: list[tuple[str, str]] = []

    assets = mod_dir / "assets"
    if assets.is_dir():
        for f in assets.rglob("*"):
            if not f.is_file():
                continue
            rel = f.relative_to(assets).as_posix()
            mod_hash = sha256(f)
            encoded = enc_map.get(rel)
            if encoded:
                orig = cooking / encoded.replace("\\", "/")
                bak = orig.with_suffix(orig.suffix + BACKUP_SUFFIX)
                src = bak if bak.exists() else orig
                if src.exists() and sha256(src) == mod_hash:
                    offenders.append((f"assets/{rel}", "matches original cooked asset"))
                    continue
            mirror = uncooked / rel
            if mirror.exists() and mirror.is_file() and sha256(mirror) == mod_hash:
                offenders.append((f"assets/{rel}", "matches data/uncooked/ mirror"))

    root = mod_dir / archive.ROOT_OVERLAY_PREFIX
    if root.is_dir():
        game_root = DEFAULT_GAME_DIR
        for f in root.rglob("*"):
            if not f.is_file():
                continue
            rel = f.relative_to(root).as_posix()
            orig = game_root / rel
            if orig.exists() and orig.is_file() and sha256(orig) == sha256(f):
                offenders.append((f"{archive.ROOT_OVERLAY_PREFIX}{rel}",
                                  "matches game install file"))

    return offenders


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    allow_vanilla = False
    args = []
    for a in argv:
        if a in ("-h", "--help"):
            print(_USAGE)
            return 0
        if a == "--allow-vanilla":
            allow_vanilla = True
        else:
            args.append(a)
    if len(args) != 1:
        print(_USAGE, file=sys.stderr)
        return 2
    from rsmm.cli._suggest import UnknownMod, resolve_mod
    try:
        mod_id = resolve_mod(args[0], MODS_DIR)
    except UnknownMod as e:
        print(e, file=sys.stderr)
        return 1
    if not _ID_RE.match(mod_id):
        print(f"invalid mod id: {mod_id!r}", file=sys.stderr)
        return 1
    src = MODS_DIR / mod_id
    from rsmm.engine.values_backport import MARKER
    if (src / MARKER).exists() and not allow_vanilla:
        print(f"refusing to pack {mod_id}: it is a generated backport (`rsmm values "
              f"backport`) — every asset in it is the game's own data from an older "
              f"patch, so packing it for anyone else redistributes copyrighted files. "
              f"It is meant to stay on this machine. (--allow-vanilla makes a zip for "
              f"your own backup only; `rsmm publish` never passes it.)", file=sys.stderr)
        return 1
    if not allow_vanilla:
        offenders = _vanilla_offenders(src)
        if offenders:
            print(
                f"refusing to pack {mod_id}: contains files byte-identical to original "
                f"game assets — that's redistribution of copyrighted content, not a mod.",
                file=sys.stderr,
            )
            for rel, why in offenders[:20]:
                print(f"  {rel}  ({why})", file=sys.stderr)
            if len(offenders) > 20:
                print(f"  ... and {len(offenders) - 20} more", file=sys.stderr)
            print(
                "\nfix: replace each listed file with your own modified bytes, or "
                "delete it from the mod. authors must ship only their changes, not "
                "the originals. override with --allow-vanilla only for personal "
                "backups never distributed publicly.",
                file=sys.stderr,
            )
            return 1
    try:
        document = load_manifest(src / "manifest.toml")
        fragments = include_paths(src / "manifest.toml", document)
        for fragment in fragments:
            if _is_local_only(fragment.relative_to(src.resolve())):
                raise ValueError(f"included file {fragment.name!r} is local-only and cannot ship")
        if fragments:
            from rsmm.engine.mod_requires import parse_requires

            requires = parse_requires(document.get("requires"))
            if requires.get("cli", 0) < SPLIT_MANIFEST_MIN_CLI:
                raise ValueError("split manifests need a compatible CLI; declare "
                                 f"[requires] cli = {SPLIT_MANIFEST_MIN_CLI} or higher "
                                 "before packing")
    except (OSError, ValueError) as e:
        print(f"refusing to pack {mod_id}: {e}", file=sys.stderr)
        return 1
    regenerated = _install_regenerated(src)
    members: list[tuple[Path, str]] = []
    left_out = 0
    for f in sorted(src.rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(src)
        if _is_local_only(rel):
            continue
        if rel.as_posix() in regenerated:
            left_out += 1
            continue
        members.append((f, f"{mod_id}/{rel.as_posix()}"))
    if left_out:
        print(f"  [note] {mod_id}: left out {left_out} generated file(s); each player's "
              f"apply rebuilds them from their own game files and config")

    # Same policy the installers enforce, applied before anything is written.
    # Packing a mod that every user's `rsmm install` will refuse is a failure
    # the author should see here, not learn about from bug reports.
    blocked, overlays = archive.classify_members(
        (name for _f, name in members), strip_prefix=f"{mod_id}/",
    )
    if blocked:
        print(f"refusing to pack: {archive.blocked_message(mod_id, blocked)}",
              file=sys.stderr)
        exec_count = sum(
            Path(archive.windows_name(n.rsplit("/", 1)[-1])).suffix.lower()
            in archive.DANGEROUS_EXTENSIONS
            for n in blocked
        )
        if exec_count:
            print("\nMods ship data, not executables. `rsmm install` and the "
                  "desktop app both refuse these, so a published archive "
                  "containing them cannot be installed by anyone.",
                  file=sys.stderr)
        if exec_count < len(blocked):
            print("\nMods may not replace player saves or UsedRscList.ot "
                  "(or use Windows 8.3 short names under _root/).",
                  file=sys.stderr)
        return 1
    for rel in overlays:
        print(f"  [WARN] {mod_id} overwrites game install root file: {rel}",
              file=sys.stderr)

    # The engine decides whether the mod changes the game (mod_scope): a
    # gameplay mod's packed manifest carries the registry's "Private games
    # only" label, so every way of publishing it (rsmm publish, the desktop
    # app, a zip uploaded on the site) arrives labelled, without a moderator.
    from rsmm.engine import mod_scope as MS
    verdict = MS.classify_mod_dir(src)
    manifest = src / "manifest.toml"
    try:
        with manifest.open(encoding="utf-8", newline="") as file:
            text = file.read()
    except (OSError, UnicodeDecodeError):
        text = None
    fixed = text
    stripped = False
    if text is not None:
        try:
            fixed = _rewrite_mod_field(text, "enabled", None)
            stripped = fixed != text
            fixed = _stamp_pack_defaults(fixed, client_only=verdict.client_only)
        except ValueError as e:
            print(f"refusing to pack {mod_id}: {e}", file=sys.stderr)
            return 1
    labelled = False
    if fixed is not None and not verdict.client_only:
        tagged = MS.stamp_private_only(fixed)
        if tagged is not None:
            fixed, labelled = tagged, True
    out_dir = dist_out_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{mod_id}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for f, name in members:
            if f == manifest and fixed is not None and fixed != text:
                info = zipfile.ZipInfo.from_file(f, name)
                info.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(info, fixed)
            else:
                zf.write(f, name)
    if stripped:
        print(f"  [note] {mod_id}: omitted local [mod].enabled from the archive")
    if not verdict.client_only:
        why = "; ".join(verdict.reasons[:3]) + (" …" if len(verdict.reasons) > 3 else "")
        print(f"  [note] {mod_id} changes the game ({why}): it is labelled "
              f"\"Private games only\"{' in the packed manifest' if labelled else ''}")
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
