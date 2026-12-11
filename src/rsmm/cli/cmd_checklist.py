"""`rsmm checklist <mod>` — what to press in game, and what should happen.

Written from the manifest (and, for a lent button, the shipped button it
copies), so an author or agent can hand the player an exact test plan
instead of guessing what a build will look like:

    rsmm checklist my-hero

Each frame hero button gets a line on where it comes from, what it plays
and shows, and what to check. A feature ``data/frame_proof.json`` marks as
built but not seen in game is named, so the report says what is unproven.
"""

from __future__ import annotations

import argparse
import json
import sys

_SLOTS = ("attack", "power", "special", "defense", "trait", "ultimate", "ultimate2", "dash")


def _stem(ref: str) -> str:
    return ref.replace("/", "\\").rsplit("\\", 1)[-1].removesuffix(".entity.ot")


def _template_lines(ab: dict, catalog, cuts=None) -> list[str]:
    spec = str(ab["template"])
    hero, _, button = (x.strip() for x in spec.partition(":"))
    try:
        entry = next((e for e in catalog(hero.removeprefix("Hero_")) if button in e.names), None)
    except Exception:  # noqa: BLE001 - no game data: say what the manifest says
        entry = None
    out = [f"lent from {spec}"]
    if entry is None:
        return [*out, "(no game data here to say more about the donor button)"]
    if ab.get("clips"):
        out.append("plays " + ", ".join(_stem(v) for v in ab["clips"].values()))
    elif entry.clips:
        out.append(f"plays the donor's clip {_stem(entry.clips[0])}: on another rig it can "
                   "slide or look like a different move (remap it with `clips`)")
    omit = ab.get("omit") or []
    if omit:
        names = {"vfx": "effects", "sfx": "sounds", "anim": "animation clips"}
        gone = ", ".join(names.get(k, k) for k in omit)
        out.append(f"omit = {list(omit)}: the cast's own {gone} should be gone")
    for s in entry.spawns:
        out.append(f"shows {_stem(s)}: a separate entity, its own look and sound stay"
                   + (" (omit does not reach it)" if omit else ""))
    lost = [w.split(":")[0] for w, _ in (cuts(hero.removeprefix("Hero_"), entry.button)
                                         if cuts else []) if not w.startswith("Skill ")]
    if lost:
        out.append(f"loses donor-only parts it used ({', '.join(lost)}): if it misbehaves, "
                   "start there (rsmm templates ... --cuts)")
    return out


def _own_lines(ab: dict) -> list[str]:
    out = []
    if ab.get("clip"):
        out.append(f"plays {_stem(str(ab['clip']))}")
    for st in ab.get("combo") or []:
        out.append(f"combo step {_stem(str(st.get('clip', '?')))}")
    for h in ab.get("hits") or []:
        bits = [f"at {h.get('at')} s", f"radius {h.get('radius', 3)}",
                f"damage {h.get('damage', 100)}%"]
        kb = h.get("knockback")
        if kb:
            bits.append("pulls enemies in" if kb < 0 else f"knockback {kb}")
        bits += [f"{k} {h[k]}" for k in ("stun", "stagger", "status") if h.get(k)]
        out.append("hit " + ", ".join(bits))
    if ab.get("steps"):
        out.append(f"{len(ab['steps'])} step(s): watch each one fire")
    return out


#: Shipped heroes all carry this many talents and memoir pages.
_TALENTS, _MEMOIRS = 22, 7
_PLACEHOLDER = ("write your hero's story", "describe your", "todo", "lorem")


def thin_spots(c: dict) -> list[str]:
    """What still makes a frame hero feel like a stand-in, from its manifest:
    talents that only add a stat, placeholder story text, buttons sharing one
    clip, fewer talents or pages than a shipped hero."""
    frame = c.get("frame") or {}
    out = []
    talents = [t for t in frame.get("talents") or [] if isinstance(t, dict)]
    flat = [t for t in talents if t.get("add_stats") and not t.get("actions")]
    if talents and len(flat) * 2 > len(talents):
        out.append(f"{len(flat)} of {len(talents)} talents only add a stat: give the "
                   "signature ones an effect (`actions`: a hit, a status, a summon on a button)")
    if len(talents) < _TALENTS:
        out.append(f"{len(talents)} talents; a shipped hero has {_TALENTS}")
    pages = [m for m in c.get("memoirs") or [] if isinstance(m, dict)]
    stub = [m for m in pages if any(p in str(m.get("text", "")).lower() for p in _PLACEHOLDER)]
    if stub or len(pages) < _MEMOIRS:
        out.append(f"memoirs: {len(pages)} page(s), {len(stub)} still placeholder text; "
                   f"a shipped hero has {_MEMOIRS} written pages")
    by_clip: dict[str, list[str]] = {}
    for slot, ab in (frame.get("abilities") or {}).items():
        if isinstance(ab, dict):
            for clip in [ab.get("clip"), *[st.get("clip") for st in ab.get("combo") or []]]:
                if clip:
                    by_clip.setdefault(_stem(str(clip)), []).append(slot)
    for clip, slots in by_clip.items():
        if len(set(slots)) > 1:
            out.append(f"{' and '.join(sorted(set(slots)))} play the same clip {clip}: "
                       "give each button a move of its own")
    out += off_balance(frame)
    return out


def off_balance(frame: dict) -> list[str]:
    """Buttons whose cooldown or strongest hit is outside every shipped hero's
    range for that button (`rsmm numbers`). Nothing without the game's files."""
    from rsmm.engine import hero_numbers as HN
    out = []
    for slot, ab in (frame.get("abilities") or {}).items():
        if not isinstance(ab, dict):
            continue
        cds, dmg = HN.shipped_range(slot)
        cd = ab.get("cooldown")
        if cds and slot != "attack" and isinstance(cd, (int, float)) and not (
                cds[0] / 2 <= cd <= cds[1] * 2):
            out.append(f"ability {slot}: cooldown {cd:g} s; shipped heroes use "
                       f"{cds[0]:g}-{cds[1]:g} s (`rsmm numbers`)")
        hits = [*(ab.get("hits") or []),
                *(h for st in ab.get("combo") or [] for h in st.get("hits") or [])]
        top = max((h.get("damage", 0) for h in hits if isinstance(h, dict)), default=0)
        if dmg and top and isinstance(top, (int, float)) and top / 100 > dmg[1] * 1.5:
            out.append(f"ability {slot}: a hit of damage {top:g} (x{top / 100:g}); the "
                       f"strongest shipped {slot} hit is x{dmg[1]:g} (`rsmm numbers`)")
    return out


def _ends(ab: dict) -> str:
    """What to watch for when a button ends, in its own numbers."""
    if ab.get("hold"):
        how = "it ends when you let go"
    elif ab.get("loop"):
        how = f"it loops for {ab['duration']:g} s" if ab.get("duration") else "it loops, then ends"
    elif ab.get("duration"):
        how = f"it ends after {ab['duration']:g} s"
    else:
        how = "it ends with its clip"
    cd = ab.get("cooldown")
    cool = (f", and the button greys out for {cd:g} s" if isinstance(cd, (int, float)) and cd > 0
            else ", and its cooldown shows")
    return (f"{how}, you can move straight after{cool}. Press it twice in a row: "
            "the second press works too")


def _for_slot(slot: str, findings: list[str]) -> list[str]:
    """The build findings about one button: the build names it ("ability
    power: ...") or its parts carry its word ("State Power Ability")."""
    from rsmm.engine import hero_ability as HA
    word = f" {HA.slot_word(slot)} "
    return [f for f in findings if f.startswith(f"ability {slot}:") or word in f.replace("'", " ")]


def checklist(blocks: list[dict], catalog, unplayed, cuts=None,
              findings: list[str] | None = None) -> list[str]:
    """``findings``: what building the mod reported (``lint.build_findings``);
    each is shown under the button it is about, the rest under the hero."""
    lines: list[str] = []
    findings = list(findings or [])
    placed: set[str] = set()
    for c in blocks:
        frame = c.get("frame")
        if c.get("kind") != "hero" or not isinstance(frame, dict):
            if c.get("kind"):
                lines.append(f"{c['kind']} {c.get('id', '')}: check it in game as its "
                             "kind's guide says")
            continue
        lines.append(f"Hero {c.get('name') or c.get('id')}: pick it on the hero select "
                     "screen and start a run")
        abilities = frame.get("abilities") or {}
        for slot in sorted(abilities, key=lambda s: _SLOTS.index(s) if s in _SLOTS else 99):
            ab = abilities[slot]
            if not isinstance(ab, dict):
                lines.append(f"  {slot.upper()}: {ab}")
                continue
            lines.append(f"  {slot.upper()} ({ab.get('name') or ab.get('template') or slot}):")
            body = _template_lines(ab, catalog, cuts) if ab.get("template") else _own_lines(ab)
            lines += [f"    - {x}" for x in body]
            mine = _for_slot(slot, findings)
            placed.update(mine)
            lines += [f"    - BUILD: {x}" for x in mine]
            lines.append(f"    - check: {_ends(ab)}")
        raw = json.dumps(frame)
        for eid in frame.get("entities") or {}:
            lines.append(f"  entity {eid}: spawned by a button above; watch for it"
                         if f"own:{eid}" in raw else
                         f"  entity {eid}: nothing spawns it, so there is nothing to see; "
                         "it only has to build and apply")
        for r in unplayed(c):
            lines.append(f"  known not to work: {r['feature']} ({r['source']}): expect it "
                         "to fail, and say so" if r.get("status") == "failed" else
                         f"  unproven: {r['feature']} ({r['source']}): report exactly "
                         "what you see")
        rest = [f for f in findings if f not in placed]
        lines += [f"  BUILD: {x}" for x in rest]
        placed.update(rest)
        thin = thin_spots(c)
        if thin:
            lines.append("  still a stand-in (works, but won't feel like a hero of its own):")
            lines += [f"    - {x}" for x in thin]
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="rsmm checklist", description=__doc__.split("\n\n")[0])
    ap.add_argument("mod", help="a mod under mods/")
    args = ap.parse_args(argv)

    from rsmm.cli import lint
    from rsmm.cli._suggest import UnknownMod, resolve_mod
    from rsmm.cli.apply_mods import Mod
    from rsmm.cli.cmd_templates import _read
    from rsmm.engine import ability_template as AT
    from rsmm.engine.paths import mods_dir
    try:
        mod = Mod(mods_dir() / resolve_mod(args.mod, mods_dir()))
    except (UnknownMod, FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    cache: dict[str, list] = {}

    def catalog(hero: str):
        if hero not in cache:
            cache[hero] = AT.catalog(_read, [hero])
        return cache[hero]

    from rsmm.cli.cmd_templates import _cut_groups, trial_cuts

    def cuts(hero: str, button: str):
        try:
            return _cut_groups(trial_cuts(hero, button))
        except AT.TemplateError:
            return []

    errors, warnings = lint.build_findings(mod.root, mod.content_blocks,
                                           experimental=mod.experimental, mod_id=mod.id)
    if errors:
        print("It does not build, so there is nothing to play yet:\n"
              + "\n".join(f"  - {e}" for e in errors))
        return 1
    print("\n".join(checklist(mod.content_blocks, catalog, lint.unplayed_in, cuts, warnings)
                    or ["no [[content]] to check in game"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
