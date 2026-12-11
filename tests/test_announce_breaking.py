"""scripts/announce_breaking.py: message content, splitting and the dry run."""

from __future__ import annotations

import importlib.util
import json
import urllib.request
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "announce_breaking.py"
_SPEC = importlib.util.spec_from_file_location("announce_breaking", _SCRIPT)
ab = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(ab)


def _item(target="R.old", effect="load_error", replacement="R.new"):
    return {"target": target, "kind": "r", "effect": effect, "replacement": replacement}


def _pending(tmp_path, *items):
    p = tmp_path / "pending.json"
    entry = {"channel": "loader", "pr": 1, "highlights": ["x"]}
    if items:
        entry["breaking"] = list(items)
    entries = [entry]
    p.write_text(json.dumps({"entries": entries}), encoding="utf-8")
    return p


def test_message_names_items_date_and_how_to_test():
    (msg,) = ab.build_messages([_item(), _item("R.b", "no_op", "removed")], "2026-12-17")
    assert "2026-12-17" in msg
    assert "rsmm update-loader --channel pre" in msg
    assert "- ! breaking: R.old (load error) -> R.new" in msg
    assert "- ! breaking: R.b (no op) -> removed" in msg


def test_long_lists_split_without_losing_or_cutting_items():
    items = [_item(f"R.target_{i}", replacement="x" * 150) for i in range(40)]
    messages = ab.build_messages(items, "2026-12-17")
    assert len(messages) > 1
    assert all(len(m) <= ab.LIMIT for m in messages)
    joined = "\n".join(messages)
    for i in range(40):
        assert ab.item_line(items[i]) in joined


def test_one_oversized_line_is_split_not_truncated():
    big = _item(replacement="Z" * 5000)
    messages = ab.build_messages([big], "2026-12-17")
    assert all(len(m) <= ab.LIMIT for m in messages)
    assert "".join(messages).count("Z") == 5000


def test_no_breaking_items_exits_non_zero(tmp_path, capsys):
    pending = _pending(tmp_path)
    assert ab.main(["--merge-date", "2026-12-17", "--dry-run", "--pending", str(pending)]) == 1
    assert "nothing to announce" in capsys.readouterr().err


def test_bad_date_is_refused(tmp_path):
    assert ab.main(["--merge-date", "17/12/2026", "--dry-run",
                    "--pending", str(_pending(tmp_path, _item()))]) == 2


def test_dry_run_prints_and_never_opens_a_connection(tmp_path, monkeypatch, capsys):
    def boom(*a, **k):
        raise AssertionError("dry run opened a connection")
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    monkeypatch.setenv(ab.WEBHOOK_ENV, "https://discord.com/api/webhooks/1/secret")
    assert ab.main(["--merge-date", "2026-12-17", "--dry-run",
                    "--pending", str(_pending(tmp_path, _item()))]) == 0
    assert "R.old (load error) -> R.new" in capsys.readouterr().out


def test_posting_needs_a_webhook(tmp_path, monkeypatch):
    monkeypatch.delenv(ab.WEBHOOK_ENV, raising=False)
    pending = _pending(tmp_path, _item())
    assert ab.main(["--merge-date", "2026-12-17", "--pending", str(pending)]) == 2


def test_thread_name_only_when_given_and_later_messages_join_the_thread(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(
        ab, "post", lambda url, payload: sent.append((url, payload)) or {"channel_id": "99"})
    monkeypatch.setenv(ab.WEBHOOK_ENV, "https://discord.com/api/webhooks/1/secret")
    items = [_item(f"R.t{i}", replacement="x" * 150) for i in range(40)]
    p = _pending(tmp_path, *items)

    assert ab.main(["--merge-date", "2026-12-17", "--pending", str(p)]) == 0
    assert all("thread_name" not in payload for _, payload in sent)
    assert all("thread_id" not in url for url, _ in sent)

    sent.clear()
    args = ["--merge-date", "2026-12-17", "--thread-name", "SDK breaking", "--pending", str(p)]
    assert ab.main(args) == 0
    assert sent[0][1]["thread_name"] == "SDK breaking"
    assert all("thread_name" not in payload for _, payload in sent[1:])
    assert all(url.endswith("?thread_id=99") for url, _ in sent[1:])
