"""`rsmm lint` rejects manifest keys nothing reads, and stat/texture patches
that would do nothing.

Every case here used to lint clean and install a mod that silently had no
effect. The asset map is stubbed so the test needs no game install.
"""

from __future__ import annotations

import pytest

from rsmm.cli import lint

_MAP = {
    "GlobalValues/Common_Settings/Bleed_Duration_Value.globalvalue.ot."
    "GlobalEntityValueSettings.gen": "a",
    "Definitions/Camps/Easy.enemycampdifficultydef.ot."
    "DtEnemyCampDifficultyDefinition.gen": "b",
    "Ui/A.png.Texture.dxt": "c",
    "Ui/B.png.Texture.dxt": "d",
}


@pytest.fixture(autouse=True)
def _stub_asset_map(monkeypatch):
    monkeypatch.setattr(lint, "decoded_to_encoded", lambda: _MAP)


def _lint(tmp_path, body: str) -> int:
    root = tmp_path / "M"
    root.mkdir()
    (root / "manifest.toml").write_text(
        '[mod]\nid = "M"\nname = "M"\nversion = "1.0.0"\nauthor = "a"\n'
        'description = "d"\ntags = ["t"]\nlicense = "MIT"\n' + body,
        encoding="utf-8")
    errs, _warns = lint.lint_one(root)
    return errs


def _out(capsys) -> str:
    return capsys.readouterr().out


def test_listing_fields_are_optional_in_the_manifest(tmp_path, capsys):
    root = tmp_path / "M"
    root.mkdir()
    path = root / "manifest.toml"
    path.write_text('[mod]\nid = "M"\nname = "M"\nversion = "1.0.0"\n', encoding="utf-8")
    assert lint.lint_one(root) == (0, 0)

    path.write_text("[mod]\n", encoding="utf-8")
    assert lint.lint_one(root) == (0, 3)
    out = _out(capsys)
    for field in ("id", "name", "version"):
        assert f"manifest missing {field!r}" in out


@pytest.mark.parametrize(("scope", "warns"), [
    ("", False),
    ('multiplayer_scope = "cosmetic"\n', True),
    ('multiplayer_scope = "host-authoritative"\n', False),
])
def test_lint_only_warns_if_a_declared_scope_understates_gameplay(tmp_path, capsys, scope, warns):
    errs = _lint(tmp_path, scope + """
[[content]]
kind = "entity"
id = "Edit"
entity = "Path"
steps = [{ set = "A.value", value = 1 }]
""")
    assert errs == 0
    assert ("but it changes the game" in _out(capsys)) is warns


def test_lint_recommends_the_effective_loader_requirement(tmp_path, capsys):
    errs = _lint(tmp_path, 'min_loader = "v58"\n[requires]\nloader = 60\n')
    assert errs == 0
    assert "min_loader is deprecated. Use [requires] loader = 60." in _out(capsys)


def test_lint_warns_when_id_differs_from_the_folder(tmp_path, capsys):
    root = tmp_path / "Renamed"
    root.mkdir()
    (root / "manifest.toml").write_text(
        '[mod]\nid = "SharedId"\nname = "Mod"\nversion = "1.0.0"\n',
        encoding="utf-8")
    errs, _ = lint.lint_one(root)
    assert errs == 0
    assert "manifest id 'SharedId' differs from folder name 'Renamed'" in _out(capsys)


def test_clean_patches_pass(tmp_path, capsys):
    errs = _lint(tmp_path, """
[[patch]]
kind = "stat"
name = "bleed_duration_value"
value = 10

[[patch]]
kind = "stat"
name = "Easy"
min = 5
max = 10

[[patch]]
kind = "texture"
target = "Ui/A.png.Texture.dxt"
donor = "Ui/B.png.Texture.dxt"
""")
    assert errs == 0, _out(capsys)


def test_legacy_clone_lists_are_errors_in_manifest_edits(tmp_path, capsys):
    errs = _lint(tmp_path, """
experimental = true

[[content]]
kind = "hero"
id = "Clone"
abilities = [{ clone = ["A"], rename = { A = "B" } }, { clone = ["C"] },
             { clone = { D = "E" } }, { clone = "Group", as = "New Group" }]

[[content]]
kind = "hero"
id = "Scratch"
[content.frame]
edits = [{ clone = ["A"] }]
[content.frame.entities.Pet]
from = "Source"
edits = [{ clone = ["A"] }]

[[content]]
kind = "entity"
id = "Entity"
entity = "Path"
steps = [{ clone = ["A"] }]
""")
    out = _out(capsys)
    assert errs == 4, out
    assert out.count("list-form clone is no longer supported") == 4
    for path in ("abilities", "frame.edits", "frame.entities.Pet.edits", "steps"):
        assert f"{path}: edit 1: list-form clone is no longer supported" in out
    assert 'Use clone = { "Source Part" = "New Part" }' in out


def test_registry_rejects_list_clones_and_accepts_maps():
    from rsmm.sdk.content import ContentError, ContentRegistry

    registry = ContentRegistry(mod_id="m", experimental=True)
    frame = {"entities": {"Pet": {"from": "Source", "edits": [
        {"each": [1, 3], "clone": ["A {n}"], "rename": {"A {n}": "B {n}"}},
    ]}}}
    with pytest.raises(ContentError, match=r"frame\.entities\.Pet\.edits: edit 1"):
        registry.register("hero", id="Scratch", frame=frame)
    frame["entities"]["Pet"]["edits"] = [{"each": [1, 3], "clone": {"A {n}": "B {n}"}}]
    assert registry.register("hero", id="Scratch", frame=frame).id == "Scratch"


def test_lint_suggests_numbered_runs_for_consecutive_edits(tmp_path, capsys):
    errs = _lint(tmp_path, """
experimental = true
[[content]]
kind = "hero"
id = "Numbered"
abilities = [
  { set = "Hit 4.value_17", value = 20 },
  { set = "Hit 5.value_17", value = 24 },
  { set = "Hit 6.value_17", value = 23 },
  { set = "Hit 7.value_17", value = 24, entity = "Other" },
  { set = "Hit 9.value_17", value = 23 },
  { set = "Bolt 01.value_17", value = 21 },
  { set = "Bolt 02.value_17", value = 21 },
  { set = "Bolt 03.value_17", value = 21 },
  { each = [1, 2], set = "Orb {n}.value_17", values = [14, 15] },
]
""")
    out = _out(capsys)
    assert errs == 0, out
    assert out.count("can use each") == 1, out
    assert "edits 1–3 can use each = [4, 6] with 'Hit {n}.value_17'" in out


def test_lint_reports_invalid_numbered_runs(tmp_path, capsys):
    errs = _lint(tmp_path, """
[[content]]
kind = "entity"
id = "Numbered"
entity = "Path"
steps = [{ each = [1, 3], set = "Hit {n}.value", values = [5] }]
""")
    assert errs == 1
    assert "ability step 1: use either value or values with 3 entries" in _out(capsys)


@pytest.mark.parametrize("body, needle", [
    ('[[patch]]\nkind = "stat"\nname = "Bleed_Duration_Value"\nvaleu = 10\n',
     "unknown key 'valeu' (did you mean 'value'?)"),
    ('[[patch]]\nkind = "stat"\nname = "Bleed_Duraton_Value"\nvalue = 10\n',
     "did you mean 'Bleed_Duration_Value'?"),
    ('[[patch]]\nkind = "stat"\nname = "Easy"\nvalue = 3\n',
     "'Easy' has no 'value' field"),
    ('[[patch]]\nkind = "stat"\nname = "Bleed_Duration_Value"\nvalue = "10"\n',
     "value must be a number"),
    ('[[patch]]\nkind = "texture"\ntarget = "Ui/Nope.png.Texture.dxt"\n'
     'donor = "Ui/B.png.Texture.dxt"\n', "target is not a shipped asset"),
    ('[[patch]]\nkind = "text"\nkey = "x"\n', "unknown patch kind 'text'"),
    ('[[patch]]\nkind = "ot"\nselector = "x"\nfield = "y"\n', "missing 'value'"),
    ('[[content]]\nkind = "boss"\nid = "b"\nbase = "X"\nbecomez = "Y"\n',
     "unknown key 'becomez' (did you mean 'becomes'?)"),
    ('[[content]]\nkind = "widget"\nid = "w"\n', "unknown content kind 'widget'"),
    ('[[content]]\nkind = "talent"\nhero = "Juliet"\n', "needs both 'kind' and 'id'"),
])
def test_mistakes_are_errors(tmp_path, capsys, body, needle):
    errs = _lint(tmp_path, body)
    out = _out(capsys)
    assert errs >= 1, out
    assert needle in out, out


def test_unknown_mod_key_only_warns(tmp_path, capsys):
    root = tmp_path / "M"
    root.mkdir()
    (root / "manifest.toml").write_text(
        '[mod]\nid = "M"\nname = "M"\nversion = "1.0.0"\nauthor = "a"\n'
        'description = "d"\ntags = ["t"]\nlicense = "MIT"\nlicence = "MIT"\n',
        encoding="utf-8")
    errs, warns = lint.lint_one(root)
    out = _out(capsys)
    assert errs == 0 and warns >= 1, out
    assert "unknown key 'licence' (did you mean 'license'?)" in out


def test_unknown_base_is_an_error(tmp_path, capsys, monkeypatch):
    """An unknown `base` used to surface only at `rsmm apply`, as a skipped
    block. The ids come from `rsmm schema`'s lists, stubbed here."""
    from rsmm.cli import cmd_schema
    monkeypatch.setattr(lint, "_BASE_IDS", {})
    monkeypatch.setitem(cmd_schema.SOURCES, "melody", lambda: ["Fully_Heal", "Swift"])
    errs = _lint(tmp_path, '[[content]]\nkind = "melody"\nid = "m"\n'
                           'base = "Fully_Hael"\neffect = "Swift"\n')
    out = _out(capsys)
    assert errs >= 1 and "base 'Fully_Hael' is not a shipped melody" in out, out
    assert "did you mean 'Fully_Heal'?" in out


def test_base_check_is_skipped_without_a_corpus(tmp_path, capsys, monkeypatch):
    from rsmm.cli import cmd_schema
    monkeypatch.setattr(lint, "_BASE_IDS", {})
    monkeypatch.setitem(cmd_schema.SOURCES, "melody", list)
    errs = _lint(tmp_path, '[[content]]\nkind = "melody"\nid = "m"\n'
                           'base = "Anything"\neffect = "Swift"\n')
    assert "is not a shipped" not in _out(capsys)
    assert errs == 1    # only the experimental gate: melody is rated 'guess'


def test_lua_needing_hero_capture_without_the_flag_warns(tmp_path, capsys):
    root = tmp_path / "M"
    root.mkdir()
    (root / "init.lua").write_text('local R = require "rsmm"\n'
                                   '-- R.entity.ready() in a comment does not count\n'
                                   'if R.entity.ready() then end\n', encoding="utf-8")
    (root / "manifest.toml").write_text('[mod]\nid = "M"\nversion = "1.0.0"\n', encoding="utf-8")
    _errs, warns = lint.lint_one(root)
    assert "need hero capture" in _out(capsys)
    (root / "manifest.toml").write_text(
        '[mod]\nid = "M"\nversion = "1.0.0"\nloader_flags = ["RSMM_ENABLE_HERO_CAPTURE"]\n',
        encoding="utf-8")
    _errs, warns2 = lint.lint_one(root)
    assert "need hero capture" not in _out(capsys)
    assert warns2 == warns - 1
