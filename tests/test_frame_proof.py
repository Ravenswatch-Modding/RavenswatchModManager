"""data/frame_proof.json: what frame features were seen in game (agents read it)."""
import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "frame_proof.json"


def test_every_entry_is_well_formed_and_unique():
    rows = json.loads(DATA.read_text(encoding="utf-8"))["features"]
    names = [r["feature"] for r in rows]
    assert len(names) == len(set(names))
    for r in rows:
        assert r["status"] in ("seen", "unplayed", "failed") and r["source"], r
        if r["status"] in ("seen", "failed"):
            assert re.fullmatch(r"\d{4}-\d\d-\d\d", r.get("as_of", "")), r


def test_unplayed_keys_are_dotted_paths():
    for r in json.loads(DATA.read_text(encoding="utf-8"))["features"]:
        for k in r.get("keys", []):
            assert r["status"] in ("unplayed", "failed"), r
            assert re.fullmatch(r"[a-z_*]+(\[\])?(\.[a-z_*]+(\[\])?)*", k), r
