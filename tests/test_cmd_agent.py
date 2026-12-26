"""rsmm agent: plant/unplant the agent mod, and the request/answer round trip."""
import json
import struct
import threading
import time

import pytest

from rsmm.cli import cmd_agent as A


def test_on_plants_the_agent_mod_and_off_removes_only_it(tmp_path):
    (tmp_path / "winhttp.dll").write_bytes(b"x")
    other = tmp_path / "mods" / "SomeMod"
    other.mkdir(parents=True)
    assert A.main(["--game-dir", str(tmp_path), "on"]) == 0
    dst = tmp_path / "mods" / A.AGENT_ID
    assert "R.agent.serve()" in (dst / "init.lua").read_text()
    assert f'id          = "{A.AGENT_ID}"' in (dst / "manifest.toml").read_text()
    assert A.main(["--game-dir", str(tmp_path), "off"]) == 0
    assert not dst.exists() and other.is_dir()


def test_on_refuses_without_the_loader(tmp_path):
    assert A.main(["--game-dir", str(tmp_path), "on"]) == 2


def test_args_are_json_when_they_parse():
    assert A._arg("5") == 5 and A._arg("true") is True and A._arg("[1,2]") == [1, 2]
    assert A._arg("Some_Item") == "Some_Item"


def _answer_once(mods, result):
    """Stand in for the game: read the request, append its answer."""
    inbox = mods / "_agent_in.jsonl"
    for _ in range(100):
        if inbox.is_file() and inbox.read_text().strip():
            req = json.loads(inbox.read_text().splitlines()[-1])
            inbox.unlink()
            with (mods / "_agent_out.jsonl").open("a") as f:
                f.write(json.dumps({"id": "someone-else", "ok": True}) + "\n")
                ans = {"id": req["id"], "ok": True, "result": [req["call"], req["args"]]}
                f.write(json.dumps(ans) + "\n")
            return
        time.sleep(0.02)


def test_call_waits_for_its_own_answer(tmp_path):
    mods = tmp_path / "mods"
    mods.mkdir()
    (mods / "_agent_out.jsonl").write_text(json.dumps({"id": "old", "ok": True}) + "\n")
    t = threading.Thread(target=_answer_once, args=(mods, None))
    t.start()
    ans = A.call(tmp_path, "hp.set", [1], timeout=5)
    t.join()
    assert ans["ok"] and ans["result"] == ["hp.set", [1]]


def test_call_times_out_with_a_hint(tmp_path):
    (tmp_path / "mods").mkdir()
    try:
        A.call(tmp_path, "state", [], timeout=0.2)
    except TimeoutError as e:
        assert "rsmm agent on" in str(e)
    else:
        raise AssertionError("expected a timeout")


def _arena(tmp_path, monkeypatch, *argv):
    import tomllib
    monkeypatch.setenv("RSMM_MODS_DIR", str(tmp_path))
    assert A.main(["arena", *argv]) == 0
    root = tmp_path / A.ARENA_ID
    from rsmm.cli.playtest_script import load
    return (tomllib.loads((root / "manifest.toml").read_text()),
            (root / "init.lua").read_text(), load(root / "playtest.toml"))


def test_arena_writes_the_dummy(tmp_path, monkeypatch):
    m, lua, steps = _arena(tmp_path, monkeypatch, "--health", "250")
    assert m["mod"]["id"] == A.ARENA_ID and m["mod"]["experimental"] is True
    dummy = m["content"][0]
    assert dummy["kind"] == "enemy" and dummy["base"] == "Day_Scarecrow"
    assert dummy["power"] == 1000 and dummy["ai"]["values"]["Raw Max Health"] == 250
    assert "RSMM_ENABLE_HERO_CAPTURE" in m["mod"]["loader_flags"]
    assert A.DUMMY_ENTITY.endswith("\\" + dummy["id"] + ".entity.ot")
    assert A.DUMMY_ENTITY.replace("\\", "\\\\") in lua and "R.spawn.named" in lua
    assert any(s.get("press") == "ThirdAction" and s.get("device") == "pad" for s in steps)
    assert any(s.get("expect") == "damage.engine_totals" and s.get("field") == "dealt"
               for s in steps)


def test_arena_makes_chapter_one_the_test_chapter(tmp_path, monkeypatch):
    m, lua, steps = _arena(tmp_path, monkeypatch)
    (chapter,) = [c for c in m["content"] if c["kind"] == "map"]
    assert chapter["chapter"] == 0 and chapter["base"] == "Dark_Hills"
    assert chapter["blank"] == {"height": 0.0}
    kinds = chapter["tilegen"]["kinds"]
    assert "Start" not in kinds and "Map_Boss" not in kinds
    assert all(k["count"] == 0 for k in kinds.values()) and "Camp" in kinds
    assert "remove_slots" not in chapter["tilegen"], "every slot stays: no slot, no start"
    assert set(chapter["tilegen"]["fill"]) == set(A._ARENA_GROUPS)
    # the rings, once per run, and the long day
    assert "R.spawn.ring" in lua and "R.daynight.set" in lua
    for r, n, _ in A.ARENA_RINGS:
        assert f"radius = {r:g}, count = {n}" in lua
    # the script waits for the rings instead of spawning its own dummy
    assert not any(s.get("call") == "spawn.named" for s in steps)
    (plan,) = [s["plan"] for s in steps if "plan" in s]
    pressed = {p["press"] for p in plan if "press" in p}
    assert {"BasicAttack", "PrimaryAbility", "SecondaryAbility", "DefensiveAbility"} <= pressed
    assert any(s.get("call") == "hero.position" for s in steps)


def test_arena_draws_its_own_cleared_start_tile(tmp_path, monkeypatch):
    m, _lua, _steps = _arena(tmp_path, monkeypatch)
    kinds = [c["kind"] for c in m["content"]]
    assert kinds.index("poi") < kinds.index("map"), "the map names the poi: it emits first"
    (start,) = [c for c in m["content"] if c["kind"] == "poi"]
    (chapter,) = [c for c in m["content"] if c["kind"] == "map"]
    assert start["id"] == A.ARENA_START_POI and start["chapters"] == [] and start["own_level"]
    assert start["clear"] == {"keep": list(A._START_KEEP), "walls": True}
    assert chapter["pool"] == {"add": [f"@{A.ARENA_START_POI}"], "remove": [A._START_TILE_NAME]}
    # its ground is laid at the 2 m floor the run start stands on; nothing moves
    (ground,) = [t for t in start["terrain"] if t["layer"] == "Terrain Height"]
    assert ground["op"] == "set" and ground["amount"] == A._START_GROUND
    assert "move" not in start
    # one coloured kerb per dummy ring, round the hero's start, walked through
    kerbs = [o for o in chapter["objects"] if "model" in o]
    assert len(kerbs) == len(A.ARENA_RINGS)
    root = tmp_path / A.ARENA_ID
    for o in kerbs:
        assert (o["pos"][0], o["pos"][2]) == A._HERO_START and "collision" not in o
        assert (root / o["model"]).is_file() and (root / o["texture"]).is_file()
    assert not any(t.get("color") in A._RING_COLOURS for t in chapter.get("terrain", []))


def test_arena_kerbs_ride_the_floor_and_the_dais():
    """A kerb's top is `_RING_LIFT` over the 2 m floor, and over the dais where
    it crosses it; its sides reach below the floor."""
    import math

    from rsmm.engine import gltf

    def points(r):
        doc, binary = gltf.read_glb(A._ring_glb(r))
        acc = doc["accessors"][doc["meshes"][0]["primitives"][0]["attributes"]["POSITION"]]
        off = doc["bufferViews"][acc["bufferView"]].get("byteOffset", 0)
        return [struct.unpack_from("<3f", binary, off + 12 * i) for i in range(acc["count"])]
    cx, cz = A._HERO_START
    for r, _n, _a in A.ARENA_RINGS:
        pts = points(r)
        assert min(y for _x, y, _z in pts) < A._START_GROUND
        for x, y, z in pts:
            if y >= A._START_GROUND:
                d = math.hypot(cx + x, cz + z)
                assert y == pytest.approx(A._START_GROUND + A._dais(d) + A._RING_LIFT, abs=1e-4)
    # the 3 m ring crosses the dais (0.52 m up), the 15 m one lies past it
    assert max(y for _x, y, _z in points(3.0)) > A._START_GROUND + 0.5
    assert max(y for _x, y, _z in points(15.0)) == pytest.approx(
        A._START_GROUND + A._RING_LIFT, abs=1e-4)


def test_arena_no_map_spawns_the_dummy_from_the_script(tmp_path, monkeypatch):
    m, lua, steps = _arena(tmp_path, monkeypatch, "--no-map")
    assert [c["kind"] for c in m["content"]] == ["enemy"]
    assert "R.spawn.ring" not in lua
    spawn = next(s for s in steps if s.get("call") == "spawn.named")
    assert spawn["args"][0] == A.DUMMY_ENTITY


def _xwd(width, height, pixels, byte_order=0):
    """A minimal 32-bit TrueColor XWD dump: header, no colormap, pixels."""
    import struct
    name = b"t\x00"
    header = [100 + len(name), 7, 2, 24, width, height, 0, byte_order, 32, byte_order, 32,
              32, width * 4, 4, 0xFF0000, 0xFF00, 0xFF, 8, 256, 0, width, height, 0, 0, 0]
    return struct.pack(">25I", *header) + name + b"".join(pixels)


def test_look_turns_an_xwd_dump_into_a_png():
    import struct
    import zlib

    from rsmm.cli.agent_look import xwd_to_png
    # LSB-first pixels are B, G, R, X in memory.
    red, green = b"\x00\x00\xff\x00", b"\x00\xff\x00\x00"
    blue, white = b"\xff\x00\x00\x00", b"\xff" * 4
    png = xwd_to_png(_xwd(2, 2, [red, green, blue, white]))
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    w, h = struct.unpack(">II", png[16:24])
    raw = zlib.decompress(png[png.index(b"IDAT") + 4:png.index(b"IEND") - 8])
    assert (w, h) == (2, 2)
    assert raw == b"\x00" + b"\xff\x00\x00\x00\xff\x00" + b"\x00" + b"\x00\x00\xff\xff\xff\xff"
    half = xwd_to_png(_xwd(2, 2, [red, green, blue, white]), half=True)
    assert struct.unpack(">II", half[16:24]) == (1, 1)


def test_look_reads_24_bit_pixels():
    import struct
    import zlib

    from rsmm.cli.agent_look import xwd_to_png
    name = b"t\x00"
    # 24 bpp packs each pixel in 3 bytes (B, G, R LSB-first); rows pad to 4.
    header = [100 + len(name), 7, 2, 24, 2, 1, 0, 0, 32, 0, 32,
              24, 8, 4, 0xFF0000, 0xFF00, 0xFF, 8, 256, 0, 2, 1, 0, 0, 0]
    data = struct.pack(">25I", *header) + name + b"\x00\x00\xff" + b"\x00\xff\x00" + b"\x00\x00"
    png = xwd_to_png(data)
    raw = zlib.decompress(png[png.index(b"IDAT") + 4:png.index(b"IEND") - 8])
    assert raw == b"\x00" + b"\xff\x00\x00\x00\xff\x00"
