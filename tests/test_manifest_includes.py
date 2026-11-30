"""Split manifests must behave like inline data throughout apply and packaging."""

from __future__ import annotations

import json
import os
import tomllib
import zipfile
from pathlib import Path

import pytest

from rsmm.cli import apply_mods, cmd_pack, lint, merge
from rsmm.engine import mod_scope
from rsmm.manifest_graph import load_manifests
from rsmm.sdk.manifest import SPLIT_MANIFEST_MIN_CLI, load_manifest
from rsmm.sdk.manifest_spec import SDK_RANGE

META = ('[mod]\nid = "Split"\nname = "Split"\nversion = "1.0.0"\n'
        'author = "a"\ndescription = "d"\nlicense = "MIT"\ntags = ["balance"]\n'
        'experimental = true\n')
ITEM = '[[content]]\nkind = "item"\nid = "charm"\nbase = "Ace_Heart"\n'
PATCH = '[[patch]]\nkind = "stat"\nname = "Health"\nvalue = 10\n'


def make_mod(tmp_path, fragments=None, inline="", include=None):
    root = tmp_path / "mods" / "Split"
    root.mkdir(parents=True)
    fragments = fragments if fragments is not None else {"content/items.toml": ITEM}
    for name, text in fragments.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    names = list(fragments) if include is None else include
    (root / "manifest.toml").write_text(
        f"include = {json.dumps(names)}\n" + META + inline, encoding="utf-8")
    return root


def test_single_file_is_unchanged(tmp_path):
    path = tmp_path / "manifest.toml"
    path.write_text(META + ITEM + PATCH, encoding="utf-8")
    assert load_manifest(path) == tomllib.loads(path.read_text())


@pytest.mark.parametrize("prefix", ["", "include = []\n", 'include = ["empty.toml"]\n'])
def test_inline_duplicate_rules_do_not_depend_on_includes(tmp_path, prefix):
    path = tmp_path / "manifest.toml"
    (tmp_path / "empty.toml").write_text("")
    path.write_text(prefix + META + ITEM + ITEM)
    with pytest.raises(ValueError, match="manifest.toml: duplicate content item/charm"):
        load_manifest(path)


@pytest.mark.parametrize("name", ["content/Items.toml", "Content/items.toml"])
def test_includes_require_exact_filename_case(tmp_path, monkeypatch, capsys, name):
    root = make_mod(tmp_path, include=[name])
    with pytest.raises(ValueError, match="case.*content/items.toml|case.*content"):
        load_manifest(root / "manifest.toml")
    assert run_pack(root, tmp_path, monkeypatch) == 1
    assert "case" in capsys.readouterr().err


@pytest.mark.parametrize("problem", ["missing", "invalid", "duplicate", "conflicting"])
def test_doctor_reports_bad_include_and_continues(tmp_path, monkeypatch, problem):
    from rsmm.cli import doctor

    root = make_mod(tmp_path)
    manifest = root / "manifest.toml"
    if problem == "missing":
        (root / "content/items.toml").unlink()
    elif problem == "invalid":
        (root / "content/items.toml").write_text("not = [toml")
    elif problem == "duplicate":
        manifest.write_text('include = ["content/items.toml", "content/items.toml"]\n' + META)
    else:
        manifest.write_text(manifest.read_text() + ITEM)
    other = root.parent / "Healthy"
    other.mkdir()
    (other / "manifest.toml").write_text('[mod]\nid = "Healthy"\n')
    monkeypatch.setattr(doctor, "MODS_DIR", root.parent)
    monkeypatch.setattr(doctor, "decoded_to_encoded", dict)
    rows = doctor.check_mods()
    assert any(r.kind == "FAIL" and r.label == "Split: bad manifest" for r in rows)
    assert any(r.kind == "OK" and "2 (1 enabled)" in r.label for r in rows)


def test_order_nested_fields_and_root_relative_assets(tmp_path):
    root = make_mod(tmp_path, {
        "definitions/z.toml": ITEM + 'icon = "icons/charm.png"\n' + PATCH,
        "definitions/a.toml": '[[content]]\nkind = "hero"\nid = "hero"\n'
                              'base = "Beowulf"\n[content.transform]\nscale = 2\n',
    }, inline='[[content]]\nkind = "game_mode"\nid = "chapters"\nchapters = []\n')
    doc = load_manifest(root / "manifest.toml")
    assert [c["id"] for c in doc["content"]] == ["chapters", "charm", "hero"]
    assert doc["content"][1]["icon"] == "icons/charm.png"
    assert doc["content"][2]["transform"] == {"scale": 2}
    assert doc["patch"][0]["value"] == 10
    assert apply_mods.Mod(root).content_blocks == doc["content"]


@pytest.mark.parametrize("name", [
    "../outside.toml", "/outside.toml", "C:/outside.toml", "C:outside.toml",
    r"content\items.toml", "content/../items.toml", "./items.toml", "items//a.toml",
    "content/*.toml", "", "items.json", "content/\x00.toml",
    "NUL.toml", "content./items.toml", "content /items.toml", "a|b.toml",
])
def test_rejects_unsafe_or_ambiguous_paths(tmp_path, name):
    root = make_mod(tmp_path, include=[name])
    with pytest.raises(ValueError, match="invalid include path"):
        load_manifest(root / "manifest.toml")


@pytest.mark.parametrize("include", ["content/items.toml", {}, [1], False])
def test_rejects_wrong_include_shape(tmp_path, include):
    root = make_mod(tmp_path, include=include)
    with pytest.raises(ValueError, match="array of relative TOML paths"):
        load_manifest(root / "manifest.toml")


@pytest.mark.parametrize("names", [
    ["manifest.toml"], ["content/items.toml", "content/items.toml"],
    ["content/items.toml", "CONTENT/items.toml"],
])
def test_rejects_duplicate_and_self_includes(tmp_path, names):
    root = make_mod(tmp_path, include=names)
    with pytest.raises(ValueError, match="duplicate or self include"):
        load_manifest(root / "manifest.toml")


@pytest.mark.parametrize("directory", [False, True])
def test_rejects_file_and_directory_symlinks(tmp_path, directory):
    root = make_mod(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "items.toml").write_text(ITEM)
    link = root / ("linked" if directory else "linked.toml")
    try:
        link.symlink_to(outside if directory else outside / "items.toml",
                        target_is_directory=directory)
    except OSError:
        pytest.skip("symlinks unavailable")
    name = "linked/items.toml" if directory else "linked.toml"
    (root / "manifest.toml").write_text(f'include = ["{name}"]\n' + META)
    with pytest.raises(ValueError, match="must not use symlinks"):
        load_manifest(root / "manifest.toml")


@pytest.mark.parametrize("body, message", [
    ('[mod]\nid = "Replacement"', "only accept"),
    ('include = ["another.toml"]', "only accept"),
    ('[requires]\nloader = 1', "only accept"),
    ('content = "bad"', "list of tables"),
    ('patch = [1]', "list of tables"),
    ('[[content]]\nbroken = =', "cannot read included TOML"),
])
def test_fragment_errors_name_the_file(tmp_path, body, message):
    root = make_mod(tmp_path, {"content/broken.toml": body})
    with pytest.raises(ValueError, match=f"content/broken.toml:.*{message}"):
        load_manifest(root / "manifest.toml")


def test_invalid_utf8_names_the_fragment(tmp_path):
    root = make_mod(tmp_path)
    (root / "content/items.toml").write_bytes(b"\xff")
    with pytest.raises(ValueError, match="content/items.toml: cannot read"):
        load_manifest(root / "manifest.toml")


@pytest.mark.parametrize("inline", [True, False])
def test_duplicate_content_reports_both_sources(tmp_path, inline):
    fragments = {"content/items.toml": ITEM}
    if not inline:
        fragments["content/more.toml"] = ITEM
    root = make_mod(tmp_path, fragments, inline=ITEM if inline else "")
    with pytest.raises(ValueError, match="duplicate content item/charm") as caught:
        load_manifest(root / "manifest.toml")
    assert "content/items.toml" in str(caught.value)
    assert ("manifest.toml" if inline else "content/more.toml") in str(caught.value)


@pytest.mark.parametrize("inline", [True, False])
def test_duplicate_status_names_use_apply_identity(tmp_path, inline):
    status = '[[content]]\nkind = "status"\nname = "SharedStatus"\n'
    fragments = {"content/statuses.toml": status}
    if not inline:
        fragments["content/more.toml"] = status.replace('name =', 'id =')
    root = make_mod(tmp_path, fragments, inline=status if inline else "")
    with pytest.raises(ValueError, match="duplicate content status/SharedStatus") as caught:
        load_manifest(root / "manifest.toml")
    assert "content/statuses.toml" in str(caught.value)
    assert ("manifest.toml" if inline else "content/more.toml") in str(caught.value)
    with pytest.raises(ValueError, match="duplicate content status/SharedStatus"):
        apply_mods.Mod(root)
    assert load_manifests(root.parent)["Split"].parse_error


@pytest.mark.parametrize("name", [
    "assets/mesh.toml", "assets/_root/mesh.toml", "_root/mesh.toml", "Assets/mesh.toml",
])
def test_fragments_cannot_use_game_asset_trees(tmp_path, monkeypatch, capsys, name):
    root = make_mod(tmp_path, {name: '[[content]]\nkind = "mesh"\nid = "look"\n'})
    with pytest.raises(ValueError, match="game asset tree"):
        apply_mods.Mod(root)
    assert "game asset tree" in " ".join(mod_scope.classify_mod_dir(root).reasons)
    assert run_pack(root, tmp_path, monkeypatch) == 1
    assert "game asset tree" in capsys.readouterr().err
    assert not (tmp_path / "dist/Split.zip").exists()


def test_includes_keep_existing_folder_precedence_and_poi_order(tmp_path):
    root = make_mod(tmp_path, {"content/items.toml": ITEM,
                              "content/pois.toml": '[[content]]\nkind = "poi"\n'
                              'id = "edit"\nreplace_base = true\n'})
    folder = root / "items/charm"
    folder.mkdir(parents=True)
    (folder / "item.toml").write_text('base = "NotSelected"\n')
    blocks = apply_mods.Mod(root).content_blocks
    assert [b["id"] for b in blocks] == ["edit", "charm"]
    assert blocks[1]["base"] == "Ace_Heart"


def test_missing_fragment_fails_all_consumers_without_partial_patches(
        tmp_path, monkeypatch, capsys):
    root = make_mod(tmp_path, inline=PATCH, include=["missing.toml"])
    monkeypatch.setattr(merge, "MODS_DIR", root.parent)
    with pytest.raises(ValueError, match="missing.toml"):
        apply_mods.Mod(root)
    assert merge.collect_patches() == []
    assert lint.lint_one(root) == (1, 0)
    assert "missing.toml" in capsys.readouterr().out
    assert load_manifests(root.parent)["Split"].parse_error
    verdict = mod_scope.classify_mod_dir(root)
    assert not verdict.client_only
    assert "missing.toml" in " ".join(verdict.reasons)


def test_patch_merge_and_lint_read_fragments(tmp_path, monkeypatch, capsys):
    root = make_mod(tmp_path, {"patches/stats.toml": PATCH}, inline=PATCH.replace("10", "5"))
    monkeypatch.setattr(merge, "MODS_DIR", root.parent)
    assert [p.data["value"] for p in merge.collect_patches()] == [5, 10]
    monkeypatch.setattr(lint, "decoded_to_encoded", dict)
    assert lint.lint_one(root)[0] == 0
    assert "patches=2" in capsys.readouterr().out
    (root / "patches/stats.toml").write_text(PATCH.replace("value", "valeu"))
    assert lint.lint_one(root)[0] > 0
    assert "unknown key 'valeu'" in capsys.readouterr().out


def test_included_content_fields_are_linted(tmp_path, monkeypatch, capsys):
    root = make_mod(tmp_path, {"content/items.toml": ITEM + 'colour = "red"\n'})
    monkeypatch.setattr(lint, "decoded_to_encoded", dict)
    assert lint.lint_one(root)[0] > 0
    assert "unknown key 'colour'" in capsys.readouterr().out


def test_runtime_copy_retains_scope_and_dry_run_writes_nothing(tmp_path):
    root = make_mod(tmp_path)
    game = tmp_path / "game"
    game.mkdir()
    mod = apply_mods.Mod(root)
    apply_mods._sync_mod_manifests([mod], game, dry_run=True)
    assert not (game / "mods").exists()
    apply_mods._sync_mod_manifests([mod], game, dry_run=False)
    installed = game / "mods/Split"
    assert load_manifest(installed / "manifest.toml")["content"] == mod.content_blocks
    assert not mod_scope.classify_runtime(installed, []).client_only


@pytest.mark.parametrize("escape", ["mods", "Split", "content", "file"])
def test_runtime_include_cannot_write_through_an_escape(tmp_path, capsys, escape):
    root = make_mod(tmp_path)
    game = tmp_path / "game"
    installed = game / "mods/Split"
    installed.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    target = {"mods": game / "mods", "Split": installed,
              "content": installed / "content", "file": installed / "content/items.toml"}[escape]
    if escape == "mods":
        installed.rmdir()
    if target.is_dir():
        target.rmdir()
    target.parent.mkdir(parents=True, exist_ok=True)
    outside_file = outside / "items.toml"
    outside_file.write_text("untouched")
    try:
        target.symlink_to(outside_file if escape == "file" else outside,
                          target_is_directory=escape != "file")
    except OSError:
        pytest.skip("symlinks unavailable")
    later = root.parent / "Later"
    later.mkdir()
    (later / "manifest.toml").write_text('[mod]\nid = "Later"\n')
    (later / "init.lua").write_text("-- later mod")
    mods = [apply_mods.Mod(root), apply_mods.Mod(later)]
    apply_mods._sync_mod_manifests(mods, game, dry_run=False)
    assert "symlink" in capsys.readouterr().err
    assert list(outside.iterdir()) == [outside_file]
    assert outside_file.read_text() == "untouched"
    if escape != "mods":
        assert (game / "mods/Later/init.lua").read_text() == "-- later mod"


def test_runtime_fragments_follow_content_not_timestamps(tmp_path):
    root = make_mod(tmp_path)
    game = tmp_path / "game"
    game.mkdir()
    apply_mods._sync_mod_manifests([apply_mods.Mod(root)], game, dry_run=False)
    source = root / "content/items.toml"
    source.write_text(ITEM.replace("charm", "newcharm"))
    os.utime(source, (1, 1))
    apply_mods._sync_mod_manifests([apply_mods.Mod(root)], game, dry_run=True)
    installed = game / "mods/Split"
    assert load_manifest(installed / "manifest.toml")["content"][0]["id"] == "charm"
    assert apply_mods._sync_mod_manifests([apply_mods.Mod(root)], game, dry_run=False) > 0
    assert load_manifest(installed / "manifest.toml")["content"][0]["id"] == "newcharm"
    assert apply_mods._sync_mod_manifests([apply_mods.Mod(root)], game, dry_run=False) == 0


@pytest.mark.parametrize("replacement", [[], ["content/renamed.toml"]])
def test_runtime_removes_only_retired_fragments(tmp_path, replacement):
    root = make_mod(tmp_path)
    game = tmp_path / "game"
    game.mkdir()
    apply_mods._sync_mod_manifests([apply_mods.Mod(root)], game, dry_run=False)
    installed = game / "mods/Split"
    unrelated = installed / "content/user.toml"
    unrelated.write_text('note = "keep"')
    manifest = root / "manifest.toml"
    manifest.write_text(f'include = {json.dumps(replacement)}\n' + META)
    if replacement:
        (root / replacement[0]).write_text(ITEM)
    os.utime(manifest, (1, 1))
    apply_mods._sync_mod_manifests([apply_mods.Mod(root)], game, dry_run=True)
    assert (installed / "content/items.toml").exists()
    apply_mods._sync_mod_manifests([apply_mods.Mod(root)], game, dry_run=False)
    assert not (installed / "content/items.toml").exists()
    assert unrelated.read_text() == 'note = "keep"'
    assert load_manifest(installed / "manifest.toml").get("include") == replacement


def test_runtime_case_only_rename_keeps_the_current_fragment(tmp_path):
    root = make_mod(tmp_path, {"Content/Items.toml": ITEM})
    game = tmp_path / "game"
    game.mkdir()
    apply_mods._sync_mod_manifests([apply_mods.Mod(root)], game, dry_run=False)
    (root / "Content/Items.toml").rename(root / "Content/items.toml")
    (root / "Content").rename(root / "content")
    (root / "manifest.toml").write_text('include = ["content/items.toml"]\n' + META)
    apply_mods._sync_mod_manifests([apply_mods.Mod(root)], game, dry_run=False)
    installed = game / "mods/Split"
    assert load_manifest(installed / "manifest.toml")["content"][0]["id"] == "charm"
    assert {p.relative_to(installed).as_posix() for p in installed.rglob("*.toml")} == {
        "manifest.toml", "content/items.toml"}


@pytest.mark.parametrize("old_include", ["../outside.toml", "content/link.toml"])
def test_runtime_cleanup_cannot_escape_through_old_include(tmp_path, capsys, old_include):
    root = make_mod(tmp_path, fragments={})
    game = tmp_path / "game"
    installed = game / "mods/Split"
    (installed / "content").mkdir(parents=True)
    outside = game / "mods/outside.toml"
    outside.write_text("keep me")
    if old_include == "content/link.toml":
        try:
            (installed / old_include).symlink_to(outside)
        except OSError:
            pytest.skip("symlinks unavailable")
    (installed / "manifest.toml").write_text(f'include = ["{old_include}"]\n' + META)
    apply_mods._sync_mod_manifests([apply_mods.Mod(root)], game, dry_run=False)
    assert outside.read_text() == "keep me"
    assert "[warn]" in capsys.readouterr().err


@pytest.mark.parametrize("name", ["definitions.toml", "lang/EN.toml"])
def test_retired_include_keeps_an_ordinary_runtime_sidecar(tmp_path, name):
    root = make_mod(tmp_path, {name: ITEM})
    game = tmp_path / "game"
    game.mkdir()
    apply_mods._sync_mod_manifests([apply_mods.Mod(root)], game, dry_run=False)
    (root / "manifest.toml").write_text(META)
    apply_mods._sync_mod_manifests([apply_mods.Mod(root)], game, dry_run=False)
    assert (game / "mods/Split" / name).read_bytes() == (root / name).read_bytes()


def test_runtime_copy_error_does_not_stop_the_next_mod(tmp_path, monkeypatch, capsys):
    root = make_mod(tmp_path)
    game = tmp_path / "game"
    game.mkdir()
    later = root.parent / "Later"
    later.mkdir()
    (later / "manifest.toml").write_text('[mod]\nid = "Later"\n')
    (later / "init.lua").write_text("-- later mod")
    write = Path.write_bytes

    def fail_fragment(path, content):
        if path == game / "mods/Split/content/items.toml":
            raise PermissionError("fixture file is locked")
        return write(path, content)

    monkeypatch.setattr(Path, "write_bytes", fail_fragment)
    mods = [apply_mods.Mod(root), apply_mods.Mod(later)]
    apply_mods._sync_mod_manifests(mods, game, dry_run=False)
    assert "Split: skipped runtime sync: fixture file is locked" in capsys.readouterr().err
    assert not (game / "mods/Split/manifest.toml").exists()
    assert (game / "mods/Later/init.lua").read_text() == "-- later mod"


def run_pack(root, tmp_path, monkeypatch):
    monkeypatch.setattr(cmd_pack, "MODS_DIR", root.parent)
    monkeypatch.setattr(cmd_pack, "dist_out_dir", lambda: tmp_path / "dist")
    monkeypatch.setattr(cmd_pack, "_vanilla_offenders", lambda _: [])
    return cmd_pack.main(["Split"])


@pytest.mark.parametrize("newline", ["\n", "\r\n"], ids=["lf", "crlf"])
@pytest.mark.parametrize("declared_scope, expected_scope", [
    (None, "deterministic-shared"),
    ("cosmetic", "deterministic-shared"),
    ("host-authoritative", "host-authoritative"),
])
def test_pack_round_trip_preserves_fragments_and_pack_defaults(
        tmp_path, monkeypatch, declared_scope, expected_scope, newline):
    metadata = 'enabled = false\nsdk_version = ">=2.0,<3"\n'
    if declared_scope:
        metadata += f'multiplayer_scope = "{declared_scope}"\n'
    metadata += f'\n[requires]\ncli = {SPLIT_MANIFEST_MIN_CLI}\n'
    fragments = {"content/items.toml": ITEM, "patches/stats.toml": PATCH}
    root = make_mod(tmp_path, fragments, inline=metadata)
    for name, body in fragments.items():
        (root / name).write_bytes(body.replace("\n", newline).encode("utf-8"))
    original_fragments = {name: (root / name).read_bytes() for name in fragments}
    original = (root / "manifest.toml").read_bytes()
    assert run_pack(root, tmp_path, monkeypatch) == 0
    with zipfile.ZipFile(tmp_path / "dist/Split.zip") as zf:
        for name, original_bytes in original_fragments.items():
            assert zf.read(f"Split/{name}") == original_bytes
        # This test archive is generated above from known, bounded fixture names.
        zf.extractall(tmp_path / "unpacked")
    unpacked = tmp_path / "unpacked/Split"
    assert apply_mods.Mod(unpacked).content_blocks == apply_mods.Mod(root).content_blocks
    doc = load_manifest(unpacked / "manifest.toml")
    assert doc["patch"] == load_manifest(root / "manifest.toml")["patch"]
    assert "private-only" in doc["mod"]["tags"]
    assert "enabled" not in doc["mod"]
    assert doc["mod"]["sdk_version"] == SDK_RANGE
    assert doc["mod"]["multiplayer_scope"] == expected_scope
    assert doc["include"] == ["content/items.toml", "patches/stats.toml"]
    assert doc["requires"]["cli"] == SPLIT_MANIFEST_MIN_CLI
    assert (root / "manifest.toml").read_bytes() == original
    from rsmm.engine import mod_requires

    monkeypatch.setattr(mod_requires, "running_cli_version", lambda: 50)
    assert mod_requires.check(doc["requires"], None)["needs"] == {"cli": SPLIT_MANIFEST_MIN_CLI}


def test_pack_derives_cosmetic_scope_from_included_mesh(tmp_path, monkeypatch):
    root = make_mod(tmp_path, {"content/mesh.toml":
                              '[[content]]\nkind = "mesh"\nid = "appearance"\n'},
                    inline=f'enabled = true\n[requires]\ncli = {SPLIT_MANIFEST_MIN_CLI}\n')
    assert run_pack(root, tmp_path, monkeypatch) == 0
    with zipfile.ZipFile(tmp_path / "dist/Split.zip") as zf:
        doc = tomllib.loads(zf.read("Split/manifest.toml").decode())
    assert doc["mod"]["multiplayer_scope"] == "cosmetic"
    assert doc["mod"]["sdk_version"] == SDK_RANGE
    assert "enabled" not in doc["mod"]
    assert "private-only" not in doc["mod"]["tags"]


@pytest.mark.parametrize("requires", [
    "", "[requires]\nloader = 65\n", "[requires]\ncli = 50\n",
    '[requires]\ncli = "51"\n', "[requires]\ncli = true\n", "[requires]\ncli = 0\n",
])
def test_pack_refuses_split_mod_without_effective_cli_minimum(
        tmp_path, monkeypatch, capsys, requires):
    root = make_mod(tmp_path, inline=requires)
    original = (root / "manifest.toml").read_bytes()
    assert run_pack(root, tmp_path, monkeypatch) == 1
    assert "[requires]" in capsys.readouterr().err
    assert not (tmp_path / "dist/Split.zip").exists()
    assert (root / "manifest.toml").read_bytes() == original


def test_pack_preserves_stricter_requirements_and_old_cli_refuses_package(tmp_path, monkeypatch):
    from rsmm.engine import mod_requires

    root = make_mod(tmp_path, inline='[requires]\ncli = 99\nloader = 65\n')
    assert run_pack(root, tmp_path, monkeypatch) == 0
    with zipfile.ZipFile(tmp_path / "dist/Split.zip") as zf:
        doc = tomllib.loads(zf.read("Split/manifest.toml").decode())
    assert doc["requires"] == {"cli": 99, "loader": 65}
    monkeypatch.setattr(mod_requires, "running_cli_version", lambda: 50)
    assert mod_requires.check(doc["requires"], None)["needs"]["cli"] == 99


def test_pack_keeps_single_file_mods_without_cli_requirement(tmp_path, monkeypatch):
    root = make_mod(tmp_path, fragments={}, inline=ITEM)
    assert run_pack(root, tmp_path, monkeypatch) == 0
    with zipfile.ZipFile(tmp_path / "dist/Split.zip") as zf:
        doc = tomllib.loads(zf.read("Split/manifest.toml").decode())
    assert "requires" not in doc


@pytest.mark.parametrize("name", ["missing.toml", "config.toml", "nested/config.toml"])
def test_pack_refuses_missing_or_excluded_fragments(tmp_path, monkeypatch, name):
    fragments = {} if name == "missing.toml" else {name: ITEM}
    root = make_mod(tmp_path, fragments, include=[name])
    assert run_pack(root, tmp_path, monkeypatch) == 1
    assert not (tmp_path / "dist/Split.zip").exists()


def test_example_mod_is_readable():
    root = Path(__file__).resolve().parents[1] / "examples/ExampleSplitManifest"
    doc = load_manifest(root / "manifest.toml")
    assert doc["requires"]["cli"] >= SPLIT_MANIFEST_MIN_CLI
    assert len(doc["content"]) == 2
    assert len(doc["patch"]) == 1
