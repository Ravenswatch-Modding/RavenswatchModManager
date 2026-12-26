# Map editor redesign preview

Before: `main` at `01bc17eb`. After: `feat/map-editor-redesign`.

All captures use `rsmm-map-editor --ui-snapshot` at 1904 × 1028 on the Avalon chapter, native build, dark "Raven" theme (the new default; a saved theme still wins).

- `before-select.jpeg` / `after-select.jpeg`: the editor on open. Before: five text tabs on the right and a Save box in the side panel. After: a left mode rail (Select, Terrain, Layout, Tiles, Changes), actions in the top bar, and a short "Getting started" card.
- `before-layout.jpeg` / `after-layout.jpeg`: the room-layout page. Before: a long list of room kinds in the sidebar. After: four short sections, with the room table moved into a window.
- `after-room-rules.jpeg`: the "Room rules" window, one row per room kind.
- `after-brush-bar.jpeg`: Terrain mode. The brush options are one slim, draggable bar on the map.
- `after-tile-gallery.jpeg`: the "Tiles" window as a card gallery (Camp group, 40x40 filter).

Not tested: dragging the brush bar, painting with the bar open, small window sizes, the Changes page with real entries, and the "Ground textures and map options" window. Captures are the headless snapshot, not a live window.
