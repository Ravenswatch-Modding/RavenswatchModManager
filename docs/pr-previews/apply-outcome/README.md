# Apply outcome preview

Before: `main` at `91715b8b`. After: `fix/apply-unreadable-override`.

All captures use the desktop browser preview (`?preview=library`) at a 1708 × 1248 viewport, Grimoire, 100% scale.

- `apply-before.jpeg`: `main` after the preview's apply progress has finished. The progress card disappears and nothing says how the apply went.
- `apply-fail-collapsed.jpeg` / `apply-fail-expanded.jpeg`: a failed apply, with the details closed and open. The output is the real `[FAIL]` line the CLI now prints for an unreadable override file (the path is shortened to `/home/you/...`).
- `apply-ok-collapsed.jpeg` / `apply-ok-expanded.jpeg`: a successful apply, with the details closed and open. The output is sample text in the CLI's format.

The outcome was set through `reportApplyOutcome(describeApplyOutcome(...))`, the same functions `applyMods` uses. Not tested in the native Tauri window.
