"""Disk cache for whole-corpus sweeps of the uncooked mirror.

Several `poi` guards answer questions that can only be settled by reading every
cooked file in `data/uncooked/` — "which tiles place this prop", "what else
uses this mesh", "can this entity stand at a transform on its own". Each is a
pure function of the mirror, and each costs tens of seconds: profiling a real
`apply` put `_placeable_entities` at 25.9s and the exclusivity sweep at 19.8s
out of 57s total, because between them they parse thousands of files and run
the lstr scanner over every byte.

`functools.lru_cache` already stops a sweep repeating *within* one process, but
the dev loop is `restore` -> `apply` -> `install-loader`, over and over, and
each `apply` is a fresh process that pays the whole cost again.

Validity is a fingerprint of the mirror rather than a timestamp: file count,
total size and newest mtime, which a stat walk answers in ~0.3s for 49k files.
Any edit, addition or removal moves at least one of the three, and a stale
cache is therefore rebuilt rather than trusted. Cheap enough to check every
time; the failure direction that matters (silently using a stale index and
mis-answering an exclusivity guard) cannot happen without the mirror being
byte-identical.

Nothing here is required for correctness: every entry point degrades to
rebuilding when the cache is missing, unreadable, stale or written by a
different schema.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from types import ModuleType
from typing import Any

from .paths import DATA_DIR, user_data_dir

#: Bumped when a cached value's SHAPE changes, so an old file is ignored
#: rather than deserialized into the wrong structure.
_SCHEMA = 2


def _cache_dir() -> Path:
    """Where the sweep cache lives.

    Frozen builds must not use `DATA_DIR`: it sits inside `_MEIPASS`, the
    temp directory PyInstaller deletes on exit. Writing there succeeds, so
    nothing errors — the entry is simply gone by the next invocation and
    every run rebuilds from scratch, permanently, while looking cached.
    """
    if getattr(sys, "frozen", False):
        return user_data_dir() / ".corpus_cache"
    return DATA_DIR / ".corpus_cache"


def _fingerprint(root: Path) -> str:
    """Cheap identity of a directory tree: count, total size, newest mtime."""
    n = size = 0
    newest = 0
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            try:
                st = os.stat(os.path.join(dirpath, f))
            except OSError:
                continue          # vanished mid-walk: treated as a change
            n += 1
            size += st.st_size
            if st.st_mtime_ns > newest:
                newest = st.st_mtime_ns
    return f"{_SCHEMA}:{n}:{size}:{newest}"


#: In-process results, keyed by (name, root). The fingerprint walk is ~0.2s,
#: and `enemy_index()` alone is called once per enemy an override emits — 200
#: walks for one `kind="enemy"` block before this existed. The corpus is not
#: expected to change under a running process; a different root (the
#: `install_only` fixture, a mirror appearing) is a different key.
_memo: dict[tuple[str, str], Any] = {}


def load_or_build(name: str, root: Path, build: Callable[[], Any],
                  code: Iterable[ModuleType] = ()) -> Any:
    """Return the cached sweep `name`, rebuilding it if the corpus moved.

    `build` must return something JSON-serialisable; callers convert back to
    whatever runtime shape they want (sets, frozensets) themselves, so this
    module does not have to know about any of them.

    `code` names the modules whose source decides the answer (the sweep and
    the parsers it calls): an edit to any of them rebuilds the entry, so a
    parser fix is never answered from a sweep the old parser made.
    """
    if not root.is_dir():
        return build()
    mkey = (name, str(root))
    if mkey in _memo:
        return _memo[mkey]
    _memo[mkey] = value = _load_or_build(name, root, build, tuple(code))
    return value


#: One fingerprint walk per root per process (~0.2 s over 100k files), shared
#: by every sweep name, on the same assumption as `_memo`.
_prints: dict[str, str] = {}


def _code_key(code: tuple[ModuleType, ...]) -> str:
    """Hash of the source of ``code``. A frozen build has no source beside its
    modules, and its code changes only with a new executable, so it hashes
    that instead."""
    if not code:
        return ""
    h = hashlib.sha1()
    for m in code:
        h.update(m.__name__.encode())
        try:
            h.update(Path(m.__file__ or "").read_bytes())
        except OSError:
            h.update(str(os.stat(sys.executable).st_mtime_ns).encode())
    return ":" + h.hexdigest()


def _game_key(root: Path) -> str:
    """The installed game build, when `root` is the default mirror.

    `corpus.read` answers from the install instead of that mirror when the
    install's copy is newer (a game update after the last extract), so a key
    of the mirror alone would serve pre-patch sweeps after an update. The
    build fingerprint is content-based and blind to rsmm's own edits, so
    `apply` itself does not invalidate the cache."""
    if root != DATA_DIR / "uncooked":
        return ""
    if "game" not in _prints:
        from . import corpus
        from .paths import game_fingerprint

        cooking = corpus.cooking_dir()
        try:
            _prints["game"] = ":" + game_fingerprint(cooking.parents[1]) if cooking else ""
        except OSError:
            _prints["game"] = ""
    return _prints["game"]


def _load_or_build(name: str, root: Path, build: Callable[[], Any],
                   code: tuple[ModuleType, ...] = ()) -> Any:
    key = _prints.get(str(root)) or _prints.setdefault(str(root), _fingerprint(root))
    key += _game_key(root) + _code_key(code)
    cache_dir = _cache_dir()
    path = cache_dir / f"{name}.json"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if doc.get("key") == key:
            return doc["value"]
    except (OSError, ValueError, KeyError):
        pass                      # missing / corrupt / older schema — rebuild

    value = build()
    # Per process: xdist workers and parallel CLI runs build the same sweep at
    # once, and a shared temp name lets one replace another's half-written file.
    tmp = path.with_suffix(f".json.{os.getpid()}.tmp")
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps({"key": key, "value": value}),
                       encoding="utf-8")
        os.replace(tmp, path)
    except (OSError, TypeError):
        # A cache that cannot be written is a slow apply, not a broken one.
        # On Windows the replace fails while another process reads `path`.
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
    return value
