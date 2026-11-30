"""Real pipe tests for progress delivery; never touch an installed game or data/."""
import io
import json
import sys

import pytest

from rsmm.cli import apply_mods, json_bridge


def events(text):
    return [json.loads(line)["applyProgress"] for line in text.splitlines()]


def test_progress_opt_in_and_throttling(monkeypatch, capsys):
    monkeypatch.delenv("RSMM_APPLY_PROGRESS", raising=False)
    apply_mods._report_progress("preparing")
    assert capsys.readouterr().err == ""
    monkeypatch.setenv("RSMM_APPLY_PROGRESS", "1")
    clock = iter([0, 0.01, 0.11, 0.12])
    monkeypatch.setattr(apply_mods.time, "monotonic", lambda: next(clock))
    progress = apply_mods._Progress("installing", 3)
    for _ in range(3):
        progress.step()
    progress.done()
    output = capsys.readouterr()
    assert output.out == ""
    assert events(output.err) == [
        {"phase": "installing", "completed": 0, "total": 3},
        {"phase": "installing", "completed": 2, "total": 3},
        {"phase": "installing", "completed": 3, "total": 3},
    ]


def test_empty_phase_does_not_announce_completion(monkeypatch, capsys):
    monkeypatch.setenv("RSMM_APPLY_PROGRESS", "1")
    apply_mods._Progress("restoring", 0).done()
    assert capsys.readouterr().err == ""
    apply_mods._report_progress("finalizing")
    assert events(capsys.readouterr().err) == [
        {"phase": "finalizing", "completed": 0, "total": None},
    ]


def test_bridge_delivers_progress_before_child_exits_and_drains_stdout(tmp_path, monkeypatch):
    """The child only finishes after the parent observes the progress event.

    A pipe-sized stdout flood catches a reader that blocks on stderr alone.
    """
    ack = tmp_path / "ack"

    class Observer(io.StringIO):
        def write(self, text):
            if '"applyProgress"' in text:
                ack.touch()
            return super().write(text)

    observer = Observer()
    monkeypatch.setattr(json_bridge.sys, "stderr", observer)
    script = '''
import json, os, pathlib, sys, time
assert os.environ.get("RSMM_APPLY_PROGRESS") == "1"
sys.stdout.write("x" * 200000)
sys.stdout.flush()
print(json.dumps({"applyProgress": {"phase": "installing", "completed": 1, "total": 2}}),
      file=sys.stderr, flush=True)
ack = pathlib.Path(sys.argv[1])
deadline = time.monotonic() + 3
while not ack.exists() and time.monotonic() < deadline:
    time.sleep(0.01)
print("diagnostic retained", file=sys.stderr)
sys.exit(0 if ack.exists() else 9)
'''
    monkeypatch.setattr(json_bridge, "self_cmd", lambda _: [sys.executable, "-c", script, str(ack)])
    result = json_bridge._collect_rsmm(["apply"])
    assert result == {"ok": True, "code": 0, "stdout": "x" * 200000,
                      "stderr": "diagnostic retained\n"}
    assert events(observer.getvalue()) == [
        {"phase": "installing", "completed": 1, "total": 2},
    ]


@pytest.mark.parametrize("code", [0, 1, 2])
def test_bridge_preserves_result_and_diagnostics(code, capsys):
    result = json_bridge._collect_apply([
        sys.executable, "-c",
        f"import sys; print('summary'); print('warning', file=sys.stderr); sys.exit({code})",
    ])
    json_bridge._emit(result)
    output = capsys.readouterr()
    assert json.loads(output.out) == {
        "ok": code == 0, "code": code, "stdout": "summary\n", "stderr": "warning\n",
    }
    assert output.err == ""


def test_missing_apply_executable(tmp_path):
    result = json_bridge._collect_apply([str(tmp_path / "missing-executable")])
    assert result["ok"] is False
    assert result["code"] == 127
