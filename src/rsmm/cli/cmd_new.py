"""rsmm new — scaffold a mod directory."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys

from rsmm.engine.paths import MODS_DIR
from rsmm.sdk.manifest_spec import SCHEMA_URL

try:
    from rsmm.sdk.content import kind_confidence
except ImportError:  # pragma: no cover - SDK always present in practice
    def kind_confidence(_k: str) -> str:
        return "guess"

_CONTENT_KINDS = ("item", "talent", "enemy", "boss", "map", "hero", "poi")

#: Per-kind seed for the `[[content]]` block — extra manifest lines beyond
#: the common id/base/name/description. Keeps scaffolds concrete so a fresh
#: `rsmm new <id> --kind X` lints clean and points at real next steps.
#:
#: `item` is absent on purpose: its block is mined from the chosen base by
#: :func:`_item_content_lines`, because a templated `value_patches` line is
#: wrong for every base but the one it was copied from.
_KIND_FIELDS: dict[str, list[str]] = {
    "enemy": [
        '# tribe       = "Gnolls"              # optional: repoint tribe_ref',
        '# add_flags   = ["Elite"]             # optional: extend base tag list',
    ],
    "map": [],
    "boss": [
        'becomes = "Boss_Crab"   # the boss this arena fights instead',
    ],
}

#: Suggested vanilla base ids per kind, so the placeholder is actionable.
_KIND_BASE_HINT: dict[str, str] = {
    "item": "Armor_Per_Object",
    "enemy": "Gnoll_Shielded",
    "hero": "Kintaro",
    "map": "Dark_Hills",
    "boss": "Boss_Marsh_Ghoul",
}

#: Kinds scaffolded as a FOLDER rather than a `[[content]]` block. The manifest
#: should describe the mod, not accumulate one table per thing in it — see
#: :mod:`rsmm.sdk.discovery`. `talent` and `item` stay inline for now: talent
#: keys off the hero entity rather than an id, and the item block is mined from
#: its base, so neither is a plain "fields in a file" case yet.
_FOLDER_SEED: dict[str, list[str]] = {
    "poi": [
        "# A point of interest / structure. Drop `model.glb` + `albedo.png`,",
        "# `mra.png`, `normal.png` next to this file to make it your OWN art;",
        "# with no art it is a clone of the preset's shipped tile.",
        "#",
        "# Everything not set here comes from the preset: which tile it stands",
        "# in, which object it replaces, and which prop/material it inherits",
        "# structure from. `rsmm poi` browses what else is available.",
        'chapters = ["Dark_Hills", "Avalon", "Storm_Island"]',
        '# preset = "clearing"',
        '# weight = 0.15',
        '# kinds  = ["Fountain"]',
        '# icon   = "MiniMap\\Icons\\Map_Icons_Crow_Mark.png"',
    ],
    "enemy": [
        '# tribe     = "Gnolls"             # optional: repoint tribe_ref',
        '# add_flags = ["Elite"]            # optional: extend base tag list',
    ],
    "map": [],
    "boss": [
        'becomes = "Boss_Crab"   # the boss this arena fights instead',
    ],
}
_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
#: The store's tag rule (the editor's `mod_meta` holds new mods to the same).
_TAG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
_MAX_TAGS = 16
_USAGE = (
    f"usage: rsmm new <id> [--kind {'|'.join(_CONTENT_KINDS)}] [--base ID]\n"
    "                     [--name TEXT] [--desc TEXT] [--icon ID] [--rarity R]\n"
    "                     [--author NAME] [--tags a,b] [--license ID]\n"
    "\n"
    "Scaffold a new mod directory under mods/<id>/.\n"
    "\n"
    "  <id>         mod identifier ([A-Za-z][A-Za-z0-9_-]*, up to 64 chars)\n"
    f"  --kind KIND  also seed a [[content]] block; one of {', '.join(_CONTENT_KINDS)}\n"
    "  --base ID    vanilla id to clone (`rsmm items list` for kind=item).\n"
    "               For kind=item this reads the real base and seeds its\n"
    "               icon, rarity and every editable value field with its\n"
    "               true default, so the scaffold applies as-is.\n"
    "  --name TEXT  display name for the content (default: derived from <id>)\n"
    "  --desc TEXT  description shown in-game and on the store card\n"
    "  --icon ID    vanilla icon stem (`rsmm items icons`) or assets/<file>.png\n"
    "  --rarity R   Common|Rare|Epic|Legendary|Cursed|Powerups (default: the\n"
    "               base item's own rarity)\n"
    "  --author NAME  who made it (default: your `git config user.name`)\n"
    "  --tags a,b   store tags, comma-separated (lower-case, digits, '-')\n"
    "  --license ID SPDX id such as MIT, or a licence name\n"
    "\n"
    "With --kind item and no --base, an interactive picker lists the vanilla\n"
    "items to clone. Piped or redirected, it falls back to a placeholder base.\n"
    "Pass --desc, --tags and --license and the new mod lints with no warnings.\n"
)

#: Where the SDK reference lives.
_GUIDE_URL = "https://docs.rsmm.me/guides/modding/"

#: Cap on how many search hits the interactive base picker prints at once.
_PICK_LIMIT = 20


def _toml_str(value: str) -> str:
    """Quote a value as TOML, backslashes intact.

    Cooked asset references are Windows paths (``Objects\\UI_Object_X.png``),
    and in a TOML *basic* string ``\\U`` starts a unicode escape — emitting one
    raw produced a manifest that no longer parsed. A literal (single-quoted)
    string takes no escapes at all, which is exactly what these need.
    """
    text = str(value)
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        import json
        return json.dumps(text, ensure_ascii=False).replace("\x7f", "\\u007f")
    if "'" not in text:
        return f"'{text}'"
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _git_author() -> str | None:
    """`git config user.name`: the name most authors have already told a tool.

    None when git is missing or has no name set, so the scaffold falls back to
    the placeholder that `rsmm lint` flags.
    """
    try:
        out = subprocess.run(
            ["git", "config", "--get", "user.name"], capture_output=True,
            text=True, timeout=5, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return None
    name = out.stdout.strip()
    return name or None


def _parse_tags(raw: str) -> tuple[list[str], str | None]:
    """Split `--tags`, normalised the way the store keeps them. Returns
    (tags, error message or None)."""
    tags = list(dict.fromkeys(t.strip().lower() for t in raw.split(",") if t.strip()))
    bad = [t for t in tags if not _TAG_RE.match(t)]
    if bad:
        return [], (f"--tags: {bad[0]!r} is not a tag (lower-case letters, "
                    "digits and '-', up to 32 characters)")
    if len(tags) > _MAX_TAGS:
        return [], f"--tags: at most {_MAX_TAGS} tags"
    return tags, None


def _interactive() -> bool:
    """True when both ends are a terminal, so prompting is safe.

    `rsmm new` is scripted (CI, the desktop sidecar) as often as it's typed;
    prompting a pipe would hang it.
    """
    try:
        return bool(sys.stdin.isatty() and sys.stdout.isatty())
    except (AttributeError, ValueError):  # pragma: no cover - detached stdio
        return False


def _pick_base() -> str | None:
    """Search-and-pick a vanilla magical object. None if the user backs out."""
    from rsmm.cli import cmd_items
    items = [(iid, rarity) for iid, rarity, _ in cmd_items._iter_items()]
    if not items:
        print("  (no vanilla item corpus — run scripts/extract_uncooked.py)")
        return None
    print(f"\n{len(items)} vanilla items available to clone.")
    while True:
        try:
            needle = input("  search (blank = list all, q = skip): ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        if needle.lower() == "q":
            return None
        hits = [r for r in items if not needle or needle.lower() in r[0].lower()]
        if not hits:
            print("  no match — try a shorter search")
            continue
        for n, (iid, rarity) in enumerate(hits[:_PICK_LIMIT], 1):
            print(f"  {n:>2}. [{rarity:>10}] {iid}")
        if len(hits) > _PICK_LIMIT:
            print(f"  … and {len(hits) - _PICK_LIMIT} more — narrow the search")
        try:
            sel = input("  pick a number (blank = search again): ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        if not sel:
            continue
        if sel.isdigit() and 1 <= int(sel) <= min(len(hits), _PICK_LIMIT):
            return hits[int(sel) - 1][0]
        print("  not one of the listed numbers")


def _item_content_lines(mod_id: str, base: str | None, name: str | None,
                        desc: str | None, icon: str | None,
                        rarity: str | None,
                        ) -> tuple[list[str], list[str], str | None]:
    """Build the item `[[content]]` block, mined from the real base.

    Returns (manifest lines, notes to print, resolved base id or None).

    When the base resolves we read its cooked bytes for the icon, the rarity
    and every editable value field with its true default — a scaffold whose
    `value_patches` were copied from another item errors out on `rsmm apply`,
    because `set_value_after_label` anchors on the expected old value.
    """
    notes: list[str] = []
    lines = [
        "[[content]]",
        'kind          = "item"',
        f'id            = "{mod_id}_item_1"',
    ]
    found = None
    if base:
        from rsmm.cli import cmd_items
        found = cmd_items._find_item(base)
        if found is None:
            notes.append(f"base {base!r} is not a known vanilla item — left as "
                         "a placeholder. `rsmm items list` shows the real ids.")
    if found is None:
        lines += [
            f'base          = {_toml_str(base or _KIND_BASE_HINT["item"])}',
            f'name          = {_toml_str(name or mod_id)}',
            f'description   = {_toml_str(desc or "")}',
        ]
        # An explicit --rarity is the author's answer, not something mined:
        # dropping it because the base could not be read (no game install on
        # this machine, an unknown id) silently loses what they typed. With
        # no base to read and no flag, there is nothing to infer, so the key
        # is left out rather than guessed.
        if rarity:
            lines.append(f'rarity        = {_toml_str(rarity)}')
        lines += [
            f'icon          = {_toml_str(icon or "GreenArmor")}'
            "          # vanilla icon id, or assets/<file>.png",
            "# value_patches = [[\"<label>\", <old>, <new>]]  "
            "# `rsmm items show <base>` lists label + default",
        ]
        return lines, notes, None

    from rsmm.engine import magic_item_cook as cook
    from rsmm.engine.talent_values import list_talent_values
    base_id, base_rarity, path = found
    data = path.read_bytes()
    base_icon = cook.find_icon(data) or "GreenArmor"
    # A shadowed label's inline value is overridden by a selector, so patching
    # it is a silent no-op — `set_value_after_label` refuses it outright. Never
    # seed one into a scaffold that is meant to apply cleanly.
    shadowed = {tv.label for tv in list_talent_values(data) if tv.is_overridden}
    # `list_value_fields` is best-effort: it can report a (label, default)
    # pair whose default `set_value_after_label` then can't re-find, which
    # would ship a scaffold that fails its own lint. Seed only what actually
    # round-trips — the same call the applier will make.
    fields = []
    unpatchable = 0
    for lb, val in cook.list_value_fields(data):
        if lb in shadowed:
            continue
        try:
            cook.set_value_after_label(data, lb, val, val)
        except (ValueError, TypeError):
            unpatchable += 1
            continue
        fields.append((lb, val))
    lines += [
        f'base          = {_toml_str(f"{base_rarity}/{base_id}")}',
        f'name          = {_toml_str(name or mod_id)}',
        f'description   = {_toml_str(desc or "")}',
        f'rarity        = {_toml_str(rarity or base_rarity)}',
        f'icon          = {_toml_str(icon or base_icon)}',
    ]
    if fields:
        patches = ", ".join(f"[{_toml_str(lb)}, {val!r}, {val!r}]"
                            for lb, val in fields)
        lines += [
            "# [label, current, new] — currents are read from the base, so",
            "# these apply as-is. Change the third number to retune.",
            f"value_patches = [{patches}]",
        ]
        notes.append(f"seeded {len(fields)} value field(s) from {base_id}: "
                     + ", ".join(lb for lb, _ in fields))
    else:
        lines.append("# value_patches = []   # this base exposes no editable "
                     "f32 value fields")
        notes.append(f"{base_id} exposes no editable value fields — the clone "
                     "will differ by name/description/icon only.")
    if shadowed:
        notes.append(f"skipped {len(shadowed)} shadowed label(s) "
                     f"({', '.join(sorted(shadowed))}) — their value is "
                     "overridden by a selector, so patching them is a no-op.")
    if unpatchable:
        notes.append(f"skipped {unpatchable} label(s) whose default didn't "
                     "round-trip — `rsmm items show` lists them, but they "
                     "aren't safely patchable by label.")
    return lines, notes, f"{base_rarity}/{base_id}"


def _editor(method: str, route: str, body: dict) -> dict:
    """One request to the editor (the same routes `rsmm editor --call` serves)."""
    from rsmm.cli.editor import app
    ctx = app.Context(start="hero", mods=MODS_DIR)   # where main() made the mod
    headers = {"X-RSMM-Token": ctx.token, "Content-Type": app.JSON}
    r = app.handle(ctx, method, route, headers, json.dumps(body).encode("utf-8"))
    out = json.loads(r.data or b"{}")
    if not 200 <= r.status < 300:
        raise ValueError(out.get("error") or f"{route} answered {r.status}")
    return out


def _scaffold_hero(mod_id: str, base: str, name: str | None, notes: list[str]) -> str | None:
    """A hero written from scratch, as complete as a shipped one: ``base``'s body,
    clips as its own, button and talent icons, 22 talents, 7 memoir pages
    (the editor's "Rebuild it from scratch"). Its talents are stand-in stats
    and its moves plain hits on the real clips: the place to start changing.
    Returns why it failed, or None."""
    rig = "Hero_" + base.removeprefix("Hero_")
    hid = "".join(w[:1].upper() + w[1:] for w in re.split(r"[-_]", mod_id) if w)
    hid = re.sub(r"[^A-Za-z0-9]", "", hid) or "Hero"
    try:
        made = _editor("POST", "/hero/api/recreate_hero", {"rig": rig, "mod": mod_id})
        hero = {**made["hero"], "id": hid, "name": name or made["hero"].get("name") or hid,
                "frame": made["frame"], "memoirs": made["memoirs"]}
        _editor("POST", "/hero/api/save", {"mod": mod_id, "hero": hero})
    except (ValueError, KeyError) as e:
        return str(e)
    notes.append(f"hero {hid} rebuilt from scratch on {rig}'s body; its talents are "
                 "stand-in stats and its moves plain hits, to change")
    notes += [f"left out: {n}" for n in made.get("notes", [])]
    notes.append("not yet played in game: `rsmm apply`, then have the player go through "
                 f"`rsmm checklist {mod_id}` before you change it")
    return None


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    kind: str | None = None
    opts: dict[str, str | None] = {
        "kind": None, "base": None, "name": None,
        "desc": None, "icon": None, "rarity": None,
        "author": None, "tags": None, "license": None,
    }
    args: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("-h", "--help"):
            print(_USAGE)
            return 0
        matched = False
        for opt in opts:
            if a == f"--{opt}":
                i += 1
                if i >= len(argv):
                    print(f"--{opt} takes a value", file=sys.stderr)
                    return 2
                opts[opt] = argv[i]
                matched = True
                break
            if a.startswith(f"--{opt}="):
                opts[opt] = a.split("=", 1)[1]
                matched = True
                break
        if not matched:
            if a.startswith("-"):
                print(f"unknown option: {a}\n\n{_USAGE}", file=sys.stderr)
                return 2
            args.append(a)
        i += 1
    kind = opts["kind"]
    if len(args) != 1:
        print(_USAGE, file=sys.stderr)
        return 2
    if kind is not None and kind not in _CONTENT_KINDS:
        print(f"--kind must be one of: {', '.join(_CONTENT_KINDS)}",
              file=sys.stderr)
        return 2
    mod_id = args[0]
    if not _ID_RE.match(mod_id):
        print(f"invalid mod id: {mod_id!r} (must match {_ID_RE.pattern})",
              file=sys.stderr)
        return 2
    tags: list[str] = []
    if opts["tags"] is not None:
        tags, err = _parse_tags(opts["tags"])
        if err:
            print(err, file=sys.stderr)
            return 2
    target = MODS_DIR / mod_id
    if target.exists():
        print(f"mod already exists: {target}", file=sys.stderr)
        return 1

    # Pick the donor before anything is written, so backing out of the picker
    # leaves no half-scaffolded directory behind.
    if kind == "item" and not opts["base"] and _interactive():
        opts["base"] = _pick_base()

    if kind == "hero":
        from rsmm.cli.editor import herobuilder as HB
        bodies = sorted(r.removeprefix("Hero_") for r in HB.rigs())
        if (opts["base"] or _KIND_BASE_HINT["hero"]).removeprefix("Hero_") not in bodies:
            print(f"--base for a hero is the shipped hero whose body it takes: one of "
                  f"{', '.join(bodies)} (a paid DLC hero can't be one)", file=sys.stderr)
            return 2

    (target / "assets").mkdir(parents=True)

    # Keep the opt-in explicit so a new scaffold cannot apply unverified bytes.
    conf = kind_confidence(kind) if kind else "confirmed"
    experimental = conf != "confirmed"

    author = (opts["author"] or "").strip() or _git_author()
    notes: list[str] = []
    manifest = [
        # Taplo / Even Better TOML load this for autocomplete and flag unknown
        # keys as you type — the same rule `rsmm lint` applies.
        f"#:schema {SCHEMA_URL}",
        "",
        "[mod]",
        f'id          = "{mod_id}"',
        f'name        = {_toml_str(opts["name"] or mod_id)}',
        'version     = "0.1.0"',
    ]
    for key, value in (("author", author), ("description", opts["desc"]),
                       ("license", opts["license"])):
        if value:
            manifest.append(f"{key:<11} = {_toml_str(value)}")
    if tags:
        manifest.append("tags        = [" + ", ".join(_toml_str(t) for t in tags) + "]")
    if experimental:
        manifest.append(
            f"# experimental = true          # opt in to the {conf} {kind!r} kind")
    if kind == "talent":
        # Talent edits a vanilla hero entity in place — no base clone, no
        # name/description; it keys off `hero` + `value_patches`.
        manifest += [
            "",
            f"# kind {kind!r} confidence: {conf}",
            "[[content]]",
            'kind          = "talent"',
            f'id            = "{mod_id}"',
            'hero          = "Juliet"             # EntitySettings/Heroes/Hero_<hero>',
            'value_patches = [["<talent label>", 0.0, 0.0]]  # [label, old, new]',
        ]
    elif kind == "item":
        # The item block is mined from the chosen base rather than templated,
        # so the scaffold applies without hand-editing every field.
        item_lines, notes, resolved_base = _item_content_lines(
            mod_id, opts["base"], opts["name"], opts["desc"],
            opts["icon"], opts["rarity"])
        manifest += ["", f"# kind {kind!r} confidence: {conf}", *item_lines]
    elif kind in _FOLDER_SEED:
        # Folder form: the content lives in its own directory and is discovered,
        # so the manifest gains nothing but a pointer comment.
        from rsmm.sdk.discovery import KIND_DIRS

        dirname = next(d for d, k in KIND_DIRS.items() if k == kind)
        slug = f"{mod_id}_{kind}_1".replace("-", "_")
        folder = target / dirname / slug
        folder.mkdir(parents=True, exist_ok=True)
        seed = [f"# {kind} — confidence: {conf}", *_FOLDER_SEED[kind]]
        # An explicitly passed --base must always land as a real key. A hint is
        # only a placeholder, so it stays commented; conflating the two is how
        # `--base` got silently dropped for every folder kind.
        if opts["base"]:
            seed.append(f'base = {_toml_str(opts["base"])}')
        elif kind != "poi" and (hint := _KIND_BASE_HINT.get(kind)):
            seed.append(f'# base = {_toml_str(hint)}   # vanilla id to clone')
        (folder / f"{kind}.toml").write_text("\n".join(seed) + "\n",
                                             encoding="utf-8")
        manifest += [
            "",
            f"# Content lives in {dirname}/ — one folder per {kind}, discovered",
            f"# automatically. Edit {dirname}/{slug}/{kind}.toml, or add another",
            "# folder beside it. Nothing to declare here.",
        ]
    elif kind == "hero":
        pass                  # written below, once the mod folder exists
    elif kind:
        base = opts["base"] or _KIND_BASE_HINT.get(kind, "<vanilla id to clone>")
        manifest += [
            "",
            f"# kind {kind!r} confidence: {conf}",
            "[[content]]",
            f'kind          = "{kind}"',
            f'id            = "{mod_id}_{kind}_1"',
            f'base          = {_toml_str(base)}',
            f'name          = {_toml_str(opts["name"] or f"{mod_id} sample {kind}")}',
            f'description   = {_toml_str(opts["desc"] or "")}',
        ]
        manifest += _KIND_FIELDS.get(kind, [])
    (target / "manifest.toml").write_text("\n".join(manifest) + "\n",
                                          encoding="utf-8")

    (target / "init.lua").write_text(
        '-- ' + mod_id + ' — SDK reference: ' + _GUIDE_URL + '\n'
        '\n'
        'local R = require "rsmm"\n'
        'R.health.checkpoint("per_mod:' + mod_id + '")\n'
        '\n'
        'R.on("ready", function()\n'
        '    R.log("[' + mod_id + '] loaded")\n'
        'end)\n',
        encoding="utf-8",
    )
    (target / "config_schema.toml").write_text(
        '# Optional: declare typed config fields here.\n'
        '# [fields.example]\n'
        '# type    = "bool"\n'
        '# default = true\n',
        encoding="utf-8",
    )
    (target / "lang").mkdir()
    name = _toml_str(opts["name"] or mod_id)
    description = _toml_str(opts["desc"] or "")
    (target / "lang" / "EN.toml").write_text(
        '# English metadata mirrors manifest.toml; keep them in sync.\n'
        '[manifest]\n'
        f'name = {name}\n'
        + (f'description = {description}\n' if opts["desc"] else '')
        + '\n[strings]\n'
        f'name = {name}\n',
        encoding="utf-8",
    )
    (target / "lang" / "ZH-S.toml").write_text(
        '# Optional Simplified Chinese translations.\n'
        '# Uncomment entries after translating; omitted text falls back to English.\n'
        '# An agent can draft translations. Mark drafts and preserve author corrections.\n'
        '# Guide: https://docs.rsmm.me/guides/translating-mods/\n'
        '[manifest]\n'
        f'# name = {name}\n'
        + (f'# description = {description}\n' if opts["desc"] else '')
        + '\n[strings]\n'
        f'# name = {name}\n',
        encoding="utf-8",
    )
    (target / "README.md").write_text(
        f"# {mod_id}\n\nDescribe your mod here.\n\n"
        "## Optional translations\n\n"
        "Keep English metadata in manifest.toml and lang/EN.toml in sync.\n"
        "Translate and uncomment the entries in lang/ZH-S.toml to add Simplified Chinese.\n"
        "An agent can draft translations; review its terminology and preserve placeholders.\n"
        f"Check coverage with `rsmm lint {mod_id} --translations`. Ordinary lint and\n"
        "publishing do not require translations. See the [translation guide]"
        "(https://docs.rsmm.me/guides/translating-mods/).\n",
        encoding="utf-8",
    )
    if kind == "hero":
        # A mod without its hero is not one to keep: it would block running
        # the same command again ("mod already exists"), so it goes (the
        # folder is this run's own: an existing one was refused above).
        try:
            err = _scaffold_hero(mod_id, opts["base"] or _KIND_BASE_HINT["hero"],
                                 opts["name"], notes)
        except BaseException:
            shutil.rmtree(target, ignore_errors=True)
            raise
        if err:
            shutil.rmtree(target, ignore_errors=True)
            print(f"{mod_id} was not created: its hero could not be written: {err}",
                  file=sys.stderr)
            return 1
    print(f"Created {target}" + (f" (kind={kind}, confidence={conf})" if kind else ""))
    for note in notes:
        print(f"  · {note}")
    if experimental:
        print(f"  ! kind {kind!r} is {conf!r}. Uncomment experimental = true "
              "in manifest.toml when you're ready to test it.")
    if kind == "hero":
        print(f"Next: `rsmm checklist {mod_id}` for what it does now, change its "
              f"buttons, talents and memoirs in manifest.toml (or `rsmm editor --tab "
              f"hero`), then `rsmm lint {mod_id} --content` and `rsmm apply`.")
    elif kind == "item" and resolved_base:
        print(f"Next: `rsmm items show {resolved_base}` to see every editable "
              f"field, then `rsmm lint {mod_id}` and `rsmm apply`.")
    else:
        print(f"Next: edit init.lua + manifest.toml, then `rsmm lint {mod_id}` "
              "and `rsmm apply` (or leave `rsmm watch` running to re-apply on "
              "every save).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
