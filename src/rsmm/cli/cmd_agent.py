"""rsmm agent — drive a running game from the command line.

For coding agents checking a mod in game: grant items, set HP, end a chapter,
and see which of the hero's parts ran, without asking a person to play.

    rsmm agent on                       # after apply + install-loader; then launch
    rsmm agent call state               # hero, hp, level, run, open menus
    rsmm agent call give.by_name Some_Item
    rsmm agent trace "^Kit " --seconds 10
    rsmm agent call calls               # every call the channel accepts
    rsmm agent arena --health 500       # write the test-chapter mod into mods/
    rsmm agent look                     # screenshot the game window to a PNG
    rsmm agent off

`on` plants the rsmm-agent mod in <game>/mods/; its init.lua runs
R.agent.serve() (src/loader/lua/rsmm/agent.lua), which answers requests the CLI
appends to <game>/mods/_agent_in.jsonl. Only an allowlist of R.* calls is
reachable. `rsmm restore --all` and `apply` clear <game>/mods/, so run `on`
again after them.

`arena` writes the rsmm-test-arena mod into your mods folder (not the game's).
It turns chapter 1 into a test chapter: Dark Hills flattened, with no camps,
crystals or teleporters, only the start (always in the middle) and the boss
(in a far corner), a walled 80 m pen with range rings painted on the ground,
and a ten-hour day.
Rings of training dummies stand around the hero from the start of each run:
6 at 3 m, 6 at 8 m, 8 at 15 m. A dummy is a Day Scarecrow copy (scarecrows
stand still and never attack) with `--health` hit points, priced out of every
camp. `--no-map` writes only the dummy, for a normal Dark Hills run, where a
script spawns it (`spawn.named` or `spawn.ring` with DUMMY_ENTITY) or a key the
player binds in Settings > Controls. It is content, so `rsmm apply` installs
it, and `rsmm playtest` keeps it on beside the mod under test.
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

ARENA_ID = "rsmm-test-arena"
ARENA_MAP = "RSMM_Test_Arena"
DUMMY_ENTITY = "Enemies\\Scarecrows\\RSMM_Dummy.entity.ot"

#: The dummy rings the arena spawns around the hero once per run: metres out,
#: how many, and where the first one stands (degrees from the world +x axis).
#: Every swing direction meets the 3 m ring, so a button is checked without
#: aiming; the 8 m and 15 m rings are for shots and long reach.
ARENA_RINGS = ((3.0, 6, 0.0), (8.0, 6, 30.0), (15.0, 8, 0.0))

#: Dark Hills generation kinds the test chapter does not place (counts 0):
#: every kind but Start and Map_Boss. Ruin and Key ship at 0 already.
_ARENA_ZERO_KINDS = ("Teleporter", "Altar_Of_Heroes", "Thieves_Entrance", "Special",
                     "Key_Keeper", "Corpse_Master", "Camp", "Fountain",
                     "Wandering_Camp", "Crystal")
#: Its footprint groups: the fill pass puts nothing on a leftover spot.
_ARENA_GROUPS = ("3x3", "6x6", "40x40", "64x64")

#: Where the run starts: the middle of the map. Dark Hills has one Start slot
#: per difficulty scenario (40x40 slots 30, 32, 35 and 40, each allowing Start
#: through its scenario's override), so the start rolled among four corners.
#: All four move here, so whichever scenario rolls, the start tile is here.
ARENA_CENTER = (0.0, 0.0, 0.0)
_START_SLOTS = ("30", "32", "35", "40")
#: The boss tile's five 64x64 slots all move to one far corner: the boss
#: sleeps for the whole ten-hour day, out of the way.
_BOSS_SLOTS = ("25", "26", "27", "28", "29")
_BOSS_CORNER = (176.0, 0.0, 176.0)

#: The pen: invisible walls this far from the centre on each side (metres),
#: so a dash, a knockback or a stray press never leaves the dummies behind.
ARENA_HALF = 40.0
_WALL_HEIGHT = 8.0

#: Range marks: a thin coloured kerb under each dummy ring, a model of the
#: mod's own (`_ring_glb`) on the start tile. Paint did not show (2026-12-17):
#: on the chapter's ground it is under the start tile, and on the tile's own
#: colour layer it only darkens a dark ground texture.
_RING_COLOURS = ("#ff3030", "#ffd020", "#3080ff")
_RING_WIDTH = 0.3
_RING_LIFT = 0.06     # the kerb's top above the surface under it
#: Where the dummy rings stand: around the hero, who appears on the start
#: tile's first hero start marker (`Hero_Start_Pos_0`; tiles stand unrotated).
_HERO_START = (-1.97, -2.03)
#: The start dais (`Raven_Spawner`, under the teleporter at the tile's 0, 0):
#: its top above the ground, by metres from its middle (mesh maxima, 0.5 m).
_DAIS = ((0.0, 0.52), (4.0, 0.52), (4.5, 0.69), (5.0, 0.76), (5.5, 0.76),
         (6.0, 0.72), (6.5, 0.63), (7.0, 0.36), (7.5, 0.0))
_BORDER_COLOUR = "#303030"
_DAB = 1.5     # paint dab radius, metres: the chapter's ground colour has 2 m cells

#: The start tile, as the arena's own cleared copy (a `poi` with chapters = []
#: that the map draws instead of the shipped one). The shipped tile stands a
#: 40 x 40 m plaza mesh with ruins, walls and grass, and its run start (hero
#: start markers at 2.5 m, the dais, the Sandman) on a 2 m floor: an invisible
#: collision floor under the plaza plus its own terrain. The copy sinks
#: everything but what a run start needs and lays its whole ground at that 2 m
#: (`_START_GROUND`), so the drawn ground meets the floor the hero walks on.
#: Flattened to 0 m instead (2026-12-17), the ground was drawn 2 m below where
#: the hero and the dummies stood.
ARENA_START_POI = "Arena_Start"
_START_TILE = "Dark_Hills/40x40_Dark_Hills_Start_Update3"
_START_TILE_NAME = "40x40_Dark_Hills_Start_Update3"
#: Placements the cleared start keeps: the hero's spawn, the start's safe zone
#: and the Sandman (run flow; nothing in the arena needs him gone).
_START_KEEP = ("Teleporter_Start_Dark_Hills", "Starting_Safe_Zone", "NPC_Sandman")
_START_GROUND = 2.0

_ARENA_HEAD = """[mod]
id           = "rsmm-test-arena"
name         = "RSMM test arena"
version      = "0.2.0"
author       = "RSMM"
description  = "{description}"
license      = "MIT"
sdk_version  = ">=3.0,<4"
enabled      = true
tags         = ["tools"]
experimental = true
# Spawning beside the hero needs the hero's position.
loader_flags = ["RSMM_ENABLE_HERO_CAPTURE"]

# A Day Scarecrow copy: scarecrows already stand still and never attack
# (Skigim, #653). Power 1000 is more than any camp can pay, so camps never pick
# it. Its def loads on maps that list the Scarecrows tribe (Dark Hills).
[[content]]
kind  = "enemy"
id    = "RSMM_Dummy"
base  = "Day_Scarecrow"
tribe = "Scarecrows"
power = 1000

[content.ai.values]
"Raw Max Health" = {health:g}
"""

_ARENA_DESC_MAP = (
    "A test chapter for playtests. Chapter 1 becomes flat, empty Dark Hills "
    "ground with no camps, crystals or teleporters, only the start and the boss. "
    "Rings of training dummies stand around the hero, and the day lasts ten hours. "
    "Disable it to play the real Dark Hills.")
_ARENA_DESC_DUMMY = (
    "A training dummy for playtests: a scarecrow that stands still and never "
    "attacks, with its health set by `rsmm agent arena`. Camps never pick it; "
    "a script or a key spawns it.")

# Chapter 1 played on a blank copy of Dark Hills. Every generation slot stays
# (the empty chapter that removed them had no start and no hero, 2026-11-26);
# every kind but Start and Map_Boss places 0 and the fill pass places nothing.
_ARENA_MAP = """
# Chapter 1 becomes this test chapter: Dark Hills flattened at 0 m, its
# scenery, invisible walls and fixed camps sunk under the ground.
[[content]]
kind    = "map"
id      = "{map_id}"
base    = "Dark_Hills"
chapter = 0
blank   = {{ height = 0.0 }}
# The cleared start tile above instead of the shipped one.
pool    = {{ add = ["@{start_poi}"], remove = ["{start_tile}"] }}

# Only the start and the boss are placed. Every slot stays; the start's slots
# move to the middle and the boss's to a far corner.
{kinds}
[content.tilegen.fill]
{fill}
{slots}
{walls}
{rings}
{paint}"""

_ARENA_INIT = """-- Written by `rsmm agent arena`.
local R = require "rsmm"
local TAG = "[rsmm-test-arena]"
local DUMMY = "{entity}"

-- A key (unbound until you set it in Settings > Controls) drops one more
-- training dummy three metres from the hero.
local K = R.input.keybinds
local key, why = K.add{{ id = "SpawnDummy", label = "Spawn training dummy" }}
if key then
    K.on_press(key, function()
        local ok, err = R.spawn.named(DUMMY, {{ offset = {{ 3, 0, 0 }} }})
        if not ok then R.log(TAG, "spawn refused: " .. tostring(err)) end
    end)
else
    R.log(TAG, "no spawn key: " .. tostring(why))
end
{rings_block}"""

_ARENA_RINGS_LUA = """
-- Rings of dummies around the hero, once per run: metres out, how many, and
-- where the first stands. Every swing direction meets the first ring.
local RINGS = {{
{rings}
}}
-- The chapter timer: ten hours of day, so night and the boss never come.
-- It applies from the next chapter that loads, so it is set at load.
local TIMER = {{ start_day = true, day = 36000, night = 36000, half_cycles = 100 }}

local function long_day(why)
    if not R.daynight then return end
    local ok, err = R.daynight.set(TIMER)
    local said = ok and "ten-hour day" or ("NOT set: " .. tostring(err))
    R.log(TAG, "timer (" .. why .. "): " .. said)
end
R.on("ready", function() long_day("mod load") end)
R.on("run:end", function() long_day("run ended") end)

local placed, poll = false, nil
local function try_rings()
    if placed then return end
    if not (R.run.playing() and R.entity.hero()) then return end
    for _, ring in ipairs(RINGS) do
        local n, err = R.spawn.ring(DUMMY, ring)
        if not n then
            R.log(TAG, "rings not placed yet: " .. tostring(err))
            return
        end
    end
    placed = true
    if poll then R.schedule.cancel(poll); poll = nil end
    R.log(TAG, "dummy rings placed")
end
R.on("run:start", function()
    placed = false
    if poll then R.schedule.cancel(poll) end
    -- After the loading screen: the hero and the scene's spawner exist.
    poll = R.schedule.every(2, try_rings)
end)
R.on("run:end", function()
    if poll then R.schedule.cancel(poll); poll = nil end
end)
"""


# From the game's boot to a verdict, the route proven in game on 2026-12-11.
# The boot lands on the lobby (PlayPage) with the last hero picked. Menus are
# driven with the pad bindings: a keyboard press acts on whatever the mouse
# cursor is over, a pad press moves the focus and shows the pad prompts.
_ARENA_SCRIPT_HEAD = """# Run with --launch, from the folder that holds mods/:
#   rsmm playtest rsmm-test-arena --script mods/rsmm-test-arena/playtest.toml --launch --observe
# To test a hero mod instead, name it (the arena stays on):
#   rsmm playtest <hero-mod> --script mods/rsmm-test-arena/playtest.toml --launch --observe
# Then `rsmm observe report` checks each button against what the mod built.
# Boot to the lobby, press READY, wait for the dummies, press every button.
# The run starts with the last hero you picked.

[[step]]
until = {{ page = "PlayPage" }}
timeout = 300
nudge = "Validate"        # boot: skips the intro video, then the title's START
every = 3
name = "the lobby is up"

[[step]]
press = "Down"            # any pad press switches the menus to the pad
device = "pad"

[[step]]
wait = 1

# To test a hero, pick it first: a shipped hero or a mod's, by its herodef name.
# [[step]]
# hero = "Kintaro"

[[step]]
press = "ThirdAction"     # Y: READY
device = "pad"
name = "press READY"

[[step]]
until = {{ run = true, loading = false }}
timeout = 180
name = "the run has loaded"

[[step]]
wait = 2

[[step]]
clear = true              # then press through whatever else is in the way
name = "nothing blocks the hero"

[[step]]
call = "damage.enable"

[[step]]
call = "damage.reset"
"""

_ARENA_SCRIPT_SPAWN = """
[[step]]
call = "spawn.named"
args = ["{entity}", {{ offset = [2, 0, 0] }}]
name = "spawn the dummy"
"""

_ARENA_SCRIPT_MAP = """
[[step]]
wait = 4                  # the arena places its dummy rings every 2 s until it can
"""

_ARENA_SCRIPT_BUTTONS = """
# Every button, played by the game itself (R.plan): the presses keep their
# timing instead of waiting an agent round trip each. Cooldowns are reset
# before each one. `rsmm observe report` says what each press did.
[[step]]
name = "every button, played in game"
plan = [
  {{ press = "BasicAttack", hold = 1.5, device = "pad" }},
  {{ wait = 2 }},
  {{ mark = "power" }},
  {{ reset_cooldown = true }},
  {{ press = "PrimaryAbility", device = "pad" }},
  {{ wait = 2 }},
  {{ mark = "special" }},
  {{ reset_cooldown = true }},
  {{ press = "SecondaryAbility", device = "pad" }},
  {{ wait = 2 }},
  {{ mark = "defense" }},
  {{ reset_cooldown = true }},
  {{ press = "DefensiveAbility", device = "pad" }},
  {{ wait = 2 }},
]

# The game's own total for this hero (the end-of-run figure), not R.damage's
# meter: under --observe the recorder's Lua state owns the damage hooks, and
# the agent's meter, in another state, then counts nothing.
[[step]]
expect = "damage.engine_totals"
field = "dealt"
above = 0
name = "the dummies took damage"

[[step]]
expect = "hp.get"
above = 0
name = "the hero is alive"

[[step]]
call = "hero.position"
name = "where the hero stands (the test chapter starts it near 0, 0)"
"""


def _toml_pos(p) -> str:
    return "[" + ", ".join(f"{v:g}" for v in p) + "]"


def _arena_slots() -> str:
    out = []
    for sid in _START_SLOTS:
        out.append(f'[content.tilegen.slots."{sid}"]\nmove = {_toml_pos(ARENA_CENTER)}\n')
    for sid in _BOSS_SLOTS:
        out.append(f'[content.tilegen.slots."{sid}"]\nmove = {_toml_pos(_BOSS_CORNER)}\n')
    return "\n".join(out)


def _arena_walls() -> str:
    """Four invisible walls, one per side of the pen."""
    cx, _, cz = ARENA_CENTER
    h, long_side = ARENA_HALF, 2 * ARENA_HALF + 2
    sides = (((cx + h, 0, cz), (2, _WALL_HEIGHT, long_side)),
             ((cx - h, 0, cz), (2, _WALL_HEIGHT, long_side)),
             ((cx, 0, cz + h), (long_side, _WALL_HEIGHT, 2)),
             ((cx, 0, cz - h), (long_side, _WALL_HEIGHT, 2)))
    out = ["# The pen: invisible walls on each side."]
    for pos, size in sides:
        out.append('[[content.objects]]\nname = "Arena wall"\ncollider = true\n'
                   f'pos = {_toml_pos(pos)}\n'
                   f'collision = [{{ kind = "wall", at = [0, {_WALL_HEIGHT / 2 - 1:g}, 0], '
                   f'size = {_toml_pos(size)} }}]\n')
    return "\n".join(out)


def _dab(x: float, z: float, colour: str) -> str:
    return ('[[content.terrain]]\nop = "tint"\nlayer = "Base Terrain Vertex Color"\n'
            f'x = {x:.2f}\nz = {z:.2f}\nradius = {_DAB:g}\namount = 1.0\n'
            f'color = "{colour}"\nfalloff = "smooth"\n')


def _arena_start() -> str:
    """The cleared start tile: a poi this mod's map draws instead of the shipped one."""
    keep = ", ".join(f'"{k}"' for k in _START_KEEP)
    out = [
        "# The start tile, cleared: the map below draws this copy instead of the",
        "# shipped one, its ground laid at the 2 m floor the run start stands on.",
        '[[content]]',
        'kind      = "poi"',
        f'id        = "{ARENA_START_POI}"',
        f'base      = "{_START_TILE}"',
        'chapters  = []           # only this mod\'s map draws it',
        'own_level = true',
        f'clear     = {{ keep = [{keep}], walls = true }}',
        "terrain = [",
        f'  {{ op = "set", layer = "Terrain Height", x = 0, z = 0, radius = 30, '
        f'amount = {_START_GROUND:g}, falloff = "constant" }},',
        '  { op = "set", layer = "Grass Meshes", x = 0, z = 0, radius = 30, '
        'amount = 0.0, falloff = "constant" },',
    ]
    out.append("]")
    return "\n".join(out) + "\n"


def _ring_art(r: float) -> str:
    return f"art/ring_{r:g}m"


def _dais(d: float) -> float:
    """The start dais's top above the ground, `d` metres from its middle."""
    for (d0, h0), (d1, h1) in zip(_DAIS, _DAIS[1:], strict=False):
        if d <= d1:
            return h0 + (h1 - h0) * max(0.0, d - d0) / (d1 - d0)
    return 0.0


def _ring_glb(radius: float, width: float = _RING_WIDTH, segments: int = 120) -> bytes:
    """A kerb `width` metres wide round `_HERO_START`, its middle `radius` out,
    in coordinates relative to that point. Its top follows the start tile's
    ground and the dais `_RING_LIFT` above them; its sides reach below the
    ground, so it never floats where the surface steps."""
    import math

    from rsmm.engine import gltf

    cx, cz = _HERO_START
    r_in, r_out = radius - width / 2, radius + width / 2
    pos: list[tuple[float, float, float]] = []
    nrm: list[tuple[float, float, float]] = []
    idx: list[int] = []

    def top(x: float, z: float) -> float:
        return _START_GROUND + _dais(math.hypot(cx + x, cz + z)) + _RING_LIFT

    def strip(ra: float, rb: float, a_up: bool, b_up: bool, normal) -> None:
        """A quad strip round the circle, from radius `ra` to `rb`; an `up`
        edge is on the top, the other below the ground."""
        base = len(pos)
        for i in range(segments + 1):
            t = 2 * math.pi * i / segments
            c, s = math.cos(t), math.sin(t)
            for rr, up in ((ra, a_up), (rb, b_up)):
                x, z = rr * c, rr * s
                pos.append((x, top(x, z) if up else _START_GROUND - 0.2, z))
                nrm.append(normal(c, s))
        for i in range(segments):
            k = base + 2 * i
            idx.extend((k, k + 2, k + 1, k + 1, k + 2, k + 3))

    strip(r_in, r_out, True, True, lambda c, s: (0.0, 1.0, 0.0))
    strip(r_out, r_out, True, False, lambda c, s: (c, 0.0, s))
    strip(r_in, r_in, False, True, lambda c, s: (-c, 0.0, -s))
    b = gltf.GlbBuilder()
    pi, ni = b.add_positions(pos), b.add_vec3(nrm)
    ui = b.add_vec2([(0.5, 0.5)] * len(pos))      # one colour: every vertex mid-texture
    ii = b.add_indices(idx)
    m = b.add_mesh(gltf.Mesh(name="ring", primitives=[gltf.Primitive(
        attributes={"POSITION": pi, "NORMAL": ni, "TEXCOORD_0": ui}, indices=ii)]))
    b.add_node(gltf.Node(name="ring", mesh=m), is_root=True)
    return b.build_glb()


def _ring_png(colour: str) -> bytes:
    from rsmm.engine import image as IMG

    rgb = bytes.fromhex(colour.lstrip("#"))
    return IMG.encode_png(8, 8, (rgb + b"\xff") * 64)


def _arena_rings() -> str:
    """One kerb per dummy ring, round the hero's start, walked through (no collision)."""
    out = ["# Range marks: a coloured ring under each dummy ring, walked through."]
    for r, _, _ in ARENA_RINGS:
        art = _ring_art(r)
        out.append(f'[[content.objects]]\nname = "Range ring {r:g} m"\n'
                   f'model = "{art}.glb"\ntexture = "{art}.png"\n'
                   f'pos = {_toml_pos((_HERO_START[0], 0.0, _HERO_START[1]))}\n')
    return "\n".join(out)


def _arena_paint() -> str:
    """The pen's edge, as paint dabs on the chapter's ground. (The range rings
    are on the start tile's own ground: `_arena_start`.)"""
    cx, _, cz = ARENA_CENTER
    out = ["# The pen's edge, painted on the chapter's ground."]
    edge = ARENA_HALF - 1.5
    steps = round(2 * edge / 2)                   # a dab every 2 m
    for i in range(steps):
        t = -edge + 2 * edge * i / steps
        for x, z in ((t, -edge), (edge, t), (-t, edge), (-edge, -t)):
            out.append(_dab(cx + x, cz + z, _BORDER_COLOUR))
    return "\n".join(out)


def _arena_map() -> str:
    kinds = "".join(f'[content.tilegen.kinds."{k}"]\ncount = 0\n\n' for k in _ARENA_ZERO_KINDS)
    fill = "".join(f'"{g}" = []\n' for g in _ARENA_GROUPS)
    return _arena_start() + _ARENA_MAP.format(
        map_id=ARENA_MAP, kinds=kinds, fill=fill, slots=_arena_slots(),
        walls=_arena_walls(), rings=_arena_rings(),
        paint=_arena_paint(), start_poi=ARENA_START_POI, start_tile=_START_TILE_NAME)


def write_arena(mods_dir: Path, health: float, test_map: bool = True) -> Path:
    """Write the rsmm-test-arena mod: the training dummy and, with `test_map`,
    the test chapter that replaces chapter 1 and the rings that fill it."""
    dst = mods_dir / ARENA_ID
    dst.mkdir(parents=True, exist_ok=True)
    desc = _ARENA_DESC_MAP if test_map else _ARENA_DESC_DUMMY
    manifest = _ARENA_HEAD.format(description=desc, health=health)
    if test_map:
        manifest += _arena_map()
    (dst / "manifest.toml").write_text(manifest, encoding="utf-8")
    entity = DUMMY_ENTITY.replace("\\", "\\\\")
    rings = ""
    if test_map:
        rows = ",\n".join(f"    {{ radius = {r:g}, count = {n}, start_deg = {a:g} }}"
                          for r, n, a in ARENA_RINGS)
        art = dst / "art"
        art.mkdir(exist_ok=True)
        for (r, _, _), colour in zip(ARENA_RINGS, _RING_COLOURS, strict=True):
            (dst / f"{_ring_art(r)}.glb").write_bytes(_ring_glb(r))
            (dst / f"{_ring_art(r)}.png").write_bytes(_ring_png(colour))
        rings = _ARENA_RINGS_LUA.format(rings=rows)
    (dst / "init.lua").write_text(_ARENA_INIT.format(entity=entity, rings_block=rings),
                                  encoding="utf-8")
    script = (_ARENA_SCRIPT_HEAD.format()
              + (_ARENA_SCRIPT_MAP if test_map else _ARENA_SCRIPT_SPAWN.format(entity=entity))
              + _ARENA_SCRIPT_BUTTONS.format())
    (dst / "playtest.toml").write_text(script, encoding="utf-8")
    return dst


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
    lk = sub.add_parser("look", help="screenshot the game window to a PNG and print its path")
    lk.add_argument("out", nargs="?", type=Path, help="where to write it (default: a temp file)")
    lk.add_argument("--half", action="store_true", help="half size (Linux)")
    ar = sub.add_parser("arena", help="write the test-chapter mod into your mods folder")
    ar.add_argument("--health", type=float, default=1000.0,
                    help="the dummy's hit points (default 1000)")
    ar.add_argument("--no-map", action="store_true",
                    help="only the dummy: chapter 1 stays the real Dark Hills")
    a = ap.parse_args(argv if argv is not None else sys.argv[1:])
    if a.cmd == "look":
        import tempfile

        from rsmm.cli.agent_look import LookError, look
        try:
            print(look(a.out or Path(tempfile.gettempdir()) / "rsmm-look.png", a.half))
        except LookError as e:
            print(f"rsmm agent look: {e}", file=sys.stderr)
            return 1
        return 0
    if a.cmd == "arena":
        if not a.health > 0:
            ap.error("--health must be above 0")
        from rsmm.engine import paths as P
        dst = write_arena(P.mods_dir(), a.health, test_map=not a.no_map)
        print(f"wrote {dst}; `rsmm apply` installs it. A whole check, boot to verdict:\n"
              f"  rsmm playtest {ARENA_ID} --script {dst / 'playtest.toml'} --launch --observe\n"
              f"  rsmm observe report")
        if a.no_map:
            print(f"In a Dark Hills run, bind Spawn training dummy in Settings > Controls, or:\n"
                  f"  rsmm agent call spawn.named '{DUMMY_ENTITY}' '{{\"offset\": [3, 0, 0]}}'")
        else:
            print("While it is enabled, chapter 1 of every run is the test chapter.")
        return 0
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
        try:
            time.sleep(a.seconds)
            evs = call(game, "trace.events", [], a.timeout)
        finally:
            # Every exit stops it, Ctrl+C included: a trace left on logs every
            # change for the rest of the session.
            try:
                call(game, "trace.stop", [], a.timeout)
            except TimeoutError:
                pass
    except TimeoutError as e:
        print(f"rsmm agent: {e}", file=sys.stderr)
        return 3
    if a.json or not evs.get("ok"):
        return _print(evs, a.json)
    for e in evs.get("result") or []:
        print(f"{e['t']:8.3f}  {'on ' if e['on'] else 'off'}  {e['name']}")
    return 0
