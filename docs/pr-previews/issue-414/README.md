# Scroll clearance below the footer fade

Before: `main` at `aa56a956`. After: `codex/414-bottom-blur-clearance`.

Both captures use the actual desktop Library preview at 1440 × 900, Grimoire,
100% scale, identical fictional mod metadata, twelve description sections and
eight releases. Version history is expanded and the main pane is scrolled to its
maximum. Native window controls are exposed through a capture-only API stub.
The `compact` pair reproduces the report; the `cozy` pair confirms the default
spacing is preserved. No files are installed or downloaded.

Compact padding previously fell to 13.6px under a 112px overlay. Both densities
now reserve 128px, derived from the same 7rem token that sizes the fade plus 1rem
of clearance. Also checked the last release clears the fade at 960 × 600 with
80%, 100%, and 150% text scale in both densities; `after-scaled.png` shows 150%.
