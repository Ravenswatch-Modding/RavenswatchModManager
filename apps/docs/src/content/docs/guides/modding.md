---
title: Authoring mods
description: Design a Ravenswatch mod around cooked data, add Lua where it earns its place, and prove it in-game.
---

Write one sentence that describes what the player should experience. Include
when the effect starts, when it stops, and what should happen when the player
starts another run or disables the mod. Then ask **how much of that behavior
can Ravenswatch already express through cooked data?**

If you're setting up your tools or making your first mod, follow
[Make your first mod](/getting-started/first-mod/). For exact fields, file
layouts, and examples, use the [Mod authoring reference](/reference/mod-authoring/).

Translations are optional. [Translate your mod](/guides/translating-mods/)
explains how to ship English and Simplified Chinese catalogs, ask an agent for
editable drafts, and check coverage with `rsmm lint <id> --translations`.

## 1. Start with cooked data

RSMM's cooked bridge applies manifest patches, content definitions, and asset
overrides when you run `rsmm apply`. Ravenswatch loads the resulting assets and runs the
behavior they describe. That can include triggers, conditions, and timers.
An effect that happens during combat can still be entirely data-driven.

Use the first option that expresses the part you're building.

| If you need to… | Use… |
| --- | --- |
| Change a supported field, such as a number or texture reference | A [manifest patch](/reference/mod-authoring/#2-compose-patch-blocks-recommended). Patches to different fields of the same file can compose. |
| Add or change a supported item, talent, enemy, or other content definition | A [content definition](/reference/mod-authoring/#where-content-definitions-go). Check the kind's supported operations and [confidence](/reference/sdk-api/kinds/). |
| Replace an asset whose change needs the whole file | A [cooked asset override](/reference/mod-authoring/#replace-a-cooked-file-raw). Two mods replacing the same file conflict. |
| Make a decision the cooked definitions can't express | [Lua through the public SDK](#2-use-lua-for-the-remaining-decisions). |

For example, suppose you want an item that **grants a brief crit bonus when the
hero takes damage**. Before writing a damage callback, check how the game
already handles timed item effects. The existing
[timed bonus recipe](/reference/mod-authoring/#which-stat-an-items-effect-gives-stats)
shows a cooked trigger and timer for this behavior. The game can apply and
expire the bonus itself. If you add a rule the cooked definition cannot express,
keep the supported parts in data and use Lua for the remaining decision where
the SDK supports it.

## 2. Use Lua for the remaining decisions

All game interaction in mod Lua must go through the public, high-level RSMM
SDK. Load it with `local R = require "rsmm"` in `init.lua`. Direct engine calls,
hooks, memory access, and the loader's native table are reserved for RSMM
internals. The SDK provides reusable events, state, and actions. The mod decides which event matters,
what conditions qualify, and what action to take. For example, if a rule should
run once per run, the mod owns that flag and clears it at the run boundary.

- Subscribe to the narrowest supported event that represents the change you
  care about. Keep the handler short. If polling is necessary, limit its
  frequency and the state it reads.
- Follow the SDK's thread and readiness requirements. Route game mutations
  through the [main-thread scheduler](/reference/mod-authoring/#events) and
  verify the required game state is available before acting.
- Track when temporary effects and cached state expire. Test cleanup on run
  end and any other transition where the feature should stop.

The [Lua gameplay API](/reference/lua-api/) lists the public surface. If a
needed event, state read, or action is missing, describe that specific
[capability gap](/guides/agent-instructions/#when-rsmm-is-missing-something).

## 3. Verify the contracts before building around them

Check the dependencies your feature actually uses.

- **Cooked data.** Verify the kind, fields, and supported operation. An
  experimental kind or an unfamiliar combination of effects needs an in-game
  check before you build the rest of the feature around it.
- **Lua.** Verify the public `R.*` call, required loader features, and when it
  is safe to use. If it depends on an engine event, use
  `rsmm symbols events <filter>` to find candidates. Check when the event fires,
  what its [payload](/reference/mod-authoring/#event-payloads) contains, and
  whether it can fire more than once for the same action.
- **Missing behavior.** Name the smallest dependency that needs proof. An event
  name in the symbol catalog is a lead. A focused in-game check tells you
  whether it provides the behavior your mod needs.

## 4. Prove one complete path, then measure what repeats

Build the smallest version that produces the intended effect in-game.
`rsmm lint <id>` checks the mod's structure and `rsmm diff <id>` shows what it
touches and where it overlaps. Enable it and run `rsmm apply`. If the mod uses
Lua, install the matching loader with `rsmm install-loader`. Launch with
`rsmm run`, check the trigger, and use `rsmm log` to diagnose Lua errors.

Check a qualifying action, an action that should have no effect, and each
transition that matters to the feature. A once-per-run effect should stay spent
in the same run and work again after starting another. A temporary effect should
expire as specified, including when its trigger repeats.

If runtime work is a concern, count how often the handler runs and time the
work it does in a representative encounter. Compare the same scenario with and
without the mod when investigating frame-time changes. Start with work that
repeats most often, such as per-frame entity scans or repeated writes of the
same value.

## 5. Package the playtested mod

Large mods can [split content and patches across TOML files](/reference/mod-authoring/#split-content-across-files),
keeping `manifest.toml` focused on metadata. Include files explicitly and ship
those files with the mod.

Ship the manifest, the content and assets it needs, and `init.lua` when it uses
Lua. The [Python SDK](/reference/mod-authoring/#authoring-with-the-python-sdk)
can generate repetitive definitions during development. It stays outside the
mod folder. Before running `rsmm pack <id>`, check the mod's
[online play requirements](/reference/mod-authoring/#online-play-client-only-and-gameplay-mods)
and [packaging rules](/reference/mod-authoring/#dont-ship-vanilla-bytes).
Record which behaviors you observed in-game and which still need a playtest.
