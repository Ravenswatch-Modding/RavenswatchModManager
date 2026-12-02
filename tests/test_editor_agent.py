"""What scripts and agents use to drive the map editor without its window:
route discovery, edits to a saved mod, the build report, the merged game
mode, and `rsmm playtest`'s log reading."""

from __future__ import annotations

import pytest

from rsmm.cli import cmd_playtest as PT
from rsmm.cli.editor import app
from rsmm.cli.editor.maps import apply_ops
from rsmm.engine import corpus

_MODE = "Definitions/GameModes/All_Chapters.gamemodedefaultdef.ot.meModeDefaultDefinition.gen"
needs_corpus = pytest.mark.skipif(corpus.read(_MODE) is None, reason="no corpus")


def test_every_map_route_says_what_it_is_for():
    got = {(r["method"], r["path"]): r["help"] for r in app.routes()}
    maps = {k: v for k, v in got.items() if k[1].startswith("/map/")}
    assert ("GET", "/map/api/report") in maps and ("POST", "/map/api/edit") in maps
    assert all(maps.values()), [k for k, v in maps.items() if not v]


def test_ops_set_add_and_remove_walk_the_document():
    doc = {"map": {"objects": [{"pos": [0, 0, 0]}], "place": {}}, "edits": {}}
    done = apply_ops(doc, [
        {"op": "set", "path": "map/objects/0/pos", "value": [1, 2, 3]},
        {"op": "add", "path": "map/objects", "value": {"pos": [4, 5, 6]}},
        {"op": "set", "path": "edits/kinds/Camp/count", "value": 0},
        {"op": "set", "path": "map/place/new0", "value": "Dark_Hills/6x6_Ruin_01"},
        {"op": "remove", "path": "map/objects/0"},
    ])
    assert len(done) == 5
    assert doc["map"]["objects"] == [{"pos": [4, 5, 6]}]
    assert doc["edits"]["kinds"]["Camp"]["count"] == 0
    assert doc["map"]["place"] == {"new0": "Dark_Hills/6x6_Ruin_01"}


@pytest.mark.parametrize("ops", [
    [], [{"op": "move", "path": "map"}], [{"op": "remove", "path": "map/objects/3"}],
    [{"op": "set", "path": "mod_id", "value": "other"}], [{"op": "set", "path": "map/x"}],
])
def test_bad_ops_are_refused(ops):
    with pytest.raises(ValueError):
        apply_ops({"map": {"objects": []}}, ops)


@needs_corpus
def test_game_mode_merge_keeps_every_mods_chapter():
    from rsmm.engine import map_cook as MC
    from rsmm.engine.content_merge import merge_game_mode
    van = corpus.read(_MODE)
    a = MC.set_chapter_map(van, 0, "Mod_A")
    b = MC.set_chapter_map(van, 1, "Mod_B")
    merged, clashes = merge_game_mode(van, [a, b])
    chapters = MC.read_chapters(merged)
    assert chapters[0]["map"][1].endswith("Mod_A.mapdef.ot")
    assert chapters[1]["map"][1].endswith("Mod_B.mapdef.ot")
    assert chapters[2] == MC.read_chapters(van)[2] and not clashes
    _, clashes = merge_game_mode(van, [a, MC.set_chapter_map(van, 0, "Mod_C")])
    assert clashes


@needs_corpus
def test_report_reads_back_a_blank_map_with_one_pin(tmp_path):
    from rsmm.cli.editor import map_report
    from rsmm.engine import map_editor as ME
    tg = ME.load(ME.find_chapter("DarkHills"))
    edits = {"kinds": {k: {"count": 0} for k in tg.kind_names},
             "fill": {g: [] for g in tg.size_names},
             "remove_slots": {str(i): list(s.pos) for i, s in tg.slots.items() if s.kinds},
             "add_slots": [{"group": "6x6", "pos": [0.0, 0.0, 0.0]}]}
    as_map = {"id": "Report_Check", "play": False, "pool": {"add": [], "remove": []},
              "place": {"new0": "Dark_Hills/6x6_Ruin_01"}, "terrain": [], "blank": 0.0}
    (tmp_path / "mm").mkdir()
    (tmp_path / "mm" / "manifest.toml").write_text(
        ME.manifest_toml("mm", "", ME.find_chapter("DarkHills"), edits, as_map))
    got = map_report.report(tmp_path, "mm")
    assert got["ground"]["flat"] and got["ground"]["min_m"] == 0.0
    assert (got["pinned"], got["unpinned"]) == (1, 0)
    assert got["slots"][0]["tile"] == "Dark_Hills/6x6_Ruin_01"
    assert not any("pinned" in w and "times" in w for w in got["warnings"])


def test_playtest_reads_generations_and_counts_each_pin():
    log = [
        "[ts] [rsmm-playtest] armed",
        "[ts] [rsmm-playtest] generated 3 0",
        "[ts] [rsmm-playtest] tile 1.0,0.0,2.0 1 Tiles\\Dark_Hills\\M_P1_6x6_Ruin_01.tiledef.ot",
        "[ts] [rsmm-playtest] tile ? 0 Tiles\\Dark_Hills\\M_P1_6x6_Ruin_01.tiledef.ot",
        "[ts] [rsmm-playtest] tile 5.0,0.0,5.0 1 Tiles\\Dark_Hills\\40x40_Story_01.tiledef.ot",
        "[ts] [rsmm-playtest] end",
        "[ts] [rsmm-playtest] generated 1 0",          # not finished yet
    ]
    gens = PT.parse_generations(log)
    assert len(gens) == 1 and gens[0][1]["pos"] is None
    out = PT.compare("M", ["Dark_Hills/6x6_Ruin_01", "Dark_Hills/3x3_Crystal_01"], gens[0])
    assert out["more_than_once"] == ["Dark_Hills/6x6_Ruin_01"]
    assert out["missing"] == ["Dark_Hills/3x3_Crystal_01"]
    assert out["extra"] == ["Tiles\\Dark_Hills\\40x40_Story_01.tiledef.ot"]
    assert not out["ok"]


@needs_corpus
def test_place_links_drop_a_pinned_tiles_surface_asks(tmp_path):
    from rsmm.cli.editor import map_report
    from rsmm.engine import map_editor as ME
    from rsmm.engine import tile_cook as TC
    from rsmm.sdk.content import ContentDef
    from rsmm.sdk.kinds import maps as map_kind
    tg = ME.load(ME.find_chapter("DarkHills"))
    edits = {"kinds": {k: {"count": 0} for k in tg.kind_names},
             "fill": {g: [] for g in tg.size_names},
             "remove_slots": {str(i): list(s.pos) for i, s in tg.slots.items() if s.kinds},
             "add_slots": [{"group": "40x40", "pos": [0.0, 0.0, 0.0]}]}
    house = "Dark_Hills/40x40_Straw_House"          # asks 2 StrawReserve + 15 materials
    as_map = {"id": "Links_Check", "play": False, "pool": {"add": [], "remove": []},
              "place": {"new0": house}, "terrain": [], "blank": 0.0,
              "place_links": "underground"}
    text = ME.manifest_toml("mm", "", ME.find_chapter("DarkHills"), edits, as_map)
    assert 'place_links = "underground"' in text
    (tmp_path / "mm").mkdir()
    (tmp_path / "mm" / "manifest.toml").write_text(text)
    assert not any("asks for" in w for w in map_report.report(tmp_path, "mm")["warnings"])
    block = map_report._block(text)
    out = tmp_path / "out"
    fields = {k: v for k, v in block.items() if k not in ("kind", "id")}
    map_kind.emit("mm", ContentDef("map", block["id"], fields), out)
    copy = next(out.rglob("*Links_Check_P1_*.tiledef.ot.DtTileDefinition.gen"))
    assert TC.read(copy.read_bytes()).children == []
