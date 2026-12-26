"""Stamping pending breaking-change items into a published channel entry."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "add_loader_changelog.py"
spec = importlib.util.spec_from_file_location("add_loader_changelog", SCRIPT)
alc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(alc)

ITEM = {"target": "R.foo.bar", "kind": "r", "effect": "load_error", "replacement": "R.foo.baz"}
OLD = {"version": "5.0.0", "date": "2026-01-01", "highlights": ["old"]}


def _setup(tmp_path, pending):
    feed = tmp_path / "feed.json"
    feed.write_text(json.dumps({"generated": "2026-01-01", "entries": [OLD]}), encoding="utf-8")
    pend = tmp_path / "pending.json"
    pend.write_text(json.dumps({"entries": pending}), encoding="utf-8")
    return feed, pend


def _run(feed, pend, *args):
    return alc.main(["--feed", str(feed), "--pending", str(pend), "--summary", "S",
                     "--date", "2026-02-02", *args])


def _pending(channel, pr, breaking=(ITEM,), highlights=("pending note",)):
    return {"channel": channel, "pr": pr, "highlights": list(highlights),
            "breaking": list(breaking)}


def test_loader_publish_consumes_only_loader_items(tmp_path):
    feed, pend = _setup(tmp_path, [_pending("loader", 1), _pending("cli", 2)])
    assert _run(feed, pend, "--loader-version", "9", "--highlight", "mine") == 0
    entry = json.loads(feed.read_text(encoding="utf-8"))["entries"][0]
    assert entry["loader_version"] == 9
    assert entry["highlights"] == ["mine", "pending note"]
    assert entry["breaking"] == [ITEM]
    left = json.loads(pend.read_text(encoding="utf-8"))["entries"]
    assert [e["channel"] for e in left] == ["cli"]


def test_pending_alone_supplies_highlights(tmp_path):
    feed, pend = _setup(tmp_path, [_pending("cli", 3)])
    assert _run(feed, pend, "--cli-version", "4") == 0
    entry = json.loads(feed.read_text(encoding="utf-8"))["entries"][0]
    assert entry["cli_version"] == 4
    assert entry["highlights"] == ["pending note"]
    assert json.loads(pend.read_text(encoding="utf-8"))["entries"] == []


def test_breaking_items_concatenate(tmp_path):
    other = {**ITEM, "target": "R.a.b"}
    feed, pend = _setup(tmp_path, [_pending("loader", 1), _pending("loader", 2, [other])])
    assert _run(feed, pend, "--loader-version", "9") == 0
    entry = json.loads(feed.read_text(encoding="utf-8"))["entries"][0]
    assert entry["breaking"] == [ITEM, other]


def test_no_highlights_anywhere_still_fails(tmp_path):
    feed, pend = _setup(tmp_path, [])
    assert _run(feed, pend, "--loader-version", "9") == 2


def test_app_entry_leaves_pending_untouched(tmp_path):
    feed, pend = _setup(tmp_path, [_pending("loader", 1)])
    before = pend.read_text(encoding="utf-8")
    assert _run(feed, pend, "--app-version", "5.1.0", "--highlight", "app") == 0
    assert pend.read_text(encoding="utf-8") == before
    assert "breaking" not in json.loads(feed.read_text(encoding="utf-8"))["entries"][0]


def test_dropped_breaking_item_fails(tmp_path, capsys):
    bad = {**ITEM, "kind": "nope"}
    feed, pend = _setup(tmp_path, [_pending("loader", 1, [ITEM, bad])])
    assert _run(feed, pend, "--loader-version", "9") == 1
    assert "breaking" in capsys.readouterr().err


@pytest.mark.parametrize("flag", ["--loader-version", "--cli-version"])
def test_missing_pending_file_is_fine(tmp_path, flag):
    feed, _ = _setup(tmp_path, [])
    assert _run(feed, tmp_path / "absent.json", flag, "9", "--highlight", "x") == 0
