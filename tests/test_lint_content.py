"""`rsmm lint --content` builds content in a scratch copy and fails what apply rejects."""
from pathlib import Path

from rsmm.cli import lint
from rsmm.sdk import content as C


class _Reg:
    boom = ""

    def __init__(self, **_):
        pass

    def register(self, *_a, **_k):
        pass

    def emit(self, out):
        assert Path(out).name == "assets" and not list(Path(out).iterdir())
        if self.boom:
            raise C.ContentError(self.boom)
        return []


def test_content_that_fails_to_build_is_an_error(tmp_path, monkeypatch, capsys):
    (tmp_path / "manifest.toml").write_text("x")
    monkeypatch.setattr(C, "ContentRegistry", _Reg)
    blocks = [{"kind": "hero", "id": "H"}]
    assert lint._lint_emit("m", tmp_path, blocks, experimental=False, mod_id="m") == 0
    _Reg.boom = "a template button takes clips; not omti"
    assert lint._lint_emit("m", tmp_path, blocks, experimental=False, mod_id="m") == 1
    assert "omti" in capsys.readouterr().out
