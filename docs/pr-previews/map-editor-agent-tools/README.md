# Map editor: pinned tiles in the 3D view

Before: `fix/map-editor-review` at `5cf26047`, plus only the new `--mod` start
flag, because the base build cannot open a saved mod from the command line.
After: this branch.

Both were captured with `rsmm-map-editor --mod test-all-pois-dark-hills
--snapshot <file>` at 1600 × 1000, on a local test mod that pins all 72
slot-placeable Dark Hills tiles on a blank, flat copy of the chapter.

- `pins-before.jpg`: the opened mod shows only the slot outlines.
- `pins-after.jpg`: each pinned tile is drawn on its slot.
- `pins-after-close.jpg`: the same, close up (`--view -150,-180,140`).
