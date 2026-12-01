"""Optional translation checks must never become a default publication gate."""
from __future__ import annotations

import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from rsmm.cli import lint
from rsmm.cli._translation_lint import translation_issues
from rsmm.sdk.i18n import I18nBundle, mod_text


@pytest.fixture
def mod(tmp_path, monkeypatch):
    monkeypatch.setenv("RSMM_MODS_DIR", str(tmp_path))
    monkeypatch.setattr(lint, "decoded_to_encoded", dict)
    root = tmp_path / "FrostBlade"
    root.mkdir()
    (root / "manifest.toml").write_text(
        '[mod]\nid = "FrostBlade"\nname = "Frost Blade"\nversion = "1.0.0"\n'
        'description = "Ready, {name}!"\n', encoding="utf-8")
    return root


def _write(mod, locale, body):
    (mod / "lang").mkdir(exist_ok=True)
    (mod / "lang" / f"{locale}.toml").write_text(body, encoding="utf-8")


def _issues(mod):
    manifest = tomllib.loads((mod / "manifest.toml").read_text(encoding="utf-8"))
    return translation_issues(mod, manifest)


def _complete(mod):
    # English metadata mirrors are optional: clients read the manifest/schema.
    _write(mod, "EN", '[strings]\nready = "Ready, {name}!"\n')
    _write(mod, "ZH-S", '[manifest]\nname = "寒霜之刃"\ndescription = "{name}，准备就绪！"\n'
           '[strings]\nready = "{name}，准备就绪！"\n')


def _cli(mod, *args):
    env = dict(os.environ, RSMM_MODS_DIR=str(mod.parent),
               PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
    return subprocess.run([sys.executable, "-m", "rsmm.cli.lint", *args],
                          env=env, text=True, capture_output=True, check=False)


def test_missing_languages_are_opt_in(mod, capsys):
    assert lint.lint_one(mod) == (0, 0)
    assert "lang/" not in capsys.readouterr().out
    assert lint.lint_one(mod, translations=True) == (2, 0)
    output = capsys.readouterr().out
    assert "lang/EN.toml" in output and "lang/ZH-S.toml" in output
    assert _cli(mod, mod.name).returncode == 0
    assert _cli(mod, mod.name, "--translations").returncode == 1
    assert _cli(mod, "--translations").returncode == 1


def test_complete_catalog_passes_single_and_all_mods(mod):
    _complete(mod)
    assert _issues(mod) == []
    assert _cli(mod, "--translations", mod.name).returncode == 0
    assert _cli(mod, "--translations").returncode == 0


def test_publication_still_uses_normal_lint(mod, monkeypatch):
    from rsmm.cli import cmd_publish, json_bridge
    calls = []

    def collect(args):
        calls.append(args)
        result = _cli(mod, *args[1:])
        return {"ok": result.returncode == 0, "stdout": result.stdout, "stderr": result.stderr}

    monkeypatch.setattr(json_bridge, "_collect_rsmm", collect)
    cmd_publish._lint(mod.name)  # no catalogs, no failure, no network
    assert calls == [["lint", mod.name]]


@pytest.mark.parametrize("body", [
    '[manifest]\nname = "寒霜之刃"\n',
    '[manifest]\nname = "寒霜之刃"\ndescription = "  "\n',
])
def test_missing_and_blank_metadata(mod, body):
    _write(mod, "EN", "")
    _write(mod, "ZH-S", body)
    assert _issues(mod) == ['lang/ZH-S.toml: missing translation for manifest.description']
    assert lint.lint_one(mod) == (0, 0)


@pytest.mark.parametrize("source, translated, passes", [
    ("{name} {0}", "{0}：{name}", True),
    ("{name} {0}", "{name}", False),
    ("{name}", "{player}", False),
    ("{name} {name}", "{name}", False),
    ("{name}", "{name} {0}", False),
    ("{player_name}", "{player_name}", True),
])
def test_brace_placeholders_preserve_names_and_counts(mod, source, translated, passes):
    _complete(mod)
    with (mod / "lang/EN.toml").open("a", encoding="utf-8") as f:
        f.write(f'tokens = "{source}"\n')
    with (mod / "lang/ZH-S.toml").open("a", encoding="utf-8") as f:
        f.write(f'tokens = "{translated}"\n')
    issues = _issues(mod)
    assert (issues == []) is passes
    if not passes:
        assert issues == ['lang/ZH-S.toml: strings.tokens placeholders differ from English']


def test_config_and_overlay_coverage_uses_real_labels_and_choice_ids(mod):
    _complete(mod)
    (mod / "config_schema.toml").write_text(
        '[fields."mode.key"]\ntype = "enum"\nlabel = "Mode"\n'
        'values = ["easy.mode", "normal"]\n', encoding="utf-8")
    with (mod / "manifest.toml").open("a", encoding="utf-8") as f:
        f.write('[overlay]\ntitle = "Damage"\nempty = "No hits"\n'
                '[[overlay.columns]]\nkey = "player"\nlabel = "Player"\n')
    issues = _issues(mod)
    assert len(issues) == 6
    assert any("config.'mode.key'.choices.'easy.mode'" in i for i in issues)
    with (mod / "lang/ZH-S.toml").open("a", encoding="utf-8") as f:
        f.write('[config."mode.key"]\nlabel = "模式"\n'
                '[config."mode.key".choices]\n"easy.mode" = "轻松"\nnormal = "标准"\n'
                '[overlay]\ntitle = "伤害"\nempty = "暂无命中"\n'
                '[overlay.columns]\nplayer = "玩家"\n')
    assert _issues(mod) == []


def test_config_fallback_labels_and_static_choices_are_checked(mod):
    _complete(mod)
    (mod / "config_schema.toml").write_text(
        '[fields.enabled]\ntype = "bool"\ndefault = true\n', encoding="utf-8")
    assert _issues(mod) == ['lang/ZH-S.toml: missing translation for config.enabled.label']


def test_english_mirror_detects_source_changes_without_claiming_chinese_drift(mod):
    _complete(mod)
    with (mod / "lang/EN.toml").open("a", encoding="utf-8") as f:
        f.write('[manifest]\nname = "Old name"\n')
    assert _issues(mod) == [
        'lang/EN.toml: manifest.name differs from the English manifest/schema']


def test_missing_runtime_key_and_orphan_translation(mod):
    _complete(mod)
    with (mod / "lang/EN.toml").open("a", encoding="utf-8") as f:
        f.write('added = "New message"\n')
    with (mod / "lang/ZH-S.toml").open("a", encoding="utf-8") as f:
        f.write('orphan = "旧消息"\n')
    assert _issues(mod) == ['lang/ZH-S.toml: missing translation for strings.added',
                            'lang/ZH-S.toml: strings.orphan has no English source']


def test_same_proper_name_is_allowed(mod):
    _complete(mod)
    p = mod / "lang/ZH-S.toml"
    p.write_text(p.read_text(encoding="utf-8").replace("寒霜之刃", "Frost Blade"),
                 encoding="utf-8")
    assert _issues(mod) == []


@pytest.mark.parametrize("body, expected", [
    ('[manifest]\nname = 42\n', 'manifest.name must be text'),
    ('strings = "invalid"\n', 'strings must be a table'),
    ('[strings]\nbroken = ["nested"]\n', 'strings.broken must be text'),
    ('[strings]\n"a.b" = "invalid"\n', "strings key 'a.b' must match"),
    ('[config]\nmode = "invalid"\n', 'config.mode must be a table'),
    ('[overlay]\ncolumns = []\n', 'overlay.columns must be a table'),
    ('[manifest]\nsummmary = "typo"\n', "unsupported key 'summmary'"),
])
def test_malformed_sections_report_errors_without_tracebacks(mod, body, expected, capsys):
    _complete(mod)
    _write(mod, "ZH-S", body)
    assert lint.lint_one(mod, translations=True)[0] > 0
    assert expected in capsys.readouterr().out


@pytest.mark.parametrize("payload", [b"not = [valid toml", b"\xff"])
def test_invalid_catalog_is_reported(mod, payload, capsys):
    _complete(mod)
    (mod / "lang/ZH-S.toml").write_bytes(payload)
    assert lint.lint_one(mod, translations=True)[0] > 0
    assert 'lang/ZH-S.toml' in capsys.readouterr().out


def test_optional_check_keeps_validation_of_other_catalogs(mod):
    _complete(mod)
    _write(mod, "FR", '[strings]\n"bad.key" = "texte"\n')
    _write(mod, "zh-CN", '[manifest]\nname = "中文"\n')
    issues = _issues(mod)
    assert any("FR.toml" in i and "must match" in i for i in issues)
    assert any("zh-CN.toml" in i and "locale filename" in i for i in issues)


def test_scaffold_preserves_fallback_and_quotes_user_text(tmp_path, monkeypatch):
    import importlib
    monkeypatch.setenv("RSMM_MODS_DIR", str(tmp_path))
    from rsmm.cli import cmd_new
    importlib.reload(cmd_new)
    monkeypatch.setattr(cmd_new, "_interactive", lambda: False)
    name = 'A "quoted" name \\ path'
    description = 'Two lines\nwith "quotes", DEL \x7f and {name}'
    assert cmd_new.main(['Quoted', '--name', name, '--desc', description]) == 0
    root = tmp_path / 'Quoted'
    en = tomllib.loads((root / 'lang/EN.toml').read_text(encoding='utf-8'))
    zh = tomllib.loads((root / 'lang/ZH-S.toml').read_text(encoding='utf-8'))
    assert en['manifest'] == {'name': name, 'description': description}
    assert en['strings']['name'] == name
    assert zh == {'manifest': {}, 'strings': {}}
    from rsmm.cli.json_bridge import _manifest_translations
    assert _manifest_translations(root) == {}
    assert mod_text(root, 'ZH-S')['manifest'] == {}
    assert I18nBundle.load('Quoted', root).by_locale['ZH-S'] == {}
    assert lint.lint_one(root)[0] == 0
    assert lint.lint_one(root, translations=True)[0] == 3
    assert '--translations' in (root / 'README.md').read_text(encoding='utf-8')


def test_check_does_not_write_files(mod):
    _complete(mod)
    before = {p.relative_to(mod): p.read_bytes() for p in mod.rglob('*') if p.is_file()}
    assert _issues(mod) == []
    after = {p.relative_to(mod): p.read_bytes() for p in mod.rglob('*') if p.is_file()}
    assert after == before
