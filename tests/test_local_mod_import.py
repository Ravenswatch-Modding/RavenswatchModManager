"""Local desktop imports share archive safety and never replace installed mods."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from rsmm.cli import json_bridge, repo_cmd
from rsmm.engine import net

MANIFEST = b'[mod]\nid = "local-mod"\nname = "Local Mod"\nversion = "1.2.3"\n'


@pytest.fixture
def env(tmp_path, monkeypatch):
    mods = tmp_path / "profiles" / "current"
    keys = tmp_path / "keys"
    keys.mkdir()
    monkeypatch.setenv("RSMM_MODS_DIR", str(mods))
    monkeypatch.setattr(json_bridge, "MODS_DIR", mods)
    monkeypatch.setattr(repo_cmd, "KEYS_DIR", keys)
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: pytest.fail("unexpected network"))
    return mods, keys


def packed(tmp_path, files):
    path = tmp_path / "my mod 测试.ZIP"
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return path


def run(path, capsys):
    assert json_bridge.main(["install-local-mod", str(path)]) == 0
    return json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("prefix", ["", "local-mod/"])
def test_installs_flat_and_wrapped_zips_into_target_profile(env, tmp_path, capsys, prefix):
    path = packed(tmp_path, {prefix + "manifest.toml": MANIFEST,
                             prefix + "init.lua": b"-- local mod\n"})
    result = run(path, capsys)
    assert result["ok"] and result["slug"] == "local-mod"
    assert result["name"] == "Local Mod" and result["version"] == "1.2.3"
    assert Path(result["installedTo"]) == env[0] / "local-mod"
    assert (env[0] / "local-mod" / "init.lua").read_bytes() == b"-- local mod\n"
    assert (env[0] / "local-mod" / "manifest.toml").read_bytes() == MANIFEST


@pytest.mark.parametrize("files", [
    {"manifest.toml": MANIFEST, "../escaped.txt": b"escape"},
    {"manifest.toml": MANIFEST, "/escaped.txt": b"escape"},
    {"manifest.toml": MANIFEST, "x/../../escaped.txt": b"escape"},
    {"manifest.toml": MANIFEST, "bad.dll": b"binary"},
    {"manifest.toml": MANIFEST, "init.lua": b'local I = require("rsmm")._internal'},
    {"manifest.toml": MANIFEST, "init.lua": b"\x1bLua bytecode"},
    {"manifest.toml": b'[mod]\nid = "../outside"'},
    {"manifest.toml": b'[mod]\nid = "CON"'},
    {"manifest.toml": b'[mod]\nid = 123'},
    {"manifest.toml": b'[mod]\nname = "missing id"'},
    {"manifest.toml": b'not valid toml'},
    {"manifest.toml": b'mod = "not a table"'},
    {"wrong-id/manifest.toml": MANIFEST},
    {"local-mod/init.lua": b"-- no manifest"},
])
def test_rejects_unsafe_or_invalid_archives_without_installing(env, tmp_path, capsys, files):
    result = run(packed(tmp_path, files), capsys)
    assert result["ok"] is False and result["error"]
    assert not (env[0] / "local-mod").exists()
    assert not (tmp_path / "escaped.txt").exists()
    assert not env[0].exists() or list(env[0].iterdir()) == []


def test_existing_mod_and_config_are_untouched(env, tmp_path, capsys):
    old = env[0] / "local-mod"
    old.mkdir(parents=True)
    (old / "manifest.toml").write_text("original")
    (old / "config.toml").write_text("keep my settings")
    result = run(packed(tmp_path, {"manifest.toml": MANIFEST}), capsys)
    assert not result["ok"] and "already installed" in result["error"]
    assert (old / "manifest.toml").read_text() == "original"
    assert (old / "config.toml").read_text() == "keep my settings"


def test_destination_symlink_is_never_followed(env, tmp_path, capsys):
    env[0].mkdir(parents=True)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (env[0] / "local-mod").symlink_to(elsewhere, target_is_directory=True)
    result = run(packed(tmp_path, {"manifest.toml": MANIFEST}), capsys)
    assert not result["ok"]
    assert list(elsewhere.iterdir()) == []


def test_unsigned_local_zip_cannot_bypass_signer_pin(env, tmp_path, capsys):
    (env[1] / "pins.json").write_text('{"local-mod":"trusted-signer"}')
    result = run(packed(tmp_path, {"manifest.toml": MANIFEST}), capsys)
    assert not result["ok"] and "pin" in result["error"].lower()
    assert not (env[0] / "local-mod").exists()


def test_rejects_corrupt_zip(env, tmp_path, capsys):
    path = tmp_path / "corrupt.zip"
    path.write_bytes(b"not a zip")
    assert not run(path, capsys)["ok"]


@pytest.mark.parametrize("path", ["relative.zip", "https://example.com/mod.zip", "/missing.zip"])
def test_requires_existing_absolute_local_zip(env, capsys, path):
    assert not run(path, capsys)["ok"]


def test_manifest_size_is_bounded_before_read(env, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(net, "MAX_METADATA_BYTES", 10)
    result = run(packed(tmp_path, {"manifest.toml": MANIFEST}), capsys)
    assert not result["ok"] and "too large" in result["error"]
