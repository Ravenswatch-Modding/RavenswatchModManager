"""Classify core changes and open post-merge owner review issues.

  report    --base SHA --head SHA          report core changes covered by the audit
  audit     --repo O/N --pr N --base SHA --head SHA
                                           open a post-merge review issue
  match     --files-from FILE              which listed paths are core?
  owners    [--exclude LOGIN]              logins from .github/CODEOWNERS

The audit covers breaking contracts, core changes over EXEMPT_LINES in total,
and any change to a core path tagged `no exemption` or a CODEOWNERS path.
A PR merged into main with covered changes and missing owner approval of its
head gets a follow-up issue.
Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE_PATHS = ROOT / ".github" / "core-paths.txt"
CODEOWNERS = ROOT / ".github" / "CODEOWNERS"
EXEMPT_LINES = 2
AUDIT_TITLE = "Post-merge core review: #{pr}"

_LOGIN_RE = re.compile(r"^@([A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)$")


# --- core paths --------------------------------------------------------------

def parse_sections(text: str) -> tuple[list[str], list[str]]:
    """Return all core patterns and those under the `[no exemption]` header."""
    patterns, strict = [], []
    no_exemption = False
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            if line != "[no exemption]":
                raise ValueError(f"core-paths line {n}: unknown section: {line}")
            no_exemption = True
            continue
        if line.startswith("!"):
            raise ValueError(f"core-paths line {n}: negation is not supported: {line}")
        patterns.append(line)
        if no_exemption:
            strict.append(line)
    return patterns, strict


def parse_patterns(text: str) -> list[str]:
    return parse_sections(text)[0]


def _glob_to_regex(pat: str) -> re.Pattern[str]:
    dir_only = pat.endswith("/")
    anchored = pat.startswith("/") or "/" in pat.rstrip("/")
    pat = pat.strip("/")
    i, out = 0, []
    while i < len(pat):
        if pat.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pat.startswith("**", i):
            out.append(".*")
            i += 2
        elif pat[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pat[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pat[i]))
            i += 1
    body = "".join(out)
    prefix = "" if anchored else "(?:.*/)?"
    # A match on a directory covers everything below it.
    tail = "/.*$" if dir_only else "(?:/.*)?$"
    return re.compile(f"^{prefix}{body}{tail}")


def compile_patterns(patterns: list[str]) -> list[re.Pattern[str]]:
    return [_glob_to_regex(p) for p in patterns]


def is_core(path: str, regexes: list[re.Pattern[str]]) -> bool:
    path = path.replace("\\", "/")
    if path.startswith("./"):
        path = path[2:]
    return any(r.match(path) for r in regexes)


def load_core_regexes(path: Path | None = None) -> list[re.Pattern[str]]:
    return compile_patterns(parse_patterns((path or CORE_PATHS).read_text(encoding="utf-8")))


def load_strict_regexes(path: Path | None = None) -> list[re.Pattern[str]]:
    return compile_patterns(parse_sections((path or CORE_PATHS).read_text(encoding="utf-8"))[1])


# --- diff size ---------------------------------------------------------------

def parse_numstat(raw: str) -> list[tuple[str, int]]:
    """``git diff --numstat -z --no-renames`` -> [(path, changed lines)].

    A binary file counts as more than the exemption allows.
    """
    out = []
    for rec in raw.split("\0"):
        if not rec.strip():
            continue
        added, deleted, path = rec.lstrip("\n").split("\t", 2)
        n = EXEMPT_LINES + 1 if added == "-" else int(added) + int(deleted)
        out.append((path, n))
    return out


def core_changes(numstat: list[tuple[str, int]],
                 regexes: list[re.Pattern[str]]) -> list[tuple[str, int]]:
    return [(p, n) for p, n in numstat if is_core(p, regexes)]


def assess(numstat: list[tuple[str, int]], breaking: list[str],
           core_re: list[re.Pattern[str]], strict_re: list[re.Pattern[str]]) -> list[str]:
    """Return the reasons the post-merge audit covers this diff."""
    core = core_changes(numstat, core_re)
    total = sum(n for _, n in core)
    strict = core_changes(core, strict_re)
    reasons = []
    if breaking:
        reasons.append("breaking contract changes:")
        reasons += [f"  {ln}" for ln in breaking]
    if strict:
        reasons.append("paths with no line exemption changed:")
        reasons += [f"  {p} ({n})" for p, n in strict]
    if total > EXEMPT_LINES:
        reasons.append(f"core files changed by {total} lines (limit {EXEMPT_LINES}):")
        reasons += [f"  {p} ({n})" for p, n in core]
    return reasons


# --- owners and approval -----------------------------------------------------

def parse_owners(text: str) -> list[str]:
    """User logins named in CODEOWNERS (teams and e-mail owners are skipped)."""
    seen: dict[str, None] = {}
    for raw in text.splitlines():
        for tok in raw.split("#", 1)[0].split():
            m = _LOGIN_RE.match(tok)
            if m:
                seen.setdefault(m.group(1), None)
    return list(seen)


def read_owners(path: Path | None = None) -> list[str]:
    path = path or CODEOWNERS
    if not path.is_file():
        return []
    return parse_owners(path.read_text(encoding="utf-8"))


def codeowned_changes(numstat: list[tuple[str, int]], codeowners: str) -> dict[str, list[str]]:
    """Return changed files and the user owners from their last matching rule."""
    rules = []
    for raw in codeowners.splitlines():
        parts = raw.split("#", 1)[0].split()
        if parts:
            rules.append((_glob_to_regex(parts[0]), parse_owners(" ".join(parts[1:]))))
    changed = {}
    for path, _ in numstat:
        for pattern, owners in reversed(rules):
            if pattern.match(path):
                if owners:
                    changed[path] = owners
                break
    return changed


def approving_owners(reviews: list[dict], owners: list[str], author: str,
                     head: str) -> list[str]:
    """Owners (not the author) whose latest non-comment review approves ``head``."""
    owner_set = {o.lower() for o in owners}
    author = (author or "").lower()
    latest: dict[str, dict] = {}
    for rv in sorted(reviews, key=lambda r: r.get("id", 0)):
        user = ((rv.get("user") or {}).get("login") or "").lower()
        # PENDING reviews are drafts; COMMENTED never changes a verdict.
        if not user or rv.get("state") in ("COMMENTED", "PENDING"):
            continue
        latest[user] = rv
    return [
        user for user, rv in latest.items()
        if user in owner_set and user != author
        and rv.get("state") == "APPROVED" and rv.get("commit_id") == head
    ]


def audit_assignees(owners: list[str], author: str) -> list[str]:
    """Owners other than the author (every owner when the author is not one)."""
    return [o for o in owners if o.lower() != (author or "").lower()]


def audit_issue(pr: int, title: str, url: str, author: str, head: str,
                reasons: list[str]) -> tuple[str, str]:
    body = "\n".join([
        f"#{pr} ([{title}]({url})) by @{author} merged without an owner's approval "
        f"of its head `{head[:12]}`. Review these changes:",
        "",
        "```",
        *reasons,
        "```",
        "",
        "Review the merged change, then close this issue or link the fix here.",
    ])
    return AUDIT_TITLE.format(pr=pr), body


def load_paginated(raw: str) -> list[dict]:
    """``gh api --paginate`` prints one JSON array per page, back to back."""
    dec, idx, out = json.JSONDecoder(), 0, []
    raw = raw.strip()
    while idx < len(raw):
        val, idx = dec.raw_decode(raw, idx)
        out.extend(val if isinstance(val, list) else [val])
        while idx < len(raw) and raw[idx].isspace():
            idx += 1
    return out


# --- git / gh ----------------------------------------------------------------

def _run(cmd: list[str]) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    if r.returncode != 0:
        sys.exit(f"{' '.join(cmd)} failed:\n{r.stderr.strip()}")
    return r.stdout


# --- commands ----------------------------------------------------------------

def _assess_diff(base: str, head: str) -> tuple[list[str], list[tuple[str, int]]]:
    # Compare against where the branch left the base, like `git diff base...head`;
    # the contract snapshots are read from the working tree (the head checkout).
    fork = _run(["git", "merge-base", base, head]).strip()
    breaking = _run([sys.executable, str(ROOT / "scripts" / "contract_pins.py"),
                     "breaking", "--base", fork]).splitlines()
    numstat = parse_numstat(_run(["git", "diff", "--numstat", "-z", "--no-renames",
                                  f"{fork}...{head}"]))
    reasons = assess(numstat, breaking, load_core_regexes(), load_strict_regexes())
    return reasons, numstat


def cmd_report(base: str, head: str) -> int:
    reasons, _ = _assess_diff(base, head)
    if reasons:
        print("Core changes covered by the post-merge audit")
        print("\n".join(reasons))
    else:
        print("No core changes covered by the post-merge audit")
    return 0


def cmd_audit(repo: str, pr: int, base: str, head: str) -> int:
    reasons, numstat = _assess_diff(base, head)
    codeowners_path = CODEOWNERS.relative_to(ROOT).as_posix()
    codeowners = ""
    if _run(["git", "ls-tree", "--name-only", base, "--", codeowners_path]).strip():
        codeowners = _run(["git", "show", f"{base}:{codeowners_path}"])
    owned = codeowned_changes(numstat, codeowners)
    if not reasons and not owned:
        print(f"#{pr} has no changes to audit")
        return 0
    info = json.loads(_run(["gh", "api", f"repos/{repo}/pulls/{pr}"]))
    author = info["user"]["login"]
    owners = parse_owners(codeowners)
    reviews = load_paginated(_run(["gh", "api", "--paginate", f"repos/{repo}/pulls/{pr}/reviews"]))
    approved = set(approving_owners(reviews, owners, author, head))
    if approved:
        reasons = []
    assignees = dict.fromkeys(owners if reasons else [])
    unapproved = []
    for path, path_owners in owned.items():
        if approved.isdisjoint(owner.lower() for owner in path_owners):
            unapproved.append(f"  {path}")
            assignees.update(dict.fromkeys(path_owners))
    if unapproved:
        reasons = [*reasons, "CODEOWNERS paths changed:", *unapproved]
    if not reasons:
        print(f"#{pr} was approved at {head[:12]} by {', '.join(sorted(approved))}")
        return 0
    title, body = audit_issue(pr, info["title"], info["html_url"], author, head, reasons)
    found = _run(["gh", "issue", "list", "--repo", repo, "--state", "all",
                  "--search", f'"{title}" in:title', "--json", "title", "--jq", ".[].title"])
    if title in found.splitlines():
        print(f"an issue titled {title!r} already exists")
        return 0
    cmd = ["gh", "issue", "create", "--repo", repo, "--title", title, "--body", body]
    for login in audit_assignees(list(assignees), author):
        cmd += ["--assignee", login]
    print(_run(cmd).strip())
    return 0


def cmd_match(files_from: Path) -> int:
    regexes = load_core_regexes()
    for line in files_from.read_text(encoding="utf-8").splitlines():
        if line.strip() and is_core(line.strip(), regexes):
            print(line.strip())
    return 0


def cmd_owners(exclude: str | None) -> int:
    for o in read_owners():
        if not exclude or o.lower() != exclude.lower():
            print(o)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("report")
    p.add_argument("--base", required=True)
    p.add_argument("--head", required=True)
    p = sub.add_parser("audit")
    p.add_argument("--repo", required=True)
    p.add_argument("--pr", required=True, type=int)
    p.add_argument("--base", required=True)
    p.add_argument("--head", required=True)
    p = sub.add_parser("match")
    p.add_argument("--files-from", required=True, type=Path)
    p = sub.add_parser("owners")
    p.add_argument("--exclude", help="login to leave out (the PR author)")
    args = ap.parse_args(argv)
    if args.cmd == "report":
        return cmd_report(args.base, args.head)
    if args.cmd == "audit":
        return cmd_audit(args.repo, args.pr, args.base, args.head)
    if args.cmd == "match":
        return cmd_match(args.files_from)
    return cmd_owners(args.exclude)


if __name__ == "__main__":
    sys.exit(main())
