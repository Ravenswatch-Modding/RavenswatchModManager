"""rsmm observe — record what a hero does while a person plays, then explain it.

    rsmm observe on                 # record every run from the next game start
    rsmm observe list               # recorded sessions, newest first
    rsmm observe report [SESSION] [--mod ID]
    rsmm observe compare BEFORE AFTER [--mod ID]
    rsmm observe off

Nothing is pressed for you. With the RSMM_OBSERVE loader flag on, the loader
records every run (R.observe, src/loader/lua/rsmm/observe.lua) to
<game>/rsmm/observe/<session>.jsonl: the hero's parts switching, the parts of
every enemy it hits, damage, modifiers (key, duration, source), stats and value
parts, on one clock, flushed twice a second so a crash keeps all but the last
half second. `rsmm restore` keeps the folder. An agent can start and stop a
session without the flag (`rsmm observe start` / `stop`, over `rsmm agent`).

`report` checks each of the hero's buttons against what its mod built (see
observe_report.py) and writes <session>.report.json beside the session: the
checks, the summary, the loader log's warnings and errors from the session's
time, and the expectations it checked against with the hero file's hash. The
first report pins them, so a later `compare` against a rebuilt mod still reads
the build that was played; `--repin` (or `--mod`) re-reads the mod.

`compare` sets two sessions' checks side by side: ++ now passes, -- stopped
passing. Play the same presses before and after a fix and compare.
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

from rsmm.cli import observe_report as OR

FLAG = "RSMM_OBSERVE"
#: Loader log lines worth keeping with a report.
_LOG_KEEP = ("error", "warn", "fail", "[rsmm.observe]", "traceback", "stack")


def _game_dir(arg: str | None) -> Path:
    if arg:
        return Path(arg)
    from rsmm.engine.paths import default_game_dir
    return default_game_dir()


def sessions(game: Path) -> list[Path]:
    d = game / "rsmm" / "observe"
    if not d.is_dir():
        return []
    return sorted(d.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)


def _session(game: Path, name: str | None) -> Path:
    if name and Path(name).is_file():
        return Path(name)
    found = sessions(game)
    if not found:
        raise FileNotFoundError(f"no session in {game / 'rsmm' / 'observe'} "
                                f"(`rsmm observe on`, then play a run)")
    if not name:
        # The newest that recorded play: a session opened as the game quit
        # holds only its header and would report "not pressed" everywhere.
        played = [p for p in found if not _empty(p)]
        if not played:
            raise FileNotFoundError("every session is empty: none recorded a run yet")
        return played[0]
    hit = [p for p in found if p.stem == name or p.stem.startswith(name)]
    if len(hit) != 1:
        raise FileNotFoundError(f"{len(hit)} sessions match {name!r}; `rsmm observe list`")
    return hit[0]


def _empty(path: Path) -> bool:
    """True when the session holds nothing but its header and notes."""
    with path.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                kind = json.loads(line).get("type")
            except (ValueError, AttributeError):
                continue
            if kind not in ("header", "note"):
                return False
    return True


def _header(path: Path) -> dict:
    with path.open(encoding="utf-8", errors="replace") as f:
        try:
            r = json.loads(f.readline())
        except ValueError:
            return {}
    return r if isinstance(r, dict) and r.get("type") == "header" else {}


def _mod_dir(records: list[dict], mod: str | None) -> Path:
    """The mod whose hero was played: --mod, else, of the session's mods with
    a built hero, the one whose hero file has the most of the parts the
    session saw switch. The first such mod was taken before, and a stale mod
    loaded beside the played one got the report (2026-12-12)."""
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import paths as P
    root = P.mods_dir()
    if mod:
        return root / mod if (root / mod).is_dir() else Path(mod)
    head = next((r for r in records if r.get("type") == "header"), {})
    seen = {r.get("name") for r in records if r.get("type") == "part"}
    best, score = None, -1
    for m in head.get("mods", []):
        d = root / str(m.get("id"))
        try:
            names = {c.name for c in EG.parse(OR.hero_file(d).read_bytes()).components}
        except (FileNotFoundError, OSError, ValueError):
            continue
        if len(names & seen) > score:
            best, score = d, len(names & seen)
    if best is None:
        raise FileNotFoundError("no mod of this session has a built hero; pass --mod ID")
    return best


def log_slice(game: Path, records: list[dict]) -> list[str]:
    """Warnings and errors the loader logged during the session (local times)."""
    head = next((r for r in records if r.get("type") == "header"), None)
    if not head or not head.get("started_local") or not records:
        return []
    try:
        start = datetime.strptime(head["started_local"], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return []
    end = start + timedelta(seconds=OR._end(records) - head.get("t", 0.0) + 5)
    start -= timedelta(seconds=30)
    out = []
    for log in sorted((game / "rsmm" / "logs").glob("*.log")):
        try:
            if datetime.strptime(log.name[:17], "%Y-%m-%d_%H%M%S") > end:
                continue
        except ValueError:
            continue
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.startswith("[20") or not any(k in line.lower() for k in _LOG_KEEP):
                continue
            try:
                t = datetime.strptime(line[1:20], "%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
            if start <= t <= end:
                out.append(line)
    return out


def _button(d: dict) -> OR.Button:
    return OR.Button(
        controller=d["controller"], state=d["state"],
        hits=[OR.Hit(**{**h, "statuses": [OR.Status(**s) for s in h["statuses"]]})
              for h in d["hits"]],
        held=[OR.Held(**{**x, "modifiers": [OR.Status(**s) for s in x["modifiers"]]})
              for x in d["held"]],
        looks=[OR.Look(**x) for x in d.get("looks", [])])   # pins older than looks: none


def build_report(game: Path, path: Path, mod: str | None = None, repin: bool = False) -> dict:
    """The session's report, written to <session>.report.json. The expectations
    (and the hero file hash) are pinned by the first report and reused after,
    unless `mod` or `repin` asks to read the mod again."""
    pin = path.with_suffix(".report.json")
    records = OR.load(path)
    old = json.loads(pin.read_text(encoding="utf-8")) if pin.is_file() else None
    if old and not (mod or repin):
        exp, hero, sha, mod_id = (old["expectations"], old["hero_file"],
                                  old["hero_sha256"], old["mod"])
    else:
        md = _mod_dir(records, mod)
        hf = OR.hero_file(md)
        raw = hf.read_bytes()
        exp = [dataclasses.asdict(b) for b in OR.expectations(raw)]
        hero, sha, mod_id = str(hf), hashlib.sha256(raw).hexdigest(), md.name
    rep = {"session": path.stem, "mod": mod_id, "hero_file": hero, "hero_sha256": sha,
           "records": len(records), "rows": OR.report([_button(b) for b in exp], records),
           "summary": OR.summary(records), "log": log_slice(game, records),
           "expectations": exp}
    pin.write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return rep


def _print_report(rep: dict) -> None:
    print("\n".join(rep["summary"]))
    print(f"  checked against {rep['mod']} (hero file {rep['hero_sha256'][:12]})\n")
    print(OR.render(rep["rows"]))
    if rep["log"]:
        print(f"\nloader log, {len(rep['log'])} warning/error line(s) in the session:")
        print("\n".join(f"  {x}" for x in rep["log"][:40]))


def set_flag(game: Path, on: bool) -> None:
    """Switch the RSMM_OBSERVE loader flag (`observe on|off`, `run --observe`,
    `playtest --observe`). It is the player's flag: apply keeps it."""
    from rsmm.engine import loader_flags as LF
    fp = game / LF.FLAGS_FILE
    LF.write_flags(fp, [f for f in LF.read_flags(fp) if f != FLAG] + ([FLAG] if on else []))
    print(f"{FLAG} {'on' if on else 'off'}; it takes effect at the next game start"
          + (f". Sessions go to {game / 'rsmm' / 'observe'}" if on else ""))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rsmm observe", description=__doc__.split("\n\n")[0])
    ap.add_argument("--game-dir", help="the game folder (default: the detected install)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("on", help=f"set the {FLAG} loader flag: record every run")
    sub.add_parser("off", help=f"clear the {FLAG} loader flag")
    sub.add_parser("list", help="recorded sessions, newest first")
    sub.add_parser("start", help="start a session now (needs `rsmm agent on` and a run)")
    sub.add_parser("stop", help="stop the session started with `start`")
    r = sub.add_parser("report", help="check each button of the played hero")
    r.add_argument("session", nargs="?", help="session name, prefix or path (default: the newest)")
    r.add_argument("--mod", help="the hero's mod id (default: found from the session)")
    r.add_argument("--repin", action="store_true", help="re-read the mod's hero file")
    r.add_argument("--json", action="store_true", help="print the report as JSON")
    c = sub.add_parser("compare", help="two sessions' checks side by side")
    c.add_argument("before")
    c.add_argument("after")
    a = ap.parse_args(argv if argv is not None else sys.argv[1:])
    game = _game_dir(a.game_dir)

    if a.cmd in ("on", "off"):
        set_flag(game, a.cmd == "on")
        return 0
    if a.cmd in ("start", "stop"):
        from rsmm.cli import cmd_agent
        try:
            ans = cmd_agent.call(game, f"observe.{a.cmd}", [])
        except TimeoutError as e:
            print(f"rsmm observe: {e} (is `rsmm agent on` planted and the game running?)",
                  file=sys.stderr)
            return 3
        if not ans.get("ok") or not ans.get("result"):
            print(f"rsmm observe {a.cmd}: {ans.get('error') or 'no session (be in a run)'}",
                  file=sys.stderr)
            return 1
        print(ans["result"])
        return 0
    if a.cmd == "list":
        for p in sessions(game):
            done = (" (empty)" if _empty(p) else
                    " (reported)" if p.with_suffix(".report.json").is_file() else "")
            print(f"{p.stem}  {p.stat().st_size // 1024:>6} KB  "
                  f"hero {_header(p).get('hero', '?')}{done}")
        return 0
    try:
        if a.cmd == "report":
            rep = build_report(game, _session(game, a.session), a.mod, a.repin)
            if a.json:
                print(json.dumps(rep, indent=1))
            else:
                _print_report(rep)
            return 0 if all(ch["ok"] is not False for r in rep["rows"] for ch in r["checks"]) else 1
        before = build_report(game, _session(game, a.before))
        after = build_report(game, _session(game, a.after))
        if before["hero_sha256"] != after["hero_sha256"]:
            print(f"hero file {before['hero_sha256'][:12]} -> {after['hero_sha256'][:12]} "
                  "(the mod was rebuilt between them)")
        print("\n".join(OR.compare(before["rows"], after["rows"])))
        return 0
    except (FileNotFoundError, OSError, ValueError, KeyError) as e:
        print(f"rsmm observe: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
