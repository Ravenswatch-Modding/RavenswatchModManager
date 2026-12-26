"""The frozen CLI must report the version the channel ships it as.

cli v57 was built before `publish` bumped data/cli_version.json, so the archive
carried 56. The app showed "CLI v57" (from the manifest) while the `[requires]`
gate, which reads the bundled stamp, said "this is v56" and skipped mods that
asked for 57.
"""

from __future__ import annotations

import importlib.util
import io
import json
import tarfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = REPO_ROOT / ".github/workflows/publish-cli.yml"


@pytest.fixture
def pc(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "publish_cli", REPO_ROOT / "scripts/publish_cli.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    stamp = tmp_path / "cli_version.json"
    stamp.write_text(json.dumps({"cli_version": 57, "abi": 1}), encoding="utf-8")
    monkeypatch.setattr(mod, "STAMP", stamp)
    monkeypatch.delenv("BUILT_FROM", raising=False)
    return mod


def _archive(pc, out: Path, key: str, version: int) -> None:
    out.mkdir(exist_ok=True)
    data = json.dumps({"cli_version": version, "abi": 1}).encode()
    with tarfile.open(out / pc.archive_name(key), "w:gz") as tf:
        ti = tarfile.TarInfo(pc.ARCHIVE_STAMP)
        ti.size = len(data)
        tf.addfile(ti, io.BytesIO(data))


def test_stamp_next_bumps_before_the_build(pc):
    assert pc.stamp_next() == 58
    assert json.loads(pc.STAMP.read_text(encoding="utf-8"))["cli_version"] == 58


def test_archive_version_reads_the_bundled_stamp(pc, tmp_path):
    _archive(pc, tmp_path / "a", "windows-x86_64", 58)
    assert pc.archive_version(tmp_path / "a" / pc.archive_name("windows-x86_64")) == 58


def test_publish_refuses_archives_that_disagree(pc, tmp_path):
    _archive(pc, tmp_path / "a", "linux-x86_64", 58)
    _archive(pc, tmp_path / "a", "windows-x86_64", 57)
    with pytest.raises(SystemExit, match="disagree"):
        pc.publish(tmp_path / "a", "", dry_run=True)


def test_publish_refuses_a_stale_archive(pc, tmp_path):
    # Archives built from an older stamp would ship under a number the channel
    # already used.
    pc.STAMP.write_text(json.dumps({"cli_version": 58, "abi": 1}), encoding="utf-8")
    for key in ("linux-x86_64", "windows-x86_64"):
        _archive(pc, tmp_path / "a", key, 56)
    with pytest.raises(SystemExit, match="stamp-next"):
        pc.publish(tmp_path / "a", "", dry_run=True)


def test_workflow_publish_refuses_a_number_main_already_has(pc, tmp_path, monkeypatch):
    # A workflow run whose archives equal main's stamp either skipped stamp-next
    # (the v57 bug) or raced a bot PR that already took that number.
    monkeypatch.setenv("BUILT_FROM", "abc123")
    for key in ("linux-x86_64", "windows-x86_64"):
        _archive(pc, tmp_path / "a", key, 57)
    with pytest.raises(SystemExit, match="stamp-next"):
        pc.publish(tmp_path / "a", "", dry_run=True)


def test_workflow_stamps_before_it_builds():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert text.index("publish_cli.py stamp-next") < text.index("build-sidecar.py --onedir")
