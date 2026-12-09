"""`rsmm new --kind hero` writes a hero built from scratch, not a clone of a
shipped one, and refuses a body it can't use before writing anything."""

import importlib

import pytest


@pytest.fixture
def cmd_new(tmp_path, monkeypatch):
    monkeypatch.setenv("RSMM_MODS_DIR", str(tmp_path))
    import rsmm.engine.paths as paths

    importlib.reload(paths)
    mod = importlib.reload(importlib.import_module("rsmm.cli.cmd_new"))
    from rsmm.cli.editor import herobuilder as HB
    monkeypatch.setattr(HB, "rigs", lambda: {"Hero_Kintaro": "Kintaro"})
    calls = []

    def editor(method, route, body):
        calls.append((route, body))
        if route.endswith("recreate_hero"):
            return {"hero": {"name": "Kintaro", "id": "Kintaro"}, "frame": {"rig": body["rig"]},
                    "memoirs": [{}] * 7, "notes": ["the move X (it does not fit)"]}
        return {}
    monkeypatch.setattr(mod, "_editor", editor)
    mod.calls = calls
    return mod


def test_a_hero_is_rebuilt_from_scratch_on_the_named_body(cmd_new, tmp_path, capsys):
    assert cmd_new.main(["jack-hero", "--kind", "hero", "--base", "Kintaro",
                         "--name", "Jack"]) == 0
    (route, rec), (save_route, save) = cmd_new.calls
    assert route == "/hero/api/recreate_hero" and rec == {"rig": "Hero_Kintaro", "mod": "jack-hero"}
    hero = save["hero"]
    assert save_route == "/hero/api/save"
    assert (hero["id"], hero["name"], hero["frame"]["rig"]) == ("JackHero", "Jack", "Hero_Kintaro")
    assert "base" not in hero
    out = capsys.readouterr().out
    assert "left out: the move X" in out and "rsmm checklist jack-hero" in out


def test_a_body_it_cannot_use_is_refused_before_anything_is_written(cmd_new, tmp_path, capsys):
    assert cmd_new.main(["m1", "--kind", "hero", "--base", "Merlin"]) == 2
    assert not (tmp_path / "m1").exists()
    assert "Kintaro" in capsys.readouterr().err
