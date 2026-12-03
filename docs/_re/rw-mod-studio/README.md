# Notes from RW Mod Studio

Reverse-engineering notes by segamanov, from the RW Mod Studio Blender add-on,
copied here with the author's permission. They are raw field notes, as the
author wrote them: paths such as `doc/VFX_FORMAT.md`, `tools/…` or `core/…`
point into the add-on's repository, not this one.

| File | What it covers |
|------|----------------|
| [LOCATOR_RUNTIME.md](LOCATOR_RUNTIME.md) | How the engine places a 3D node or graphic object from its locator and own transform |
| [VFX_RUNTIME.md](VFX_RUNTIME.md) | How particles, trails and beams become vertices at runtime |
| [LOCOMOTION_RUNTIME.md](LOCOMOTION_RUNTIME.md) | How a hero's walk, run and strafe clips are played |
| [FX_PLACEMENT_AUDIT.md](FX_PLACEMENT_AUDIT.md) | Every FxSetup in the game's entities, by placement feature |

Tags in the notes: **[V-gh]** read from decompiled code, **[data]** read from
game data, **[inf]** inferred. Addresses are for the exe of 2026-10-12; find
them again before using them on a newer build. None of it is proven in game
unless a note says so.
