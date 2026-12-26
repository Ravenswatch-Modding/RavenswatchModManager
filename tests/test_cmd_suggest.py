import pytest

from rsmm.cli import cmd_suggest
from rsmm.cli.cmd_suggest import _lines, scan

MANIFEST = '''\
include = ["more.toml"]

[[content]]
kind = "hero"
id = "Wolf"

[content.frame]
edits = [
    { add_subobject = "Bite Damage.bytes_36", from = "Carmilla", donor = "Bleed.bytes_36[0]" },
    { clone = ["Skill Primary Wolf Quest Proc Counter"], from = "Red" },
    {clone={"Skill Attack Block Cooldown Timer"="Harvest Timer"},from="Romeo"},
    { entity = "Hero_Wolf_Bomb", swap_ref = "A", node = "B", to = "C" },
    { entity = "Hero_Wolf_SpreadBomb", swap_ref = "A", node = "B", to = "C" },
    { entity = "Hero_Wolf_SpreadBomb", swap_ref = "Z", node = "B", to = "C" },
    # { set = "X.value_3", value = 1 },
]

[content.frame.entities.Bomb]
edits = [
    { swap_ref = "A", node = "B", to = "C" },
]
'''


def test_scan_finds_each_pattern_with_lines(tmp_path, monkeypatch):
    monkeypatch.setattr(cmd_suggest, "_has_key", lambda rule_id: True)
    (tmp_path / "manifest.toml").write_text(MANIFEST)
    (tmp_path / "more.toml").write_text('x = [\n  { set = "Ctrl.value_8", value = true },\n]\n')
    got = {r.id: [(f, n) for f, n, _ in r.matches] for r in scan(tmp_path)}
    assert got["status-on-hit"] == [("manifest.toml", 9)]
    assert got["quest"] == [("manifest.toml", 10)]
    assert got["proc"] == [("manifest.toml", 11)]
    # same edit on two entities by key and one by section; the odd one out stays out
    assert got["shared-edit"] == [
        ("manifest.toml", 12), ("manifest.toml", 13), ("manifest.toml", 20)]
    # commented lines are skipped; includes are read
    assert got["positional-field"] == [("manifest.toml", 9), ("more.toml", 2)]


def test_clean_mod_has_no_matches(tmp_path):
    (tmp_path / "manifest.toml").write_text('[[content]]\nkind = "hero"\n')
    assert scan(tmp_path) == []


def test_lines_collapse_runs():
    m = [("a.toml", n, "") for n in (1, 2, 3, 7)] + [("b.toml", 4, "")]
    assert _lines(m) == "a.toml: 1-3, 7; b.toml: 4"


def test_a_bad_include_does_not_crash_the_scan(tmp_path):
    """lint runs the scan on every mod: an include outside the mod or a file
    that is not UTF-8 is lint's manifest check to report, not a traceback."""
    mod = tmp_path / "mod"
    mod.mkdir()
    (tmp_path / "outside.toml").write_text('x = [{ set = "A.value_3", value = 1 }]\n')
    (mod / "manifest.toml").write_text('include = ["../outside.toml"]\nx = "value_9"\n')
    assert [r.id for r in scan(mod)] == []           # the include is refused, not read
    (mod / "bad.toml").write_bytes(b"\xff\xfe x = 1\n")
    (mod / "manifest.toml").write_text('include = ["bad.toml"]\n')
    assert scan(mod) == []


@pytest.mark.parametrize("rule_id", ["status-on-hit", "quest", "proc", "shared-edit"])
def test_a_rule_shows_only_when_this_build_has_its_key(tmp_path, monkeypatch, rule_id):
    """The frame hero keys land on the milestone branch first: on a build
    without one, the scan must not point a mod at it."""
    (tmp_path / "manifest.toml").write_text(MANIFEST)
    monkeypatch.setattr(cmd_suggest, "_has_key", lambda r: r != rule_id)
    got = {r.id for r in scan(tmp_path)}
    assert rule_id not in got and "positional-field" in got
