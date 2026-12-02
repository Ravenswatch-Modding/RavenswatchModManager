---
title: Map editor
description: The native map editor for building new chapters and placing your own models.
---

The map editor is a desktop app (`apps/map-editor`, Rust + wgpu) for making
**new chapters** and editing the map of an existing one. It reads the game
through the `rsmm` CLI (`rsmm editor --stdio`) and saves ordinary mods: a
`map` content block, plus `scenery` edits and your art in `art/`.

:::caution[Test builds]
The editor is new. Test builds come from the **Map editor** workflow on
GitHub Actions (artifact `rsmm-map-editor-Windows` or `-Linux`). There is no
release download yet.
:::

## Running it

- **Test build:** unzip and run `rsmm-map-editor`. The `rsmm` next to it is
  the CLI it reads the game through. Ravenswatch must be installed, or set
  `RSMM_GAME_DIR`.
- **Updates:** a packaged editor checks for a newer build when it starts, and
  on **Help > Check for updates**. An **Update** button then appears in the
  menu bar. It downloads the signed build, swaps the files, and **Restart**
  runs it. A build from a clone never updates itself.
- **From a clone:** `cd apps/map-editor && cargo run --release`. It finds the
  repository's `./rsmm` on its own. `--rsmm <path>` or `RSMM_BIN` picks
  another CLI.

## Making a chapter

1. **File › New chapter…** gives you flat ground with no scenery and one
   start and one boss spot, using the sky, light and enemies of the world
   you pick. **Keep the run's tiles** leaves the shipped chapter's camps,
   crystals, shrines and so on rolling on its spots instead. **Edge walls**
   (on by default) puts invisible walls round the ground, since the
   chapter's own walls are removed. **File › New map from a chapter…**
   (Ctrl+N) copies a shipped chapter instead.
2. Shape the ground with the **Terrain** tab's brushes. The Layer brush
   makes the 4 m terraces the shipped chapters use. Each ground layer has a
   **tiling** slider (repeats per metre; smaller = bigger, less repetitive
   ground), saved with the map. The **Water** brush sets a water surface at
   a level (Ctrl dries it); water shows wherever that level is above the
   ground, so dig a hollow and fill it. It works on blank chapters too.
3. Drag props from **Project › Game** into the scene, or **Import…** your own
   `.glb` (and a `.png` with the same name for its texture). Imported models
   are solid by default. **Inspector › Collision** sets the box.
4. **Create › Enemy camp** places one of the chapter's camps (the
   `Wandering` ones roam on their own; the game has no route points for
   them). In the Inspector, **Own spawn settings** sets the camp's difficulty
   (Very easy … Very hard) and power (min / max: how big a group it rolls).
   Which monsters come is the map's tribe.
5. **Create › Invisible wall** and **Walkable floor** place boxes that block
   or carry heroes, with nothing drawn in game. A new chapter has no walls of
   its own, so wall off its edges. Tilt a floor for a ramp. These only work on
   a map of your own (New chapter / New map from chapter).
6. The **Terrain** tab's **Block** brush paints ground nobody can enter
   (Ctrl clears it). It saves as invisible walls. **View › Walkability** shows
   blocked ground in red and every wall and walkable box.
7. **Inspector › Collision** lists a model's or a collider's boxes: Wall or
   Ground, size, centre and rotation, in the object's own space. Walls draw
   orange, ground green.
8. Place spots in the **Spots** tab: what the run can put where.
9. **Check** builds the mod without saving, and **Save** (Ctrl+S) writes it
   to your mods folder. Then apply it in RSMM as usual.
10. **Play** (F5, also in File and the Save panel) saves, enables the mod
    and starts Ravenswatch through `rsmm run`. That applies every enabled
    mod, and puts the game files back when the game closes.

## Moving things

| Do | How |
|---|---|
| Look around / fly | Hold right mouse, move; add WASD, Q / E. Flying is slower when you are zoomed in |
| Orbit, pan, zoom | Alt + left drag, middle drag, wheel (zooms toward the pointer) |
| Pick what is behind | Click the same spot again for the next object behind; Alt + right-click lists everything under the pointer |
| Game camera | Numpad 0 or View › Game camera: the in-run camera, with the 16:9 screen a player sees. Orbit or zoom to leave it |
| Split view | Ctrl+2 or View › Split view: a live top view beside the Scene. Click it to look there, wheel to zoom it |
| Display | View › Display: Lit, Unshaded, Lighting only, Normals, Wireframe (where the GPU can draw lines) |
| Move / rotate / scale tool | W / E / T, then drag an arrow, ring or handle |
| Move along a plane | Drag a coloured square between two arrows |
| Uniform scale | Drag the centre cube |
| Blender-style keys | G / R / S, then X / Y / Z to lock an axis (Shift = a plane), type a number, Enter |
| Snap | Ctrl while dragging. View sets the move, rotate and scale steps (1 m, 15°, 0.1× to start) |
| World / Local axes | The axes button by the gizmo tools: Local moves and rotates along the object's own axes (scale always does) |
| Snap to surfaces | Toolbar: a dragged object lands on whatever is under the pointer (a roof, a rock, the ground) |
| Snap to objects | Toolbar (on by default): box edges and centres line up with nearby objects, shown by blue guides |
| Repeat in a row | Object › Array…: copies, step, turn per copy (fences, walls, paths) |
| Edit many at once | With several selected, the Inspector's Turn and Size change them all (each about its own origin) |
| Paint props | Right-click a prop in Project › Scatter paint: drag to scatter copies with a spacing, random turn and size; Ctrl + drag erases them; [ / ] resize the brush |
| Along a path | Right-click a prop › Place along a path: click points, Enter places copies every few metres, turned along the curve; Backspace removes a point |
| On a grid | Right-click a prop › Paint on a grid: drag fills cells (one piece each), R turns the next piece, Ctrl + drag empties cells |
| Replace | Select objects, right-click a prop › Replace selected with this: same place, turn and size |
| Lights | Create › Light: the chapter's lanterns and the plain point light. Inspector › Light sets a copy's radius and intensity (its colour stays the game's). View › Prop lights previews the 16 nearest |
| Prefabs | Select objects, Object › Save as prefab…; place it from Create › Prefab on any map (models of another mod are skipped). Placements stay linked: change one, select it and use Object › Update prefab from selection, and every other placement is rebuilt where it stands |
| Undo history | The History tab under the Scene names every step; click one to go back (or forward) to it |
| Measure | Toolbar ruler: click two points for the distance, flat distance and height difference; Esc ends |
| Frame selection / whole map | F / Home |
| Every command | F3 or Ctrl+P. F1 lists the shortcuts |

An arrow that points straight at you fades and can't be grabbed. Turn the
camera to use it. Objects you add rotate and scale on every axis. Objects in a
tile tab only turn about Y and scale evenly, because a tile's `places` store
only that.

## What gets saved

- Your objects go in the `map` kind's `objects`, each with `pos`, `yaw` or
  `quat`, and `scale` (one number or `[x, y, z]`). A collider is
  `collider = true` with its `collision` boxes.
- Moves and removals of the base chapter's own objects go to the clone's
  copy of its levels. The shipped chapter is never edited.
- Art you imported is copied into `mods/<id>/art/`. Saving a model or
  texture again in Blender reloads it in the editor within a second.
- An object placed from a prefab also saves `prefab = { name, instance }`,
  so its placement stays linked. The game never sees it.

The editor autosaves to `~/.config/rsmm-map-editor` and offers to recover
after a crash.

## Tiles

The **Tiles** tab opens one of the chapter's tiles in a tab of its own.
Objects you add there appear in every spawn of that tile; moving, turning,
resizing or removing the tile's own objects saves an own copy of it. Both
take any rotation and per-axis scale. **Empty this tile** starts a tile from
scratch: everything but its enemies, camp reward, terrain shapes and reward
pedestal is removed, and it keeps the size, kind and ground of the tile you
opened.

## Driving it from a script or an agent

Everything the window does goes through `rsmm editor` routes, so a script or
an AI agent can do the same work without clicking.

- **Find out what it can do:** `rsmm editor --call GET /routes` lists every
  route with what it is for.
- **Ask or save:** `rsmm editor --call METHOD ROUTE [BODY]` answers one request
  and exits, with the window's own routes and checks. `BODY` is JSON, `@file`
  or `-` for stdin. The exit code is 0 when the request worked.

  ```sh
  ./rsmm editor --call GET /map/api/state                      # chapters and saved editor mods
  ./rsmm editor --call GET /map/api/catalog                    # every tile: biome, size, flags
  ./rsmm editor --call GET "/map/api/recipe?chapter=DarkHills" # a chapter's slots, kinds, fill
  ./rsmm editor --call GET "/map/api/mod?id=my-map"            # what a saved mod holds
  ./rsmm editor --call POST /map/api/check @save.json          # what a save would change
  ./rsmm editor --call POST /map/api/save @save.json           # write mods/<mod_id>/manifest.toml
  ```

  A save body is `{chapter, mod_id, name, edits, map}`: `edits` is the recipe
  (`kinds`, `fill`, `remove_slots`, `add_slots`, ...), `map` is
  `{id, play, blank, place, objects, terrain, ...}` as the `map` kind takes it.
  The save is refused if the map does not cook, so nothing broken is written.
- **Change a saved mod a little:** `POST /map/api/edit` takes
  `{id, ops, check}`. Each op is `{op: "set" | "add" | "remove", path, value}`,
  and `path` walks the document `/map/api/mod` returns
  (`map/objects/3/pos`, `edits/kinds/Camp/count`, `map/place/new4`). With
  `check: true` it only reports what would change.
- **Check what it builds into:** `GET /map/api/report?id=<mod>` builds the mod
  the way `rsmm apply` does and reads it back: the objects still standing on
  the map, the ground's height range, every slot and the tile pinned to it,
  and warnings about what generation could still add (a kind with a count, a
  fill, a tile pinned twice, a tile that asks for more tiles, another mod on
  the same chapter).
- **Look at the result:** `rsmm-map-editor --mod <id> --snapshot out.png` opens
  a saved mod, draws its pinned tiles on their slots, writes the 3D view to a
  PNG and quits. `--view x,z,distance` aims the camera. `--ui-snapshot out.png`
  captures the whole window, panels included, and `--ui-click x,y`
  (repeatable) clicks before it.
- **Check it in the game:** `rsmm playtest <mod>` installs the mod with a small
  probe that logs every tile map generation places, then waits for you to
  reach the chapter and reports which pinned tiles were placed, how often, and
  what else was. `--launch` starts the game, `--json` prints JSON, and it
  exits 0 only when every pinned tile was placed exactly once. Turn the probe
  off after with `rsmm disable rsmm-playtest-probe`.
- **Pins and the tiles they pull in:** a pinned tile keeps its own links. A
  pinned Start still asks for a Story tile, and a pig house asks for 15
  material tiles, and the generator piles them onto the map. Set
  `place_links = "underground"` on the map to keep only the off-map rooms an
  entrance needs, or `"none"` to drop every link. Never pin an underground
  room itself: its entrance brings it in off-map. `/map/api/report` warns when
  the entrances ask for more rooms than the map has off-map slots.

Several map mods can be enabled together: `rsmm apply` merges the chapter list,
so each chapter plays its own map. Two mods on the same chapter: the later one
wins.
