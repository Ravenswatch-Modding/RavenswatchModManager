"""rsmm agent: plant/unplant the agent mod, and the request/answer round trip."""
import json
import threading
import time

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


def test_arena_writes_the_dummy_mod(tmp_path, monkeypatch):
    import tomllib
    monkeypatch.setenv("RSMM_MODS_DIR", str(tmp_path))
    assert A.main(["arena", "--health", "250"]) == 0
    m = tomllib.loads((tmp_path / A.ARENA_ID / "manifest.toml").read_text())
    assert m["mod"]["id"] == A.ARENA_ID and m["mod"]["experimental"] is True
    (dummy,) = m["content"]
    assert dummy["power"] == 1000 and dummy["ai"]["values"]["Raw Max Health"] == 250
    assert dummy["base"] == "Day_Scarecrow"
    assert "RSMM_ENABLE_HERO_CAPTURE" in m["mod"]["loader_flags"]
    assert A.DUMMY_ENTITY.endswith("\\" + dummy["id"] + ".entity.ot")
    lua = (tmp_path / A.ARENA_ID / "init.lua").read_text()
    assert A.DUMMY_ENTITY.replace("\\", "\\\\") in lua and "R.spawn.named" in lua
    from rsmm.cli.playtest_script import load
    steps = load(tmp_path / A.ARENA_ID / "playtest.toml")
    spawn = next(s for s in steps if s.get("call") == "spawn.named")
    assert spawn["args"][0] == A.DUMMY_ENTITY
    assert any(s.get("press") == "ThirdAction" and s.get("device") == "pad" for s in steps)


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
