"""`rsmm playtest <mod>` — did the game place the mod's pinned tiles, once each?

    rsmm playtest test-all-pois-dark-hills             install, then wait for a run
    rsmm playtest my-map --launch                      ...and start the game too
    rsmm playtest my-map --no-install --timeout 600    the game is already set up
    rsmm playtest my-map --json                        the answer as JSON
    rsmm playtest my-hero --script checks.toml         run a script of presses and checks
    rsmm playtest --script checks.toml --no-install    ...against the game as it is
    rsmm playtest my-hero --script checks.toml --launch   start the game, play, close it

`rsmm editor --call GET /map/api/report?id=<mod>` says what the built files
ask for. This asks the game. It installs a small probe mod
(``rsmm-playtest-probe``) whose ``init.lua`` logs every tile the generator
placed (`R.poi.on_generated` + `R.poi.placed`), enables it next to the mod,
installs both (``restore --all``, ``apply``, ``install-loader``), and reads the
loader log until a map generation names one of the mod's pinned tiles. Start a
run and reach the chapter; the command answers by itself.

With ``--script`` it plays instead: it installs the mod (if one is named) and
the `rsmm agent` channel, waits for the game to answer, then runs the
script's steps (presses, waits, part traces, calls) and prints a pass or fail
per check; see `rsmm.cli.playtest_script` for the format. Exit 0 when every
check passed, 1 when one failed. With ``--launch`` (and the game not already
running) it starts the game and closes it after the script: first through the
agent's ``quit``, as Alt+F4, so the game saves and shuts down itself.
Other enabled mods are off for the run (``--keep-others`` keeps them), Steam
gets ``--launch-timeout`` seconds to start the game, a game that stops running
ends the script at once, and a failure keeps evidence (results, screenshot,
log tail, error lines, boot canary) under ``~/.cache/rsmm/playtest/``.

Exit 0 when every pinned tile was placed exactly once. A pinned tile is found
in the placed list by its copy's name (``<map>_P<n>_<tile>``, see
`rsmm.sdk.kinds.maps._place_tiles`); every other placed tile is listed as
``extra`` (a tile's constraints, a kind the recipe still counts).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import tomllib
from pathlib import Path

from rsmm.engine import paths as P

PROBE_ID = "rsmm-playtest-probe"
TAG = "[rsmm-playtest]"

PROBE_MANIFEST = f'''[mod]
id          = "{PROBE_ID}"
name        = "RSMM playtest probe"
version     = "0.1.0"
author      = "RSMM"
description = "Logs every tile map generation places, for `rsmm playtest`. Disable it after."
license     = "MIT"
tags        = ["tools"]
enabled     = true
'''

# Runs inside the map-generation detour, mid level load: log only, no engine calls.
PROBE_LUA = f'''-- Written by `rsmm playtest`. Logs every tile map generation places.
local R = require "rsmm"
local TAG = "{TAG}"
local armed = R.poi and R.poi.on_generated and R.poi.on_generated(function(spawner)
    local entries, misses = R.poi.placed(spawner)
    entries = entries or {{}}
    R.log(("%s generated %d %d"):format(TAG, #entries, misses or 0))
    for _, e in ipairs(entries) do
        local p = e.pos and ("%.1f,%.1f,%.1f"):format(e.pos[1], e.pos[2], e.pos[3]) or "?"
        R.log(("%s tile %s %s %s"):format(TAG, p, e.entity and "1" or "0", e.name or "?"))
    end
    R.log(TAG .. " end")
end)
R.log(TAG .. (armed and " armed" or " unavailable: R.poi did not arm on this build"))
'''


def write_probe(mods_dir: Path) -> Path:
    root = mods_dir / PROBE_ID
    root.mkdir(parents=True, exist_ok=True)
    (root / "manifest.toml").write_text(PROBE_MANIFEST, encoding="utf-8")
    (root / "init.lua").write_text(PROBE_LUA, encoding="utf-8")
    return root


def pinned(mods_dir: Path, mod_id: str) -> tuple[str, list[str]]:
    """``(map id, ["<Biome>/<Tile>", ...])`` in ``place`` order."""
    man = mods_dir / mod_id / "manifest.toml"
    if not man.is_file():
        raise SystemExit(f"rsmm playtest: no mod {mod_id!r} in {mods_dir}")
    for c in tomllib.loads(man.read_text(encoding="utf-8")).get("content") or []:
        if c.get("kind") == "map" and c.get("place"):
            return str(c["id"]), [str(v) for v in c["place"].values()]
    raise SystemExit(f"rsmm playtest: {mod_id} has no map with pinned tiles (`place`)")


def other_poi_users(mods_dir: Path, mod_id: str) -> list[str]:
    """Enabled mods whose Lua also hooks map generation: only one mod at a
    time can (`R.poi.on_generated`), and then the probe stays silent."""
    out = []
    for lua in sorted(mods_dir.glob("*/init.lua")):
        mid = lua.parent.name
        if mid in (mod_id, PROBE_ID):
            continue
        try:
            text = (lua.parent / "manifest.toml").read_text(encoding="utf-8")
            if tomllib.loads(text).get("mod", {}).get("enabled", True) is False:
                continue
            if "R.poi.on_generated" in lua.read_text(encoding="utf-8"):
                out.append(mid)
        except (OSError, ValueError):
            continue
    return out


def parse_generations(lines: list[str]) -> list[list[dict]]:
    """Every completed generation block in the log, oldest first."""
    gens, cur = [], None
    for ln in lines:
        i = ln.find(TAG)
        if i < 0:
            continue
        msg = ln[i + len(TAG):].strip()
        if msg.startswith("generated "):
            cur = []
        elif msg == "end" and cur is not None:
            gens.append(cur)
            cur = None
        elif msg.startswith("tile ") and cur is not None:
            parts = msg.split(" ", 3)
            if len(parts) == 4:
                pos = None if parts[1] == "?" else [float(v) for v in parts[1].split(",")]
                cur.append({"pos": pos, "instantiated": parts[2] == "1", "name": parts[3]})
    return gens


def compare(map_id: str, tiles: list[str], placed: list[dict]) -> dict:
    """Each pinned tile's placements, and every placed tile no pin explains."""
    found: dict[int, list] = {n: [] for n in range(1, len(tiles) + 1)}
    pin_re = re.compile(rf"{re.escape(map_id)}_P(\d+)_")
    extra = []
    for e in placed:
        m = pin_re.search(e["name"])
        if m and int(m.group(1)) in found:
            found[int(m.group(1))].append(e)
        else:
            extra.append(e)
    rows = [{"tile": t, "placed": len(found[n]),
             "at": [e["pos"] for e in found[n]]} for n, t in enumerate(tiles, 1)]
    missing = [r["tile"] for r in rows if r["placed"] == 0]
    twice = [r["tile"] for r in rows if r["placed"] > 1]
    return {"map": map_id, "pinned": len(tiles), "placed_total": len(placed),
            "missing": missing, "more_than_once": twice,
            "extra": [e["name"] for e in extra], "tiles": rows,
            "ok": not missing and not twice}


def _rsmm(*args: str) -> int:
    cmd = P.self_cmd(list(args))
    print(f"running: {' '.join(cmd)}", file=sys.stderr)
    return subprocess.run(cmd, cwd=P.REPO_ROOT, check=False).returncode


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="rsmm playtest",
        description="install a map mod with a placement probe, then report which of "
                    "its pinned tiles the game placed, and how often")
    ap.add_argument("mod", nargs="?",
                    help="a map mod with pinned tiles (`place`); with --script, any mod or none")
    ap.add_argument("--script", type=Path,
                    help="play a TOML script of presses and checks through `rsmm agent`")
    ap.add_argument("--launch", action="store_true", help="start the game too (`rsmm run`)")
    ap.add_argument("--no-install", action="store_true",
                    help="skip restore --all / apply / install-loader (already done)")
    ap.add_argument("--timeout", type=float, default=1800.0,
                    help="seconds to wait for the chapter to generate (default 1800)")
    ap.add_argument("--json", action="store_true", help="print the answer as JSON")
    ap.add_argument("--with", dest="also", action="append", default=[], metavar="ID",
                    help="with --script: keep this mod enabled too (repeatable)")
    ap.add_argument("--keep-others", action="store_true",
                    help="with --script: leave the other enabled mods on (default: only the "
                         "named mod, what it requires, the test arena and --with)")
    ap.add_argument("--launch-timeout", type=float, default=240.0,
                    help="with --launch: seconds for Steam to start the game (default 240)")
    ap.add_argument("--observe", action="store_true",
                    help="record the run to <game>/rsmm/observe/ (sets RSMM_OBSERVE before "
                         "the game starts); then `rsmm observe report --mod ID`")
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])

    if args.observe:
        from rsmm.cli import cmd_agent, cmd_observe
        cmd_observe.set_flag(cmd_agent._game_dir(None), True)

    from rsmm.cli.cmd_log import log_file
    from rsmm.cli.cmd_mods import set_mod_enabled

    if args.script:
        return _play_script(args)
    if not args.mod:
        ap.error("name a map mod, or give --script")
    mods_dir = P.mods_dir()
    map_id, tiles = pinned(mods_dir, args.mod)
    for mid in other_poi_users(mods_dir, args.mod):
        print(f"[warn] {mid} also hooks map generation; only one mod can, so disable "
              f"it or the probe may stay silent", file=sys.stderr)
    write_probe(mods_dir)
    for mid in (args.mod, PROBE_ID):
        status = set_mod_enabled(mods_dir, mid, True)
        if status not in ("ok", "unchanged"):
            print(f"rsmm playtest: enable {mid}: {status}", file=sys.stderr)
            return 2
    if not args.no_install:
        for step in (("restore", "--all"), ("apply",), ("install-loader",)):
            if _rsmm(*step) != 0:
                print(f"rsmm playtest: `rsmm {' '.join(step)}` failed", file=sys.stderr)
                return 2

    log = log_file()
    start = log.stat().st_size if log.is_file() else 0
    if args.launch and _rsmm("run") != 0:
        return 2
    print(f"waiting for map generation in {log} — start a run and reach the chapter "
          f"({len(tiles)} pinned tiles to find)", file=sys.stderr)
    deadline = time.monotonic() + args.timeout
    while time.monotonic() < deadline:
        if log.is_file():
            if log.stat().st_size < start:      # a new game session started a new log
                start = 0
            with log.open("r", encoding="utf-8", errors="replace") as f:
                f.seek(start)
                lines = f.read().splitlines()
            if any(f"{TAG} unavailable" in ln for ln in lines):
                print("rsmm playtest: the probe could not hook map generation on this "
                      "build (see `rsmm log --grep rsmm-playtest`)", file=sys.stderr)
                return 2
            for placed in reversed(parse_generations(lines)):
                if any(f"{map_id}_P" in e["name"] for e in placed):
                    out = compare(map_id, tiles, placed)
                    _print(out, args.json)
                    return 0 if out["ok"] else 1
        time.sleep(2.0)
    print("rsmm playtest: timed out before the chapter generated", file=sys.stderr)
    return 3


def _play_script(args) -> int:
    from rsmm.cli import cmd_agent
    from rsmm.cli.cmd_mods import set_mod_enabled
    from rsmm.cli.playtest_script import ScriptError, load, run

    try:
        steps = load(args.script)
    except ScriptError as e:
        print(f"rsmm playtest: {e}", file=sys.stderr)
        return 2
    mods_dir = P.mods_dir()
    turned_on = False
    if args.mod:
        status = set_mod_enabled(mods_dir, args.mod, True)
        if status not in ("ok", "unchanged"):
            print(f"rsmm playtest: enable {args.mod}: {status}", file=sys.stderr)
            return 2
        turned_on = status == "ok"   # it was disabled: disable it again after
    # Only the mod under test (and what it needs) is installed, so a failure
    # is its own and not another enabled mod's. The flags are put back after.
    # A stopped playtest (SIGTERM, as a task runner sends) must still put the
    # mods back and close a game it started: exit through `finally` instead
    # of dying in place.
    import signal
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    turned_off = []
    try:
        if args.mod and not args.no_install and not args.keep_others:
            turned_off = _isolate(mods_dir, args.mod, args.also)
        return _play_installed(args, steps, run, cmd_agent)
    finally:
        if turned_on:
            set_mod_enabled(mods_dir, args.mod, False)
        for mid in turned_off:
            set_mod_enabled(mods_dir, mid, True)
        if turned_off:
            print(f"re-enabled {len(turned_off)} mod(s) turned off for the playtest "
                  f"(`rsmm apply` installs them again)", file=sys.stderr)


def _isolate(mods_dir: Path, mod: str, also: list[str]) -> list[str]:
    """Disable every enabled mod but `mod`, what it requires (transitively),
    the test arena and `also`. Returns the folders it turned off."""
    from rsmm.cli import cmd_agent
    from rsmm.cli.cmd_mods import set_mod_enabled
    from rsmm.manifest_graph import load_manifests, split_dep

    recs = load_manifests(mods_dir)
    by_id = {r.id: r for r in recs.values()}
    # `mod` is a folder name (set_mod_enabled needs one); its manifest id can
    # differ, and `requires` are followed by id: keep both.
    root = next((r for r in recs.values() if r.path.parent.name == mod), None)
    keep, todo = set(), [mod, cmd_agent.ARENA_ID, *also, *([root.id] if root else [])]
    while todo:
        mid = todo.pop()
        if mid in keep:
            continue
        keep.add(mid)
        rec = by_id.get(mid)
        todo += [split_dep(spec)[0] for spec in (rec.requires if rec else [])]
    off = []
    for rec in recs.values():
        folder = rec.path.parent.name
        if rec.enabled and rec.id not in keep and folder not in keep:
            if set_mod_enabled(mods_dir, folder, False) == "ok":
                off.append(folder)
    if off:
        print(f"playtest: turned off {len(off)} other mod(s) for this run: {', '.join(off)}",
              file=sys.stderr)
    return off


def _hero_ids(game: Path) -> dict[str, int]:
    """Lowercase hero name -> lobby hero id, from the installed versiondef's
    hero order (RequestedHero is the index in it). Empty when unreadable."""
    from rsmm.engine import versiondef as V

    path = V._locate_cooked_by_leaf(game, V.VERSIONDEF_GEN_LEAF)
    if path is None:
        return {}
    b = path.read_bytes()
    loc = V._find_hero_vector(b)
    if loc is None:
        return {}
    out = {}
    for i, (_s, _e, ref) in enumerate(V._mo_vector_entries(b, loc[0], loc[2])):
        stem = ref.replace("/", "\\").rsplit("\\", 1)[-1].split(".herodef", 1)[0]
        out.setdefault(stem.lower().removesuffix("_update6"), i)
    return out


def _wait_for_game(game_proc, timeout: float) -> bool:
    """After `rsmm run`: True once the game process is up, False when Steam
    has not started it within `timeout` (Steam starting cold, a sign-in or
    update dialog, a game update)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if game_proc.probe_game() is True:
            return True
        time.sleep(2.0)
    return False


def _play_installed(args, steps, run, cmd_agent) -> int:
    from rsmm.engine import game_proc

    if not args.no_install:
        for step in (("restore", "--all"), ("apply",), ("install-loader",)):
            if _rsmm(*step) != 0:
                print(f"rsmm playtest: `rsmm {' '.join(step)}` failed", file=sys.stderr)
                return 2
    game = cmd_agent._game_dir(None)
    cmd_agent.plant(game)                     # apply removes it, so after the install
    heroes = _hero_ids(game)
    # Only a game this command started is closed at the end.
    launched = args.launch and not game_proc.is_game_running()
    if launched:
        if _rsmm("run") != 0:
            return 2
        print(f"waiting up to {args.launch_timeout:.0f} s for Steam to start the game",
              file=sys.stderr)
        if not _wait_for_game(game_proc, args.launch_timeout):
            msg = (f"Steam did not start the game in {args.launch_timeout:.0f} s: look at "
                   f"Steam for a sign-in, update or error dialog")
            print(f"rsmm playtest: {msg}", file=sys.stderr)
            _evidence(game, [{"step": "launch", "ok": False, "detail": msg}], shot=False)
            return 3

    def call(name, call_args):
        try:
            return cmd_agent.call(game, name, call_args, timeout=10.0)
        except TimeoutError as e:
            if game_proc.probe_game() is False:
                return {"ok": False, "gone": True,
                        "error": "the game is no longer running (crashed or closed)"}
            return {"ok": False, "error": str(e)}

    print("waiting for the game to answer" + ("" if launched else
          " (start it if it is not running)"), file=sys.stderr)
    deadline = time.monotonic() + args.timeout
    while True:
        ans = call("state", [])
        if ans.get("ok"):
            break
        why = ("the game closed before the agent answered" if ans.get("gone") and launched
               else "the game never answered" if time.monotonic() >= deadline else None)
        if why:
            print(f"rsmm playtest: {why}", file=sys.stderr)
            _evidence(game, [{"step": "agent answers", "ok": False, "detail": why}],
                      shot=not ans.get("gone"))
            if launched:
                _close(call, game_proc)
            return 3
    try:
        results = run(steps, call, heroes=heroes)
        failed = not results or not all(r["ok"] for r in results)
        if failed:
            _evidence(game, results, shot=game_proc.probe_game() is True)
    finally:
        if game_proc.probe_game() is True:
            call("trace.stop", [])      # a `trace` step must not outlive the script
        if launched:
            _close(call, game_proc)
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            detail = "" if r["detail"] is None else f"  ({r['detail']})"
            print(f"{'PASS' if r['ok'] else 'FAIL'}  {r['step']}{detail}")
    return 1 if failed else 0


def _evidence(game: Path, results: list[dict], shot: bool) -> Path | None:
    """On a failure, keep what explains it: the results, a screenshot of the
    game, the loader log's tail, its error lines and the boot canary. Prints
    and returns the folder (`~/.cache/rsmm/playtest/<time>/`)."""
    import os

    from rsmm.cli.cmd_log import line_severity, log_file

    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "rsmm" / "playtest"
    out = base / time.strftime("%Y%m%d-%H%M%S")
    try:
        out.mkdir(parents=True, exist_ok=True)
        (out / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        log = log_file(game)
        if log.is_file():
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            (out / "log.txt").write_text("\n".join(lines[-300:]) + "\n", encoding="utf-8")
            errs = [ln for ln in lines if line_severity(ln) == "err"
                    or "[lua] error" in ln.lower() or "stack traceback" in ln]
            (out / "errors.txt").write_text("\n".join(errs[-100:]) + "\n", encoding="utf-8")
        health = Path(game) / "mods" / "_health.json"
        if health.is_file():
            (out / "health.json").write_bytes(health.read_bytes())
    except OSError as e:
        print(f"rsmm playtest: could not keep the evidence: {e}", file=sys.stderr)
        return None
    if shot:
        try:
            from rsmm.cli.agent_look import look
            look(out / "look.png")
        except Exception as e:  # noqa: BLE001 - a missing screenshot must not hide the result
            print(f"rsmm playtest: no screenshot: {e}", file=sys.stderr)
    print(f"evidence: {out}", file=sys.stderr)
    return out


def _close(call, game_proc, grace: float = 60.0) -> None:
    """Close the game this command launched: the agent's `quit` (WM_CLOSE, as
    Alt+F4, so the game saves and shuts down itself), then game_proc.stop_game
    (polite, then forced) if it is still up after `grace` seconds."""
    ans = call("quit", [])
    if not ans.get("ok"):
        print(f"rsmm playtest: quit: {ans.get('error')}", file=sys.stderr)
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline and game_proc.is_game_running():
        time.sleep(1.0)
    if game_proc.is_game_running():
        print("rsmm playtest: the game did not close; stopping it", file=sys.stderr)
        if not game_proc.stop_game():
            print("rsmm playtest: could not stop the game", file=sys.stderr)


def _print(out: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(out, indent=2))
        return
    print(f"{out['map']}: {out['pinned']} pinned, {out['placed_total']} placed in total")
    for label, key in (("missing", "missing"), ("more than once", "more_than_once"),
                       ("extra (not pinned)", "extra")):
        if out[key]:
            print(f"  {label} ({len(out[key])}):")
            for t in out[key]:
                print(f"    {t}")
    print("  every pinned tile placed exactly once" if out["ok"] else "  NOT OK")
    print(f"  done: `rsmm disable {PROBE_ID}` turns the probe off")


if __name__ == "__main__":
    sys.exit(main())
