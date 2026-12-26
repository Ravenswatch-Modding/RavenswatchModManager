"""Whole-corpus sweeps kept on disk (`rsmm.engine.corpus_cache`) answer what
the sweep itself answers, and are rebuilt when the game files or the code
behind them change.

The pins read the game data and skip without it."""

from __future__ import annotations

import itertools
import types

import pytest

from rsmm.engine import corpus, corpus_cache
from rsmm.engine import entity_graph_edit as GE
from rsmm.engine import entity_parts as P
from rsmm.engine import item_modifier as IM
from rsmm.engine import rsc_cache as RC
from rsmm.sdk.kinds import heros as H


@pytest.fixture
def fresh_cache(monkeypatch, tmp_path):
    """An empty disk cache and no in-process answers."""
    monkeypatch.setattr(corpus_cache, "_memo", {})
    monkeypatch.setattr(corpus_cache, "_prints", {})
    monkeypatch.setattr(corpus_cache, "_cache_dir", lambda: tmp_path / "cache")
    return tmp_path / "cache"


def _from_disk(fresh_cache, answer):
    """``answer()`` built into an empty cache, then read back from the file
    by a process that has no answer in memory."""
    built = answer()
    assert list(fresh_cache.glob("*.json")), "nothing was written to disk"
    corpus_cache._memo.clear()
    return built, answer()


# --- the cache itself ---------------------------------------------------------

def _module(path):
    m = types.ModuleType("fake_sweep_code")
    m.__file__ = str(path)
    return m


def test_an_entry_is_rebuilt_when_its_code_changes(fresh_cache, tmp_path):
    src = tmp_path / "sweep.py"
    src.write_text("v = 1\n")
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "a.gen").write_bytes(b"a")
    builds = []

    def load():
        corpus_cache._memo.clear()
        return corpus_cache.load_or_build("x", root, lambda: builds.append(1) or len(builds),
                                          code=(_module(src),))

    assert load() == 1
    assert load() == 1 and len(builds) == 1          # same code: read from disk
    src.write_text("v = 2\n")
    assert load() == 2                               # edited code: rebuilt


def test_an_entry_is_rebuilt_when_the_game_files_change(fresh_cache, tmp_path):
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "a.gen").write_bytes(b"a")
    builds = []

    def load():
        corpus_cache._memo.clear()
        corpus_cache._prints.clear()
        return corpus_cache.load_or_build("x", root, lambda: builds.append(1) or len(builds))

    assert load() == 1 and load() == 1
    (root / "b.gen").write_bytes(b"b")
    assert load() == 2


def test_a_failed_replace_leaves_no_temp_file(fresh_cache, tmp_path, monkeypatch):
    """On Windows the replace fails while another process reads the entry."""
    root = tmp_path / "corpus"
    root.mkdir()

    def refuse(src, dst):
        raise PermissionError(dst)

    monkeypatch.setattr(corpus_cache.os, "replace", refuse)
    assert corpus_cache.load_or_build("x", root, lambda: [1]) == [1]
    assert list(fresh_cache.iterdir()) == []


# --- each sweep, cached and uncached ------------------------------------------

needs_corpus = pytest.mark.skipif(corpus.source() == "none",
                                  reason="no mirror or game install")


@needs_corpus
@pytest.mark.slow
@pytest.mark.parametrize("cls", [
    "oCEntityCpntModifierSettings",       # item_modifier._MODIFIER_CLASS
    "oCEntityCpntStateSettings",          # item_modifier._STATE_CLASS
    "oCEntityCpntGpnTraverserSettings",   # entity_graph_edit.id_list_pad
])
def test_kind_label_from_disk_is_the_vote(fresh_cache, cls):
    want = GE._kind_label_vote(cls)
    assert want is not None
    built, read = _from_disk(fresh_cache, lambda: GE.kind_label.__wrapped__(cls))
    assert built == read == want


@needs_corpus
@pytest.mark.slow
def test_class_sources_from_disk_are_the_sweep(fresh_cache):
    want = P._class_sources_sweep()
    built, read = _from_disk(fresh_cache, P._class_sources.__wrapped__)
    assert built == read == want
    assert list(read) == list(want)                   # first-seen order kept


@needs_corpus
@pytest.mark.slow
def test_modifier_survey_from_disk_is_the_sweep(fresh_cache):
    used, hit, own, ints = IM._modifier_sweep()
    want = IM.ModifierSurvey(used, hit, own, ints)
    built, read = _from_disk(fresh_cache, IM.modifier_survey.__wrapped__)
    assert built == read == want
    assert all(isinstance(k, int) for k in read.used)


def _scan(targets):
    """`heros._borrow_closure`'s selection as it was before the index: walk the
    caches in order and take each one that lists a target not yet found."""
    lines, found = [], set()
    for def_rel in itertools.chain(corpus.rels("Definitions/", ".gen"),
                                   corpus.rels("EntitySettings/", ".gen")):
        raw = corpus.read(RC.cache_path_for(def_rel))
        if raw is None:
            continue
        cache = RC.parse(raw)
        refs = {ln.split("|")[1] for ln in cache if ln.count("|") == 2}
        hit = [t for t in targets if t in refs and t not in found]
        if hit:
            found.update(hit)
            lines.extend(cache)
        if found == set(targets):
            break
    return lines, found


@needs_corpus
@pytest.mark.slow
@pytest.mark.parametrize("hero", ["Piper", "Red", "Beowulf"])
def test_preload_index_selects_what_the_scan_selects(fresh_cache, hero):
    built, read = _from_disk(fresh_cache, H._preload_index)
    assert built == read
    _caches, first = read
    named = sorted(r for r in first if f"Hero_{hero}" in r)
    if not named:
        pytest.skip(f"no shipped cache names Hero_{hero}")
    # The hero's own first, middle and last resources, the one first listed
    # latest, and one nothing lists.
    late = max(first, key=first.get)
    targets = sorted({named[0], named[len(named) // 2], named[-1], late,
                      "No\\Such\\Resource.vfx.ot"})
    assert H._preloading_lines(targets) == _scan(targets)
