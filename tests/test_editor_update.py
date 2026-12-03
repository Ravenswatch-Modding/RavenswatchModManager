"""rsmm update-editor: a signed channel swaps the editor's files in place."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile

import pytest
from test_loader_update import _pubkey_text, _sign

from rsmm.engine import editor_update as EU


def _publish(remote, files: dict[str, bytes], *, build=5, sha=None):
    remote.mkdir(exist_ok=True)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, b in files.items():
            z.writestr(n, b)
    zbytes = buf.getvalue()
    name = f"rsmm-map-editor-{EU.platform_key()}.zip"
    (remote / name).write_bytes(zbytes)
    asset = {"name": name, "sha256": sha or hashlib.sha256(zbytes).hexdigest(), "size": len(zbytes)}
    raw = json.dumps({"build": build, "assets": {EU.platform_key(): asset}}).encode()
    (remote / EU.MANIFEST_NAME).write_bytes(raw)
    (remote / EU.SIGNATURE_NAME).write_text(_sign(raw), encoding="utf-8")
    return remote.as_uri()


@pytest.fixture
def install(tmp_path, monkeypatch):
    monkeypatch.setenv("RSMM_LOADER_UPDATE_PUBKEY", _pubkey_text())
    d = tmp_path / "editor"
    d.mkdir()
    (d / "rsmm-map-editor").write_bytes(b"old editor")
    (d / "rsmm").write_bytes(b"old cli")
    return d


def test_update_swaps_the_files_and_keeps_the_old_ones_aside(tmp_path, install):
    base = _publish(tmp_path / "ch", {"rsmm-map-editor": b"new editor", "rsmm": b"new cli"})
    st = EU.check(3, base)
    assert st["status"] == "available" and st["latest"] == 5
    assert EU.apply_update(install, st, base) == ["rsmm", "rsmm-map-editor"]
    assert (install / "rsmm-map-editor").read_bytes() == b"new editor"
    assert (install / "rsmm.old").read_bytes() == b"old cli"
    EU.clear_old(install)
    assert not (install / "rsmm.old").exists()
    assert EU.check(5, base)["status"] == "up_to_date"
    assert EU.check(0, base)["status"] == "dev_build"


@pytest.mark.parametrize("files,sha,err", [
    ({"rsmm-map-editor": b"x"}, "0" * 64, "sha256"),
    ({"rsmm-map-editor": b"x", "../evil": b"x"}, None, "unexpected"),
])
def test_a_bad_zip_changes_nothing(tmp_path, install, files, sha, err):
    base = _publish(tmp_path / "ch", files, sha=sha)
    with pytest.raises(EU.EditorUpdateError, match=err):
        EU.apply_update(install, EU.check(1, base), base)
    assert (install / "rsmm-map-editor").read_bytes() == b"old editor"


def test_a_folder_without_the_editor_is_never_written(tmp_path, install):
    base = _publish(tmp_path / "ch", {"rsmm-map-editor": b"x"})
    with pytest.raises(EU.EditorUpdateError, match="does not hold"):
        EU.apply_update(tmp_path, EU.check(1, base), base)


def test_an_unsigned_manifest_is_refused(tmp_path, install):
    base = _publish(tmp_path / "ch", {"rsmm-map-editor": b"x"})
    (tmp_path / "ch" / EU.MANIFEST_NAME).write_text('{"build": 99, "assets": {}}')
    with pytest.raises(EU.EditorUpdateError, match="signature"):
        EU.check(1, base)


def test_an_old_file_still_in_use_stops_the_update_before_anything_changes(
        tmp_path, install, monkeypatch):
    """Windows, updated twice without a restart: the last `.old` is the running
    editor and cannot be removed, so this swap could not move its file."""
    base = _publish(tmp_path / "ch", {"rsmm-map-editor": b"new editor", "rsmm": b"new cli"})
    (install / "rsmm-map-editor.old").write_bytes(b"running")
    monkeypatch.setattr(EU, "clear_old", lambda d: None)        # it could not delete it
    with pytest.raises(EU.EditorUpdateError, match="restart"):
        EU.apply_update(install, EU.check(1, base), base)
    assert (install / "rsmm").read_bytes() == b"old cli"
    assert not list(install.glob("*.new"))


def test_a_swap_failing_half_way_puts_every_file_back(tmp_path, install, monkeypatch):
    base = _publish(tmp_path / "ch", {"rsmm-map-editor": b"new editor", "rsmm": b"new cli"})
    real = EU.os.replace

    def replace(src, dst):
        if str(dst).endswith("rsmm-map-editor") and str(src).endswith(".new"):
            raise PermissionError("in use")
        return real(src, dst)
    monkeypatch.setattr(EU.os, "replace", replace)
    with pytest.raises(EU.EditorUpdateError, match="nothing was changed"):
        EU.apply_update(install, EU.check(1, base), base)
    assert (install / "rsmm-map-editor").read_bytes() == b"old editor"
    assert (install / "rsmm").read_bytes() == b"old cli"
    assert not list(install.glob("*.new"))
