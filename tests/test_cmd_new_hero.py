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


def test_a_hero_that_cannot_be_written_leaves_no_mod_behind(cmd_new, tmp_path, monkeypatch,
                                                          capsys):
    """A failed rebuild removes the folder, so the same command can run again
    instead of stopping at "mod already exists"."""
    good = cmd_new._editor

    def broken(method, route, body):
        raise ValueError("no game data")
    monkeypatch.setattr(cmd_new, "_editor", broken)
    assert cmd_new.main(["m2", "--kind", "hero", "--base", "Kintaro"]) == 1
    assert not (tmp_path / "m2").exists()
    assert "no game data" in capsys.readouterr().err
    monkeypatch.setattr(cmd_new, "_editor", good)
    assert cmd_new.main(["m2", "--kind", "hero", "--base", "Kintaro"]) == 0


_BODIES = ("Aladdin", "Beowulf", "Carmilla", "Geppetto", "Juliet", "Kintaro", "Melusine",
           "Piper", "Red", "Romeo", "Snow_Queen", "Sun_Wukong")


@pytest.mark.slow
@pytest.mark.parametrize("body", _BODIES)
def test_every_body_scaffolds_a_hero_that_builds_clean(body, tmp_path, monkeypatch):
    """The real thing, where the game is installed: `rsmm new --kind hero` on
    each shipped body, then the build `lint --content` runs. Run after a
    change to the hero build: `pytest -m slow -k every_body -n auto`."""
    from rsmm.cli.editor import herobuilder as HB
    if "Hero_" + body not in HB.rigs():
        pytest.skip("no game install")
    monkeypatch.setenv("RSMM_MODS_DIR", str(tmp_path))
    import rsmm.engine.paths as paths

    importlib.reload(paths)
    cmd_new = importlib.reload(importlib.import_module("rsmm.cli.cmd_new"))
    mid = "s-" + body.lower().replace("_", "-")
    assert cmd_new.main([mid, "--kind", "hero", "--base", body]) == 0
    from rsmm.cli import lint
    from rsmm.cli.apply_mods import Mod
    mod = Mod(tmp_path / mid)
    errors, warnings = lint.build_findings(mod.root, mod.content_blocks,
                                           experimental=mod.experimental, mod_id=mod.id)
    assert (errors, warnings) == ([], [])
