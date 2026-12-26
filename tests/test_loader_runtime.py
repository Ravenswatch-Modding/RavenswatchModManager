"""Build (and run when on Windows or Wine) tests/cpp/test_loader_runtime.cpp.

Links directly against the loader's C++ units (mem_safe, fn_call, fn_resolver,
hook_lua, script_lua, loader, health, watchpoint) via MinGW so VEH recovery,
x64 ABI thunks, .pdata/.text checks, MinHook detours, Lua sandbox isolation,
and override locking are tested end-to-end. Skipped when MinGW is absent.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
LOADER_DIR = REPO / "src" / "loader"
_THIRD_PARTY_SENTINELS = (
    LOADER_DIR / "third_party" / "minhook" / "src" / "hook.c",
    LOADER_DIR / "third_party" / "lua" / "lapi.c",
    LOADER_DIR / "third_party" / "nlohmann" / "json.hpp",
    LOADER_DIR / "third_party" / "tomlplusplus" / "toml.hpp",
)


def test_loader_runtime_cpp():
    mingw_gxx = shutil.which("x86_64-w64-mingw32-g++")
    cmake = shutil.which("cmake")
    if mingw_gxx is None or cmake is None:
        pytest.skip("x86_64-w64-mingw32-g++ or cmake not on PATH")
    missing = [p.relative_to(LOADER_DIR) for p in _THIRD_PARTY_SENTINELS if not p.is_file()]
    if missing:
        pytest.skip(
            f"loader third_party deps not fetched (run src/loader/fetch_deps.sh): {missing[0]}"
        )

    # Kept between runs: CMake tracks every source and header, so a rerun
    # rebuilds only what changed (a fresh tree is a full MinGW build each time).
    # RSMM_TEST_BUILD_DIR moves it; CI starts from an empty one either way.
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    build_dir = Path(os.environ.get("RSMM_TEST_BUILD_DIR")
                     or cache / "rsmm" / "test-loader-build")
    cfg_cmd = [
        cmake,
        "-S",
        str(LOADER_DIR),
        "-B",
        str(build_dir),
        "-DCMAKE_BUILD_TYPE=Release",
        "-DRSMM_BUILD_TESTS=ON",
    ]
    if sys.platform == "win32":
        if shutil.which("ninja"):
            cfg_cmd.extend(["-G", "Ninja"])
        elif shutil.which("mingw32-make"):
            cfg_cmd.extend(["-G", "MinGW Makefiles"])
        cfg_cmd.extend(
            [
                "-DCMAKE_C_COMPILER=x86_64-w64-mingw32-gcc",
                "-DCMAKE_CXX_COMPILER=x86_64-w64-mingw32-g++",
            ]
        )
    else:
        cfg_cmd.append(f"-DCMAKE_TOOLCHAIN_FILE={LOADER_DIR / 'cmake' / 'toolchain-mingw.cmake'}")

    cfg = subprocess.run(cfg_cmd, capture_output=True, text=True)
    assert cfg.returncode == 0, cfg.stdout + cfg.stderr

    build = subprocess.run(
        [cmake, "--build", str(build_dir), "--target", "test_loader_runtime",
         "-j", str(os.cpu_count() or 4)],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stdout + build.stderr

    exe = build_dir / "test_loader_runtime.exe"
    assert exe.exists(), "test_loader_runtime.exe was not produced"

    if sys.platform == "win32":
        cmd = [str(exe)]
    elif shutil.which("wine64") or shutil.which("wine"):
        wine = shutil.which("wine64") or shutil.which("wine")
        cmd = [wine, str(exe)]
    else:
        return  # Cross-compile succeeded; no Windows/Wine runtime available here.

    env = dict(os.environ)
    env.pop("RSMM_ALLOW_RAW_NATIVE", None)
    run = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=60)
    assert run.returncode == 0, run.stdout + run.stderr
