"""`rsmm entity-graph --mod`: read what a mod built, not the donor."""
from rsmm.cli import cmd_entity_graph as CE


def _mod(tmp_path, monkeypatch, stems):
    monkeypatch.setenv("RSMM_MODS_DIR", str(tmp_path))
    d = tmp_path / "m" / "assets" / "EntitySettings" / "Heroes"
    d.mkdir(parents=True)
    for s in stems:
        (d / f"{s}{CE._GEN}").write_bytes(b"")


def test_mod_lists_its_built_entities(tmp_path, monkeypatch, capsys):
    _mod(tmp_path, monkeypatch, ["Hero_A", "Hero_A_Pet"])
    assert CE.main(["--mod", "m"]) == 0
    assert capsys.readouterr().out.split() == ["Hero_A", "Hero_A_Pet"]


def test_mod_errors_name_what_is_missing(tmp_path, monkeypatch, capsys):
    _mod(tmp_path, monkeypatch, ["Hero_A"])
    assert CE.main(["--mod", "m", "Nope"]) == 1
    assert "have: Hero_A" in capsys.readouterr().err
    assert CE.main(["--mod", "ghost"]) == 1
