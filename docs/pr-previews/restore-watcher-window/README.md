# Restore watcher window preview

Before screenshot: `main` at `ab49904da3dfcc04e5fcc6f798a8b2bc01006eb1`.
After screenshot: the fix at `95103ba1`.

Captured on Windows 11 with Windows Terminal as the default terminal, at 1280 × 720. Each image comes from running that version's `_spawn_restore_watcher()` against the same packaged `rsmm.exe`, with an empty game folder and a temporary data folder. The dark backdrop stands in for the game, which was not running. The terminal window was moved over the backdrop for the picture.

- `before.png`: the watcher opens a blank terminal window titled with the path of `rsmm.exe`.
- `after.png`: the same two watcher processes run with no window.
