"""What a recorded hero session says about each button (`rsmm observe report`).

A session is the JSONL R.observe writes to <game>/rsmm/observe/ (see
src/loader/lua/rsmm/observe.lua for the record types). This module reads one,
reads what the hero's mod BUILT from its entity file, and checks every button
press against it:

* pressed: the ability controller's state switched on;
* each hit: the event its timer fires switched on; the event its damage
  record fires on a character (``on_hit``) switched on; damage of that
  button's type was dealt and to whom (per hit when only that hit deals the
  type, else once for the button: the trace cannot tell its hits apart);
* stun / stagger built: an enemy part named Stun / Stagger switched on (a
  stagger that never broke the bar is not a FAIL: it builds over hits);
* statuses built: an ADD_MODIFIER with the status's key reached an enemy, with
  the duration it carried, and ticks for statuses that deal damage over time;
* held effects (a buff): the state holding the modifier lasted as long as the
  timer that ends it, the modifier reached the hero, and which stats moved.

Every check says PASS, FAIL or - (nothing built to check, or the session
cannot tell) with the evidence,
so a FAIL names the first link in the chain that broke. `compare` puts two
sessions' checks side by side: a fix is proven by the same press going from
FAIL to PASS.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

#: A ref as entity_fields prints it: ``<- [Class] Scope\\Group\\Part``.
_REF = re.compile(r"<- \[[^\]]+\] (?:[^\\<]*\\)*([^\\<]+?)\s*(?=<-|$)")
_CONTROLLER = "oCDtEntityCpntAbilityControllerSettings"
_CONTINUOUS = "oCDtEntityCpntContinuousAttackSettings"
_DAMAGE = "oCDtEntityCpntDamageSettings"
_STATE = "oCEntityCpntStateSettings"
_TIMER = "oCEntityCpntTimerSettings"
_MODIFIER = "oCEntityCpntModifierSettings"
#: The fields of a state or timer that start or end other parts.
_FLOW = ("activates", "on_enter_deactivate", "on_exit_activate", "on_exit_deactivate",
         "while_active", "on_tick", "on_end", "on_end_deactivate", "on_tick_deactivate")
#: The damage record's ability_type, as the damage meter names it (damage.lua TYPES).
KINDS = ("attack", "power", "special", "defense", "trait", "ultimate", "dash")
#: Seconds after a press still counted as its effect (a hit lands, a stun starts).
GRACE = 1.5
#: Seconds after a press in which damage from no button counts as its damage over time.
AFTER = 8.0
# Which statuses tick. talent_status.DONORS marks Bleed and Poison `dot` and the
# four below not. Ignite is not marked there, but Character_Common has an Ignite
# Damage record and an Ignite Raw Tick Damage value. Chilled is left out: that
# file has a Chilled Dot Damage record, which does not show ordinary Chilled ticks.
_DOT = {"Bleed", "Poison", "Ignite"}
_NO_DOT = {"Weak", "Marked", "Rooted", "Vulnerable"}


@dataclass
class Status:
    part: str                   # the modifier part
    key: int                    # its modifier_id: the stat / status key
    seconds: float | None       # its duration as built


@dataclass
class Hit:
    event: str                  # the state its timer fires
    at: float | None            # the timer's duration: seconds after the press
    damage: str = ""            # the damage record
    kind: str = ""              # its ability type, as the damage meter names it
    timer: str = ""             # the timer whose end fires it (an event state
                                # itself never shows in the part trace)
    landed: str = ""            # the event the record fires on a character
    shows: dict = field(default_factory=dict)   # stun, stagger, ... as built
    statuses: list[Status] = field(default_factory=list)


@dataclass
class Held:
    state: str                  # a state holding a modifier while on
    seconds: float | None       # the timer that ends it, if any
    modifiers: list[Status] = field(default_factory=list)


#: What a player sees or hears, and what a button spawns: class -> its label.
LOOKS = {"oCEntityCpntFxSettings": "effect", "oCEntityCpntFModEventSettings": "sound",
         "oCEntityCpnt3dGraphicObjectSettings": "shape",
         "oCEntityCpntEntitySpawnerSettings": "spawn"}
#: Seconds a fired projectile may fly before it lands (lifetime caps it).
FLIGHT = 3.0
#: A hit within this many seconds of a projectile ending was that projectile's.
LANDS = 0.15
#: Seconds after a press (past its hold) in which the button's state
#: must start for the press to count as reaching it.
REACT = 0.5
#: What a look check that passed means, said once under the report.
LOOK_NOTE = ("A look that started but did not show or play in game points at its asset "
             "or its look, not its wiring.")
#: Stats a held buff's check leaves out: they move in a fight whatever it holds.
_NOT_A_BUFF = {"hp", "shards"}


@dataclass
class Look:
    part: str                   # an Fx, FMod event, 3D object or spawner
    kind: str                   # LOOKS label
    template: str = ""          # a spawner's entity (a projectile, a summon)


@dataclass
class Button:
    controller: str
    state: str
    hits: list[Hit] = field(default_factory=list)
    held: list[Held] = field(default_factory=list)
    looks: list[Look] = field(default_factory=list)


def _field_refs(f) -> list[str]:
    if f is None:
        return []
    out = []
    for it in (f.items or [f]):
        out += _REF.findall(it.text)
    return out


def _num(text: str) -> float | None:
    m = re.match(r"\s*(?:f32|int|u32)?\s*(-?[\d.]+(?:e-?\d+)?)", text)
    return float(m.group(1)) if m else None


def key_name(key: int | str | None) -> str:
    """A stat / status key as its catalog name, else hex."""
    if key is None:
        return "?"
    k = int(key, 16) if isinstance(key, str) else int(key)
    try:
        from rsmm.engine import item_modifier as IM
        name = IM.stat_name(k)
    except (ImportError, OSError, ValueError, KeyError):   # no catalog: still report
        name = None
    return name or f"0x{k:08x}"


def expectations(raw: bytes) -> list[Button]:
    """Each button of the hero entity ``raw``, with what pressing it should do."""
    from rsmm.engine import entity_fields as EF
    from rsmm.engine import entity_graph as EG
    from rsmm.engine import entity_graph_edit as GE
    alias = {v: k for k, v in EF.ALIASES[_DAMAGE].items()}
    comps = {c.name: c for c in EG.parse(raw).components}
    fields = {n: {f.name: f for f in EF.fields(c)} for n, c in comps.items()}
    # Sub-objects (a zone attack's attacks, a combo's steps, a hit's debuffs)
    # name parts by GUID.
    objects = GE.EntityFile(raw).objects
    by_guid = {c.guid: n for n, c in comps.items()}

    def sub_refs(f) -> list[str]:
        ids = [int(i) for i in re.findall(r"#(\d+)", f.text)] if f.kind == "ids" else []
        if f.kind == "bytes":                  # u32 count, then that many u32 ids
            hexed = re.fullmatch(r"[0-9a-f ]+", f.text)
            b = bytes.fromhex(f.text.replace(" ", "")) if hexed else b""
            n = int.from_bytes(b[:4], "little") if len(b) >= 4 else 0
            if n and len(b) == 4 + 4 * n:
                ids = [int.from_bytes(b[4 + 4 * i:8 + 4 * i], "little") for i in range(n)]
        return [by_guid[g] for i in ids if i < len(objects)
                for g in by_guid if g in objects[i]]

    def refs(n) -> list[str]:
        return [r for f in fields[n].values() for r in _field_refs(f) + sub_refs(f)]

    def status(n) -> Status | None:
        f = fields.get(n, {})
        if comps[n].cls != _MODIFIER or "modifier_id" not in f:
            return None
        d = _num(f["duration"].text) if "duration" in f else None
        return Status(n, int(_num(f["modifier_id"].text) or 0), d or None)

    starts: dict[str, list[str]] = {}       # flow part -> parts it starts or ends
    for n, c in comps.items():
        if c.cls in (_STATE, _TIMER):
            starts[n] = [r for k in _FLOW for r in _field_refs(fields[n].get(k))]
        elif c.cls.endswith(("SelectorSettings", "AttackComboSettings", "AnimClipSettings")):
            starts[n] = refs(n)             # combo steps and clips, whose events fire hits
    damage_of: dict[str, str] = {}          # attack part -> its damage record
    for n, c in comps.items():
        if c.cls != _DAMAGE:
            hit = [r for r in refs(n) if r in comps and comps[r].cls == _DAMAGE]
            if hit:
                damage_of[n] = hit[0]

    def make_hit(ev, secs) -> Hit:
        h = Hit(event=ev, at=secs)
        h.damage = next((damage_of[a] for a in starts.get(ev, []) if a in damage_of), "")
        if not h.damage:
            return h
        by = {alias.get(k, k): v for k, v in fields[h.damage].items()}
        h.landed = next(iter(_field_refs(by.get("on_hit"))), "")
        for k in ("stun", "stagger", "knockback", "damage_multiplier"):
            v = _num(by[k].text) if k in by else None
            if v:
                h.shows[k] = v
        t = _num(by["ability_type"].text) if "ability_type" in by else None
        h.kind = KINDS[int(t)] if t is not None and 0 <= int(t) < len(KINDS) else ""
        if "debuffs" in by:
            h.statuses = [s for s in map(status, sub_refs(by["debuffs"])) if s]
        return h

    buttons = []
    for n, c in comps.items():
        if c.cls != _CONTROLLER:
            continue
        st = next(iter(_field_refs(fields[n].get("ref_2"))), None)
        if not st or st not in comps:
            continue
        todo = [st]
        channelled = comps[st].cls == _CONTINUOUS
        if channelled:
            # The state lasts for the press. Each tick fires a separate event.
            channel = fields[st]
            st = next(iter(_field_refs(channel.get("ref_5"))), None)
            if not st or st not in comps:
                continue
            todo = [st, *(r for r in _field_refs(channel.get("ref_6")) if r in comps)]
        b = Button(controller=n, state=st)
        seen = set(todo)
        while todo:                          # every flow part the button reaches
            p = todo.pop()
            for r in starts.get(p, []):
                if r in comps and r not in seen and r in starts:
                    seen.add(r)
                    todo.append(r)
        timers = [t for t in seen if comps[t].cls == _TIMER]
        for p in sorted(seen):
            f = fields[p]
            if comps[p].cls == _TIMER:
                secs = _num(f["duration"].text) if "duration" in f else None
                for ev in _field_refs(f.get("on_end")):
                    if ev in comps and comps[ev].cls == _STATE:
                        h = make_hit(ev, secs)
                        h.timer = p
                        b.hits.append(h)
            elif comps[p].cls == _STATE and p != st:
                mods = [s for s in map(status, (r for r in _field_refs(f.get("while_active"))
                                                if r in comps)) if s]
                if mods:
                    ender = next((t for t in timers
                                  if p in _field_refs(fields[t].get("on_end_deactivate"))), None)
                    secs = _num(fields[ender]["duration"].text) if ender else None
                    b.held.append(Held(p, secs, mods))
        if channelled:
            # A beam deals damage while its state is active. Its timer only ends it.
            timed = {h.event for h in b.hits}
            b.hits += [make_hit(p, None) for p in sorted(seen)
                       if p not in timed and comps[p].cls == _STATE
                       and any(a in damage_of for a in starts.get(p, []))]
        if not any(h.damage for h in b.hits):
            # A combo's hits are fired by timed events inside its anim clips
            # (sub-objects no field names), so nothing above reaches them: take
            # the damage-dealing events of the button's own group instead.
            grp = comps[st].group
            b.hits += [make_hit(ev, None) for ev, c in comps.items()
                       if c.cls == _STATE and c.group == grp
                       and any(a in damage_of for a in starts.get(ev, []))]
        landed = {h.landed for h in b.hits}
        b.hits = [h for h in b.hits if h.damage and h.event not in landed] or b.hits
        b.hits.sort(key=lambda h: (h.at is None, h.at or 0))
        # What it shows, plays and spawns: the looks its flow starts, and the
        # ones its hits start on a character (the damage record's on_hit).
        # Anim clips start theirs from sub-objects no field names, so the
        # button's own group's looks count too.
        grp = comps[st].group
        found = [r for p in [*sorted(seen), *(h.landed for h in b.hits if h.landed in starts)]
                 for r in starts.get(p, [])]
        found += [n for n, c in comps.items() if c.group == grp]
        for r in found:
            kind = LOOKS.get(comps[r].cls) if r in comps else None
            if kind and all(x.part != r for x in b.looks):
                tf = fields[r].get("template") if kind == "spawn" else None
                b.looks.append(Look(r, kind, tf.text if tf is not None else ""))
        buttons.append(b)
    return buttons


def hero_files(mod_dir: Path) -> list[Path]:
    """The mod's main hero entities: the ones with ability controllers. Skins,
    FX, shots, summons and the mod's own entities share the Hero_<id> prefix."""
    root = mod_dir / "assets" / "EntitySettings" / "Heroes"
    return sorted(p for p in root.rglob("Hero_*.entity.ot.EntitySettingsResource.gen")
                  if _CONTROLLER.encode() in p.read_bytes())


def match_hero(found: list[Path], played: str | None) -> Path:
    """A skin adds an underscore and its name to the hero's template stem."""
    stems = {p: p.name.split(".", 1)[0] for p in found}
    if played:
        stem = re.split(r"[\\/]", played)[-1].split(".", 1)[0]
        matches = [p for p, name in stems.items() if stem == name or stem.startswith(name + "_")]
        if matches:
            return max(matches, key=lambda p: len(stems[p]))
        why = f"the session played {stem}"
    elif len(found) == 1:
        return found[0]
    else:
        why = "the session does not name its hero"
    raise FileNotFoundError(f"{why}, built heroes: {', '.join(stems.values())}")


def hero_file(mod_dir: Path, played: str | None = None) -> Path:
    """The played hero's main built entity in the mod."""
    found = hero_files(mod_dir)
    if not found:
        root = mod_dir / "assets" / "EntitySettings" / "Heroes"
        raise FileNotFoundError(f"no built hero entity under {root} (run `rsmm apply` first)")
    return match_hero(found, played)


# --- reading a session ----------------------------------------------------------

def load(path: Path) -> list[dict]:
    """The session's records, oldest first. A line cut short by a crash is skipped."""
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    out.sort(key=lambda r: r.get("seq", 0))
    _align(out)
    return out


_TRACE = ("part", "epart")


def _align(records: list[dict]) -> None:
    """Put part changes on the recorder's clock. The trace stamps system uptime
    (``ms``; sessions before it was recorded carry it in ``t``) and is written
    when drained, after the change: the record written next is never earlier
    than the change, so the smallest gap is the offset between the clocks."""
    head = next((r for r in records if r.get("type") == "header"), {})

    def raw(r):
        if r.get("ms") is not None:
            return r["ms"] / 1000
        # An old session: t is raw uptime when it is far from the header's clock.
        return r["t"] if abs(r.get("t", 0) - head.get("t", 0)) > 1000 else None

    off, nxt = None, None
    for r in reversed(records):
        if r.get("type") in _TRACE:
            x = raw(r)
            if x is not None and nxt is not None and (off is None or nxt - x < off):
                off = nxt - x
        elif "t" in r:
            nxt = r["t"]
    if off is None:
        return
    for r in records:
        if r.get("type") in _TRACE and raw(r) is not None:
            r["t"] = raw(r) + off


def button_key(name: str) -> str:
    """An input action ("Explo::PrimaryAbility", "BasicAttack", "Dash") and a
    button controller ("Primary Ability Controller", "Alt Primary Ability
    Controller") reduce to the same key, so an agent's press finds its button.
    A hero's two ultimates ("Ultimate Power 1 Controller", "... 2 ...") and an
    alt form's ("Alt Ultimate Power Controller 1") are on the one ultimate key."""
    k = re.sub(r"[^a-z0-9]", "", str(name).split("::")[-1].lower())
    k = re.sub(r"controller(\d*)$", r"\1", k).removeprefix("alt")
    return re.sub(r"^ultimatepower\d+$", "ultimate", k.replace("ability", ""))


def key_presses(records, controller: str) -> list[dict]:
    """The presses of `controller`'s key: {t, hold, by} from the recorder's
    `input` edges (a down, then the up of the same action and device). `by` is
    "agent" for a press the loader held (R.input.press, a plan), else "player".
    A press still down when the session ended has hold None."""
    want = button_key(controller)
    out, down = [], {}
    for r in records:
        if r.get("type") != "input" or button_key(r.get("action", "")) != want:
            continue
        dev = r.get("device")
        if r.get("down"):
            if dev not in down:
                down[dev] = {"t": r.get("t", 0.0), "hold": None, "by": r.get("by", "player")}
                out.append(down[dev])
        elif dev in down:
            p = down.pop(dev)
            p["hold"] = max(0.0, r.get("t", 0.0) - p["t"])
    return out


def _started(press: dict, on: list[tuple[float, float | None]]) -> bool:
    """Whether a key press started one of a state's `on` spans, or fell in one."""
    t0 = press["t"]
    t1 = t0 + (press["hold"] or 0.0) + REACT
    return any(t0 - 0.05 <= s <= t1 or (s < t0 and (e is None or e >= t0)) for s, e in on)


def props(records) -> set[str]:
    """Labels of the things hit that are not enemies (barrels, bottles): every
    hit on them says enemy = false."""
    seen: dict[str, bool] = {}
    for r in records:
        if r.get("type") == "hit" and r.get("target") and r.get("enemy") is not None:
            seen[r["target"]] = seen.get(r["target"], False) or bool(r["enemy"])
    return {t for t, enemy in seen.items() if not enemy}


def spans(records, name, *, kind="part", entity=None) -> list[tuple[float, float | None]]:
    """(on, off) times of a traced part; off is None while it was still on."""
    out, on = [], None
    for r in records:
        if r.get("type") != kind or r.get("name") != name:
            continue
        if entity is not None and r.get("entity") != entity:
            continue
        if r.get("on") and on is None:
            on = r["t"]
        elif not r.get("on") and on is not None:
            out.append((on, r["t"]))
            on = None
    if on is not None:
        out.append((on, None))
    return out


def _shoots(x: Look) -> bool:
    """A spawner whose entity is a shot, not a summon (hero_kit names those
    Hero_<id>_Summon<k>: a summon ends no projectile, and its despawn is not
    a missed shot)."""
    return x.kind == "spawn" and not re.search(r"_Summon\d+\.entity", x.template)


def has_pulses(records) -> bool:
    """Whether the recording loader queued one-frame parts (hit effects,
    sounds, events). Older loaders lost them, so a part missing there proves
    nothing."""
    head = next((r for r in records if r.get("type") == "header"), {})
    return bool(head.get("pulses"))


def _end(records) -> float:
    return max((r.get("t", 0.0) for r in records), default=0.0)


def _in(r, a, b) -> bool:
    return a <= r.get("t", -1e9) <= b


def _fmt(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".")


# --- checking each button -------------------------------------------------------

def report(buttons: list[Button], records: list[dict]) -> list[dict]:
    """One row per button: each check with a verdict (True, False, or None when
    nothing was built to check) and its evidence."""
    end_all = _end(records)
    hits = [r for r in records if r.get("type") == "hit"]
    mods = [r for r in records if r.get("type") == "event" and r.get("key")]
    eparts = [r for r in records if r.get("type") == "epart" and r.get("on")]
    stats = [r for r in records if r.get("type") == "stat"]
    all_presses = sorted(s for b in buttons for s, _ in spans(records, b.state))
    pulses = has_pulses(records)
    not_enemies = props(records)
    # Each projectile end belongs to the last press of a spawning button
    # before it, if that press was at most FLIGHT s ago.
    shots = sorted((s, b.controller) for b in buttons if any(_shoots(x) for x in b.looks)
                   for s, _e in spans(records, b.state))
    owner: dict[int, tuple[float, str]] = {}
    for i, r in enumerate(records):
        if r.get("type") == "event" and r.get("name") == "PROJECTILE_DESTROYED":
            last = [(s, c) for s, c in shots if s <= r.get("t", -1e9) <= s + FLIGHT]
            if last:
                owner[i] = last[-1]
    # Their hits: a projectile's damage borrows a type (often "attack"), so
    # without this a fired shot counts as the basic attack's hit. A hit of
    # the spawning button's own type stays the button's: one that swings and
    # fires a shot ending at point blank would lose its swing's hits.
    own = {b.controller: {h.kind for h in b.hits if h.kind} for b in buttons}
    shot_hits = {id(h) for h in hits for i, (_, c) in owner.items()
                 if abs(h.get("t", -1e9) - records[i]["t"]) <= LANDS
                 and h.get("damage") not in own[c]}
    # A piercing shot can hit before it ends. Rule out damage already
    # explained by a button of that type during its press or grace period.
    direct = [(s, (e if e is not None else end_all) + GRACE, own[b.controller])
              for b in buttons if own[b.controller] for s, e in spans(records, b.state)]
    unexplained = [h for h in hits if h.get("kind") == "dealt" and h.get("local_hero", True)
                   and id(h) not in shot_hits
                   and not any(h.get("damage") in kinds and _in(h, s, e) for s, e, kinds in direct)]
    rows = []
    for b in buttons:
        presses = spans(records, b.state)
        row = {"button": b.controller, "state": b.state, "presses": len(presses), "checks": []}
        rows.append(row)

        def add(check, ok, detail, row=row):
            row["checks"].append({"check": check, "ok": ok, "detail": detail})

        pressed = key_presses(records, b.controller)
        key = button_key(b.controller)
        # Another button on this key (the other ultimate, an Alt ability): a
        # press that started its state is not this button's. When only the other
        # one ever started, a press that started neither could have been meant
        # for either: this button gets no verdict, but the press is reported.
        others = [x for o in buttons if o is not b and button_key(o.controller) == key
                  for x in spans(records, o.state)]
        unclear = 0
        if others:
            pressed = [r for r in pressed
                       if _started(r, presses) or not _started(r, others)]
            if not presses:
                unclear, pressed = len(pressed), []
        if pressed:
            # The first link: did each press of the key start the button's
            # state? A press that did not points at cooldown, another state
            # holding the hero, or a binding, never at the effect.
            late = [r for r in pressed if not _started(r, presses)]
            agent = sum(r["by"] == "agent" for r in pressed)
            add("presses started its state", not late,
                f"{len(pressed) - len(late)} of {len(pressed)} press(es) started {b.state}"
                + (f" ({agent} by the agent)" if agent else "")
                + ("; not at " + ", ".join(f"{_fmt(r['t'])} s" for r in late[:6])
                   + (f" and {len(late) - 6} more" if len(late) > 6 else "")
                   + (": not unlocked yet, on cooldown, or another state held the hero"
                      if key == "ultimate" else
                      ": on cooldown, or another state held the hero") if late else ""))
        if not presses:
            if not pressed:
                add("pressed", None,
                    f"{unclear} press(es) of its key started neither this nor another button on it"
                    if unclear else "not pressed in this session")
            continue
        windows = [(s, (e if e is not None else end_all) + GRACE) for s, e in presses]

        def within(r, windows=windows):
            return any(_in(r, a, z) for a, z in windows)

        def dealt(kind):
            return [r for r in hits if r.get("kind") == "dealt" and r.get("damage") == kind
                    and r.get("local_hero", True) and within(r) and id(r) not in shot_hits]

        def damage_detail(mine):
            return (f"{len(mine)} hit(s), {_fmt(sum(r.get('amount', 0) for r in mine))} total, "
                    f"on {_targets(mine, not_enemies)}") if mine else "no hit of this type"

        # Damage records carry the button's type, not the hit: when several
        # hits share a type, the session cannot say which of them landed.
        # Their damage is checked once for the button, never per hit.
        sharing: dict[str, list[int]] = {}
        for i, h in enumerate(b.hits, 1):
            if h.kind:
                sharing.setdefault(h.kind, []).append(i)
        for kind, ids in sharing.items():
            if len(ids) > 1:
                mine = dealt(kind)
                landed = any(b.hits[i - 1].landed for i in ids)
                add(f"hits {', '.join(map(str, ids))} dealt {kind} damage",
                    bool(mine) if landed else None,
                    damage_detail(mine) + " (shared by these hits: not split per hit)")

        for i, h in enumerate(b.hits, 1):
            label = f"hit {i} ({h.event})"
            mine = dealt(h.kind) if h.kind else []
            shared = len(sharing.get(h.kind, ())) > 1
            # An event state is instant and never shows in the part trace: the
            # hit fired when its timer ran out (stayed on for its duration).
            fired = spans(records, h.event)
            by_damage = False
            if not fired and h.timer:
                fired = [(s, e) for s, e in spans(records, h.timer)
                         if e is not None and e - s >= (h.at or 0) - 0.1]
            elif not fired and h.at is None:
                fired, by_damage = [(r["t"], r["t"]) for r in mine], True
            built = [f"{k} {_fmt(v)}" for k, v in h.shows.items()]
            built += [key_name(s.key) for s in h.statuses]
            # A combo step (found by group, at None) fires on its own turn only.
            # A press cut short before the hit's time (another button, a
            # dash) never reaches it: only the ones that lasted count.
            lasted = [(x, y) for x, y in presses
                      if h.at is None or (y if y is not None else end_all) - x >= h.at - 0.1]
            cut = len(presses) - len(lasted)
            # Presses in which it fired, not every firing: a hit that lands on
            # three enemies fires three times in one press.
            got = sum(1 for x, y in lasted
                      if any(x <= s <= (y if y is not None else end_all) + GRACE
                             for s, _e in fired))
            need = len(lasted) if h.at is not None else min(1, len(lasted))
            ok = None if not lasted else got >= need
            if by_damage and shared:
                ok = None               # another hit of its type may have dealt it
            add(f"{label} fired", ok,
                f"{got} of {len(lasted)} press(es)"
                + (f" ({cut} cut short before {_fmt(h.at)} s)" if cut else "")
                + ("; seen only as damage its other hits share" if by_damage and shared else "")
                + f"; built: {', '.join(built) or 'damage only'}")
            if h.kind and not shared:
                add(f"{label} dealt {h.kind} damage", bool(mine) if h.landed else None,
                    damage_detail(mine))
            for k in ("stun", "stagger"):
                if k not in h.shows:
                    continue
                seen = [r for r in eparts if k in r.get("name", "").lower() and within(r)]
                names = sorted({f"{r.get('entity')}: {r['name']}" for r in seen})
                # Stagger fills a bar (an enemy's Stagger Max Points) over many
                # hits: a press that did not break it has not failed.
                add(f"{label} {k}s ({k} {_fmt(h.shows[k])})",
                    True if seen else (None if k == "stagger" else False),
                    ", ".join(names[:6]) if seen else
                    "no enemy broke its stagger bar in these presses (it fills over "
                    "hits; this proves nothing either way)" if k == "stagger" else
                    f"no enemy part named {k.title()} switched on "
                    "(were enemies hit? see the damage check)")
            for s in h.statuses:
                # ADD_MODIFIER often arrives with no dispatcher, so no entity:
                # count those too, but never one known to be the hero's.
                got = [r for r in mods if int(r["key"], 16) == s.key
                       and r.get("entity") != "hero" and within(r)]
                durs = sorted({_fmt(r["duration"]) for r in got if r.get("duration") is not None})
                add(f"{label} puts {key_name(s.key)} on the target"
                    + (f" for {_fmt(s.seconds)} s" if s.seconds else ""),
                    bool(got),
                    (f"{len(got)} time(s), duration {'/'.join(durs) or '?'} s, on "
                     f"{', '.join(sorted({r.get('entity') or 'unnamed' for r in got}))}")
                    if got else
                    f"no ADD_MODIFIER {key_name(s.key)} reached an enemy")
        for x in b.looks:
            ran = [s for s, _e in spans(records, x.part) if within({"t": s})]
            add(f"{x.kind} {x.part} started",
                True if ran else (False if pulses or x.kind == "shape" else None),
                f"{len(ran)} time(s) in {len(presses)} press(es)" + (
                    "" if ran else "; never started: the button's wiring does not reach it")
                if pulses or x.kind == "shape" or ran else
                "this session's loader records no one-frame parts (update the loader)")
        if any(_shoots(x) for x in b.looks):
            # A projectile's damage carries its own ability type (often
            # "attack"), so it is found by when it landed instead: a hit at
            # the moment a projectile of this button ended.
            ends = [(s, records[i]["t"]) for i, (s, c) in owner.items() if c == b.controller]
            landed = [h for h in hits if h.get("kind") == "dealt" and h.get("local_hero", True)
                      and id(h) in shot_hits
                      and any(abs(h.get("t", -1e9) - t) <= LANDS for _, t in ends)]
            if not landed and any(_in(h, s, t) for s, t in ends for h in unexplained):
                add("its projectiles hit", None,
                    f"{len(ends)} ended, earlier hits cannot be tied to the shot")
            else:
                add("its projectiles hit", bool(landed) if ends else None,
                    (f"{len(ends)} ended, {len(landed)} hit(s) "
                     f"{_fmt(sum(r.get('amount', 0) for r in landed))} total on "
                     f"{_targets(landed, not_enemies) if landed else 'nothing'}") if ends else
                    "no PROJECTILE_DESTROYED after a press "
                    "(nothing fired, or it spawns no projectile)")
        statuses = {s.key: key_name(s.key) for h in b.hits for s in h.statuses}
        dots = {k for k, name in statuses.items() if name in _DOT}
        unknown = sorted(set(statuses.values()) - _DOT - _NO_DOT)
        if dots:
            # Match each press to its own targets. Older records can omit a label.
            # A channel's ticks can all land before it is let go.
            later = []
            for start, e in presses:
                e = e if e is not None else end_all
                nxt = next((t for t in all_presses if t > e), e + AFTER)
                applied = [m for m in mods if m.get("name") == "ADD_MODIFIER"
                           and int(m["key"], 16) in dots and m.get("entity") != "hero"
                           and _in(m, start, min(nxt, e + GRACE))]
                named = [m for m in applied if m.get("entity")]
                later += [r for r in hits if r.get("kind") == "dealt" and r.get("local_hero", True)
                          and r.get("damage") not in KINDS and _in(r, start, min(nxt, e + AFTER))
                          and r.get("target") != "hero"
                          and any(m["t"] <= r["t"] and (not named or not r.get("target")
                                  or m["entity"] == r["target"]) for m in named or applied)]
            add("damage over time after it", bool(later),
                f"{len(later)} tick(s), {_fmt(sum(r.get('amount', 0) for r in later))} total"
                if later else "no matching damage tick in the press or the "
                f"{_fmt(AFTER)} s after")
        if unknown:
            check = "damage over time after it" + (" (unconfirmed statuses)" if dots else "")
            add(check, None, f"cannot confirm damage over time for {', '.join(unknown)}")
        for x in b.held:
            sp = spans(records, x.state)
            if not sp:
                add(f"held {x.state}", False,
                    f"never on; holds {', '.join(key_name(m.key) for m in x.modifiers)}")
                continue
            lasted = [(e if e is not None else end_all) - s for s, e in sp]
            short = [d for d in lasted if x.seconds and d < x.seconds - 0.5]
            add(f"held {x.state}" + (f" for {_fmt(x.seconds)} s" if x.seconds else ""),
                not short, "lasted " + ", ".join(f"{d:.1f} s" for d in lasted))
            moved = [r for r in stats if r.get("name") not in _NOT_A_BUFF
                     and any(_in(r, s, (e or end_all) + 0.6) for s, e in sp)]
            for m in x.modifiers:
                got = [r for r in mods if int(r["key"], 16) == m.key
                       and r.get("entity") in ("hero", None)
                       and any(_in(r, s - 0.2, (e or end_all) + 0.2) for s, e in sp)]
                # A while_active modifier need not cross the event bus: a stat
                # that moved while the state was on proves it as well.
                add(f"{key_name(m.key)} modifier reached the hero",
                    True if got else (None if moved else False),
                    f"{len(got)} ADD_MODIFIER(s)" if got else
                    "not seen on the event bus; see the stats below" if moved else
                    "no ADD_MODIFIER with this key while the state was on")
            add("stats while held", bool(moved) if x.modifiers else None,
                ", ".join(f"{r['name']} {r.get('was')} -> {r['value']}" for r in moved[:8])
                or "no stat changed")
    return rows


# --- the whole session ------------------------------------------------------------

def _targets(hits, not_enemies: set[str]) -> str:
    """"enemy 1, enemy 3 and 2 props" for the targets of `hits`."""
    who = sorted({r.get("target") or "?" for r in hits})
    foes = [w for w in who if w not in not_enemies]
    n = len(who) - len(foes)
    text = ", ".join(foes)
    if n:
        text += (" and " if text else "") + (f"{n} prop" + ("s" if n > 1 else ""))
    return text or "?"


def summary(records: list[dict]) -> list[str]:
    """What else happened: the session, enemies, damage by type, modifiers by
    key and entity, enemy parts that switched on, the recorder's notes."""
    out = []
    head = next((r for r in records if r.get("type") == "header"), {})
    mods = ", ".join(f"{m.get('id')} {m.get('version', '')}".strip() for m in head.get("mods", []))
    t0 = records[0].get("t", 0.0) if records else 0.0
    out.append(f"session {head.get('started', '?')}  hero {head.get('hero', '?')}  "
               f"{len(records)} record(s) over {_end(records) - t0:.0f} s")
    out.append(f"  game build {str(head.get('exe_sha256') or '?')[:12]}  mods: {mods or '?'}")
    by: dict = {}
    for r in records:
        by[r.get("type")] = by.get(r.get("type"), 0) + 1
    out.append("  records: " + ", ".join(f"{k} {v}" for k, v in sorted(by.items(), key=str)))
    not_enemies = props(records)

    def named(r):
        return f"{r['label']} {Path(str(r.get('name') or '?').replace(chr(92), '/')).name}"
    hit_things = [r for r in records if r.get("type") == "enemy"]
    enemies = [r for r in hit_things if r.get("label") not in not_enemies]
    things = [r for r in hit_things if r.get("label") in not_enemies]
    if enemies:
        out.append(f"  enemies: {len(enemies)}; " + ", ".join(named(r) for r in enemies[:8])
                   + (f", and {len(enemies) - 8} more" if len(enemies) > 8 else ""))
    if things:
        out.append(f"  props hit: {len(things)}; " + ", ".join(named(r) for r in things[:8])
                   + (f", and {len(things) - 8} more" if len(things) > 8 else ""))
    dmg: dict[tuple, list] = {}
    for r in records:
        if r.get("type") == "hit":
            key = (r.get("kind"), r.get("damage") or "other")
            dmg.setdefault(key, []).append(r)
    for (k, d), v in sorted(dmg.items(), key=str):
        on_props = [r for r in v if r.get("target") in not_enemies]
        out.append(f"  {k} {d}: {len(v)} hit(s), {_fmt(sum(r.get('amount', 0) for r in v))} total"
                   + (f" ({len(on_props)} on props)" if on_props else ""))
    inputs: dict[str, list[int]] = {}
    for r in records:
        if r.get("type") == "input" and r.get("down"):
            n = inputs.setdefault(str(r.get("action", "?")).split("::")[-1], [0, 0])
            n[0] += 1
            n[1] += r.get("by") == "agent"
    if inputs:
        out.append("  presses: " + ", ".join(
            f"{a} {n}x" + (f" ({g} by the agent)" if g else "") for a, (n, g) in inputs.items()))
    keys: dict[tuple, list] = {}
    for r in records:
        if r.get("type") == "event" and r.get("key"):
            keys.setdefault((r.get("entity") or "other", r["key"]), []).append(r)
    for (who, k), v in sorted(keys.items(), key=str):
        durs = sorted({_fmt(r["duration"]) for r in v if r.get("duration") is not None})
        out.append(f"  modifier {key_name(k)} on {who}: {len(v)}x, "
                   f"duration {'/'.join(durs) or '?'} s")
    on: dict = {}
    for r in records:
        if r.get("type") == "epart" and r.get("on"):
            on[r["name"]] = on.get(r["name"], 0) + 1
    if on:
        top = sorted(on.items(), key=lambda x: -x[1])
        out.append("  enemy parts switched on: " + ", ".join(f"{n} {c}x" for n, c in top[:8])
                   + (f", and {len(top) - 8} more" if len(top) > 8 else ""))
    for r in records:
        if r.get("type") == "note":
            out.append(f"  note: {r.get('text')}")
    return out


def render(rows: list[dict]) -> str:
    mark = {True: "PASS", False: "FAIL", None: "  - "}
    out = []
    for r in rows:
        out.append(f"{r['button']}  ({r['presses']} press(es))")
        out += [f"  {mark[c['ok']]}  {c['check']}: {c['detail']}" for c in r["checks"]]
    if any(c["ok"] and c["check"].split(" ")[0] in LOOKS.values() and
           c["check"].endswith(" started") for r in rows for c in r["checks"]):
        out += ["", LOOK_NOTE]
    return "\n".join(out)


def compare(before: list[dict], after: list[dict]) -> list[str]:
    """Each check of two reports side by side; a changed verdict is marked
    ++ (now passes), -- (no longer passes) or ~~ (other change)."""
    mark = {True: "PASS", False: "FAIL", None: "-"}
    old = {(r["button"], c["check"]): c for r in before for c in r["checks"]}
    new = {(r["button"], c["check"]): c for r in after for c in r["checks"]}
    out = []
    for key in dict.fromkeys([*old, *new]):
        a, b = old.get(key), new.get(key)
        va = mark[a["ok"]] if a else "absent"
        vb = mark[b["ok"]] if b else "absent"
        flag = "  " if va == vb else ("++" if vb == "PASS" else "--" if va == "PASS" else "~~")
        out.append(f"{flag} {va:>6} -> {vb:<6} {key[0]}: {key[1]}"
                   + (f"\n           now: {b['detail']}" if b and va != vb else ""))
    return out
