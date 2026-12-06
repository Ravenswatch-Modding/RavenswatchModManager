# Open hand-written POIs in the map editor

Before: `main` at `77f4f928a742bdf3af384c68fd754018fe16c12f`.
After: this branch.

All three are the native map editor (`apps/map-editor`, release build) at
1904 × 1028, run with `RSMM_MODS_DIR` pointing at a folder holding one demo mod,
`hand-poi-demo`. Its `pois/ruined_crates/poi.toml` is written by hand: an own
copy of `Dark_Hills/6x6_3Pigs_Material_Crates` with its spawner removed and one
shipped wall block placed. It contains shipped objects only.

- `before.jpg`: Dark Hills open, File > Open mod. The list says "No map-editor
  mods yet": a mod whose POIs were written by hand is not offered.
- `after.jpg`: the same menu lists `hand-poi-demo`.
- `opened.jpg`: after File > Open mod > hand-poi-demo. The POI opens in a tab
  named after its folder, with its placed wall block under Added and the
  removed spawner counted in Changes (2). The Inspector names the file the
  Save button writes back into.
