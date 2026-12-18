# Additive heroes playtest

The `feat/additive-heroes-p2` branch holds the next additive heroes release.
Custom heroes written with `[content.frame]` get new attacks, triggers,
companions and effects. This page covers installing the branch, trying it, and
sending back what you find. [#736](https://github.com/Ravenswatch-Modding/RavenswatchModManager/pull/736)
lists every change.

You need the `rsmm` command-line tools. The desktop app can't run this branch.
[docs.rsmm.me](https://docs.rsmm.me) describes the released version, so use the
links on this page for anything new.

## Install the branch

1. If you don't have the command-line tools yet, follow
   [Set up the modding tools](https://docs.rsmm.me/getting-started/modding-tools/).
2. Close the RSMM desktop app, and keep it closed while you test. The app
   replaces a test loader with the published one.
3. In the `RavenswatchModManager` folder, with `(.venv)` showing, switch to the
   branch:

   ```sh
   git fetch origin
   git switch feat/additive-heroes-p2
   git pull
   ```

4. Get the branch's loader, `winhttp.dll`. The published loader is older than
   this branch, and `rsmm` can't tell them apart because both say v69.
   - Sign in to GitHub and open the
     [branch's passing CI runs](https://github.com/Ravenswatch-Modding/RavenswatchModManager/actions/workflows/ci.yml?query=branch%3Afeat%2Fadditive-heroes-p2+is%3Asuccess).
   - Open the newest run, scroll to **Artifacts**, and download `winhttp-dll`.
   - Unzip it and put `winhttp.dll` in the `dist` folder inside
     `RavenswatchModManager`. Make the folder if it isn't there, and replace the
     old file if it is. Delete `winhttp.dll.prebuilt.json` from that folder if
     you see it.

   You can also [build the loader yourself](https://docs.rsmm.me/contributing/setup/#building-the-native-loader).
5. Install the loader:

   ```sh
   rsmm install-loader
   ```

To update later, run `git pull`, download the newest `winhttp.dll` again, and
run `rsmm install-loader`.

## Try the example hero

Make the file `mods/playtest-hero/manifest.toml` in the `RavenswatchModManager`
folder and paste this in:

```toml
[mod]
id                = "playtest-hero"
name              = "Playtest Hero"
version           = "0.1.0"
author            = "you"
description       = "A frame hero for the additive heroes playtest."
enabled           = true
sdk_version       = ">=3.0,<4"
license           = "MIT"
experimental      = true
multiplayer_scope = "deterministic-shared"
loader_flags      = ["RSMM_ENABLE_HERO_CAPTURE"]

[[content]]
kind        = "hero"
id          = "PlaytestHero"
name        = "Playtest Hero"
description = "A frame hero for the additive heroes playtest."

[content.frame]
rig      = "Hero_Juliet"
mesh     = "Characters\\Heroes\\Juliet\\Juliet_GEO.fbx"
material = "Characters\\Heroes\\Juliet\\Textures\\M_Juliet.mat.ot"

[content.frame.weapon]
from = "Juliet"

# Attack: a melee hit that pulls enemies in.
[content.frame.abilities.attack]
clip     = "Characters\\Heroes\\Juliet\\Animations\\Juliet_BasicAttack_01.fbx"
duration = 0.45
hits     = [ { at = 0.15, radius = 4, damage = 60, knockback = -10 } ]

# Power: a shot that aims itself at the nearest enemy.
[content.frame.abilities.power]
clip     = "Characters\\Heroes\\Juliet\\Animations\\Juliet_Power_Out.fbx"
duration = 0.6
cooldown = 1
steps    = [ { wait = 0.15 }, { fire = "Heroes/Hero_Red/Hero_Red_Projectile_Spike", auto_aim = true } ]

# Special: a lasting zone, placed ahead of the hero or at the first wall.
[content.frame.abilities.special]
clip     = "Characters\\Heroes\\Juliet\\Animations\\Juliet_BasicAttack_02.fbx"
duration = 0.6
cooldown = 2
steps    = [ { wait = 0.15 }, { zone = { radius = 4, damage = 25 }, forward = 5, clamp = true } ]

# Defense: a dash toward the cursor, then a hit with slow motion.
[content.frame.abilities.defense]
clip     = "Characters\\Heroes\\Juliet\\Animations\\Juliet_Dash.fbx"
duration = 0.75
cooldown = 2
steps    = [ { move = { speed = 15, duration = 0.3, direction = "aim" } } ]
hits     = [ { at = 0.4, radius = 4, damage = 100, slow_motion = { scale = 0.3, hold = 0.2, ramp = 0.4 } } ]

# Trait: a chain that jumps between enemies.
[content.frame.abilities.trait]
clip     = "Characters\\Heroes\\Juliet\\Animations\\Juliet_Trait.fbx"
duration = 0.5
cooldown = 2
steps    = [ { wait = 0.1 }, { target_attack = { range = 10, damage = 80, chain = 3 } } ]

# Each enemy the power hits is hit again by a small blast.
[[content.frame.hooks]]
on    = "hit"
by    = "power"
steps = [ { hit = { radius = 2, damage = 30 } } ]
```

Then check it, add the test arena, and start the game with recording on:

```sh
rsmm lint playtest-hero --content
rsmm agent arena
rsmm run --observe
```

`rsmm lint` warns that the hero has no talents or story pages. That is expected.

Pick **Playtest Hero** and start a run. The arena replaces chapter 1 with flat
ground and rings of training dummies, and night doesn't come for ten hours. Press
each button a few times, then quit the game and read the report:

```sh
rsmm observe report
```

It lists each button with PASS or FAIL for every step it should have done.

## Test your own hero

If you already have a frame hero, play it on this branch without changing it
first. Tell us about anything that worked on the released version and doesn't
here. [Updating existing frame heroes](../apps/docs/src/content/docs/guides/frame-hero-compatibility.md#8-check-what-the-next-release-changes)
lists what behaves differently.

Then add what you like. Everything is in the
[hero section of First mod, by kind](../apps/docs/src/content/docs/guides/first-mod-by-kind.md#hero--add-a-hero-to-the-roster).

| To make | Use |
| --- | --- |
| Ground zones, beams, thrown shots, chained hits | `zone`, `beam`, `lob`, `target_attack` |
| Teleports and dashes | `teleport`, `move` |
| Shots that aim, home, follow or come back | `auto_aim`, `homing`, `follow`, `return_after`, `boomerang` |
| Attacks that repeat while held | `channel` |
| Companions and allied summons | `frame.pets` with `base = "ally"`, `summon` with `follow` |
| Effects that start when a hit lands or kills | `frame.hooks` with `on`, hit `outputs`, talent `proc` and `quest` |
| Hits that pull, bleed or poison | negative `knockback`, `bleed`, `status_damage` |
| Screen effects, slow motion, coloured range rings | `screen`, `slow_motion`, `indicator` with `color` |

These have had the least play, so reports on them help most:

- co-op with any of the new features. Everyone in the lobby needs this branch
  and the same mods;
- the hit `outputs` `kill_or_destroy`, `damage_dealt`, `blocked`, `no_effect` and
  `non_character`;
- `frame.hooks` with `on = "kill"`;
- a talent bonus that uses both a time window and `when`.

## Known problems

- **The hero editor loses new steps.** The Hero tab of `rsmm editor` shows `zone`,
  `lob`, `beam`, `target_attack`, `teleport` and `move` as a wait, and changing
  one there deletes its settings. It also rejects a hook that uses `event` or
  `on`. Edit these in `manifest.toml`.
- **The resource gauge under the life bar draws empty** until a script fills it.
  See [HUD gauges](../apps/docs/src/content/docs/reference/lua-api.md#hud-gauges-ruihud).
- **Don't publish a mod that uses the new keys yet.** It won't build for players
  on the released version.

## Send feedback

Post in the Discord thread for this playtest, or comment on
[#736](https://github.com/Ravenswatch-Modding/RavenswatchModManager/pull/736).
Include:

- what you pressed, what you expected, and what happened;
- the hero's `manifest.toml`;
- the output of `git rev-parse --short HEAD`, so we know which build you had;
- the output of `rsmm doctor` and `rsmm observe report`;
- the recording: the newest `.jsonl` file in `rsmm/observe/` in the game folder.

If the game crashed or a script failed, add the output of `rsmm log -n 200`.
Folder paths in these can show your Windows user name, so remove it first if you
want to.

## Go back to the released version

1. Run `rsmm observe off` and `rsmm disable rsmm-test-arena`.
2. Run `git switch main`, then `git pull`.
3. Delete `winhttp.dll` from the `dist` folder and run `rsmm install-loader`. It
   downloads the published loader.
4. Open the desktop app again if you use it.
