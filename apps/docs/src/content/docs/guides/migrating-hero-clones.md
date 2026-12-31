---
title: Migrating a clone hero to frame
description: Step-by-step guide to move a hero block off base onto an additive frame hero.
---

Hero clones (`kind = "hero"` with `base`) are being replaced by additive heroes (`frame` with no `base`; tracked in [issue #509](https://github.com/Ravenswatch-Modding/RavenswatchModManager/issues/509)). A `base` hero still builds today so mod authors can migrate before clones are removed.

A `frame` hero builds its own entities from `Hero_Common` and `Character_Common` instead of cloning a shipped hero's entity family. Because it owns its own entity files cleanly, `talent` blocks, custom buttons, lent donor abilities, and save progress all work without clone path workarounds.

## Prerequisites

- **CLI `cli_version >= 57`** (or the latest desktop app release, which pulls the CLI update automatically).
- **A local Ravenswatch install** so RSMM can read `Hero_Common`, `ApplicationSettings.ot`, and shipped donor entities.
- **No paid DLC donors.** Don't use `Merlin` or `Kintaro` as `frame.rig`, a lent button `template`, or an asset donor. The build refuses Merlin; it doesn't refuse Kintaro yet.

Tools you will use:

- `rsmm editor --tab hero` (or the [web editor](/guides/web-editor/)) — edits `[content.frame]` blocks and runs **Check** and **Build check**.
- `rsmm templates [Hero] [--button "<button>"]` — lists every shipped button a slot can lend with `template`.
- `rsmm entity-graph <Entity>` — inspects part names and fields inside `Hero_Common` or a donor hero.
- `rsmm lint <mod-id>`, `rsmm restore --all`, `rsmm apply`, and `rsmm install-loader` — validates and installs the mod.

## Step-by-step migration

### 1. Audit your clone block

A `frame` hero only accepts `kind`, `id`, `frame`, `name`, `description`, and `memoirs` at the top level of `[[content]]`. Passing any clone-only key alongside `frame` fails the build with an error naming its `frame` counterpart.

Check every key in your existing `[[content]]` hero block against the [field reference table](#clone-to-frame-field-reference). If your mod depends on a field that has no frame counterpart yet (`effects` color tints, `materials` stem retextures, body `mra`/`normal`, `outfits` with custom meshes, `transform`, `placeholder`, `borrow`, `hide`, or `references`), check the [workarounds for current gaps](#workarounds-for-current-gaps) or keep the hero on `base` until the missing counterpart lands.

### 2. Replace `base` with `[content.frame]`

Remove `base` and `own_entity` (a frame hero always owns its entities). Add `[content.frame]` with `rig`, `mesh`, and `material`.

- **`rig`** (`"Hero_Piper"`, `"Hero_Red"`, etc.) lends only assets and shared layout: on-foot animation slots, hero sounds, bone layers (move split and physics), and fallback UI art.
- **`mesh`** and **`material`** set the hero's body mesh and material. Picking a `rig` in `rsmm editor --tab hero` fills these in automatically.
- Move **`model`**, **`albedo`**, **`portrait`**, and **`weapons`** inside `[content.frame]`, renaming `weapons` to `[content.frame.weapon]` (`from`, `model`, `albedo`, `mesh`, `material`, `parts`). `frame.weapon` copies only the donor's hand weapon. List any other weapon part of the donor's in `parts`, for example `parts = ["Weapon Shield Back Mesh"]` for Beowulf's shield on his back. A wrong name fails the build and lists the donor's parts. `model`, `albedo`, `mesh` and `material` change the hand weapon only.

### 3. Port each button (`[content.frame.abilities.<slot>]`)

Every slot (`attack`, `power`, `special`, `defense`, `trait`, `dash`, `ultimate`, `ultimate2`) moves into `[content.frame.abilities.<slot>]`. You have three options per slot:

1. **Lend a shipped button whole (`template`)** — keeps the donor's states, timing, effects, and hit logic:
   - Run `rsmm templates <Hero>` to find the exact `"<Hero>: <button>"` string.
   - Set `template = "<Hero>: <button>"`, plus optional `cooldown`, `name`, `description`, and `icon`.
   - Tune numbers with `values = { "<part name>" = <number> }` and swap animations with `clips = { "<donor clip>" = "<new clip>" }`.
   - Optionally set `release = "<copied state>"` to start a state when the button is released (not allowed on `attack`, not allowed when the lent entry is not a state, and refused if two slots share the same lent entry).
   - Automatic wiring handles spawned-entity owner reads (as `_Lent` copies), button input re-pointing (including `Red: Alt Ultimate Power 1`), held attack repeat, spawned-entity event listeners, and multi-submesh body material slots.
2. **Write a button from data** — set `clip`, `duration`, `cooldown`, `hits` (with optional `stun`, `knockback`, `stagger`, `status`, `status_duration`, `status_amount`, `bleed`, `status_damage`, `gain`, `gain_on`, `outputs`, `fx`, `impact`, `shake`, `sound`, `arc`), `combo` (2+ steps on `attack`), `steps` (`fire`, `hit`, `zone`, `lob`, `beam`, `target_attack`, `teleport`, `move`, `heal`, `summon`, `wait`, `repeat`), `channel`, `screen`, `slow_motion`, `strike`, `hold`, `charges`, `indicator`, `buffs`, `moving`, `loop`, `intangible`, `root_motion`, or `passive = true`.
   - **No `anim` steps:** `anim` inside `steps` fails the build on a frame hero. Set the animation on the button's `clip` field instead (`clip = "anim:<Name>"` or a shipped `.fbx` path).
   - **`duration` past `clip`:** On `cli >= 57`, when `duration` is longer than `clip` (and `loop` is not `true`), the button stays in its ability state for the full `duration` instead of ending when the clip finishes.
   - **Resource gauges (`gain`):** Declare the gauge in `[content.frame.resources.<Name>]` (`max = <number>`, one resource per hero for now) whenever any hit uses `gain = { <Name> = <amount> }`.
3. **Disable a button** — replace `kit.<slot> = "none"` with `frame.abilities.<slot> = "none"`. Leaving `dash` out keeps `Hero_Common`'s dash; setting `dash = "none"` clears it.

### 4. Move `kit`, `abilities`, `values`, and `attacks`

- **`kit.talents`** moves to `[[content.frame.hooks]]` entries with `when = "<state name>"` and `steps = [...]`.
- **`kit.pets`** moves to `[content.frame.pets]` (same fields; `when` defaults to `"State <Button> Ability"`).
- **`attacks`** moves to `[content.frame.projectiles.<Id>]`, fired by `{ fire = "own:<Id>", ... }` inside a button's or hook's `steps`.
- **`abilities` and `values`** move to `[[content.frame.edits]]` and `[content.frame.entities.<Id>]`:
  - `[[content.frame.edits]]` runs after the frame hero's entities are built. It accepts the same edit ops as clone `abilities` (`set`, `link`, `add_link`, `remove_link`, `clone` as a `{ "Source Part" = "New Part" }` table, `override`, `add_subobject`, `replace_subobject`, `set_effect`, `lend`, and `each` blocks). List-form `clone = [...]` is deprecated.
  - Use `{ set = "<Part>.<field>", value = ... }` in `frame.edits` in place of `[content.values]`.
  - Use `{ lend = "<Part>", from = "<Hero>" }` to copy a single non-controller donor part and its reachable graph, then link it from an event or state.
  - Use `[content.frame.entities.<Id>]` (`from = "<shipped entity>"`, `edits = [...]`) to copy and edit a spawned entity, then point a spawner at `"own:<Id>"` (in `frame.edits` or `steps`).
  - To inspect target part names: run `rsmm entity-graph "Heroes\Hero_Common\Hero_Common.entity.ot"` for shared base parts, and `rsmm entity-graph <DonorHero> --group "<group>"` for lent donor parts.

### 5. Move cards, animations, skins, and memoirs

- **Ability cards (`skills`):** Move `name` and `description` onto each `[content.frame.abilities.<slot>]`.
- **Talents (`talents` + `skills`):** Move into `[[content.frame.talents]]` tables (`name` starting with its column — `Attack`, `Power`, `Special`, `Defense`, `Trait`, `Dash`, or `Passive` — plus `title`, `description`, `icon`, `starter`, `show_counter`, `unlock_rank`, `add_stats`, and `actions`). Shipped heroes carry 22 talents and 7 memoir pages; fewer builds with a warning.
- **Ultimate cards:** Define `[content.frame.ultimates."Ultimate Power 1"]` (and `"Ultimate 1 Upgrade 1"`, `"Ultimate 1 Upgrade 2"`, `"Ultimate Power 2"`, `"Ultimate 2 Upgrade 1"`, `"Ultimate 2 Upgrade 2"`).
- **Animations (`animations`):** Move to `[content.frame.animations.<Name>]` (`source`, `template`, optional `travel` and `travel_until`) and reference them as `"anim:<Name>"`.
- **Skins (`outfits`):** Replace with `frame.skins` (or separate `kind = "skin"` blocks targeting `hero = "<id>"`) for alternate skins built from a shipped skin of the rig (`from`).
- **Memoirs:** Keep `[[content.memoirs]]` at the top level of the hero block. You can add `unlock_rank` (`0..9`) per page.

### 6. Example: clone before and frame after

Clone manifest (`base = "Piper"`):

```toml
[[content]]
kind        = "hero"
id          = "Bard"
base        = "Piper"
name        = "The Bard"
description = "Plays heavy chords and summons wolves."
albedo      = "art/bard_alb.png"

[content.kit]
dash    = "none"
special = { steps = [ { summon = "Enemies/Wolves/Standard_Wolf_Timber" } ] }

[content.values]
"Primary Ability Cooldown Max" = 4

[content.skills."Ability Power"]
name        = "Power Chord"
description = "Blasts notes ahead."
```

Converted `frame` manifest (no `base`):

```toml
[[content]]
kind        = "hero"
id          = "Bard"
name        = "The Bard"
description = "Plays heavy chords and summons wolves."

[content.frame]
rig      = "Hero_Piper"
mesh     = "Characters\\Heroes\\Piper\\Piper_GEO.fbx"
material = "Characters\\Heroes\\Piper\\Textures\\M_Piper.mat.ot"
albedo   = "art/bard_alb.png"

[content.frame.abilities.attack]
template = "Piper: Basic Attack"

[content.frame.abilities.power]
template    = "Piper: Primary"
cooldown    = 4
name        = "Power Chord"
description = "Blasts notes ahead."

[content.frame.abilities.special]
clip     = "Characters\\Heroes\\Piper\\Animations\\Piper_Secondary_Default.fbx"
duration = 0.8
cooldown = 8
steps    = [ { summon = "Enemies/Wolves/Standard_Wolf_Timber" } ]

[content.frame.abilities]
dash = "none"
```

### 7. Verify the migrated hero

1. **Static checks:** Run `rsmm lint <mod-id>`, or open the mod in `rsmm editor --tab hero` and run **Check** followed by **Build check**. The build check compiles the hero into a throwaway folder and runs the scratch wiring check across the main entity, FX entity, skins, life bar, and `_Lent` copies (verifying links, preloads, and owner reads).
2. **Apply locally:** Run `rsmm restore --all`, `rsmm apply` (and `rsmm install-loader` if your mod adds custom statuses or Lua scripts).
3. **Playtest in game:** Verify the hero on the select screen, in a run, and on the end-of-run screen:
   - **Seen in game on frame heroes (as of 2026-12-06):** hero select registration and run start, body mesh and multi-submesh material slots, `dash = "none"`, `frame.hooks`, lent buttons with spawned-entity owner reads, slot input re-pointing (including `Red: Alt Ultimate Power 1`), held attack repeat, Juliet's lent listener, and `release` timeout disarm.
   - **Built from static analysis; verify in game if your hero uses them:** `release` stun disarm, a lent button waiting on press/release in the `attack` slot, Beowulf's or Geppetto's lent listeners, `frame.edits` `lend`, custom statuses on `hits`, and the Carmilla-donor `frame.resources` life-bar gauge.

## Clone-to-frame field reference

| Clone field | Frame counterpart |
| --- | --- |
| `kit` | `frame.abilities` (`clip`, `steps`, `template`), `frame.pets`, `frame.hooks` |
| `kit.<slot> = "none"` | `frame.abilities.<slot> = "none"` |
| `kit.talents` | `[[content.frame.hooks]]` |
| `abilities` | `frame.edits` and `frame.entities` |
| `attacks` | `frame.projectiles`, fired with `fire = "own:<id>"` |
| `talents` | `frame.talents` |
| `values` | `set` steps in `frame.edits` |
| `skills` | `name` and `description` on each `frame.abilities.<slot>` and `frame.talents` entry |
| `model`, `albedo` | `frame.model`, `frame.albedo` |
| `mra`, `normal` | `frame.materials.<Name>.mra` and `.normal` (on a named material, not the body) |
| `portrait` | `frame.portrait` |
| `animations` | `frame.animations` and a button's `clip` |
| `weapons` | `frame.weapon` |
| `own_entity` | No field to set: a frame hero always owns its entities |
| `effects` | No frame counterpart yet for tinting a base's effects; `frame.effects` writes new effects from `layers` |
| `materials` | No frame counterpart yet for retexturing a shipped material by stem; `frame.materials` writes named materials (`"mat:<Name>"`) |
| `outfits` | No frame counterpart yet for skins with a custom body mesh; `frame.skins` adds shipped-rig skins (`from`) |
| `transform`, `placeholder`, `borrow`, `hide`, `references` | No frame counterpart yet |

## Workarounds for current gaps

- **Tinted shipped effects (`effects`):** Author new particle effects under `[content.frame.effects.<Name>]` (`layers`), or swap an effect slot on a lent button or `frame.entities` entry to another shipped `.vfx.ot` with `{ set_effect = "<Fx part>", value = "<Settings\\...\\x.vfx.ot>" }` in `frame.edits`.
- **Body `mra`/`normal` and by-stem `materials`:** Define a named material in `[content.frame.materials.<Name>]` (`template`, `albedo`, `mra`, `normal`) and assign `"mat:<Name>"` via `frame.edits` (`{ set = "Character Mesh.materials[0]", value = "mat:<Name>" }`, or on a summon `look`).
- **Preloading extra shipped assets (`borrow`) and swapping arbitrary strings (`references`):** A frame hero automatically builds its preload cache from every asset its entities, `frame.edits`, and `frame.entities` reference; use `set` / `set_effect` in `frame.edits` instead of `references`.
- **`outfits` with custom meshes, `transform`, `placeholder`, `hide`:** If your clone mod relies on these today, keep it on `base` until their frame counterparts are added (or split alternate-rig outfits to shipped-skin `frame.skins`).

## What the build catches in a migration

- **A lent button's talent operands.** A lent value operation drops each operand after the first that read a talent of the donor's, so the result is what the donor's is without that talent. Before, the operand became 0 and a product of it (Beowulf's "Primary Ability Damage Multiplier Operation") was 0.
- **Reads of the donor hero in `frame.entities`.** An entity copied from a donor's spawn (Beowulf's Shockwave) still reads parts of the donor hero, which is not its owner, so it reads nothing. The build prints a warning for each such read. Read the number from your hero with an `owner_read` step in that entity's `edits`.
- **The hero's own entities in the wiring check.** The build's whole-file wiring check now also runs over `frame.entities` and `projectiles`, not only the main files and lent copies.
- **`swap_ref` on an effect override.** A hero's effect selectors (Beowulf's "Secondary Ability Wind Fx Selector") override parts of its `_FX` file, and its states link the `_FX` part. `swap_ref` with `node` naming the override now moves those links too.

## Where to go next

- [Updating existing frame heroes](/guides/frame-hero-compatibility/) — compatibility changes for heroes already written with `frame`.
- [First mod, by kind — `hero`](/guides/first-mod-by-kind/#hero--add-a-hero-to-the-roster) — full reference for every `[content.frame]` key, hit field, effect layer, and projectile option.
- [First mod, by kind — `status`](/guides/first-mod-by-kind/#status--a-status-of-your-own-with-a-hud-icon) — defining custom statuses applied by `frame` button hits.
- [Mod authoring reference](/guides/modding/) — manifest layout, `rsmm lint`, `rsmm diff`, and publishing.
