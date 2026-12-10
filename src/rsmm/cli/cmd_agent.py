"""rsmm agent — drive a running game from the command line.

For coding agents checking a mod in game: grant items, set HP, end a chapter,
and see which of the hero's parts ran, without asking a person to play.

    rsmm agent on                       # after apply + install-loader; then launch
    rsmm agent call state               # hero, hp, level, run, open menus
    rsmm agent call give.by_name Some_Item
    rsmm agent trace "^Kit " --seconds 10
    rsmm agent call calls               # every call the channel accepts
    rsmm agent off

`on` plants the rsmm-agent mod in <game>/mods/; its init.lua runs
R.agent.serve() (src/loader/lua/rsmm/agent.lua), which answers requests the CLI
appends to <game>/mods/_agent_in.jsonl. Only an allowlist of R.* calls is
reachable. `rsmm restore --all` and `apply` clear <game>/mods/, so run `on`
again after them.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
import uuid
from pathlib import Path

AGENT_ID = "rsmm-agent"

_MANIFEST = f"""[mod]
id          = "{AGENT_ID}"
name        = "RSMM agent channel"
version     = "1.0.0"
author      = "rsmm"
description = "Answers `rsmm agent` requests. Planted by `rsmm agent on`, removed by `off`."
enabled     = true
"""

_INIT = """local R = require "rsmm"
local ok, why = R.agent.serve()
if not ok then R.log("[rsmm-agent] " .. tostring(why)) end
"""


def _game_dir(arg: str | None) -> Path:
    if arg:
        return Path(arg)
    from rsmm.engine.paths import default_game_dir
    return default_game_dir()


def plant(game_dir: Path) -> Path:
    dst = game_dir / "mods" / AGENT_ID
    dst.mkdir(parents=True, exist_ok=True)
    (dst / "manifest.toml").write_text(_MANIFEST, encoding="utf-8")
    (dst / "init.lua").write_text(_INIT, encoding="utf-8")
    return dst


def unplant(game_dir: Path) -> bool:
    dst = game_dir / "mods" / AGENT_ID
    if not dst.is_dir():
        return False
    shutil.rmtree(dst)
    return True


def _arg(s: str):
    """A CLI word as a call argument: JSON when it parses (5, true, [1,2]), else a string."""
    try:
        return json.loads(s)
    except ValueError:
        return s


def call(game_dir: Path, name: str, args: list, timeout: float = 10.0) -> dict:
    """Send one request and wait for its answer. Raises TimeoutError."""
    mods = game_dir / "mods"
    out = mods / "_agent_out.jsonl"
    start = out.stat().st_size if out.is_file() else 0
    rid = uuid.uuid4().hex[:12]
    with (mods / "_agent_in.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"id": rid, "call": name, "args": args}) + "\n")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if out.is_file():
            if out.stat().st_size < start:      # the file was cleared: read it all
                start = 0
            with out.open("r", encoding="utf-8", errors="replace") as f:
                f.seek(start)
                for line in f:
                    try:
                        ans = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(ans, dict) and ans.get("id") == rid:
                        return ans
        time.sleep(0.1)
    raise TimeoutError(
        f"no answer to {name} in {timeout:g}s: is the game running with the loader, "
        f"and was `rsmm agent on` run since the last apply? (`rsmm log --grep rsmm-agent`)")


def _print(ans: dict, as_json: bool) -> int:
    if as_json:
        print(json.dumps(ans))
    elif ans.get("ok"):
        r = ans.get("result")
        print(r if isinstance(r, str) else json.dumps(r, indent=2))
    else:
        print(f"error: {ans.get('error')}", file=sys.stderr)
    return 0 if ans.get("ok") else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rsmm agent", description=__doc__.split("\n\n")[0])
    ap.add_argument("--game-dir", help="the game folder (default: the detected install)")
    ap.add_argument("--json", action="store_true", help="print the raw answer")
    ap.add_argument("--timeout", type=float, default=10.0, help="seconds to wait (default 10)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("on", help="plant the rsmm-agent mod in the game's mods folder")
    sub.add_parser("off", help="remove it")
    c = sub.add_parser("call", help="make one call: `state`, `calls`, or an allowlisted R.* call")
    c.add_argument("name")
    c.add_argument("args", nargs="*", help="each one JSON when it parses, else a string")
    t = sub.add_parser("trace", help="watch the hero's parts for a while and print what switched")
    t.add_argument("filter", nargs="?", help="Lua pattern on part names (default: all)")
    t.add_argument("--seconds", type=float, default=10.0, help="how long to watch (default 10)")
    a = ap.parse_args(argv if argv is not None else sys.argv[1:])
    game = _game_dir(a.game_dir)

    if a.cmd == "on":
        if not (game / "winhttp.dll").is_file():
            print("rsmm agent: no loader in the game folder; run `rsmm install-loader` first",
                  file=sys.stderr)
            return 2
        print(f"planted {plant(game)}; it answers once the game (re)starts")
        return 0
    if a.cmd == "off":
        print("removed" if unplant(game) else "was not planted")
        return 0
    try:
        if a.cmd == "call":
            return _print(call(game, a.name, [_arg(x) for x in a.args], a.timeout), a.json)
        started = call(game, "trace.start", [a.filter] if a.filter else [], a.timeout)
        if not started.get("ok") or not started.get("result"):
            why = started.get("error") or "no matching part"
            print(f"rsmm agent trace: could not start: {why}", file=sys.stderr)
            return 1
        print(f"watching {started['result']} part(s) for {a.seconds:g}s", file=sys.stderr)
        time.sleep(a.seconds)
        evs = call(game, "trace.events", [], a.timeout)
        call(game, "trace.stop", [], a.timeout)
    except TimeoutError as e:
        print(f"rsmm agent: {e}", file=sys.stderr)
        return 3
    if a.json or not evs.get("ok"):
        return _print(evs, a.json)
    for e in evs.get("result") or []:
        print(f"{e['t']:8.3f}  {'on ' if e['on'] else 'off'}  {e['name']}")
    return 0
