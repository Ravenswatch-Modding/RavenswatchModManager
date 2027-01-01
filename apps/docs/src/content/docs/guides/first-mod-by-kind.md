---
title: First mod, by kind
description: A minimal, working manifest for every content kind — what it changes, how to prove it in game, and the one trap that bites first.
---

Fifteen content kinds ship with the SDK, and every one of them starts the same
way: a folder under `mods/`, a `manifest.toml`, `rsmm apply`. What changes per
kind is the handful of fields in the `[[content]]` block — and the way you
prove the change actually landed.

This page is one starting mod per kind. Each snippet is a **complete**
`manifest.toml`: copy it into `mods/<id>/manifest.toml`, adjust the ids, apply.

:::note[Before the first one]
Read [Your first mod](/getting-started/first-mod/) for the scaffold, and
[Content kinds & confidence](/reference/sdk-api/kinds/) for which kinds are
proven in-game. A kind rated below `confirmed` needs `experimental = true` in
`[mod]` — the snippets below already carry it where it is required.
:::

## The loop, every time

```sh
./rsmm new MyMod          # scaffold mods/MyMod/
./rsmm lint MyMod         # manifest, asset paths, confidence gate
./rsmm restore --all      # back to vanilla first — restore wipes the loader
./rsmm apply              # install this mod's files
./rsmm install-loader     # re-plant the loader (apply does not)
./rsmm run                # launch through Steam
```

`restore --all` before every `apply` is not superstition: it is how you avoid
testing a mod on top of the last one's leftovers, and it is the uninstall path
you should expect to work at the end.

---

## `item` — a new magical object

**What the player sees.** A brand-new item in the compendium that drops, is
offered by chests, and works.

**Or build it on a page.** The **Items** tab of `rsmm editor`, or the
[web editor](/guides/web-editor/), writes this block from a picked base item.

```toml
[mod]
id          = "SwiftAttacks"
name        = "Swift Attacks"
version     = "0.1.0"
author      = "you"
description = "A faster cousin of the Ace card."

[[content]]
kind  = "item"
id    = "Swift_Attacks"      # SAME BYTE LENGTH as base (13) — see the trap
base  = "Damage_Attack"
name  = "Swift Attacks"
description = "Attack speed, and nothing else."
value_patches = [["Attack Speed Value", 0.15, 0.30]]
```

**Prove it.** Start a run, open the compendium — the item is listed. Then take
it from a chest and watch the value you patched.

**Trap.** The clone pipeline is length-preserving: `id` must match `base` in
byte length. Browse bases with `./rsmm items list`, and a base's editable
value labels with `./rsmm items show <base>` — a label marked `shadowed`
accepts the edit and changes nothing in game.

**Change the shipped item instead.** `mode = "replace"` takes the same fields
but edits the base itself rather than adding a copy beside it: no new id, the
base keeps its rarity, and `name`/`description` rewrite the text the item
already shows. The shipped file is backed up and comes back when the mod is
turned off. The editor's **Replace this item** / **Make a copy** switch picks
between the two.

```toml
[[content]]
kind          = "item"
id            = "Damage_Attack"
mode          = "replace"
base          = "Damage_Attack"
value_patches = [["Attack Speed Value", 0.15, 0.30]]
```

**Also does the opposite.** `mode = "ban"` with `items = [...]` removes vanilla
items from the catalog instead — the multiplayer-correct way to disable one.

---

## `talent` — retune a talent

**What the player sees.** The same talent card, different numbers.

**Or build it on a page.** The **Talents** tab of `rsmm editor`, or the
[web editor](/guides/web-editor/), lists every value a hero has and writes this
block (and `skill` blocks for renamed cards).

```toml
[mod]
id          = "JulietBuff"
name        = "Juliet Talent Buff"
version     = "0.1.0"
author      = "you"
description = "Juliet's dash shield lasts longer."

[[content]]
kind = "talent"
id   = "dash_shield_duration"
hero = "Juliet"
file = "Hero_Juliet.entity"
value_patches = [
  { label = "Skill Dash Shield Duration", old = 6.0, new = 9.0 },
]
```

**Prove it.** Take the talent in a run and read the card: the number moves.

**Trap.** A label can exist in several of a hero's entity files, and some values
are *shadowed* by an override node — the writer handles both, but you have to
name the label exactly, and `old` must match the shipped number or the apply
stops. Find labels, their files and their numbers with
`./rsmm talents Juliet --grep shield`, and see the
[talent tutorial](/guides/talent-tutorial/) for the card-text placeholders.

---

## `ability` — change a shipped hero's abilities in place

**What the player sees.** The same hero, an ability that behaves differently:
a number changed (a hit's stagger, a cooldown, a damage multiplier) or a link
rewired. No second hero is added, so the change applies to every run with that
hero, and `rsmm restore` puts the originals back.

**Or build it on a page.** The **Abilities** tab of `rsmm editor`, or the
[web editor](/guides/web-editor/): set a number, pick "Change the original
hero", and *Save to mod* writes this block. Choose "Make a separate custom
hero" there when you want a copy (`kind = "hero"`) instead, or an ability copied
with `clone`.

```toml
[mod]
id           = "BeowulfFireballNerf"
name         = "Beowulf Fireball Nerf"
version      = "0.1.0"
author       = "you"
description  = "Beowulf's Fireball staggers less."
experimental = true

[[content]]
kind = "ability"
id   = "BeowulfAbilities"
hero = "Beowulf"

[[content.abilities]]
set    = "Stagger Power Selector.entries[0][1]"
value  = 25
entity = "Hero_Beowulf_Ultimate_2_Fireball"
```

**Prove it.** Use the ability in a run and look at the effect: here the fireball
hits stagger enemies less than the 50 it ships with.

**Trap.** A hit's numbers often live in another file of the hero (the fireball's
stagger is in its own projectile file, hence `entity`), and a selector's number
is addressed as `Part.entries[i][j]`, not `Part.value`. The editor's search
lists matches in every file of a hero. `clone` steps are refused here: copying
an ability adds parts that only a custom hero builds. The kind is experimental
until the steps are proven in game.

**Bone physics.** The same steps make a bone swing on its own (hair, cloth, a
tail) or stop swinging. `add_physics` puts a body on a bone, hung from
`parent` by a spring; `set_physics` retunes a body the hero already has;
`remove_physics` hands a bone back to the animation. `preset` is `hair`,
`cloth`, `tail`, `ornament` or `stiff` (by default it is picked from the
bone's name), and `values` overrides its numbers: `shape` (`box`, `sphere`,
`cylinder`, `capsule`), `radius`, `length`, `depth` in metres, `mass`,
`damping`, `friction`, `swing` and `twist` in degrees, `stiffness`,
`spring_damping`, and `link` (the bone's place down the chain, which softens
it). The bone must exist in the hero's skeleton. None of this has been seen in
game yet.

```toml
[[content.abilities]]
add_physics = "DEF.Hair01"
parent      = "DEF.Head"
preset      = "hair"
values      = { stiffness = 5.0, swing = 40.0 }

[[content.abilities]]
remove_physics = "DEF.PHY.HatF"
```

**Effects.** `set_effect` changes the look an effect part plays; `add_effect`
copies an effect part of the same file (same bone, same offset) under a new
name, gives it a look and starts it from an animatic at `start` seconds. The
look must be one the hero already loads, such as another of its own effects:
anything else is refused, because it would load as nothing. A hero made with
`frame` and no `base` writes its own preload list, so it can take any look a
shipped preload list names, another hero's or a map's. The animatic
needs at least one cine bloc of its own. Not yet seen in game.

**Lending a part.** On a hero made with `frame` and no `base`,
`{ lend = "<part>", from = "<Hero>" }` copies a shipped hero's part and
everything it reaches, the way a button's `template` does, including its
effects file. Nothing starts the copy until a later step links it:

```toml
edits = [
  { lend = "Event Defensive Ability Active", from = "Piper" },
  { add_link = "Event Secondary Ability Activate.activates", to = "Event Defensive Ability Active" },
]
```

A controller, a talent part or a shared part cannot be lent. Not yet seen
in game.

```toml
[[content.abilities]]
add_effect = "Evasion Aura Fx"
donor      = "Fx Primary Evasion"
value      = "Settings\\Heroes\\Hero_Piper_FX\\Piper_Ultimate_2_Aura.vfx.ot"
to         = "Default Move Anim"
start      = 0.1
```

---

## `entity` — edit any shipped entity in place

**What the player sees.** One shipped object behaving differently: a boss
spawner, a camp, a UI. It takes the same `set` / `link` / `add_link` /
`remove_link` steps as `ability`, aimed at one entity file that is not a hero's.
`rsmm restore` puts the original back.

```toml
[mod]
id           = "NoOvertimeTint"
name         = "No Overtime Tint"
version      = "0.1.0"
author       = "you"
description  = "Removes the red screen tint before and during overtime."

[[content]]
kind   = "entity"
id     = "boss_spawner_no_tint"
entity = "Objects/Map_Boss_Spawner/Map_Boss_Spawner_Graph_Model"

[[content.steps]]
remove_link = "State FX PreOvertime.while_active[1]"
```

**Prove it.** Let a chapter run into overtime: the screen stays its normal
colour while the banner, minimap ping and music still arrive.

**Several files, one block.** `entity` also takes a list of paths. Each file gets the same
steps and starts from its own shipped copy, so `scale` reads each file's own number.
An empty list, a non-string item or a repeated path is an error naming the block.

```toml
entity = ["Enemies/Boss_A/Boss_A", "Enemies/Boss_B/Boss_B"]
```

**Trap.** `entity` is the path under `EntitySettings` (`.entity.ot` optional).
Part names and link indices are the ones `rsmm entity-graph` prints for that
file, and removing a link shifts the later indices of the SAME list, so remove
from the end first or list one step per field. `clone` steps are refused.

**Let the player choose the number.** A `set` step can read the mod's config
instead of a literal: `config = "<field>"` takes the player's value, and
`times = <n>` multiplies a number field by `n` — write the shipped value there,
and a multiplier of 1.0 leaves the game as it was.

```toml
# config_schema.toml
[fields.health]
label   = "Enemy health multiplier"
type    = "float"
min     = 0.5
max     = 5.0
default = 1.5

# manifest.toml
[[content.steps]]
set    = "Chapter 2 Max Health Multiplier Selector.obj_4[1]"
config = "health"
times  = 2.0          # shipped value
```

Like every content config, a change takes effect on the next launch.

**Scale the shipped number without copying it.** `scale = "<field>"` replaces
`value`, `config` and `times`: apply reads the shipped number at the step's `set`
path and writes it times the player's value, so a game patch that rebalances that
number carries into your mod. It reads the shipped file, never an earlier block's
output, so two blocks scaling one value do not compound. The target must be a
number field, and `scale` is an error beside `value`, `config` or `times`.

```toml
[[content.steps]]
set   = "Chapter 2 Max Health Multiplier Selector.obj_4[1]"
scale = "health"
```

Any step can also carry `when = "<bool field>"`: it applies only while that
switch is on. That is how a mod offers an optional structural change, e.g. a
`link` that sends a tester's `on_false` to the same state as its `on_true`.

To gate a whole block, put `when = "<bool field>"` on the `[[content]]` block
itself, for any kind. While the switch is off the block writes nothing, and the
field must be a bool in `config_schema.toml`. A step's own `when` still applies,
so a step runs only when both switches are on.

---

## `mesh` — put your model in the game

**What the player sees.** A shipped prop, weapon or body wearing your geometry.

```toml
[mod]
id          = "ShrineBlock"
name        = "Runestone Block"
version     = "0.1.0"
author      = "you"
description = "Replaces a ruin block with a runestone."

[[content]]
kind   = "mesh"
id     = "shrine_over_ruin_block"
target = "Scenery\\DarkHills\\Wall_Ruins_Block_Small_A.fbx"
model  = "art/shrine.glb"
```

**Prove it.** Walk a chapter that places the target mesh. Your shape is there,
lit and textured, with no other change.

**Trap.** The override is **global**: every tile that places that mesh now shows
yours. And replacing a *character* needs the right `transform.skin` —
`"gltf"` when you rigged to the game's bone names, `"rigid"` when you did not.
The default (`"transfer"`) assumes your mesh occupies the same space as the one
it replaces, and shreds a differently-shaped body on the first animation frame.

---

## `animation` — replace a clip with your own motion

**What the player sees.** A shipped animation, such as Piper's dash, playing your motion.

```toml
[mod]
id           = "PiperSpin"
name         = "Piper Spin Dash"
version      = "0.1.0"
author       = "you"
description  = "Piper spins through her dash."

[[content]]
kind   = "animation"
id     = "piper_dash"
target = "Characters\\Heroes\\Piper\\Animations\\Piper_Dash_Default.fbx"
source = "anims/piper_dash.glb"
```

**Prove it.** Dash in a run: the move plays your keys.

**Authoring in Blender or Maya.** `rsmm export-character Piper` writes one
`.glb` with the real armature (the game's bone names, hierarchy and bind pose),
the skinned body with its full materials (colour, normal and
metal/roughness/AO maps), the weapon or prop on the bone that carries it, and
every clip that fits that rig. `--skin Combat` exports a skin's look instead:
its materials, its body and its weapon (`--list-skins` names them). A piece
on a skeleton of its own, like the Combat cloak, comes in as a second armature
at its own origin: the entity does not say where it hangs, so place it by hand.
It imports as a posable, animated character.

For anything that is not a hero, use `rsmm export-model`. It exports any of the
game's 3,001 models: scenery, props, enemies, NPCs and mechanisms like chests.
Each comes with its full materials, and a rigged one also gets its skeleton and
every clip in its folder that fits it. `rsmm export-model --list Ogres` shows
what there is, and `rsmm export-model OgreHuman_GEO` writes one model.
`rsmm export-model --all -o export/` writes every model into a tree laid out
like the game's folders. That run is long, and `--no-textures` makes it much
faster.

Two settings matter:

1. **Set the scene frame rate to 60 *before* importing.** Clips mix a 30 fps
   grid with 60 fps keys where something snaps (Piper's weapon flips in half a
   frame). At 24 or 30 fps Blender drops those keys. At 60, all 45 of Piper's
   clips came back within 0.3 degrees after an import and export.
2. Export glTF with animations, keeping the action names.

Then `rsmm import-character edited.glb --mod my-piper` (add `--skin Combat` if
you exported a skin) writes the mod for you. It cooks every action, compares
its sampled poses with the shipped clip of the same name, and keeps only the
ones that moved more than `--threshold` degrees (default 1; an untouched round
trip stays under 0.5). The body is kept when its vertices no longer match the
shipped body. Each kept clip becomes a block like the one above, the body a
`kind = "mesh"` block with `transform = { skin = "gltf", submeshes = "map" }`
(weights bind by bone name, each submesh keeps its own material), and the
`.glb` is copied into the mod. It never overwrites an existing mod without
`--force`.

**Trap.** Bones are matched by **name**, and the target clip is the template:
it decides which bones exist. A bone your file does not animate is held at the
target's first pose (`strict = true` makes that an error). A bone the target
lacks is refused. Like `mesh`, the override is global: everything that plays
that clip plays yours.

---

## `poi` — a structure in a chapter

**What the player sees.** A shrine / cauldron / camp appearing on a map that
never had one.

A POI is a folder, and needs no `[[content]]` block at all. The mod's
`manifest.toml` is just the `[mod]` table; everything else lives beside the
model:

```
mods/MyShrine/
  manifest.toml
  pois/runestone_shrine/
      poi.toml
      model.glb
      albedo.png  normal.png  mra.png  icon.png
```

This is the shrine that was proven in game end to end: tile, mesh, minimap
marker and interaction.

```toml
# pois/runestone_shrine/poi.toml
base     = "Dark_Hills/6x6_Crystal_01"   # the tile it is generated as
chapters = ["Dark_Hills"]
kinds    = ["Crystal"]                   # which generator slots it may fill
copies   = 1

replaces      = "Objects_Common\\DreamCrystal_Medium.entity.ot"
entity_base   = "DarkHills\\SceneryObjects_DarkHills\\Wall_Ruins_Block_Small_A.entity.ot"
material_base = "Scenery\\DarkHills\\M_Walls_Ruins.mat.ot"
transform     = { fit = "rig", scale = 2.0 }
interactive   = true

[slots]
albedo = "Scenery\\DarkHills\\T_Walls_Ruins_ALB.tga"
mra    = "Scenery\\DarkHills\\T_Walls_Ruins_MRA.tga"
normal = "Scenery\\DarkHills\\T_Walls_Ruins_NRM.tga"

[marker]
icon          = "icon.png"
reveal_radius = 20000.0
```

**Prove it.** Run the chapter and look at the minimap: the icon draws, the prop
is interactable, and a mod can confirm its own placements from Lua
(`R.poi.placed`).

**Trap.** `kinds` must be slots that tiles of the base's size actually fill
— a 40×40 base can never fill a 6×6 `Fountain` slot, and the emit says so.
`weight` sets the low end of the tile's **tier band**, not a spawn rate —
raising it to make a POI commoner moves it up a tier instead. Use `copies`, which buys pool entries one for one.
Browse bases with `./rsmm poi list`.

### A tile of your own: `own_level`

`own_level = true` gives the clone its own copy of the base tile's level, so
you can rebuild it without touching the shipped tile. Everything below needs
it.

```toml
own_level = true
clear     = true        # sink the base tile's placements (spawners, reward and
                        # terrain shapes stay)
places = [
  { entity = "@prop", pos = [0.0, 0.0, 0.0] },                     # your model
  { entity = "Objects_Common\\Point_Light_Opti_Model.entity.ot", pos = [2.0, 3.0, 0.0] },  # shipped
]
move = [{ entity = "Enemy_Camp_Reward.entity.ot", pos = [0.0, 0.5, 0.0] }]
```

- **`clear`** sinks every plain placement 1000 m under the map. `true` keeps
  enemy spawners, the camp reward and terrain shapes. `{ keep = [...] }` keeps
  other entities by path substring. `{ remove = [...] }` sinks only the named
  ones. Add `walls = true` to also sink the tile's invisible walls.
  It leaves the tile's collision volumes (its "Collisions" spawners) where
  they are: invisible floors, slopes and stairs. Characters walk on the
  highest of those and the terrain. Lowering `"Terrain Height"` under such a
  floor leaves the ground drawn below where the hero walks: the Dark Hills
  start tile has a 2 m floor under its plaza (seen in game 2026-12-17).
- **`places`** adds objects: `"@prop"` is your model, `"@<part>"` a kit part
  (below), `"ingredient:<Name>/<id>"` an ingredient pickup or hand-in, anything
  else a shipped `.entity.ot`. Each takes `pos`, `yaw` and `scale`.
- **`move`** stands every placement of an entity at a new `pos`, keeping its
  rotation and scale.
- **`terrain`** paints the tile's own ground with the chapter editor's brush:
  `{ op, layer, x, z, radius, amount, falloff }`, with `op` = `set` / `flatten`
  / `tint` (`color = "#rrggbb"`). `"Terrain Height"` is in metres. The water
  level is the constant layer `"Water Height"` (one value, no brush).
- **`terrain_size = [x, z]`** stretches the tile's terrain box about its
  centre. All painted layers stretch with it.

### Solid ground and big structures: `collision`, kits, extra meshes

```toml
collision = [
  { kind = "ground", size = [4.9, 1.0, 4.15], at = [0.0, 0.0, -0.775] },          # deck
  { kind = "ground", size = [1.6, 0.5, 1.6], at = [0.0, 0.0, 2.0], rot = [18.0, 0.0, 0.0] }, # ramp
  { kind = "wall",   size = [4.0, 2.5, 3.0], at = [0.0, 1.75, -0.9] },             # blocks
]
```

Boxes are full sizes in the prop's own space, rotations in degrees. `ground` is
walkable, `wall` blocks. They do **not** follow `transform`, so keep
`scale = 1.0` and no `rotate_deg`. Only allowed on your own prop.

One mesh is capped at 65535 vertices. Split a big structure two ways:

- **`model_2.glb`, `model_3.glb`, …** beside `model.glb`: extra meshes for the
  same prop, each drawn by its own entity wherever `places` stands `"@prop"`.
- **A kit**: `parts/<name>/model.glb` folders, each a reusable entity placed
  with `entity = "@<name>"` as often as you like. `[parts.<name>]` takes its own
  `collision = [...]`. This is how the game builds its docks (about 100 parts
  placed about 470 times).

### Entrances and rooms: `needs`, `subtile`, `teleporters`

A poi can be an **entrance** that pulls in its own off-map **room**, like the
Ghoul den or a Thieves' stash. You need two pois and one tilegen block:

```toml
# pois/hut/poi.toml — the entrance, a normal map tile
flags       = ["My_Entrance"]
needs       = [{ flags = ["My_Room"] }]            # place one tile with this flag
teleporters = [{ side = "out", id = "My_Pair", pos = [0.0, 0.5, 0.7] }]
```

```toml
# pois/room/poi.toml — never picked for a map slot, only pulled in
base        = "Dark_Hills/DarkHill_Thieves_Stashes_Gold_Room_Underground_01"
subtile     = true
kinds       = ["My_Room"]
teleporters = [
  { side = "in", id = "My_Pair", replace = "Objects_Common\\Thieves_Underground_Teleporter_In.entity.ot" },
]
```

```toml
# manifest.toml — at most one entrance per map
[[content]]
kind       = "tilegen"
id         = "one_entrance"
chapter    = "DarkHills"
add_quotas = { "My_Entrance" = 1 }
```

- **`needs`**: each entry places `count` (default 1) tiles carrying every
  flag. `underground = true` (default) uses an off-map room slot;
  `underground = false` places it on the map `min`..`max` metres away.
- **`subtile = true`** makes the tile a room. **`subtile = "surface"`** keeps
  it a map tile but skips the slot-kind check, for a kind your own tilegen
  `add_kinds` adds.
- **`teleporters`**: `out` on the entrance, `in` in the room, joined by `id`.
  `replace` takes over the room's shipped teleporter instead of adding one. A
  room can have several `in` teleporters, and all of them lead back.
- **`flags`**: extra tags that a quota counts or a `needs` asks for.

A room's look (ambient light, fog, colour) is a render zone of fixed size: 34 m
across in the Gold Room. Walk out of it and the look snaps back to outdoors.
Grow it with
`level_values = { "Render Settings Zone Scale Value" = 88.0 }` and set its
light with `render_ambient = [r, g, b]` (0..4 per channel).

**Trap.** Dark Hills has 5 room slots and its own rooms use up to 4. Without
the `add_quotas` cap, a second entrance asks for a room that has nowhere to go.

---

## `enemy` — change what a camp spawns

**What the player sees.** Every Dark Hills camp full of treants, or a brand-new
creature among the usual ones.

```toml
[mod]
id           = "Treantfall"
name         = "Treantfall"
version      = "0.1.0"
author       = "you"
description  = "Dark Hills is a forest, and it has opinions."

[[content]]
kind   = "enemy"
id     = "treant_everywhere"
mode   = "override"          # rewrite a retail population in place
pools  = ["Dark_Hills"]
entity = "Enemies\\Treant\\Standard_Root_Treant.entity.ot"
```

**Prove it.** Load the chapter and fight the first camp: every creature in it
is a treant. List a biome's creatures with `./rsmm enemies pool Dark_Hills`.

**Trap.** `power` (old name `weight`) is a creature's **cost** against the
camp's power budget, not its spawn odds. A `mode = "clone"` enemy set to 20 was
priced out of every gnoll camp and never appeared. Leave it unset to keep the
base's cost. Imported creatures can also bring projectiles and attack
zones the destination chapter never loads; see
[Custom enemies](/guides/custom-enemies/).

---

## `reward` — ban or retune what spawns at reward points

**What the player sees.** No more locked chests in Avalon, or fewer of them.

```toml
[mod]
id           = "NoLockedChests"
name         = "No Locked Chests"
version      = "0.1.0"
author       = "you"
description  = "Chests spawn unlocked."

[[content]]
kind = "reward"
id   = "avalon_rewards"
base = "Camp_Rewards_Avalon_Update5"
ban  = ["Chest_Locked"]
```

**Prove it.** Play the chapter and count what the reward points produce. Pick a
number the game cannot reach on its own — `counts = { 2 = [3, 3] }` gave three
astrolabs where Dark Hills normally has at most one.

**Trap.** This bans reward *objects*, never talent or item *cards* — that lever
is the item catalog (`kind = "item"`, `mode = "ban"`). Each `ban` entry must
match something, deliberately: a typo fails the emit instead of silently doing
nothing. Use the `_Update5` def: the plain `Camp_Rewards_<Biome>` ones are never
loaded, and the SDK refuses them.

---

## `shop` — change the Sandman's stock and prices

**What the player sees.** Different items in the in-run vendor, at your prices.

```toml
[mod]
id           = "CheapSandman"
name         = "Cheap Sandman"
version      = "0.1.0"
author       = "you"
description  = "Everything is half off."

[[content]]
kind        = "shop"
id          = "sandman"
price_scale = 0.5            # every Sandman item, half price
```

**Prove it.** Find the Sandman in a run and open the shop.

**Trap.** There is one Sandman, so a mod declares at most one `shop`. The seven
generators (`minor`, `medium`, `major`, the `*_duplicate` and `*_object`
variants) each decide count, quality and flag pool separately — changing one
does not move the others. A slot's `count` can go *down* but never above what
it ships with: the shop screen has a fixed number of widgets per slot.

---

## `tilegen` — a chapter's map-generation recipe

**What the player sees.** More camps, more wells, a differently-shaped map.

```toml
[mod]
id           = "BusyHills"
name         = "Busy Dark Hills"
version      = "0.1.0"
author       = "you"
description  = "Fewer, hand-placed-feeling camps."

[[content]]
kind    = "tilegen"
id      = "camps"
chapter = "DarkHills"
[content.kinds.Camp]
count = 2                 # camps placed by the kind pass
[content.fill]
"40x40" = []              # leftover big slots stay empty instead of
"64x64" = []              # becoming camps
```

**Where tiles come from.** Generation runs in two passes, and tiles can pull
in more tiles:

1. **Kind pass.** Each kind places up to its `count`.
2. **Fill pass.** Every footprint group then fills each slot still empty with a
   tile carrying the group's flags. Dark Hills fills 40x40/64x64 with `Camp`,
   which is why an unedited map shows 8-9 camps against a Camp count of 5.
   `fill = { "<WxH>" = [] }` turns it off for that group.
3. **Tile constraints.** A placed tile can require others nearby. `Start` places
   one `Story` tile, and the Wood House story tile then places 3 Treant camps.
   The recipe doesn't control these.

Flag `quotas` are **caps** (at most N), so raising one never adds tiles.
`add_quotas` caps a flag the recipe does not know yet, such as a poi's own
`flags`.

**Adding tiles without replacing any.** `add_kinds` declares a new kind and
`add_slots` gives it places of its own, so its tiles land on new ground and
take no shipped slot:

```toml
add_kinds = { "My_Crates" = { count = 12, footprints = { "6x6" = true } } }
add_slots = [
  { group = "6x6", pos = [30.0, 0.0, -6.0], allow = { "My_Crates" = true } },
  # … one per spot
]
```

The poi that fills them uses `kinds = ["My_Crates"]` and `subtile = "surface"`,
because the shipped recipe does not know that kind.

**Prove it.** Start a run in that chapter and count what generated.
`R.poi.on_generated` + `R.poi.placed` hand you every placed tile by name, so the
count can come from the spawner itself instead of the minimap. Count camps by
source: Treant camps next to the Wood House come from its constraint, not the
recipe.

**Trap.** Edits are keyed by **name** and re-applied to the shipped recipe every
time, so a name the recipe no longer has fails the emit rather than landing on
whatever now sits at that index. The **Map** tab of `./rsmm editor` writes these
blocks for you from a 3D view of the chapter.

## `scenery` — move, remove and add the small objects on a chapter's map

**What the player sees.** A rock moved off the path, a tree gone, a few more
ruins on a hill. These are the chapter's own objects: most of what a map shows
outside its tiles (Dark Hills places about 7,000 of them in four scenery
levels), each standing once, in every run of that chapter.

```toml
[mod]
id           = "TidyHills"
name         = "Tidy Dark Hills"
version      = "0.1.0"
author       = "you"
description  = "Clears a path and adds a ruin."
experimental = true

[[content]]
kind    = "scenery"
id      = "southwest"
chapter = "DarkHills"
level   = "Ot/DarkHills/Map_Dark_Hills_Scenery_SouthWest.level.ot.GameStream.gen"

[content.moves."882"]                # object id in that level
entity = "DarkHills\\SceneryObjects_DarkHills\\Rock_Medium_C.entity.ot"
at     = [94.33, -6.63, 104.02]      # where the game stands it (the anchor)
pos    = [96.33, -6.63, 104.02]
yaw    = 30
scale  = 1.5

[content.removes."883"]
entity = "DarkHills\\SceneryObjects_DarkHills\\Planks_Walls_B.entity.ot"
at     = [121.86, -3.39, -19.66]

[[content.adds]]
entity = "DarkHills\\SceneryObjects_DarkHills\\Wall_Ruins_Block_Small_A.entity.ot"
pos    = [100.0, -6.5, 110.0]
yaw    = 45
scale  = 1.0
```

**Prove it.** Start a run in that chapter and walk to the spot: the moved
object stands at its new place, the removed one is gone, the added one is there.

**Trap.** `entity` and `at` anchor every edit to the object the game ships at
that id, so a patch that renumbers the level fails the emit instead of moving
something else. A removal *sinks* the object 1000 m under the map (it stops
showing and blocking); taking it out of the level is not proven yet. Additions
are limited to entities the chapter already places, because only those are in
its resource cache, and one the cache misses can take the whole level down. The
**Objects** tool (6) in the **Map** tab of `./rsmm editor` writes these blocks
for you.

---

## `game_mode` — reorder the chapters of a run

**What the player sees.** A run that starts in Avalon.

```toml
[mod]
id           = "AvalonFirst"
name         = "Avalon First"
version      = "0.1.0"
author       = "you"
description  = "Chapter order: 2, 0, 1, 3."

[[content]]
kind     = "game_mode"
id       = "AvalonFirst"
base     = "All_Chapters"
chapters = [2, 0, 1, 3]
```

**Prove it.** Start a new run and read the chapter you land in.

**Trap.** This rewrites the game's one run order in place — there is no
second mode to pick from a menu, so the `id` is only a label. `rsmm apply`
merges the file record by record, so a `map` mod's `chapter = N` survives
next to it; two mods that both set `chapters` still collide, and the later
one wins. A FIXED order is data-safe; per-run randomisation is not (it needs
engine RNG and multiplayer determinism). Proven in game: skipping chapters
and running them out of order. Each chapter may appear once; a repeat is
refused, because the game skips it.

---

## `map` — make a chapter play a cloned map

**What the player sees.** A chapter that plays a mapdef of your own: the
base's terrain, generated from the clone's OWN tile pool and recipe. Change
which tiles it may draw (`pool`) and how many of each kind it places
(`tilegen`) without touching the vanilla chapter.

```toml
[mod]
id           = "TwilightHills"
name         = "Twilight Hills"
version      = "0.1.0"
author       = "you"
description  = "Chapter 1 plays a Dark Hills clone."
experimental = true

[[content]]
kind    = "map"
id      = "Twilight_Hills"
base    = "Dark_Hills"   # Dark_Hills, Storm_Island, Avalon or Baba_Yaga
chapter = 0              # 0 Dark Hills, 1 Storm Island, 2 Avalon, 3 Baba Yaga

# Optional: the clone's own tile pool. "<Name>" is looked up in the base's
# biome first; "<Biome>/<Name>" borrows a tile from another biome.
pool    = { add = ["Avalon/64x64_Ponds_And_Fountains_Camp"], remove = ["3x3_Blocker_Props_01"] }

# Optional: the clone's own recipe, same fields as the `tilegen` kind.
[content.tilegen]
kinds = { Camp = { count = 2 } }
fill  = { "40x40" = [], "64x64" = [] }
```

**Prove it.** `R.maps.chapters()` lists each chapter's map: the one you
repointed says `resref` and resolves to a mapdef that is not the vanilla one.

**Trap.** `chapter` rewrites one record of `All_Chapters`. `rsmm apply`
merges the file record by record, so maps on different chapters and a
`game_mode` reorder all survive; two mods on the same chapter: the later one
wins. `tribe` has shown
no visible effect. A removal that leaves a counted recipe kind (Start,
Map_Boss, Teleporter, …) with no pool tile is refused. Baba Yaga is not
tile-generated, so it takes neither `pool` nor `tilegen`. To change what a
VANILLA chapter generates, use `tilegen` and `poi`.

**A tile of your own in the clone's pool.** `pool.add` also takes
`"@<poi id>"`: a `poi` block of the same mod with `chapters = []`, written
above the map block. That poi goes into no shipped chapter, only into this
clone. `rsmm agent arena` uses this to swap the Dark Hills start tile for a
cleared copy (`own_level`, `clear`, its ground laid at its 2 m floor):

```toml
[[content]]
kind      = "poi"
id        = "Arena_Start"
base      = "Dark_Hills/40x40_Dark_Hills_Start_Update3"
chapters  = []
own_level = true
clear     = { keep = ["Teleporter_Start_Dark_Hills", "Starting_Safe_Zone"], walls = true }

[[content]]
kind = "map"
id   = "My_Arena"
base = "Dark_Hills"
pool = { add = ["@Arena_Start"], remove = ["40x40_Dark_Hills_Start_Update3"] }
```

---

## `skill` — relabel a talent

**What the player sees.** A talent with your name and description on the
level-up card and in the Skill Menu.

```toml
[mod]
id           = "DiveRename"
name         = "Dive, Renamed"
version      = "0.1.0"
author       = "you"
description  = "Attack Dive becomes Meteor."

[[content]]
kind        = "skill"
id          = "meteor"
hero        = "Aladdin"
source      = "Attack Dive"
name        = "Meteor"
description = "Come down harder."
```

**Prove it.** Open the hero's Skill Menu — the new text is there.

**Trap.** Relabel renames an EXISTING talent — a hero's talent count is fixed.
`mode = "clone"` (add a row) and `mode = "repoint"` (rename the herodef row) are
refused: the first crashed the game, and the second changes nothing visible,
because the name shown comes from the hero entity's controller key.

---

## `modifier` — a custom run mutator

**What the player sees.** A new toggle on the challenge screen — in theory.

```toml
[mod]
id           = "DoubleXp"
name         = "Double XP"
version      = "0.1.0"
author       = "you"
description  = "A relabelled MoreExperience."
experimental = true

[[content]]
kind        = "modifier"
id          = "DoubleXp"
base        = "MoreExperience"
name        = "Double XP"
description = "Twice the experience, twice the regret."
```

**Prove it.** Open the challenge screen and look for the row.

**Trap.** The def cooks and loads; a NET-NEW modifier *appearing in the UI* is
the unproven part — the slot count looks pre-sized to the vanilla set. A
modifier's effect is hardcoded C++ keyed by an entity-value id, so a clone
reuses an existing behaviour; new behaviour is layered in Lua via `R.modifier`.

---

## `ingredient` — a new resource to collect and hand in

**What the player sees.** A new carried resource like the 3 Pigs' straw:
pickups on the map that add to a counter on the HUD, and a hand-in point with
a "{0}/{1}" counter that spawns a reward once enough is delivered.

```toml
[mod]
id           = "FishQuest"
name         = "Fish Quest"
version      = "0.1.0"
author       = "you"
description  = "Bring fish to the hand-in for a reward."

[[content]]
kind     = "ingredient"
id       = "fish"
name     = "Fish"
icon     = "icons/fish.png"
pickups  = [
  { id = "pile", count = 4, look = "DarkHills\\SceneryObjects_DarkHills\\Fishes_Ground_A.entity.ot" },
]
delivery = { id = "catch", prices = [8, 12, 20] }
```

Stand them with a poi: `places = [{ entity = "ingredient:Fish/pile", pos = [0.0, 0.0, 0.0] }]`.

**Prove it.** `R.ingredient.add("Fish", 3)` in Lua shows three fish on the HUD
if the definition loaded; then walk to a pickup and to the hand-in.

**Trap.** The engine knows an ingredient only by the hash of its NAME
(`rsmm.engine.named_id`), never a path: two mods adding `"Fish"` are the same
ingredient. A pickup is a clone of the key pickup and a hand-in a clone of the
wishing well (invisible, so it stands inside your own art) — so it behaves like
them, including the well's rising price.

---

## `sound` — replace a game sound with your own

**What the player sees.** Your sound plays wherever the game played the one
you replaced: an attack, a pickup, a menu click.

Find the event, hear what it plays now, and check your file:

```sh
rsmm sound list piper                       # event paths
rsmm sound export "event:/Heroes/Piper/Voice/HP_Whistle_LaunchRats" -o out/
rsmm sound check sounds/whistle.ogg
```

```toml
[mod]
id           = "NewWhistle"
name         = "New Whistle"
version      = "0.1.0"
author       = "you"
description  = "The Piper's rat whistle plays a different tune."
experimental = true

[[content]]
kind   = "sound"
id     = "whistle"
sounds = { "event:/Heroes/Piper/Voice/HP_Whistle_LaunchRats" = "sounds/whistle.ogg" }
```

The file must be Ogg Vorbis at 32, 44.1 or 48 kHz, mono or stereo:
`ffmpeg -i in.wav -c:a libvorbis -q:a 5 -ar 48000 sounds/whistle.ogg`. The
game's FMOD only plays encodings it has a table entry for, and the build
refuses any other.

**Prove it.** After `rsmm apply`, trigger the event in game and listen.

**Trap.** An event with random variants plays your file for every variant.
A sound shared by several events changes in all of them. Some sounds have a
copy in a second bank; when the game plays that copy, yours is not heard, and
the build log names the other bank. The mod ships the whole rebuilt bank, so
two mods that change sounds in the same bank conflict.

### Add a new sound

FMOD banks cannot gain events, so a new sound takes over one of the ten
events the game never plays. `rsmm sound slots` lists them. Put a slot and
your file in `adds`, then play the slot from Lua:

```toml
[[content]]
kind = "sound"
id   = "bell"
adds = { "event:/GUI/MainBook/Settings/GUI_Settings_Hover" = "sounds/bell.ogg" }
```

```lua
R.audio.play("event:/GUI/MainBook/Settings/GUI_Settings_Hover")
```

The build appends your file to `Master.bank` and points the slot at it; every
other event still plays what it did. `sounds` and `adds` can sit in one block.

**Trap.** Every mod that adds sounds changes `Master.bank`, so only one of
them works at a time. A game update can change which events are free; run
`rsmm sound slots` again after one.

---

## `challenge` — a new entry on the challenge screen

**What the player sees.** A new challenge beside DodgeIt and Rush Hour: a title
and a fixed set of up to five modifiers.

```toml
[mod]
id           = "NightOwl"
name         = "Night Owl"
version      = "0.1.0"
author       = "you"
description  = "Night only, no minimap, no boss timer."
experimental = true

[[content]]
kind      = "challenge"
id        = "NightOwl"
name      = "Night Owl"
modifiers = ["NightOnly", "NoMinimap", "NoBossTimer"]
```

**Prove it.** Open the challenge screen; the new entry is listed with its three
modifier icons.

**Tip.** The game's text already titles three challenges that never shipped —
`AllIn`, `TeamUp` and `TheCrucible`. Use one as the `id` and leave out `name`
to bring it back under its original title.

**Trap.** Five modifiers is the most a challenge holds, and only shipped
modifiers can be listed.

---

## `melody` — retune one of the Piper's melodies

**What the player sees.** A lost melody that grants a different effect.

```toml
[mod]
id           = "HealierHeal"
name         = "Healier Heal"
version      = "0.1.0"
author       = "you"
description  = "Fully Heal reveals the map instead."
experimental = true

[[content]]
kind   = "melody"
id     = "fully_heal"
base   = "Fully_Heal"
effect = "Reveal_Map"        # must be another retail melody's stem
```

**Prove it.** Play the Piper, collect that melody, use it.

**Trap.** There are exactly twelve melodies and twelve icons, indexed by a dense
enum — so there is no thirteenth. This kind edits the twelve that exist and
refuses to pretend otherwise.

---

## `boss` — make a boss arena fight another boss

**What the player sees.** The Dark Hills ghoul den, with the Storm Island
giant crab waiting at the bottom.

```toml
[mod]
id           = "CrabDen"
name         = "Crab Den"
version      = "0.1.0"
author       = "you"
description  = "The ghoul den fights the giant crab."

[[content]]
kind    = "boss"
id      = "crab_den"
base    = "Boss_Marsh_Ghoul"
becomes = "Boss_Crab"
```

**Prove it.** Enter the arena `base` belongs to and see who is waiting. (Proven
with `base = "Boss_White_Lady"`: her shrine raised its arena around the crab and
paid its reward when the crab died.)
`base` must be one of the bosses whose arena picks them by flag alone:
`Boss_Crab`, `Boss_Marsh_Ghoul`, `Boss_Wolf`, `Boss_White_Lady`. `becomes` can
be any boss definition.

**Trap.** Quest bosses, the Jinn and the three-part witch fight are refused
as `base`: something besides the definition names their entity, so swapping
it would split the fight from whatever holds that reference. The swap is
global — every run fights the new boss there.

---

## `skin` — add skins to a hero

**What the player sees.** One or more new skins at the end of a hero's skin
list, in the hero book and on the hero-select page, with
their own name, description and optional icon. The hero keeps every skin
the game ships.

```toml
[mod]
id           = "ScarletSkins"
name         = "Scarlet: Crimson & Frost"
version      = "0.1.0"
author       = "you"
description  = "Two new skins for Scarlet."

[[content]]
kind = "skin"
id   = "scarlet_skins"
hero = "Scarlet"
skins = [
  { name = "Crimson", description = "Red as the hood.", tint = "#c41e1e" },
  { name = "Frost", from = "Huntress", tint = "#7ad0ff", icon = "art/frost_icon.png" },
  { name = "Painted", albedo = "art/painted_ALB.png" },
]
```

Each skin copies one of the hero's skins (`from`, default `Default`) and gives
it a look of its own: `tint` recolours the albedo of every material that skin
wears (a hero with a second form, like Scarlet's wolf, is recoloured too),
keeping shading and line art; `albedo` / `mra` / `normal` are your own maps
for the body material. `icon` is a PNG for the book; without it the source
skin's icon is shown.

A skin can also wear your own meshes. `model` is a `.glb` for the body,
rigged to the game's skeleton with the original's bone names. `meshes`
replaces any other mesh the source skin uses, named by its file name. For
example, Merlin's Raven skin carries the staff `Merlin_Staff_Raven_GEO`:

```toml
[[content]]
kind = "skin"
id   = "merlin_own"
hero = "Merlin"

[[content.skins]]
name   = "Wanderer"
from   = "Raven"
model  = "art/wanderer_body.glb"
meshes = { Merlin_Staff_Raven_GEO = "art/wanderer_staff.glb" }
```

You can only replace a mesh that the source skin itself names. Default
names none, because it only changes materials and takes its body from the
hero. For your own body, pick a source skin that has a body of its own, as
most non-Default skins do. If a mesh name is wrong, the apply error lists
the meshes that skin has. `export-character --skin Raven` gives you that
skin's body and weapons to start from in Blender.

To reuse a shipped rig's skins on a frame hero, set `hero` to the id of
the frame hero in the same mod. For example, a frame hero called
`BloodWolf` that uses Scarlet's shipped wolf mesh and Default wolf
material can add these looks:

```toml
[[content]]
kind = "skin"
id = "blood_wolf_skins"
hero = "BloodWolf"
skins = [
  { from = "Carnage" },
  { from = "Huntress" },
  { from = "Cinder" },
  { from = "FullMoon" },
]
```

You can also put that `skins` list directly under `[content.frame]`. The
hero keeps its own Default skin. Each alternate uses the donor's material
for the matching body form and inherits its title, description, and icon.
You can override those with `name`, `description`, and `icon`. Set `id` to
keep the same saved skin identity if you later change its donor.

Variants from DLC skins retain the game's ownership requirement for the
original pack. Known non-DLC progression and event skins appear as unlocked
variants. RSMM rejects unsupported unlock conditions. Shipped skins keep
their original unlock rules.

**Prove it.** Open the hero book on that hero: the new skins follow the
shipped ones. Pick one on the hero-select page and start a run wearing it.

**Trap.** Put every skin for one hero in ONE block's `skins` list: two blocks
for the same hero in a mod would overwrite each other, and the emit refuses
it. Two *mods* adding skins to the same hero do not merge yet; the last one
applied wins.

**Playing online with people who don't have the mod.** The game tells other
players which skin you wear by its position in the hero's skin list. A
player without your mod doesn't have the added skins in their list. One
player reported that their teammates without the mod could then not see or
revive their hero. RSMM hasn't reproduced this yet. To avoid it, set
`default = true` on one skin. That skin then replaces the hero's Default
instead of being added after it. It gets no entry in the book and needs no
`name`. Other players see the hero's normal Default, and you see your skin.

```toml
[[content]]
kind = "skin"
id   = "scarlet_crimson"
hero = "Scarlet"
skins = [ { id = "Crimson", tint = "#c41e1e", default = true } ]
```

---

## `hero` — add a hero to the roster

**What the player sees.** A new portrait on the hero-select screen. With only
a `base` it is an exact copy of that hero; the fields under "A hero of its own"
give it its own name, body, textures, portrait and gameplay entity.

```toml
[mod]
id           = "MoreHeroes"
name         = "More Heroes"
version      = "0.1.0"
author       = "you"
description  = "A second Piper."

[[content]]
kind = "hero"
id   = "Zz_Piper_Clone"
base = "Piper"
```

**Prove it.** Open the hero-select screen: one more portrait than before. From
Lua, `#R.defs.instances("oCDtHeroDefinition")` goes from 12 to 13.

**Trap.** The roster is every hero the game has **loaded**, and heroes load only
through the LiveOps versiondef's hero list, which `apply` appends to. Dropping a
herodef file in without that loads nothing. The new hero takes the next index,
which no save has unlocked, so test with the `unlock-heroes` mod. A paid DLC
hero (Merlin or Kintaro) must not be a `base`, and a custom hero must not borrow
its art: the clone would play for anyone who installs the mod, owner or not. The
build refuses Merlin; it doesn't refuse Kintaro yet.

### A hero of its own

Everything past `base` turns the copy into a hero of its own. The fields below
are **not yet proven in game**. Only the plain copy above is.

```toml
[[content]]
kind        = "hero"
id          = "Nyx"                       # letters and digits: it names Hero_Nyx
base        = "Piper"                     # whose moves she has
name        = "Nyx"
description = "Piper's moves, her own look."
model       = "art/nyx.glb"               # body, rigged to Piper's skeleton
albedo      = "art/nyx_albedo.png"        # also: mra, normal
portrait    = "art/nyx_portrait.png"      # select screen + in-run

# A weapon of her own. The key is the base's graphic object; `rsmm
# export-character Piper` lists it as an attachment.
[content.weapons."Weapon In Left Hand Mesh"]
model  = "art/nyx_flute.glb"
albedo = "art/nyx_flute.png"

# Her own moves: a clip of Nyx's alone, the base keeps its own.
[content.animations.Piper_Dash_Default]
source = "art/nyx_moves.glb"
clip   = "Piper_Dash_Default"             # the action's name in the .glb

# Outfits fill the skin slots after Default, in order.
[[content.outfits]]
name   = "Frost"
albedo = "art/nyx_frost.png"

[[content.outfits]]
name   = "Mercenary"
model  = "art/nyx_mercenary.glb"      # a body of its own
albedo = "art/nyx_mercenary.png"

# Her numbers. `rsmm export-character Piper --list-values` lists them.
[content.values]
"Ultimate Power 2 Cooldown Max" = 30
"Trait Ability Pets Per Spawn Default Amount" = 3
"Hero_Piper_Projectile/Lifetime Duration" = 0.8   # one entity only

# What her abilities use: a VFX, a sound, a mesh, anything her entities name.
[content.references]
"Settings\\Heroes\\Hero_Piper_FX\\Piper_Note_Day_01.vfx.ot" = "Settings\\Heroes\\Hero_Juliet_FX\\Juliet_Basic_Bullet_Trail_01.vfx.ot"

# How her abilities are wired: copy, set and rewire parts, by the names
# `rsmm entity-graph Piper` shows. Applied in order.
[[content.abilities]]
clone = "Ability Secondary"          # a group
as    = "Echo"                       # new group; each part gets " Echo"

[[content.abilities]]
set   = "Primary Ability Shots Delay.value"
value = 0.2                          # on a linked number, replaces the link

[[content.abilities]]
entity = "Ice_Clone"                 # another file of the family
set    = "Explosion Attack Traverser.obj_2[3]"
value  = 4.0                         # the n-th number inside a part's settings

[[content.abilities]]
link  = "Primary Ability Shoot Timer.on_end"
to    = "State Secondary Ability Echo"
```

To copy parts under exact names, use `clone = { "Source Part" = "New Part" }`.
The map can include multiple parts and works with `from` for copies from
another entity. `rsmm lint` warns on the deprecated list syntax, with removal
planned for late December 2026. To migrate, map each source to its existing
`rename` value or to the source name plus its suffix (by default `" Copy"`,
or a space followed by `as` when set). Keep `from` and `entity` if the step
uses them.

Use `each = [first, last]` to write a numbered run of edits. Both endpoints
are included, and RSMM applies the expanded steps in ascending order. Replace a
number in a name or other string with `{n}`, including in clone map names.

```toml
[[content.abilities]]
each = [1, 3]
set = "Bleed {n} Multiplier.value"
values = [1.0, 1.1, 1.2]
```

Use `value` to give every step the same value, or `values` on a `set` step to
give one value per index. A range can expand to at most 10,000 edits.
`rsmm lint` suggests `each` when it finds three or more consecutive numeric
`set` edits that differ only by a number in the target and their values.

- **`name` / `description`** are added to the base's text bank as
  `Hero_<id>_Name` / `Hero_<id>_Desc` in every language (English text for all
  of them), and the new herodef points at them.
- **`model`** is the body. Start from `rsmm export-character Piper`, edit the
  mesh in Blender on Piper's skeleton, and export. Bones are matched by name,
  and a weapon left in the file is ignored (it is a separate object in game).
  Every skin slot shows this body.
- **`albedo` / `mra` / `normal`** replace the maps of the body material. A map
  you leave out keeps the base's.
- **`portrait`** replaces the select-screen and in-run portraits. It is the
  riskiest field: a UI texture under a new name once hung level load (a POI
  minimap icon), so try it separately.
- **`weapons`** gives a weapon its own mesh (`model`, a static mesh) and/or
  maps (`albedo`, `mra`, `normal`). Only this hero carries it; the base keeps
  its own. The mesh is used exactly as authored, in the weapon's own space:
  export it ON ITS OWN with its object transform cleared, not while it is
  parented to the hand bone of an `export-character` file (the cooker bakes
  object transforms, so a weapon exported in the hand ends up offset).
- **`animations`** cooks each clip under a new name (`Nyx_Piper_Dash_Default`)
  and points only this hero's entities at it. The `animation` kind replaces a
  clip for everyone who plays it; this does not. Keys are the base's clip
  names, as `rsmm export-character` prints them. A `.glb` path alone means the
  action carries the clip's own name.
- **`outfits`** are more skins, each with its own `name` on the skin page.
  An outfit is the Default look wearing its own body maps, and with `model` it
  gets a body of its own too, rigged like `model` (to the base's skeleton).
  Outfits take the skin slots after Default in order, and the slots after them
  show Default. They may show as locked: the base's skin unlocks do not carry
  over to a new hero.
- **`values`** sets the hero's numbers: cooldowns, durations, radii, damage
  multipliers, pet counts, projectile lifetimes.
  `rsmm export-character <Base> --list-values` lists what can be set and in
  which entity. A bare label sets it everywhere; `<Entity>/<Label>` sets it in
  one entity only. A misspelt label fails the build.
- **`references`** swaps anything the hero's own entities name: another VFX, a
  sound event, a mesh, a clip. Each new resource's preloads are borrowed from a
  shipped cache that already loads it. A resource no shipped cache lists is
  refused, because an unlisted preload crashes the game at load.
- **`skills`** gives the hero talent and ability cards of her own:
  `[content.skills."Dash Trap"]` (a talent, as its `Skill Controller` names
  it) or `[content.skills."Ability Power"]` (an ability slot), each with
  `name` and/or `description`. The base hero keeps his cards. The number of
  talents is fixed, so this relabels a slot; change what the talent does with
  `abilities` (its parts are the `Skill <talent>` group). Keep the card's
  `{N}` placeholders and `#…@` keywords: the numbers come from the card's own
  String Format.
- **`placeholder`** (a PNG, a flat pink by convention) paints every piece of
  art the hero still borrows from its base: each character material (body,
  gear, companion, every skin), every ability and talent icon, the HUD
  images, and the book's portraits, skin icons and codex pictures. Whatever
  is still pink in game is what is left to make. `albedo`, `weapons` and
  `portrait` win over it. Story pages the hero does not write itself read as
  pages still to write.
- **`effects`** gives the hero particle effects of its own. Every effect in
  the base's own FX folder (Beowulf has 99) is copied under the hero's name
  with its own materials and textures, recoloured to a tint at each colour's
  own brightness, so shapes and transparency stay. The recolour reaches the
  colour textures (never masks or surface data), the materials' colours and
  the effect's own colour ramps, which are what make fire orange:
  `[content.effects."*"]` `tint = "#7ad0ff"` for all of them, or
  `[content.effects.Beowulf_Shockwave_Front_01]` for one. With `placeholder`,
  effects given no tint turn pink. Effects shared with every hero
  (`Common_FX`) are never touched.
- **`hide`** lists meshes the hero does not have, by name (`"Wyrm_GEO"`,
  Beowulf's dragon) or full path. Each is swapped, in this hero's entities
  only, for an invisible copy: the same mesh on the same skeleton, shrunk to
  about a thousandth. Everything attached to its bones keeps working, so the
  dragon's fire still comes, just from nowhere visible. Its sounds stay.
- **`memoirs`** is the book's story pages, in order: `[[content.memoirs]]`
  tables with `title` and `text` (Beowulf has 7). A page left out keeps the
  base hero's story, or shows a placeholder when `placeholder` is set. The
  narration audio stays the base's.
- **`abilities`** edits how her abilities are wired. An ability is a graph of
  parts (states, timers, tests, spawners, values) inside the hero's entity;
  `rsmm entity-graph Piper --group "Ability Secondary"` lists one ability's
  parts and links, and `--show "<part>"` shows a part's fields by name. Each
  step is one of the steps below.

  Some parts have readable field names: damage records, ability and talent
  controllers, counters, animations and the damage-over-time owner. On those
  parts, `--show` prints `damage_multiplier (value_28)`. A step can name the field
  either way: `"Bleed Damage.damage_multiplier"` and `"Bleed Damage.value_28"` are the
  same field. A name ending in `?` is a best guess from the shipped data. A
  field name the part doesn't have fails the build, and the error lists the
  names it does have. After `rsmm apply`, `rsmm lint` lists the positional
  names in your manifest that have a readable one. `snap_direction?`,
  `has_cooldown?` and `alternate_input` (now `use_alternate_input`) are
  former names that still work, and so are the damage record's `base_damage`
  (now `flat_damage`), `damage` (now `damage_multiplier`) and `on_kill` (now
  `on_character_killed`; `on_kill_or_destroy` is the base class's kill event,
  props included).

  | Part | Readable names |
  |---|---|
  | Damage record | `flat_damage`, `pushback_scale`, `knockback`, `pushback_duration`, `pushback_direction_mix`, `full_force_distance`, `zero_force_distance`, `impulse_radius`, `linear_impulse`, `radial_impulse`, `impulse_rotation?`, `on_damage_dealt`, `on_kill_or_destroy`, `only_damage_master`, `network_prediction`, `pull_start_speed`, `pull_target`, `displacement_mode`, `pull_max_speed`, `pull_duration`, `pull_acceleration`, `pull_slow_down_distance`, `pull_snap_on_timeout`, `pull_deceleration`, `hit_feedback?`, `stun`, `damage_multiplier`, `on_impact_no_effect`, `use_owner_base_damage`, `stagger`, `on_hit`, `on_character_killed`, `on_non_character_impact`, `ability_type`, `debuffs`, `can_crit`, `stopped_by_intangible`, `can_be_blocked`, `interrupts_interaction`, `on_first_hit`, `pet_damage`, `on_blocked`, `ignore_invincible`, `ignore_armour`, `ignore_status_effects`, `on_hit_method?`, `ignore_shield`, `owner`, `delayed_damage_ratio`, `extra_values` |
  | Ability controller | `ability_type`, `state`, `send_end_event`, `cooldown`, `freeze_cooldown`, `duration`, `charges`, `interruptible`, `disable_move`, `snap_direction`, `consume_charge`, `ignore_input`, `alternate_input_icons`, `hold_repeats`, `enabled`, `has_cooldown`, `background?`, `desc_format`, `name`, `flags`, `use_alternate_input`, `show_alternate_glyph`, `skill_controller`, `has_display_max_cooldown`, `display_max_cooldown`, `show_counter`, `counter`, `send_used_event`, `can_be_cursed`, `direction_source`, `custom_direction`, `stop_on_release`, `finish_when_removed?`, `type_from_flags`, `type_label`, `on_used` |
  | Talent controller | `hero_controller`, `state`, `skill_type`, `name`, `icon`, `quest_count`, `quest_max`, `highlight?`, `desc_format`, `tips`, `cooldown`, `cooldown_timer`, `on_rarity_changed`, `before_upgrade`, `after_upgrade`, `on_chosen`, `locked`, `locked_text` |
  | Counter | `start`, `on_full`, `max`, `events` |
  | Animation | `player`, `root_motion`, `speed` |
  | Damage-over-time owner | `ignite`, `bleed`, `poison`, `ignite_explosion`, `lightning_explode`, `lightning_bolt`, `rose_seed`, `rose_seed_2?`, `chilled` |
  | Projectile attack | `hit_delay`, `width`, `damage`, `on_hit`, `on_gpn_collision`, `on_physic_collision`, `collision_damage` |
  | Continuous attack | `controller`, `delay`, `release_duration`, `state`, `on_tick` |

  - `clone = "<group>"` + `as = "<new group>"` copies a group under new part
    names (`suffix`, default `" " + as`). Use a clone map to name individual
    parts. Links among the copies point at the copies, and everything they own
    is copied too.
    `from = "Juliet"` copies from another hero. A part that is an override of
    an inherited part is refused unless `as_new = true`: the copy then drops
    the override and becomes a new part, and the clone map must give it a new
    name.
  - `set = "Part.field"` + `value`: a number, a bool, or `[x, y, z]`. A
    resource slot (a mesh's material) takes an asset path, or `"mat:<name>"`
    for one of the hero's own materials (`frame.materials`). A blank slot
    that reads its resource from another part is refused: set that part.
    `"Part.field[n]"` sets the n-th number (or `[x, y, z]`) inside an object
    field, as `--show` prints them; with a text `value` it replaces the n-th
    string instead, e.g. `set = "My Spawner.template[1]"` with
    `value = "Heroes\\Hero_Beowulf\\Hero_Beowulf_Shockwave.entity.ot"` makes
    a spawner spawn something else.
  - `link = "Part.field"` + `to = "Other Part"` (`""` for nothing); a list
    element is `"Part.list[0]"`, and `"Part.obj[n]"` is the n-th reference
    inside an object field (`--tokens` lists them, empty ones included).

    **Turning a spawn.** A spawner's own yaw fields (`position[8]`,
    `transform[5]`) are ignored for a hero's ability spawn: four shockwaves
    turned that way all went the way the hero faced. The game turns a spawn
    the way Piper fans her notes: the spawner reads a 3D node, whose Y angle
    (radians) comes from a value. Copy a spawner together with its node
    (map `"Attack Shoot Projectile Spawner 02"` and `"Attack Shoot 3d Node 02"`
    to names ending in `" Copy"`)
    and point the node's angle at a value of your own
    (`link = "Attack Shoot 3d Node 02 Copy.locator[5]"`).
  - `add_link = "Part.list"` + `to`, and `remove_link = "Part.list[i]"`.

    A state's lists, in the order the game runs them: on entry it switches
    off `on_enter_deactivate`, switches on `activates`, then
    `on_spawn_activate` or `no_spawn_activate` (both deprecated by the game),
    and holds `while_active` on while the state lasts. On exit it switches
    off `while_active` and `on_exit_deactivate`, then switches on
    `on_exit_activate`.

    Some fields had guessed names until their meaning was found, and the
    old names still work: `deactivates?`, `list_2`, `on_exit?`,
    `disables_while_active?` and `on_enter?` on a state; a tester's `ref_2`,
    `ref_4`, `ref_6` and `ref_7` (`deactivate_on_false`,
    `deactivate_on_true`, `while_true`, `while_false`); a timer's `bias?`,
    `state` and `ref_tail?` (`random_deviation`, `on_end_deactivate`,
    `on_tick_deactivate`). `--show` prints the current names.
  - `override = "Part"` + `from = "<ancestor entity>"`: the hero's own
    version of a part it INHERITS (from `Hero_Common`, `Hero_Alt_Form_Common`,
    ...). The copy replaces the ancestor's part; a `clone` would be a second
    part the game builds next to it. Change it with `set` steps after. Blood
    Wolf starts as the wolf this way:
    `{ override = "Initialize In Default Form Value", from = "Heroes/Hero_Common/Hero_Alt_Form_Common" }`
    then `{ set = "Initialize In Default Form Value.value", value = false }`.
  - `add_subobject = "Part.list"` appends a copy of one sub-object (a damage
    record's debuff, an effect's FX setup): `donor_index = i` copies entry
    `i` of the same list; `from` + `donor = "Other Part.list[i]"` copies one
    from another entity. `replace_ref = { "Their Part" = "Your Part" }`
    re-points the copy's links (keys are the donor's part names).
    `replace_subobject = "Part.list[i]"` takes the same `from` / `donor` /
    `replace_ref` and puts the copy IN PLACE of entry `i`, so whatever picks
    that entry (an Fx selector) now gets the copy. Both refuse a sub-object
    that owns sub-objects of its own.
  - Building blocks, each one step that writes what used to take a dozen:
    - `targets = "Spread"` + `radius = 4.5`, `count = 3` (0: every enemy in
      range): "Spread Target Computer" picks that many enemies around the
      entity, with its own "Spread Traverser", "Spread Radius" and "Spread Max
      Targets". `to = "<state>"` switches them on in that state;
      `hit = "<damage part>"` adds "Spread Target Attack", which hits the
      picked enemies (activate it when the hit should land). Use it instead of copying Juliet's ricochet target
      computer: hers is wired to a traverser that is no radius, so every copy
      needed another hero's shape patched in.
    - `notify_owner = "MY_EVENT"` + `to = "<state>"`: the owning hero receives
      named event MY_EVENT each time the state runs (a bomb telling its hero it
      killed something, for a talent's listener). It reaches the owner only:
      on the hero itself it reaches no one.
    - `notify = "MY_EVENT"` + `to = "<state>"`: broadcasts named event MY_EVENT
      each time the state runs, so the hero's own `event = "MY_EVENT"` hook can
      follow any of its states (played 2026-12-12: 41 sends, 41 heard). Every
      entity listening for MY_EVENT hears it, so give it a name only your hero
      uses. Untested: in co-op, a second player on the same hero hears it too.
    - `listen = "MY_EVENT"` + `to = "<state>"`: switches that state on each time
      this entity hears named event MY_EVENT. On the hero itself, a hook with
      `event = "MY_EVENT"` does the same and can run steps.
    - `no_damage = "<damage part>"`: the part deals no damage, crit, stagger or
      push; its debuff list stays, so a zero-damage contact can still plant a
      debuff.
  - An animation's timeline: `set = "Anim Part.cinebloc[i].start"` moves when
    bloc `i` fires (seconds), and `link = "Anim Part.cinebloc[i]"` with
    `to = ""` unlinks the part that bloc acts on (or `to` another part).
  - A tester's condition: `link = "Some Tester.test"` + `to` re-points the
    state its test reads.
  - Raw bytes: a `bytes_N` field takes a hex string of exactly its size
    (`value = "00 00 80 3f"`); a one-byte field also takes 0..255 or true/false.
  - A link to a part this file does not define but already references (one a
    parent entity owns) resolves by that part's name, when the name is
    unambiguous.
  Add `entity = "FX"` to a step to edit another entity of the family.
  An edit that reaches a shipped resource no step recorded (a part of another
  hero your links now read) needs it preloaded: list it in the hero's
  `borrow = ["Heroes/Hero_X/Hero_X.entity.ot"]`; the build refuses one no
  shipped preload cache lists. An entity your mod ships in its own `assets/`
  is read from there and needs no borrow.
  The **Abilities** tab of `rsmm editor` builds these steps for you.
  It opens on **Numbers**: every number the chosen ability uses, by name
  (type a value, press Enter; ↺ resets it). The **Diagram** tab draws the
  ability as a graph of parts for re-pointing links and copying groups. Every
  change is re-checked straight away; press *Copy manifest code* and paste it
  into the manifest.
  Every edit is checked before anything is written, and the build fails
  rather than install an ability that cannot work: a link into an entity the
  hero does not carry (copying Juliet's secondary drags links into
  `Hero_Romeo_Juliet_Common`, which a hero built on Piper does not have), a
  part left owning nothing, a number re-pointed at a value of another type.
  The check proves the wiring is sound, not that the ability plays the way
  you meant: that is still a playtest.
- **`[[content.attacks]]`**: an attack of the hero's own that replaces an
  ability slot, declared instead of wired step by step:

  ```toml
  [[content.attacks]]
  id        = "Crescent"             # its entity is Hero_<hero>_Crescent
  slot      = "special"
  model     = "art/crescent.glb"     # static mesh, glTF +Y = direction of flight
  albedo    = "art/crescent_alb.png" # mra / normal optional
  speed     = 16
  lifetime  = 0.9                    # seconds
  beats     = [[0, 180], [90, -90]]  # each beat's angles, 0 = where the hero faces
  delay     = 0.4                    # seconds between beats
  animation = "art/cast.glb"         # replaces the slot's clip (`clip` = its name)
  ```

  The projectile is a new entity of the hero's own on the engine's generic
  hero projectile (physics, hits, piercing, damage and despawn come from
  it), with the mod's mesh and maps, the hero's own trail and impact effects
  (tinted by `effects`) and the base's projectile sounds. Each angle fires
  from a copy of the base's projectile spawner and 3D node, turned by the
  node's angle (see *Turning a spawn* above). Beat 0 fires when the slot is
  used and each later beat on a timer inside the slot's state, so the
  slot's animation must last until the last beat. Damage is the generic
  projectile's for now. Supported bases so far: Piper (`slot = "special"`).
- **`own_entity = true`** is implied by every field above except `name`,
  `description` and `portrait`. The hero gets
  its own gameplay entity: every `Hero_<Base>*` entity (the hero, FX, pets,
  projectiles, skins) is cloned as `Hero_<id>*` with its paths and scopes
  renamed, and a new alias in `ApplicationSettings.ot` binds the skins to it.
  The whole family has to move together, because a pet or a projectile reads
  its owner's values by the owner's template name. With its own entity, the
  hero's abilities and values are its own to change later.

**Prove it.** A portrait named after your hero, your body and texture when you
pick it, and the base's abilities (Piper's rats and notes) working in a run.
How the pieces connect is written up in `docs/_re/kinds/heroes.md` under "How a
hero is assembled from data".

### Building abilities from blocks (`kit`)

A hero built on a shipped one can take a `[content.kit]` table (written in
`manifest.toml`; the editor's **Hero** tab edits heroes written from scratch,
below): a hero's form and, per button (`attack`, `power`, `special`, `defense`, `ultimate`, `ultimate2`,
`trait`, `dash`), `"none"` or a new ability made of blocks that run top to
bottom:

```toml
[content.kit]
form = { lock = "alt" }            # two-form heroes (Scarlet): "alt" or "base"
dash = "none"
power = { replace = true, steps = [
    { anim = "Characters\\Heroes\\RED\\Animations\\Skills\\RED_Wolf_Dash_Default.fbx" },
    { fire = "Heroes/Hero_Piper/Hero_Piper_Ghost_Note_Projectile", angles = [-20, 0, 20], damage = 150, burn = 4, explode = 3 },
    { wait = 0.3 },
    { repeat = 3, every = 0.15, steps = [
        { fire = "Heroes/Hero_Juliet/Hero_Juliet_Projectile", ricochet = 3 },
    ] },
    { fire = "Heroes/Hero_Snow_Queen/Hero_Snow_Queen_Projectile", reads = { "Skill Seeking Available" = true } },
    { hit = { radius = 6, damage = 200, delay = 0.2 } },
    { heal = 20 },
] }
```

- **`fire`**: any shipped projectile or attack, an enemy's included. `angles`
  fan it (degrees, 0 = facing), `offsets` set shots side by side (metres),
  `speed`, `auto_aim = true` steers the initial shot toward the nearest
  enemy within 10 m (firing straight ahead when none is in range; cannot be
  combined with `angles`), and `select = [{ when = "<state>", entity = "<entity>" }, ...]`
  picks the first matching conditional entity to spawn via `oCEntitySelectorToSpawnEntityCpnt`,
  falling back to `fire` when none holds (`when` can name any state, tester, or bool value on the hero). Projectiles also take `damage` (%), `lifetime` (s), `size`,
  `width` (path-hit sweep width in metres, `0.1..20`, via `GpnProjectileAttack`),
  `knockback` (-50..50; below 0 pulls enemies in), `stagger`, `explode`
  (radius), status effects `burn`, `poison`, `root` (seconds) and `curse`, `vulnerable` (`true`), set per shot on the
  generic projectile model (`vulnerable` sets `Projectile_Model`'s `Hero Is
  Vulnerable` flag rather than enemy `Vulnerable`; use an `own:` projectile or
  `add_status` for enemy `Vulnerable`). `ricochet` (bounces) and `ricochet_damage` (%)
  work on Juliet's projectiles. A projectile that reads its own hero
  (the Snow Queen's shard: seeking, each hit REFRESHING its lifetime) fires
  as a copy of your hero's own;
  `reads` sets those numbers (`{ "Skill Seeking Available" = true }`), each
  defaulting to the original hero's.
- **`hit`**: an area attack at that moment (`radius` m, `damage` %, `delay` s).
  On a frame hero its damage counts as the button's (in a talent action, as
  the action's `on` ability's), so per-ability talents and the damage meter
  see it there. In `frame.hooks` it counts as SPECIAL, as the shipped area it
  copies does.
- **`zone`**: a lasting ground zone spawned at that moment (`radius` m,
  default `5`; `damage` %, default `25`). It stays at its cast point when the
  hero moves away, ticks damage credited to the hero, and despawns when it
  expires. Like `hit`, its damage counts as the button's (or action's `on`)
  ability.
- **`lob`**: a ballistic lobbed projectile launched in an arc toward a point
  ahead of the hero (`distance` m, `1..30`, default `8`; `radius` m, default `4`;
  `damage` %, default `100`). It computes launch speed via a ballistic computer
  and explodes on landing, credited to the button's ability. For `hold = true`
  buttons, replace `distance` with `min_distance`, `max_distance`, and optional
  `hold_time` (s, `0.1..10`, default `1.0`): a short tap lobs at `min_distance`,
  holding increases the range to `max_distance`, and releasing fires. A `wait`
  before the lob delays the start of aiming. Use only one ranged lob per
  button, counting repeats. Use a fixed `distance` for other buttons and
  talent actions.
- **`target_attack`**: a single-target attack that picks the nearest valid
  enemy within `range` metres (`0.5..30`, default `10`) and deals `damage` %
  (`0..5000`, default `100`) directly to that target without area spillover,
  credited to the button's ability. Add `chain` (`1..20` jumps) to bounce from
  target to target, with optional `chain_range` m (`0.5..30`, default `range`),
  `chain_delay` s (`0..5`, default `0.15`), and `chain_damage` % (`0..5000`,
  default `damage`); the chain ends cleanly once `chain` jumps finish or no
  valid next target is in range.
- **`teleport`** moves the hero to a nearby ground position. Use
  `{ teleport = { distance = 6 } }` to aim ahead, or set
  `target = "enemy"` to pick a nearby enemy within that distance.
  `distance` is in metres (default 8, range 0.5–30).
- **`move`** moves the hero along its facing for a short time. Use
  `{ move = { speed = 8, duration = 0.5 } }`. Speed is in metres
  per second (default 9, range 0.5–30) and duration is in seconds
  (default 0.3, range 0.05–10). Add `direction = "aim"` to turn the hero
  toward the cursor when the move starts, as the dash does with "Dash at
  cursor"; the move then holds that line. Use it after a step that turns the
  hero, such as
  `teleport = { target = "enemy" }`. The default is `"facing"`.
- **`beam`**: a continuous raycasted beam forward along aim (`range` m, `1..50`,
  default `15`; `width` m, `0.2..10`, default `1.5`; `damage` %, `0..5000`,
  default `25`; `duration` s, `0.05..30`, default `1.0`; `tick` s, `0.05..5`,
  default `0.2`). A wall raycast terminates both the visual beam and its line
  damage at obstacles/walls, and a ground raycast + end-position operation pins
  the beam end to the ground height. Supports `forward` offset (`-30..30` m).
- **`clamp`** on a zone with a positive `forward` distance places it on
  the ground at the first wall or at the requested distance, whichever is closer.
- **`spread`** on a fire step places a volley on nearby enemies, with
  remaining shots spread around the caster. Use `spread = { count = 3, radius = 4 }`.
  `count` is 1–6 and `radius` is the fallback spread radius in metres (0.5–30).
- A hero-owned projectile can use `follow = true` to follow targets using
  pathfinding, `return_after = 0.5` to curve back to its owner via steering
  after half a second, or `boomerang = 0.5` (or
  `boomerang = { after = 0.5, speed = 15, catch = 1.0 }`) to snap straight back
  toward its owner and despawn on catch. Choose one of these or `homing`. The
  return time must be earlier than the projectile's lifetime.
- **`forward`** (on `fire`, `hit`, `zone`, and `beam`): how many metres ahead of the hero
  the shot starts or the area/zone lands (`{ hit = { radius = 3 }, forward = 2.5 }`:
  where the axe comes down). Negative is behind.
- **`heal`**: health, in the units of the hero's own heals.
- **`stance`** (a frame hero with `frame.stances`): switches to that stance,
  `{ stance = "Ice" }`, or on to the next one, `{ stance = "next" }`. See
  [Stances](#stances).
- **`summon`**: an enemy that fights for you, spawned ahead of the hero:
  `{ summon = "Enemies/Wolves/Standard_Wolf_Timber" }` (also
  `Standard_Wolf_Dire`, `Elite_Wolf_Alpha`). The hero gets a copy of it on the
  allies' base (`Ally_Model`, as Sun Wukong's clone and Kintaro's bear) with
  every attack turned on enemies. By default, the summon seeks enemies on
  its own. Add `follow = true` to have it follow the hero between fights.
  Set `lifetime` in seconds to limit how long it stays. For a Timber Wolf
  that closes in before biting, set `attack = "Bite"` and `attack_range = 1.8`.
- **`pets`** lets you start a run with one to four companions. For example,
  `pets = { entity = "Enemies/Wolves/Standard_Wolf_Dire", base = "ally", count = 2, button = "trait" }`
  gives you two Dire Wolves. They look for nearby enemies, fight, and return
  when combat ends or they stray more than 15 m from you. Press Trait to send
  them toward the cursor with a mouse or recall them with a controller.
  Omit `button` to let them fight on their own and keep your usual Trait.
  The default `base = "pet"` uses Piper's attack orders. Set `aggro = true`
  to repeat those orders during combat.
- **`anim`**: one of the base hero's own clips plays instead of the button's.
- **`replace = true`** cuts the button's own hits and spawns, keeping its
  animation and flow.

Each block is built from parts the base already has (its projectile spawner,
timers, spawner values), so what a base cannot do is refused with the reason
when you save. **None of this is proven in game yet** (2026-10-29): the open
questions are whether enemy projectiles fired by a hero hurt enemies, and
whether the status flags take effect.

#### Buttons of a hero written from scratch

:::tip[In the editor]
`rsmm editor --tab hero` (and the web editor's **Hero** tab) edits every part
of a hero written from scratch: rig and body, buttons (hits, combos, steps,
buffs, hold, charges, lent templates), talents, ultimate cards, projectiles,
effects, animations, animation slots and memoirs. Keys without a form of their
own (`sounds`, `entities`, `pets`, `edits` ...) are edited as JSON. New to it?
*Fill in a starter hero* writes a whole hero on the rig you pick (every button
on the rig's moves, effects, talents, a portrait) that builds as it is. Every
file field has *Upload…* (copies a `.png`/`.glb` into the mod's `art/`) and a
starter: the rig's body or texture, a rig clip as a `.glb` to re-pose, a drawn
effect shape, the game's own picture to paint over, a plain bolt or a hand weapon.
They are written from your own install; nothing is downloaded. Saving
rewrites only what changed, so your comments in `manifest.toml` stay. **Check**
runs the fast checks `rsmm apply` makes; **Build check** builds every file into
a throwaway folder (about half a minute) and shows what the build said.
:::

A hero with no `base` (`[content.frame]`) writes each button from data,
`[content.frame.abilities.<button>]`: its `clip`, `duration`, `cooldown`,
`name`/`description`, and `hits`, bursts around the hero at set times. A hit
can do more than damage:

```toml
[content.frame.abilities.power]
clip     = "anim:Timber"
cooldown = 6
icon     = "art/ui/timber.png"
hits     = [ { at = 0.45, radius = 3.5, damage = 350, stun = 1.0, knockback = 60, stagger = 20 } ]
steps    = [ { wait = 0.45 }, { hit = { radius = 3, damage = 250 }, forward = 2.5 } ]

[content.frame.abilities.trait]
clip = "anim:Bean"
hits = [ { at = 0.9, radius = 5, damage = 300, status = "Rooted" } ]
```

A button moves the hero only through its clip: the `DEF.RootMotion` bone's
forward travel (root motion), as every shipped attack lunges. A clip animated
in place attacks standing still. `travel` on the animation adds the step
without re-animating it:

```toml
[content.frame.animations.Chop]
source       = "art/anims/jack_Chop.glb"
template     = "Romeo_Attack_Default_Step_1"
travel       = 1.5      # metres forward, fast at first, easing out
travel_until = 0.35     # seconds; default 55% of the clip
```

- `damage` in `hits` is a percentage of a normal hit (`100` deals 10 at base
  attack). `arc` is the total cone angle in degrees centered ahead of the hero
  (`0` = full circle); `forward` is only on `steps` (`hit`, `zone`, `fire`, and `beam`),
  not `hits`.
- `stun` (seconds), `knockback` and `stagger` are fields of the hit's damage
  record; `knockback` is -200..200, and below 0 it pulls enemies in. Four more
  keys shape the push, each written when you give it (0 included) and left at
  the damage record's 0 when you don't: `pushback_direction_mix` (-1..1; 0
  pushes away from the impact, 1 along the attack), `full_force_distance` and
  `zero_force_distance` (0..30 m; the push fades linearly between them) and
  `pushback_duration` (0..1 s; 0 is one impulse). `fire` steps don't take
  them: Projectile_Model holds these four as plain numbers no spawner value
  reaches. `status`
  puts `Rooted`, `Weak`, `Vulnerable`, `Bleed`, `Chilled` or `Ignite` on whoever it hits (a copy of a shipped debuff, on only while the
  button runs). `Marked`, or a [status of your own](#status--a-status-of-your-own-with-a-hud-icon)
  named `"<mod id>:<Name>"`, also needs `status_duration` (seconds); a status of
  your own takes an optional `status_amount`:
  `{ at = 0.3, radius = 4, damage = 100, status = "mymod:Marked", status_duration = 4 }`.
- `pull_to = "hero"` pulls every enemy the hit reaches to the hero, as the
  tentacle's grapnel pulls to a point of its own. It sets the damage record's
  `displacement_mode` to 1 and `pull_target` to the hero's root node.
  `pull_speed` (10..60, default 50), `pull_duration` (0.5..1 s, default 0.6) and
  `pull_acceleration` (100..200, default 100) tune the pull; the defaults are the
  grapnel's, and the ranges span the five shipped pull-to-point records. Add
  `stun` of at least the pull's duration to hold enemies while they travel (the
  shipped pulls stun 0.5 to 0.7 s). `pull_to` can't be combined with a
  non-zero `knockback` or the four push keys. Without `pull_to`, the other
  `pull_*` keys are refused.
  `{ at = 0.3, radius = 6, damage = 100, stun = 0.7, pull_to = "hero" }`.
  Pulled enemies stop at the hero and stay there; a negative `knockback` throws
  them past.
- `while_values` changes a hit's numbers while a condition holds. Its `when`
  takes one of `during`, `stance`, `state` or `status`, as a
  [stat bonus](/guides/talent-tutorial-advanced/#the-short-way-add_stats) does.
  The rest are the numbers to use meanwhile, under `damage`, `stun`, `knockback`
  or `stagger`, each within the range of the plain key. Otherwise the hit keeps
  its own number. Piper's Defensive reads its pushback this way while Implosive
  is on. This pulls only while the hit lands during the special:
  `{ at = 0.3, radius = 4, damage = 100, knockback = 40, while_values = { when = { during = "SPECIAL" }, knockback = -40 } }`.
  A strong pull throws a close enemy past the hero: at -60, enemies within 3 m
  came out on the other side.
  A `status` here is one the game tracks itself, so Haste, Poison and Concealed
  are refused. So are `near` and `health`, which need a talent to run them.
- `state` names a state of the hero that stays on once switched on:
  `State <Button> Ability` for each button written from data, its combo steps
  `State Attack Ability Step <n>`, a strike `State <Button> Ability Strike`, a
  passive `State <Button> Ability Passive`, and a talent's own `Skill <Talent>`,
  on while the player owns it. A name the hero does not have fails the build
  and lists the valid ones. The one-frame `Event ...` states and those of the
  base hero and of lent buttons are not offered.
- `bleed = 30` makes the hit apply Bleed that deals 30, in the same units as
  `damage` (30% of a normal hit at the hero's level), spread over 5 seconds. For
  Poison, or to set the time, write `status = "Bleed"` or `"Poison"` with
  `status_damage` and an optional `status_duration` in seconds:
  `{ at = 0.4, radius = 3, damage = 150, status = "Poison", status_damage = 30, status_duration = 4 }`.
  A Bleed without `status_damage` deals nothing (the shipped debuff it copies has
  no amount). Poison always needs `status_damage`. A hit of a button is the
  hero's own, so the hero deals the damage over time.
- `gain` fills a gauge of the hero's own by an amount for each
  enemy the hit reaches (in standard `hits` or `combo` step `hits`), up to the
  gauge's `max`. Declare the gauge under `frame.resources` (one per hero for
  now), optionally setting `color` (`"#RRGGBB"` or `[r, g, b, a]` in `0..1`)
  and `show_value = true` to display the numeric count on the bar:

  ```toml
  [content.frame.resources.Energy]
  max        = 30
  color      = "#3399ff"
  show_value = true

  [content.frame.abilities.power]
  hits = [ { at = 0.3, radius = 4, damage = 100, gain = { Energy = 2 } } ]
  ```

  The gauge shows on the hero's life bar, drawn like Carmilla's blood gauge,
  and starts empty each run. A critical hit gives no extra. The gain was
  played 2026-12-12 (one per enemy hit, stopping at `max`). The bar draws empty
  until your mod's `init.lua` fills it:

  ```lua
  local R = require "rsmm"

  local bar = R.ui.hud.gauge{ widget = "BLOOD_GAUGE", color = "#3399ff", show_value = true }
  R.schedule.every_main(0.25, function()
      local cur, max = R.entity.part("Energy Current"), R.entity.part("Energy Max")
      if bar and cur and max then bar:set(cur, max) end
  end)
  ```

  `R.entity.part("<part name>")` returns the number one of the hero's value parts
  holds, or `nil`. It needs `loader_flags = ["RSMM_ENABLE_HERO_CAPTURE"]` under
  `[mod]`. A resource's parts are named `<Resource> Current` and
  `<Resource> Max`. See [HUD gauges](/reference/lua-api/#hud-gauges-ruihud).

  `gain_on` pays the gain at another moment of the hit, one of the `outputs`
  below: `gain_on = "first_hit"` pays once each time the button is used,
  however many enemies the hit reaches; `gain_on = "kill"` pays for each kill.
  
- Every hit has an event of its own that runs each time it lands on an enemy,
  `Event <Button> Ability Hit <N> Character Impact` (`Event Power Ability Hit
  1 Character Impact` for the power's first hit). `outputs` adds events for
  other moments: `kill` (it killed a character), `kill_or_destroy` (props
  too), `damage_dealt` (it dealt more than 0), `first_hit` (once each time
  the button is used, on the first enemy the hit lands on, however many it
  hits), `blocked`, `no_effect` (the target was invincible or intangible)
  and `non_character` (it hit a prop). Each is named `Event
  <Button> Ability Hit <N> <Output>`, in words: `Kill`, `Kill Or Destroy`,
  `Damage Dealt`, `First Hit`, `Blocked`, `No Effect`, `Non Character Impact`.
  `frame.hooks` starts steps on any of them. `kill` and `first_hit` were
  played 2026-12-12; the others are built from the game's data, not yet tried:

  ```toml
  [content.frame.abilities.attack]
  hits = [ { at = 0.2, radius = 3, damage = 100, outputs = ["kill"] } ]

  [[content.frame.hooks]]
  when  = "Event Attack Ability Hit 1 Kill"        # a blast where it killed
  steps = [ { hit = { radius = 4, damage = 100 } } ]
  ```
- `cost` makes a single-state button spend that gauge: `cost = { <Resource> =
  <amount> }`, above 0 and at most the gauge's `max`. The button starts only
  while the gauge holds at least the amount, and taking it away is part of the
  start (never below 0). With too little gauge the button does nothing and
  its cooldown does not start. A combo, a passive and the dash can't have a
  cost.
  `requires` and a cost that scales with the gauge are not built yet.

  ```toml
  [content.frame.abilities.special]
  clip     = "Characters\\Heroes\\Romeo\\Animations\\Romeo_Power_Default_Out.fbx"
  cooldown = 2
  hits     = [ { at = 0.3, radius = 4, damage = 200 } ]
  cost     = { Energy = 10 }
  ```

  In game, a button with `cost = { Energy = 10 }` and a 30 Energy gauge fired
  three times on a full gauge and refused the fourth press. To watch the
  amount, fill the bar from `init.lua` as shown under `gain` above.
- Every hit counts as its button's damage, so the hero's per-ability talents
  (`Crit chance basic`, `Attack power secondary`, `Increase trait damage for
  each debuff` ...) apply to it.
- `steps` is the kit's timeline above (`fire`, `hit`, `zone`, `lob`, `beam`,
  `target_attack`, `teleport`, `move`, `heal`, `summon`, `stance`, `wait`, `repeat`),
  started by the button. The hero gets its own spawner and aim to
  build from, so projectiles work without a base.
- `template = "<Hero>: <button>"` lends a shipped hero's button whole:
  its states, timing, effects and hit logic, exactly as the game plays it.
  The donor's talents, HUD and resource systems (combo points, charges) are
  cut, and the button runs on this hero's slot. `rsmm templates` lists every
  button (121 at Update 6). Tune it with `values = { "<part>" = <number> }`
  (its damage multipliers, ranges and durations, by part name) and
  `clips = { "<its clip>" = "<new clip>" }`; `frame.edits` can edit any of
  its parts by name afterwards. `cooldown`, `name`, `description` and `icon`
  still apply. `clip`, `hits` and the other keys below don't: a template's
  behaviour is the donor's. When the button spawns an entity that reads the
  donor's own numbers (Melusine's wave reads her wave width and length), the
  hero fires a copy of that entity, and the copy reads the hero's lent parts
  instead. Its reads of the donor's talents find nothing, as they would for a
  hero without those talents. A button that waits for its own button (pressed
  again, let go) waits for the slot's button instead. `release = "<one of its
  states>"` starts that state when the button is let go, once per cast. It
  must name a state of the copy, and the attack slot refuses it. For example,
  Merlin's Cataclysm casts on a second press, and with
  `release = "State Ultimate 2 Primary Out"` it would cast on release. Merlin
  is a paid DLC hero, though, so the build refuses to lend his buttons: the
  example shows the shape only. `release` hasn't been played in game yet.
  A `lend` step also works in a `frame.entities` edit (a summon or a thrown
  thing), not only in the hero's own `edits`; the entity gets its own empty
  event to cut timeline links to. Use a source entity that inherits
  `Character_Common` (such as `Enemies\NPC_Common\Ally_Model.entity.ot`),
  or the build fails on links to parts it doesn't have.
  `omit = ["vfx", "sfx"]` copies the button without its effects and sounds
  (the timing stays), so you can add your own. It also works on a `lend`
  step. Two lent buttons that share parts need the same `omit` list, or the
  build stops. It cuts only the button's own parts: an entity the button spawns
  (Piper's Secondary zone and its ground circle, a projectile) keeps its own
  look and sound. The animation can't be omitted because the clip runs the
  button's timing and ends it; `clips` swaps it.
  The attack button's input value is inferred from shipped basic attacks. A lent button
  that waits for a second press or a release hasn't been played on the attack slot.
  Beowulf's Trait and first ultimate and Geppetto's Secondary also take the
  always-on listeners that their spawned entities report to. Those lent
  listeners haven't been played in game either.

  ```toml
  [content.frame.abilities.power]
  template = "Red: Wolf Primary"      # Scarlet's wolf bite
  cooldown = 6
  values   = { "Wolf Primary Ability Damage Multiplier Default" = 1.0 }
  ```
- `strike = { clip, duration, after }` makes the button a rush that ends in
  a strike, like Scarlet's wolf bite. `clip` is the lunge. It stops at the
  first enemy in reach, and the strike's own clip (hit plus recovery) plays
  there. An enemy already in reach is struck `after` seconds in (default
  0.25). A lunge that reaches no one ends with no strike. `hits` land on the
  strike's clip.
- `intangible = true` lets attacks pass through the hero while the button
  runs, including its strike. A number (`intangible = 2.0`, up to 60) holds
  it only for the first that many seconds.
- `loop = true` loops `clip` for the button's whole `duration` instead of
  playing it once (not on a combo).
- `channel` makes a button a continuous channelled attack
  (`oCDtEntityCpntContinuousAttack`, as Piper's basic attack): `channel = true`
  (default `0.2` s tick), `channel = 0.15` (tick interval in seconds, `0.05..10`),
  or `channel = { interval = 0.15, release = 0.25 }`. The clip loops while held,
  `steps` and `hits` fire every `interval` seconds on `Event <Slot> Ability Shoot`,
  and letting go ends the state after `release` (default `interval + 0.05` s).
  When the state ends, any running beam or move stops, and steps still
  waiting to start are cancelled.
  Cannot be combined with `combo`, `passive`, `strike`, or `hold`.
- A `duration` longer than the clip keeps the button running after the clip
  ends, so later `hits` still apply their `status`. Without `duration` the
  button ends with its clip.
- `passive = true` makes the slot a passive trait: no clip, no cooldown, a
  state that is on from the moment the hero spawns. Its `add_stats` (the same
  list a talent takes) hang off that state, so they always apply.
- `icon` is the button's picture on the HUD: a PNG in the mod
  (`icon = "art/ui/timber.png"`) or a picture the game ships
  (`icon = "Heroes\\Piper\\Ability_Piper_Power.png"`). The
  greyed copy shown while it cools down is made for you (a shipped picture
  uses its own `_Disabled` twin). Without `icon` the button is blank.
- `damage` is a percentage of a normal hit. For scale, the shipped heroes deal
  about 140–180 per basic attack, 250–900 with a power, around 150 per special
  hit (finishers 600–900), and 800–4000 per ultimate hit, with ultimates on a
  60–90 second cooldown.

A `template` that starts with `Characters\\` names a clip of another rig (an
enemy, a summon). The clip is cooked on that rig's bones, written next to the
template, and is not fitted to the hero's body, so only that rig plays it:
`"anim:<name>"` names it in `frame.edits` (an `animatic_clip` step takes the
clip's own length), and a slot or button of the hero refuses it. Names in
`frame.animations` and `frame.materials` are letters, digits and `_`.

`[content.frame.materials.<name>]` writes a material of the hero's own: a copy
of a shipped `template` material with your `albedo`, `mra` and/or `normal`
maps. The template's other maps stay. `"mat:<name>"` names it in
`frame.edits`, so a summon's mesh can wear it without touching the shipped
enemy:

```toml
[content.frame.materials.BigWolf]
template = "Characters\\Enemies\\Wolves\\Textures\\M_WolfAlpha.mat.ot"
albedo   = "art/big_wolf.png"
```

Every file of a hero written from scratch is checked while it is built: each
link must reach a part the hero inherits (through Hero_Common's alias) or one
of its own, and every resource it names must be preloaded. A mistake stops
the build with the part's name, instead of a button that silently does nothing
in game.

Projectiles of the hero's own, `[content.frame.projectiles.<id>]`, are fired
with `fire = "own:<id>"`: each is the engine's generic hero projectile (flight,
hit, despawn) wearing your `model` (a static glb, +Y = flight) and `albedo` /
`mra` / `normal`, with its own `scale`, `lifetime`, `pierce` (`false` stops at
the first enemy hit; default `true`, passes through enemies), `size`, `width`
(path-hit sweep width in metres, `0.1..20`), `pitch`,
`trail` and `impact` effects (any shipped `.vfx.ot`), `splash = <m>` for
area damage of that radius wherever it hits (the projectile base's own splash,
as Piper's Big Shots), and `homing` (`homing = true` or
`homing = { range = 15, turn = 360, speed = 15 }`) to steer in flight toward
nearby enemies (`range` 1–50 m, `turn` 10–1440 deg/s, `speed` 1–100 m/s; pair
with `pierce = false` to stop on the first hit). `gain = { <resource> = <amount> }` fills one of the
hero's `frame.resources` each time the projectile lands on an enemy: the
projectile sends its hero a named event, `RSMM_<HERO>_<ID>_HIT`, and the hero
pays the gain when it hears it (played 2026-12-12: one gain per enemy hit).
Add `gain_on = "first_hit"` to pay once per shot instead, however many
enemies a piercing shot passes through. Speed, damage, size,
explode, knockback and statuses are set per shot in the `fire` step:

```toml
[content.frame.projectiles.Bean]
model    = "art/projectiles/bean.glb"
albedo   = "art/projectiles/props_alb.png"
lifetime = 0.5
pierce   = false
trail    = "Settings\\Heroes\\Hero_Piper_FX\\Piper_Skill_Ghost_Note_Trail.vfx.ot"

[content.frame.abilities.trait]
steps = [ { fire = "own:Bean", angles = [0, 90, 180, 270], speed = 14, root = 2 } ]
```

A projectile glows with the colors of its `albedo`. The maps you leave out are
plain: without an `albedo` it is grey and doesn't glow, without an `mra` it is
rough, and without a `normal` it is flat.

A talent card is dealt at level-up; give 4 or 5 of them `starter = true` for
the pick at the start of a run (a hero with none shows "available in an
upcoming update" on every starting card). `show_counter = true` puts the number
badge quest and stack talents use on the card.

A card's `description` takes the game's own text codes: `#…@` highlights a
word, `&…~` turns a number that grows with rarity green, `$…*` marks a
downside, `• ` starts a bullet and `\n` starts a new line. `{0}`, `{1}` and up
are the card's numbers, in the order the talent's stats are written:

```toml
[[content.frame.talents]]
name        = "Power Edge"
description = "• #POWER@ deals &+{0}%~ damage\n• Max health &+{1}%~"
add_stats = [
  { stat = "Attack power primary", values = [0.10, 0.15, 0.20, 0.25] },
  { stat = "Max health", values = [0.05, 0.10, 0.15, 0.20] } ]
```

The full list is in
[How to write a description](/guides/talent-tutorial/#how-to-write-a-description).

For a hero written from scratch, talents are available at the starting hero
rank by default. Set `unlock_rank` on a level-up talent to require a hero
rank from 1 to 9. Use `0` to make it available from the start. Starter
talents are always open. Ultimate rows follow the same unlock ranks as the
base game, and story pages (`memoirs`) default to ranks 2, 4, 6, 8, 9, 9
and 9. You can also set `unlock_rank` on a memoir. A hero cloned from a
base keeps the base hero's locks.

A hit's `fx` sets the burst's look
(any shipped `.vfx.ot`; the default is the shared explosion, a fire burst).

A talent's `actions` take the same: `{ on = "special", hits = [...], steps =
[...] }` runs each time that ability (or event) fires while the talent is
owned, its hits counting as that ability's damage. Played 2026-12-12 with `hit`
steps on POWER and ATTACK. A step's key goes inside `steps`, so three shots
when DEFENSE is used are
`{ on = "defense", steps = [{ fire = "own:Bolt", angles = [-15, 0, 15] }] }`.
An action needs `hits` or `steps`. Its damage is one number, the same at every
rarity. An ultimate upgrade's card takes `actions` too.

#### Stances

A frame hero can have stances: named modes, of which exactly one is on at a
time, as Sun Wukong's Yin and Yang. Declare them in order; the first is on
when the hero starts.

```toml
[content.frame.stances]
names = ["Fire", "Ice"]

[content.frame.abilities.trait]
clip     = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx"
duration = 0.6
steps    = [ { stance = "next" } ]

[[content.frame.talents]]
name        = "Cold Edge"
description = "In Ice stance, attack power &+{0}%~"
add_stats   = [ { stat = "Attack power", values = 0.3, when = { stance = "Ice" } } ]
```

- `names` holds 2 to 8 names: a letter, then letters, digits and spaces, each
  name once. `next` is taken by the step.
- A `stance` step (in a button's `steps`, a talent's `actions` or
  `frame.hooks`) switches stance: `{ stance = "Ice" }` to that one,
  `{ stance = "next" }` on to the next in `names`, the last going back to the
  first. One `next` moves one stance on.
- `when = { stance = "Ice" }` on an `add_stats` entry gives the bonus only
  while the hero is in that stance. It combines with `during` in the same
  table, and with `after` or `on` beside it.
- The stances are Wukong's state machine (one state per stance, switching
  one on switches the others off). Each is a state named
  `State Stance <Name>`, so `frame.edits` and `frame.hooks` can use them too.

Played 2026-12-26 in the arena with three stances. A TRAIT button with the
`next` step moved one stance per press and wrapped from the last to the first,
a starter card's hook on `{ stance = "Ice" }` started the run in Ice, and an
attack power bonus with `when = { stance = "Ice" }` came and went with it.

A level-up card with `when = { stance = "Ice" }` is offered only while the hero
is in that stance:

```toml
[[content.frame.talents]]
name        = "Deep Freeze"
description = "&+{0}%~ crit damage"
when        = { stance = "Ice" }
add_stats   = [ { stat = "Crit damage", values = 0.3 } ]
```

Once picked, the talent stays owned and keeps working in every stance; put
`when` on its `add_stats` entry too for a bonus that applies in Ice only. A
starter card takes no `when`. Each stance a card names needs at least three
level-up talents to offer, its own and those without a `when` together, because
an empty pick blocks every later one. The build warns about any other stance
with fewer. The compendium lists every card.

Played 2026-12-26: each stance's card entered the offers with its stance and
left with it, a level-up in Fire dealt Fire's card, and a picked Ice card kept
its bonus through all three stances.

A button's `variants` replace it while their stance is on. Each is a whole
button of its own, with its own clip, hits, steps, `combo` and cooldown. The
button itself plays in every other stance.

```toml
[content.frame.abilities.power]
clip     = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx"
duration = 0.9
cooldown = 6
hits     = [ { at = 0.3, radius = 4, damage = 100 } ]

[[content.frame.abilities.power.variants]]
when     = { stance = "Ice" }
clip     = "Characters\\Heroes\\Kintaro\\Animations\\Kintaro_Power_Out.fbx"
duration = 0.9
cooldown = 10
steps    = [ { wait = 0.3 }, { hit = { radius = 8, damage = 60 } } ]
```

- A variant without a `name`, `description` or `icon` shows the button's.
- Talents hear every variant as the same button: `during`, `by` and the
  button's damage stats cover them all.
- A variant's cooldown keeps running while another stance is on.
- A variant that switches stance in its own `steps` ends there. Its later
  steps still run.
- ATTACK, POWER, SPECIAL, DEFENSE, TRAIT and DASH take variants, one per stance. A
  button with variants takes no `template`, `passive` or `cost`, and a variant
  takes no `charges`.

Played 2026-12-26 in the arena: ATTACK's melee hits, POWER's `hit` step and
custom projectile in Ice, POWER's shipped projectile in Fire (with a `speed`),
and a DEFENSE that left Ice half way through.

#### Quest and proc talents

A talent's `quest` counts something while the talent is owned. When the count
reaches `times`, the quest is complete and its reward's stats apply from then
on. The card shows the count (`show_counter` defaults to true). Each count
plays the shared quest feedback, and so does completing the quest. The quest is
Red's, the shape Blood Wolf builds by hand.

```toml
[[content.frame.talents]]
name        = "Power Hunger"
description = "• Quest: kill #12@ enemies with #POWER@ or #Bleed@\n• Reward: &+{0}%~ #MAX HEALTH@"
quest = { count = "kill", by = ["power", "bleed"], times = 12, reward = { add_stats = [
  { stat = "Max health", values = [0.08, 0.12, 0.16, 0.20] } ] } }
```

`per_step` gives stats for every count, from the first one on. The gain is the
count times the card's number, as in Red's own quests, so it stops growing when
the quest is complete and stays. A quest can have a `reward`, `per_step` or
both. This one gives 1% to 4% attack power for each kill and 10% to 25% more at
the 12th:

```toml
[[content.frame.talents]]
name        = "Growing Hunger"
description = "• Quest: kill #12@ enemies with #POWER@\n• Each kill: &+{1}%~ #ATTACK POWER@\n• Reward: &+{0}%~ #ATTACK POWER@"
quest = { count = "kill", by = "power", times = 12, reward = { add_stats = [
  { stat = "Attack power", values = [0.10, 0.15, 0.20, 0.25] } ] }, per_step = [
  { stat = "Attack power", values = [0.01, 0.02, 0.03, 0.04] } ] }
```

A talent's `proc` lands hits each time the hero's hits land or kill, while
the talent is owned. `cooldown` makes it fire at most once every that many
seconds. Its own hits count as no ability's damage, so they never fire a
proc or count toward a quest.

A proc's `when` takes the
[conditions a stat bonus takes](/guides/talent-tutorial-advanced/#the-short-way-add_stats),
and two of its own. `every = 3` fires on every 3rd hit or kill (1 to 99).
`chance` is above 0 and up to 1, so `0.25` is 25%. The proc tests the
conditions first, then counts, then rolls the chance, then checks the cooldown.
A step that fails leaves the later ones as they are, so a failed roll does not
start the cooldown. The count is Piper's Ghost Notes counter. Each enemy hit
counts, even several in one frame, but a proc that passes more than once in a
frame lands its hits once.

```toml
[[content.frame.talents]]
name = "Attack Echo"
proc = { on = "hit", by = "attack", cooldown = 3, when = { chance = 0.25 }, hits = [ { at = 0.1, radius = 2, damage = 50 } ] }
```

- `count` (quest) and `on` (proc) are `"hit"` (once for each enemy a hit
  lands on), `"first_hit"` (once for each hit that lands, however many enemies
  it touches) or `"kill"`. One projectile, `lob`, `hit` or `zone` counts one
  first hit, so three shots that all land count three. A button with several
  `hits` counts one for each of them that lands. `bleed` has no first hit.
  `"first_hit"` was played on 2026-12-31 as a quest's `count`, with melee hits.
- `by` is whose hits count: a button (`attack`, `power`, `special`,
  `defense`, `trait`, `ultimate`, `dash`), `bleed` for Bleed's damage over
  time, or a list of them. Left out, every button counts. A button's hits are
  the ones its own records deal, by the ability they count as, and the ones
  dealt by what it spawns: a projectile (`own:<Id>` or a shipped one), a
  `lob`, a `hit`, a `zone`, and whatever a lent `template` button fires.
  Hits by a summon or a pet are not heard, nor are those of a spawner that
  `frame.edits` lends. Played 2026-12-17 with projectiles, a `lob` and
  Juliet's lent Attack and Power; a spawned `hit` or `zone` is unplayed.
- A quest's reward takes `add_stats` with `stat`, `values` and `percent`.
  The reward is always on once the quest is done, so `during`, `after` and
  `on` are refused there. So are `Invulnerable`, `Intangible` and
  `Concealed`, which last only for a while.
- `per_step` takes the same entries under the same rules. Charges, `More bleed
  damage`, `Bleed duration` and `Convert crit into damage` are refused there;
  give them as a reward.
- The card's numbers run `{0}`, `{1}` and up: the reward's stats first, then
  `per_step`'s, then the talent's own `add_stats`.

Both were played 2026-12-12 and 2026-12-17. The procs fired on their button's
hits and kept to their `cooldown`, and the quests completed and paid their max
health reward. A proc's `when` was played 2026-12-26 on 80 POWER hits:
`every = 3` was full 26 times, `chance = 0.25` passed 24 rolls, `every` worked
with `chance`, `cooldown` and a stance, and `every = 2` fired on the second
kill.

Its pictures are its own when you give a PNG from the mod; anything left out
shows the rig's. A value with `\` still names a picture the game ships.

```toml
[content.frame]
portrait  = "art/ui/portrait.png"     # select screen, in-run HUD portrait
book      = "art/ui/book.png"         # or { standard, active, locked, unavailable }
new_hero  = "art/ui/new_hero.png"     # the "new hero" announcement
skin_icon = "art/ui/skin.png"         # the Default skin's icon in the book
codex     = ["art/ui/codex_1.png", "art/ui/codex_2.png"]   # cycled over the book's slots
banner    = "art/ui/hud_banner.png"   # the HUD's ability banner (else Red's)

[[content.frame.talents]]
name = "Attack Sharp Axe"
icon = "art/ui/sharp_axe.png"         # also on [content.frame.ultimates.<name>]
```

Its effects are written from data too: no shipped effect file is copied.
Each `[content.frame.effects.<name>]` is a list of particle layers; name it
anywhere an effect goes with `fx:<name>` (a hit's `fx`, a projectile's
`trail` / `impact`, a talent action's hit).

```toml
# A sprite of the mod (white shape, alpha = outline), tinted by `colors`;
# `soft = true` fades into the ground; `material` draws a shipped one instead.
[content.frame.effects.WoodChips]
layers = [
  { texture = "art/fx/chip.png", burst = 14, lifetime = [0.35, 0.6], size = [0.25, 0.45], speed = 7, radius = 0.3, rotation = 180, colors = [[0.62, 0.42, 0.24, 1], [0.45, 0.3, 0.17, 0]], grow = [1.0, 0.7] },
  { texture = "art/fx/puff.png", soft = true, burst = 4, lifetime = 0.5, size = 1.5 },
]

# A continuous one, for a projectile's trail.
[content.frame.effects.BeanTrail]
layers = [ { texture = "art/fx/spark.png", rate = 30, burst = 0, duration = 1.0, lifetime = [0.25, 0.4], size = 0.4, colors = [[0.75, 1, 0.5, 1], [0.5, 0.9, 0.3, 0]] } ]
```

Then `hits = [ { at = 0.3, radius = 2.5, fx = "fx:WoodChips" } ]` on a button,
or `trail = "fx:BeanTrail"` on a projectile.

A layer: `burst` particles at once and/or `rate` per second for `duration`
seconds (from `delay`); each lives `lifetime` s at `size` m, flies `speed`
m/s outward, flat, from a ring of `radius` around it (`spread` degrees of it)
plus `up` m/s, starts turned up to `rotation` degrees either way (left out:
any angle), turns `spin` degrees a second, and runs through `colors` (r, g, b,
alpha) and `grow` (size multiples) over its life. Unproven in game
(2026-11-08).

Any picture slot of the hero base takes one too:
`[content.frame.slots."<slot>"] texture = "art/x.png"`. Unproven in game
(2026-11-08).

##### What the rig lends, and what you can change

A hero written from scratch takes more than clips from its `rig`. Each is
what every shipped hero fills in the shared hero base; all unproven in game
(2026-11-13).

- **Sounds.** Footsteps, the hurt voice, death, deathdoor, spawning,
  teleporting and the book's sounds are the rig's (21 slots on Kintaro or
  Scarlet). Name another shipped sound per slot, or `"none"` to keep the
  shared base's generic one:

  ```toml
  [content.frame.sounds]
  "Footstep FMod Event Default" = "Heroes\\Hero_Geppetto\\Hero_Geppetto.entity.ot | Footstep FMod Event Default"
  "Hurt Voice FMod Event"       = "none"
  ```

- **Bone layers.** The move split (upper body acts while the legs walk) and
  the physics layer (fur, cloth, hair) are the rig's, when the hero's body has
  the rig's bones: the rig mesh, or a `model` of your own on that armature.

- **Idle and movement animation slots.** By default the rig lends its idle,
  walk/run, dash, deathdoor and book animations automatically. To override
  idle or movement clips explicitly, set the shared slots under
  `frame.slots`:

  ```toml
  [content.frame.slots."Default Idle Anim"]
  clip = "anim:Idle"

  [content.frame.slots."Default Move Anim"]
  clip = ["anim:Walk", "anim:Run"]     # walk, then run
  ```

##### More a button can do

```toml
[content.frame.abilities.attack]
combo = [                     # two or more steps
  { clip = "anim:Claw1", hit_at = 0.15, link_at = 0.25, exit_at = 0.35, hits = [ { radius = 2.8, damage = 150 } ] },
  { clip = "anim:Claw2", hit_at = 0.25, link_at = 0.45, exit_at = 0.55, hits = [ { radius = 2.8, damage = 150 } ] },
  { clip = "anim:Finisher", hit_at = 0.3, exit_at = 0.9, duration = 1.4, hits = [ { radius = 3.2, damage = 180, status = "Bleed" } ] },
]

[content.frame.abilities.trait]
clip        = "anim:Pounce"     # a clip whose root bone travels carries the hero with it
root_motion = 0.5               # half the clip's travel; 0 = in place (default: all of it,
                                # stopping when the target is in range, as shipped attacks)

[content.frame.abilities.special]
clip   = "anim:Howl"
moving = true                 # may be used while walking
icon          = "Heroes\\Red\\Ability_Wolf_Special.png"
icon_disabled = "Heroes\\Red\\Ability_WOLF_Special_Disabled.png"   # when its name is not "<icon>_Disabled"
```

Set `screen` or `slow_motion` on a button to play the effect on press, or on
a hit to play it when the hit goes off, even if it strikes nobody. For a
combo, put these keys on a hit inside a combo step. A passive has no press
to trigger either effect.

```toml
[content.frame.abilities.power]
clip   = "anim:Slam"
screen = "level_up"           # the level-up screen look, on press
hits   = [ { at = 0.5, radius = 4, slow_motion = { scale = 0.2, hold = 0.3, ramp = 0.6 } } ]
```

`screen` is one of the screen looks the game ships: `level_up`, `hit`, `good`,
`bad`, `revive`, `divine_revive`, `heal` or `skill`. `slow_motion` runs the
game at `scale` (0.02 to 1) for `hold` seconds, then speeds back up to normal
over `ramp` seconds (defaults 0.1 and 0.5). It slows the whole game, like a
hero's death does, not only the hero.

To animate a number of a part over time, copy one of the game's value anims,
give it your own keys with a `curve` step, point the number at it and start it
from a state. Each key is `[time, number]`, with time from 0 to 1 of the
anim's `seconds`, joined by straight lines. This makes the hero swell during
its power:

```toml
[[content.frame.edits]]
clone = { "Level Up Render Setting Intensity Value Anim" = "Body Pulse" }
from  = "Heroes/Hero_Common/Hero_Common"
[[content.frame.edits]]
curve   = "Body Pulse"
keys    = [[0, 1], [0.4, 1.6], [1, 1]]
seconds = 1.2
[[content.frame.edits]]
link = "Character Mesh.value_10"   # the mesh's scale
to   = "Body Pulse"
[[content.frame.edits]]
add_link = "State Power Ability.activates"
to       = "Body Pulse"
```

The same steps copy other parts the game ships. The enemies' debug floating
text draws in the released game too: copy `DEBUG 3D text` and
`DEBUG text string format` from `Enemies/Cultists/Cultists_Model`, cut the
format's link to the cultist with `unlink_reads`, and show the text from a
state's `while_active`.

Each combo step's cadence is timed in seconds from the start of its clip:
`hit_at` is when the hit lands, `link_at` is when the next press chains into
the next step, `exit_at` is when movement (or, on the last step, restarting the
chain) can begin, and `duration` overrides the clip's total length (`attack`
does not use `cooldown` when `combo` is set).

The build checks two timing rules. `exit_at` may not go past the step's length.
On every step but the last, `duration` must be at least `exit_at` + 0.5 s, so
the next press can chain while the step still plays. Left out, `hit_at` is 35%
of the clip's length, `link_at` is `hit_at` + 0.1 s and `exit_at` is `hit_at` +
0.2 s.

A talent's `actions` also fire on `attack` and `trait` now, beside `dash`,
`power`, `special`, `defense` and `ultimate`.

A button set to `"none"` does nothing. The hero keeps no ability on it:

```toml
[content.frame.abilities]
dash = "none"
```

Without a `dash` entry the hero keeps the shared base's dash. `"none"` points
the button's controller at no state, as the base's empty slots are. It has been
seen in game: the dash does nothing.

`[[content.frame.hooks]]` hangs steps on any state, free of the buttons. It is
the `kit.talents` of a clone. `when` is a state name and `steps` is a
non-empty list, the same steps a button takes:

```toml
[[content.frame.hooks]]
when  = "Event Dismounted Basic Attack Active Finisher"
steps = [ { fire = "Heroes/Hero_Red/Hero_Red_Projectile_Spike" } ]
```

A hook takes `event` in place of `when` to hang on a named event the hero
hears, such as `ENEMY_DEAD_AROUND`. rsmm writes a listener and a state of the
hero's own for it. The hero hears the event only when something sends it with
a target or a broadcast; unplayed:

```toml
[[content.frame.hooks]]
event = "ENEMY_DEAD_AROUND"
steps = [ { fire = "Heroes/Hero_Red/Hero_Red_Projectile_Spike" } ]
```

A hook takes `on` to run each time the hero's hits land (`"hit"`, once for
each enemy, or `"first_hit"`, once for each hit however many enemies it
touches) or kill (`"kill"`). `by` is whose hits count, as in a talent's
`proc`: a button, `bleed` or a list, and every button when left out. Melee
hits and projectiles both count. The steps count as no button's damage, so a
hook never sets itself off. `"hit"` was played 2026-12-17, `"kill"` is
unplayed:

```toml
[[content.frame.hooks]]
on    = "hit"
by    = "power"
steps = [ { fire = "Heroes/Hero_Red/Hero_Red_Projectile_Spike" } ]
```

An `anim` step is an error on a hero written from scratch. Set the button's
animation with `clip` (`clip = "anim:<name>"` for one of your own).

##### Entities of its own

`[content.frame.entities.<Id>]` makes an entity of the hero's own from a
shipped one: a copy of `from`, with `edits` (the same steps as a hero's
`abilities`: `clone`, `set`, `link`, `add_link`, `remove_link`,
`add_subobject`, `replace_subobject`, `switch_off` ...) applied and checked.
Name it `"own:<Id>"` in a step's `fire` or a summon's `burst`:

```toml
[content.frame.entities.Bomb]
from  = "Heroes/Hero_Red/Hero_Red_Bomb"
edits = [
  { set = "Explosion Timer.duration", value = 0.1 },
  { remove_link = "State Exploding.activates", to = "Explosion Attack Heroes Tester" },
]

[content.frame.abilities.special]
steps = [ { summon = "Enemies/Wolves/Standard_Wolf_Dire", lifetime = 20, burst = "own:Bomb", burst_on_hit = true } ]
```

It gets identities of its own and is preloaded with the hero, with whatever
its edits brought in.

Don't give one a `Remote Damage Owner` of its own (a `clone` from
`Character_Common`). That part owns the Bleed, Burn and Poison it deals. When
the entity despawns, enemies it hit still point at it, and the next such hit
on them crashes the game. No shipped bomb, projectile or zone has one; the
damage over time belongs to the hero. The build warns when one does.

`[content.frame] edits = [ ... ]` runs the same edit steps on the hero's own
main entity once it is built: copy a part from a shipped hero, override a
part of the shared base (`override` + `from = "Character_Common/Character_Common"`),
put a debuff on one of its hits (`add_subobject` on `"<Button> Ability Hit <n> Damage.debuffs"`).
A value `"own:<Id>"` names one of its own entities:

```toml
[content.frame]
edits = [
  { clone = { "Blood Bomb Explode Listener" = "Bomb Listener", "Skill Power Special Bomb Spawner" = "Bomb Spawner" }, from = "Carmilla" },
  { set = "Bomb Spawner.template[1]", value = "own:Bomb" },
]
```

A step in `[content.frame] edits` with `entity = "<Id>"` runs on one of the
hero's own entities instead. `entities = [...]` runs the same step on each one
named, as if it were written once per entity. Use it for a fix several of
them need:

```toml
[content.frame]
edits = [
  { entities = ["Bomb", "SpreadBomb", "ClawBomb"], set = "Explosion Timer.duration", value = 0.1 },
]
```

An `entities` step can't also have `entity`. It works with `each`.

A summon step's `look` (`{ albedo = "art/x.png" }`) is
written for a from-scratch hero too.

##### Moving a clone to a frame hero

See [Migrating a clone hero to frame](/guides/migrating-hero-clones/) for the
full step-by-step walkthrough, before-and-after example, and workarounds for
fields with no frame counterpart yet. If you already have a `frame` hero from
an earlier CLI channel, see [Updating existing frame heroes](/guides/frame-hero-compatibility/).

A hero with `base` is a clone. A hero with `frame` and no `base` is written
from scratch. A scratch hero takes only `frame`, `name`, `description` and
`memoirs`. Any other clone field is an error that names the `frame` key to use.
Keep `base` for a clone: it still works.

| Clone field | On a frame hero |
|---|---|
| `kit` | `frame.abilities` (per button: `clip`, `steps`), `frame.pets`, `frame.hooks` |
| `kit.dash = "none"` | `frame.abilities.dash = "none"` |
| `kit.talents` | `frame.hooks` |
| `abilities` | `frame.edits` and `frame.entities` |
| `attacks` | `frame.projectiles`, fired by a step `fire = "own:<id>"` |
| `talents` | `frame.talents` |
| `values` | `set` steps in `frame.edits`. See the note below the table. |
| `skills` | the `name` and `description` of each button and talent |
| `effects` | no frame counterpart yet. A clone's `effects` tints the base's own effects. `frame.effects` defines new effects from `layers`. |
| `materials` | no frame counterpart yet. A clone's `materials` retextures a shipped material by stem. `frame.materials` defines new named materials, used as `"mat:<Name>"` in `frame.edits`. |
| `model`, `albedo` | `frame.model`, `frame.albedo` |
| `mra`, `normal` | `frame.materials.<Name>.mra` and `.normal`, on a named material, not the body |
| `portrait` | `frame.portrait` |
| `animations` | `frame.animations` (a new clip) and a button's `clip` |
| `weapons` | `frame.weapon` |
| `own_entity` | nothing to set: a frame hero always has its own entities |
| `outfits` | no frame counterpart yet. `frame.skins` adds the alternate skins of a shipped hero (`from`), not skins with a model of their own. |
| `transform`, `placeholder`, `borrow`, `hide`, `references` | no frame counterpart yet |

A `set` step names a part of the hero's own entity, such as
`"Power Ability Hit 1 Damage"`. No command lists those names for a frame hero
before it is built. `rsmm entity-graph "Heroes\Hero_Common\Hero_Common.entity.ot"`
lists the shared base's parts, which every frame hero starts from.

---

## `status` — a status of your own, with a HUD icon

**What the player sees.** A new status, like Ignite or Marked: an icon on the
HUD while it is active, a buff or debuff look, a value, and an expiry. A mod
applies it to entities by its id.

```toml
[mod]
id           = "frost"
name         = "Frostbite"
version      = "0.1.0"
author       = "you"
description  = "A Frostbite status."

[[content]]
kind       = "status"
name       = "Frostbite"
look       = "debuff"
icon       = 'HUD\Debuff_Chilled.png'
combine    = "max"
reapply    = "refresh"
```

`name` is the block's identity; the status id is the engine's hash of
`"<mod id>:<name>"`, so two mods can both declare "Frostbite". `look` is
`buff` or `debuff`; `hidden = true` keeps the status off the HUD. `icon` accepts
a texture path in the game's `Ui` archive. To use your own PNG, ship it in the
mod outside `assets/` and set `icon = "./art/frostbite.png"`. RSMM cooks and
registers it on apply, and the game positions it in the normal status row.
Leave `icon` empty to show no icon. `value` is `float`, `int` or
`bool`; `combine` (`add`, `sub`, `mult`, `max`, `min`, `reduce`, `oldest`) says
how several stacks fold into one value; `hud_combine` (same names, default
`combine`) is the kind the HUD uses to work out the icon value; `reapply` (`keep`, `extend`, `refresh`,
`replace`, `replace_shortest`) says what a second hit does; `max_stacks` caps
the live stacks, 0 for no cap.

On its own a status of yours shows an icon and does nothing. Two optional keys
give it an effect:

- `effects = ["Weak", "Increase damage taken"]` names stats from
  `data/stat_keys.json`. While a character has the status, each stat moves by
  the status's value, the same way the shipped status of that name works.
  `Weak` with `amount = 0.25` takes 25% off the damage the enemy deals.
- `fx = "Settings\\FX\\Common_FX\\Character_Chill.vfx.ot"` is an effect the game
  ships, drawn on the character's torso for as long as the status lasts.

`rsmm apply` adds a listener for each such status to `Character_Common`, the
file every character inherits. Damage over time (bleed, ignite, poison) is not
covered: those tick from native code keyed to the shipped status ids.

`rsmm apply` adds one row per status to the game's status table, merged across
every enabled mod, and writes `statuses.json` beside the mod for the loader,
which registers the status at boot.

**Apply it.** A talent's hits put the status on enemies through
[`on_hit`](/guides/talent-tutorial-advanced/#make-hits-put-a-status-on-enemies-on_hit),
naming it as `status = "frost:Frostbite"` with a `duration` and an optional
`amount`. A hero built with `frame` puts it on from a button's hit instead:
`status = "frost:Frostbite"` with `status_duration` and an optional
`status_amount` (see `hits` above).

**Prove it.** The loader log names each registered status. In game, a hit
from the talent shows the status's icon on the enemy until the duration ends.

**Trap.** Built on static analysis; not yet tried in game. A status the loader
does not register is deleted from the table when the game starts, so the mod
needs the loader installed.

---

## Where to go next

- [Content kinds & confidence](/reference/sdk-api/kinds/) — the generated rating
  table, and the only place a rating is written down for readers.
- [Mod authoring reference](/reference/mod-authoring/) — the full manifest surface, patches,
  merges, load order.
- [Conventions & best practices](/reference/conventions/) — naming, pre-flight
  checklist, surviving game updates.
- [Example mods](/guides/examples/) — complete mods that ship in the repo.
