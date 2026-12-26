"""Run only the Python tests a change can affect (`pnpm test:python:changed`).

pytest-testmon records which source lines each test executes and, on the next
run, selects the tests whose code changed. It sees Python only: a change to a
data file, Lua SDK file, page or fixture the tests read would select nothing.
So this also fingerprints every non-Python file under the inputs below
(tracked or new, gitignored left out: 238 files, ~5 ms), and when any of them
changed since the last run it runs the whole fast suite instead and says why.

The first run builds `.testmondata` and so runs everything. Extra arguments go
to pytest.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
INPUTS = ("data", "src", "tests", "examples", "scripts")
STAMP = REPO / ".testmondata.inputs"
# 4, not auto: each worker holds ~1.5 GB, and 20 of them (-n auto here) exhaust RAM.
BASE = [sys.executable, "-m", "pytest", "-m", "not slow", "-n", "4", "--dist", "worksteal"]


def _inputs() -> dict[str, str]:
    out = subprocess.run(["git", "-C", str(REPO), "ls-files", "-co", "--exclude-standard",
                          *INPUTS], capture_output=True, text=True, check=True).stdout
    prints = {}
    for rel in out.splitlines():
        if rel and not rel.endswith(".py"):
            try:
                st = os.stat(REPO / rel)
            except OSError:
                continue
            prints[rel] = f"{st.st_size}:{st.st_mtime_ns}"
    return prints


def _digest(prints: dict[str, str]) -> str:
    return hashlib.sha256(repr(sorted(prints.items())).encode()).hexdigest()


def main(argv: list[str]) -> int:
    now = _inputs()
    try:
        old = dict(ln.split("\t", 1) for ln in STAMP.read_text().splitlines() if "\t" in ln)
    except OSError:
        old = None
    # forceselect: plain --testmon turns selection off whenever -m is given.
    cmd = [*BASE, "--testmon-forceselect", *argv]
    if old is not None and _digest(old) != _digest(now):
        moved = sorted(k for k in now.keys() | old.keys() if now.get(k) != old.get(k))
        print(f"test_changed: {len(moved)} non-Python input(s) changed "
              f"({', '.join(moved[:3])}{', ...' if len(moved) > 3 else ''}): "
              "testmon cannot see those, running the whole fast suite", file=sys.stderr)
        cmd = [*BASE, "--testmon-noselect", *argv]
    code = subprocess.run(cmd, cwd=REPO).returncode
    if code in (0, 5):      # 5 = nothing selected: nothing changed
        STAMP.write_text("".join(f"{k}\t{v}\n" for k, v in sorted(now.items())))
    return 0 if code == 5 else code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
