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
    assert lint._lint_emit("m", tmp_path, blocks, experimental=False, mod_id="m") == (0, 0)
    _Reg.boom = "a template button takes clips; not omti"
    assert lint._lint_emit("m", tmp_path, blocks, experimental=False, mod_id="m") == (1, 0)
    assert "omti" in capsys.readouterr().out


def test_audit_states_flags_a_state_built_as_an_event_and_the_reverse(tmp_path, monkeypatch):
    from types import SimpleNamespace as NS

    from rsmm.cli import apply_mods
    from rsmm.engine import entity_graph as EG
    heroes = tmp_path / "EntitySettings" / "Heroes" / "Hero_X"
    heroes.mkdir(parents=True)
    (heroes / "Hero_X.entity.ot.EntitySettingsResource.gen").write_bytes(b"")
    # Outside Heroes/ the game ships states named for the other kind: not checked.
    boss = tmp_path / "EntitySettings" / "Enemies" / "Knight_Boss"
    boss.mkdir(parents=True)
    (boss / "Knight_Boss.entity.ot.EntitySettingsResource.gen").write_bytes(b"")
    st = "oCEntityCpntStateSettings"
    comps = [NS(cls=st, name="State Power", is_event=True),
             NS(cls=st, name="Event Hit", is_event=False),
             NS(cls=st, name="State Ok", is_event=False),
             NS(cls=st, name="Event Self Destruct", is_event=False),   # shipped like this
             NS(cls="oCEntityCpntTimerSettings", name="State Timer", is_event=True)]
    monkeypatch.setattr(EG, "parse", lambda raw, name: NS(name="Hero_X", components=comps))
    out = apply_mods.audit_states(tmp_path)
    assert len(out) == 2
    assert "'State Power' is built as a one-frame event" in out[0]
    assert "'Event Hit' is built as a lasting state" in out[1]


def test_unplaceable_names_a_file_in_a_folder_the_game_does_not_ship(tmp_path, monkeypatch):
    from rsmm.cli import apply_mods as A
    monkeypatch.setattr(A, "load_asset_map", lambda *a: {
        "EntitySettings/Heroes/Hero_Common/Hero_Common.entity.ot": "ENC/a!b"})
    shipped = tmp_path / "EntitySettings/Heroes/Hero_Common/Hero_New.entity.ot"
    new = tmp_path / "EntitySettings/Heroes/Hero_New/Hero_New.entity.ot"
    for f in (shipped, new):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x")
    assert A.unplaceable(tmp_path) == ["EntitySettings/Heroes/Hero_New/Hero_New.entity.ot"]


class _Rec:
    """Records what is registered; a block whose id starts with "bad" trips."""
    seen: list = []

    def __init__(self, **_):
        pass

    def register(self, kind, id, **_k):
        if id.startswith("bad"):
            raise TypeError("float() argument must be a string or a real number")
        _Rec.seen.append((kind, id))

    def emit(self, out):
        return []


def test_a_malformed_block_is_reported_and_the_rest_still_build(tmp_path, monkeypatch, capsys):
    (tmp_path / "manifest.toml").write_text("x")
    monkeypatch.setattr(C, "ContentRegistry", _Rec)
    _Rec.seen = []
    blocks = [{"kind": "item", "id": "bad1"}, {"kind": "item", "id": "good"},
              {"kind": "item", "id": "bad2"}]
    assert lint._lint_emit("m", tmp_path, blocks, experimental=False, mod_id="m") == (2, 0)
    out = capsys.readouterr().out
    assert "bad1" in out and "bad2" in out and "TypeError" in out
    assert _Rec.seen == [("item", "good")]


def test_content_checks_def_folders_as_apply_does(tmp_path, monkeypatch):
    (tmp_path / "manifest.toml").write_text('[mod]\nid = "m"\nname = "m"\nversion = "1.0.0"\n')
    (tmp_path / "heroes" / "Hero_X").mkdir(parents=True)
    (tmp_path / "heroes" / "Hero_X" / "hero.toml").write_text('name = "X"\n')
    monkeypatch.setattr(C, "ContentRegistry", _Rec)
    _Rec.seen = []
    lint.lint_one(tmp_path, content=True)
    assert ("hero", "Hero_X") in _Rec.seen
