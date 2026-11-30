"""Read a mod manifest and its explicitly listed content/patch fragments.

Metadata stays in manifest.toml. Fragments are appended in include order, after
inline blocks; paths inside their definitions remain relative to the mod root.
There are no globs, recursive includes, or implicit deep merges.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

from .archive import ArchiveError, safe_dir_name
from .content import block_id

# CLI v50 reads only root blocks. The next CLI release introduces includes.
SPLIT_MANIFEST_MIN_CLI = 51


def include_names(path: Path, document: dict) -> list[str]:
    """Validate portable relative include names, without accessing the files."""
    names = document.get("include", [])
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        raise ValueError(f"{path.name}: include must be an array of relative TOML paths")
    seen = {path.name.casefold()}
    for name in names:
        parts = name.split("/")
        if (not name or any(p in ("", ".", "..") for p in parts)
                or any(c in name for c in "\\:*?[]\x00")
                or not name.endswith(".toml")):
            raise ValueError(f"{path.name}: invalid include path {name!r}; "
                             "use a relative .toml path inside the mod with / separators")
        try:
            for part in parts:
                safe_dir_name(part, what="include path component")
        except ArchiveError as e:
            raise ValueError(f"{path.name}: invalid include path {name!r}: {e}") from e
        if parts[0].casefold() in {"assets", "_root"}:
            raise ValueError(f"{path.name}: include {name!r} is in a game asset tree; "
                             "put fragments outside assets/ and _root/")
        if name.casefold() in seen:
            raise ValueError(f"{path.name}: duplicate or self include {name!r}")
        seen.add(name.casefold())
    return names


def include_paths(path: Path, document: dict) -> list[Path]:
    """Return files inside the mod folder with exactly matching filename case."""
    root = path.parent.resolve()
    out: list[Path] = []
    for name in include_names(path, document):
        target = root
        for part in name.split("/"):
            if not target.is_dir():
                raise ValueError(f"{path.name}: included file {name!r} does not exist")
            children = {child.name for child in target.iterdir()}
            if part not in children:
                similar = sorted(n for n in children if n.casefold() == part.casefold())
                if similar:
                    actual = (target / similar[0]).relative_to(root).as_posix()
                    raise ValueError(f"{path.name}: include {name!r} has mismatched filename "
                                     f"case; use {actual!r}")
                raise ValueError(f"{path.name}: included file {name!r} does not exist")
            target /= part
            if target.is_symlink():
                raise ValueError(f"{path.name}: include {name!r} must not use symlinks")
        if not target.resolve().is_relative_to(root):
            raise ValueError(f"{path.name}: include {name!r} escapes the mod folder")
        if not target.is_file():
            raise ValueError(f"{path.name}: included file {name!r} does not exist")
        out.append(target)
    return out


def load_manifest(path: Path, *, text: str | None = None) -> dict:
    """Load one manifest, failing the whole load if any fragment is invalid.

    The same shape and duplicate checks apply to inline and included blocks.
    Only [[content]] and [[patch]] may occur in included files. Content identities
    must be unique across the participating files, rather than silently overriding
    another definition. Folder-discovery precedence is applied later, as before.
    ``text`` validates a proposed root edit against the fragments before saving.
    """
    document = tomllib.loads(path.read_text(encoding="utf-8") if text is None else text)
    paths = include_paths(path, document)
    sources = [(path.name, document)]
    for fragment in paths:
        name = fragment.relative_to(path.parent.resolve()).as_posix()
        try:
            data = tomllib.loads(fragment.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise ValueError(f"{name}: cannot read included TOML: {e}") from e
        unknown = data.keys() - {"content", "patch"}
        if unknown:
            raise ValueError(f"{name}: included files only accept [[content]] and [[patch]]; "
                             f"unexpected: {', '.join(sorted(unknown))}")
        sources.append((name, data))

    merged = dict(document)
    identities: dict[tuple[str, str], str] = {}
    for section in ("content", "patch"):
        blocks = []
        for name, data in sources:
            entries = data.get(section, [])
            if not isinstance(entries, list) or not all(isinstance(b, dict) for b in entries):
                raise ValueError(f"{name}: [[{section}]] must be a list of tables")
            for entry in entries:
                if section == "content":
                    kind, content_id = entry.get("kind"), block_id(entry)
                    if isinstance(kind, str) and isinstance(content_id, str):
                        key = (kind, content_id)
                        if key in identities:
                            raise ValueError(f"{name}: duplicate content {kind}/{content_id}; "
                                             f"already defined in {identities[key]}")
                        identities[key] = name
                blocks.append(entry)
        if blocks or section in document:
            merged[section] = blocks
    return merged
