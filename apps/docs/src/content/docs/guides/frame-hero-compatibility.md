---
title: Updating existing frame heroes
description: Compatibility changes and cleanup steps to move an existing frame hero onto the current RSMM setup.
---

If you already have a hero written with `[content.frame]` (built on an earlier CLI channel or loader), use this guide to update its manifest for **CLI `cli_version >= 57`** and current RSMM builds.

For moving a `base` clone hero onto `[content.frame]` for the first time, see [Migrating a clone hero to frame](/guides/migrating-hero-clones/).

## 1. Update `[requires]` and `[mod]` metadata

- **Raise `[requires] cli`:** Set `cli = 57` (or newer) in `[requires]` if your hero uses `duration` past `clip`, `release` on lent buttons, `frame.hooks`, `dash = "none"`, `frame.resources`, `frame.skins`, or custom statuses on `hits`.
- **Replace `min_loader`:** `[mod] min_loader` is deprecated and triggers a `rsmm lint` warning. Move the requirement to `[requires] loader = <version>`.
- **Declare `loader_flags` if using Lua:** If your mod's `init.lua` calls `R.combat`, `R.camera`, or `R.talent`, add `loader_flags = ["RSMM_ENABLE_HERO_CAPTURE"]` under `[mod]` (`rsmm lint` warns when it is missing).

## 2. Replace deprecated `list-form clone` in edits

`rsmm lint` now warns on list-form `clone = ["Source Part", ...]` inside `frame.edits` and `frame.entities.<Id>.edits`.

Update those steps to table form, mapping each source part to its new name:

```toml
# Before (deprecated)
{ clone = ["Skill Power Special Bomb Modifier"], from = "Carmilla", rename = { "Skill Power Special Bomb Modifier" = "Wolf Power Blood Seed Modifier" } }

# After
{ clone = { "Skill Power Special Bomb Modifier" = "Wolf Power Blood Seed Modifier" }, from = "Carmilla" }
```

If you have consecutive numbered edits (such as indices `1..9`), `rsmm lint` also suggests collapsing them with `each = [1, 9]` and `{n}` placeholders.

## 3. Check buttons where `duration` outlasts `clip`

In earlier CLI builds, a button's `clip` ended its ability state when the animation clip finished (`ref_11`), even if `duration` was set higher.

Starting in `cli >= 57` (PR #560), when `duration` is longer than `clip` and `loop` is not `true`, the clip no longer ends the state early — the button's end timer ends it at `duration`.

- **If you relied on the short clip ending the state early:** Lower `duration` to match the clip's length (or remove `duration` to default to the clip length).
- **If you wanted the full `duration`:** Remove any workarounds you added for early state exit.

## 4. Check button validation and `anim` steps

- **No `anim` steps:** Passing `anim` inside `steps` or `frame.hooks` fails the build on a frame hero. Move the animation to the button's `clip` field (`clip = "anim:<Name>"` or a shipped `.fbx` path).
- **Button slot types:** Each entry under `[content.frame.abilities]` must be a table or `"none"`. Other values fail validation.

## 5. Remove obsolete workarounds for lent buttons and body meshes

The SDK now wires several lent-button and body behaviors automatically. You can delete manual `frame.edits` workarounds for:

- **Spawned-entity owner reads:** Lent spawners whose spawned entity reads donor hero values now automatically spawn `_Lent` copies wired to your hero's lent parts.
- **Slot input re-pointing:** Lent buttons (including `Red: Alt Ultimate Power 1`) automatically re-point their own press/release reads to the slot they are lent to.
- **Held attack repeat:** A spell lent into `attack` automatically keeps `value_14` enabled so holding the button repeats.
- **Spawned-entity event listeners:** Unlinked named-event listeners in the lent button's group (Juliet's `Ultimate Power 2`, Beowulf's `Trait` and `Ultimate Power 1`, Geppetto's `Secondary`) are copied automatically.
- **Multi-submesh body material slots:** `fill_body` automatically reads the submesh count from the body mesh and adds matching material slots.
- **Spawners lent via `frame.edits`:** `lend` steps on spawners automatically copy their spawned entities as needed.

If you use `release = "<copied state>"` on a lent button, note the current constraints: `release` is refused on `attack`, refused if the lent entry is not a state, and refused if two slots share the same lent entry. It automatically disarms when the lent entry ends.

## 6. Check skins, book locks, and DLC donors

- **`frame.skins` material requirement:** `frame.skins` requires `frame.material` to match one form of the `rig`'s Default skin.
- **Hero book and `unlock_rank`:** Frame heroes now build from the real hero book (`unlock_rank` `0..9` on the hero, skins, or non-starter talents), and support `sort`, `book`, `new_hero`, `skin_icon`, `codex`, and `banner` under `[content.frame]`.
- **No paid DLC donors:** don't use `Merlin` or `Kintaro` as `frame.rig`, a lent `template`, `frame.skins` `from`, or an asset donor. The build refuses Merlin; it doesn't refuse Kintaro yet.

## 7. Verify your updated hero

1. Run `rsmm lint <mod-id>` and resolve any errors or deprecation warnings.
2. Open the mod in `rsmm editor --tab hero` and run **Check** followed by **Build check** to verify wiring across the main entity, FX entity, skins, life bar, and `_Lent` copies.
3. Run `rsmm restore --all`, `rsmm apply` (and `rsmm install-loader` if your mod uses custom statuses or Lua), then playtest in game — especially any buttons whose `duration` outlasts `clip`, lent `release` triggers, and skin/book unlocks.

## 8. Check what the next release changes

The release after CLI 60 adds keys and changes how some existing ones behave. An existing hero needs no new keys, but play it again and check these:

- **`hit` steps deal damage.** On a frame hero that isn't built on Kintaro, a `{ hit = { ... } }` step used to show its blast and deal 0. It now deals its `damage`, so check any hero that carried one as decoration.
- **`hit` steps count as their button.** The damage goes to the button's type, or to the `on` ability's in a talent action, so per-ability talents now apply. In `frame.hooks` it still counts as SPECIAL, unless the hook uses `on`.
- **Lent shots keep their values.** Juliet's lent Attack and Power shots dealt no damage, and Snow Queen's Attack and Romeo's second ultimate lost values the same way. Remove any edit you added to make up for it.
- **`forward` and `offsets` follow the hero's facing.** They used to point one fixed way on the map, whichever way the hero faced. Remove any edit you added to turn them.
- **`frame.pets` spawn.** Pets declared on a frame hero did not appear before. They do now.

New keys need the new CLI on every player's machine. Before you publish a hero that uses one, raise `[requires] cli` to the release that has it.

[First mod, by kind](/guides/first-mod-by-kind/#hero--add-a-hero-to-the-roster) describes the new keys.
