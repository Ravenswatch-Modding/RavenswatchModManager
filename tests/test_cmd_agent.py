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
