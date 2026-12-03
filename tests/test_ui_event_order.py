"""Build and run tests/cpp/test_ui_event_order.cpp: the loader's rule for
draining queued ui:open/ui:close events keeps one controller's events in order
across threads. Skipped when no g++ is on PATH."""

import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "tests" / "cpp" / "test_ui_event_order.cpp"
INC = REPO / "src" / "loader" / "include"


def test_ui_event_order(tmp_path):
    gxx = shutil.which("g++")
    if gxx is None:
        pytest.skip("no g++ on PATH")
    exe = tmp_path / "test_ui_event_order"
    build = subprocess.run(
        [gxx, "-std=c++17", "-Wall", "-I", str(INC), str(SRC), "-o", str(exe)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(exe)], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
