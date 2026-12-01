# Profile playtime preview (#456)

Before: `main` at `291e2f1e`. After: `feat/profile-playtime-456`.

Both captures use the desktop Library preview (`?preview=library`) at a 1904 × 921 viewport, Grimoire, 100% scale, with its four sample profiles and the profile picker open. For the after capture, playtime was added to three sample profiles through the store's `addPlaytime` action (12 h 34 min, 3 h 5 min, 42 min). The fourth profile shows the empty state.

- `picker-before.jpeg` / `picker-after.jpeg`: the profile picker. Each row's metadata line now ends with the playtime.

No game was launched; the counting in `launch.tsx` is covered by the store test, not by these images.
