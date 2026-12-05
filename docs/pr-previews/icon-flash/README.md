# Icons flash blank when switching screens

Before: `main` at `54031834`. After: fix at `65a287e6`.

Both captures use the desktop browser preview (`?preview=library`) in Chromium
at 1280 × 900, English, default appearance. Each opens Browse, waits for every
visible card image to load, switches to Library, switches back to Browse, and
takes the screenshot 600 ms later.

The real IndexedDB read takes a few milliseconds, too short to catch in a
screenshot. In both captures, a test-only page script delays each IndexedDB
`get` result by 3 s so the gap stays on screen. The delay is the same in both
captures. It is not part of the change.

- `before.png`: the cards show only the browser's alt text ("Damage Meter
  preview") while the cached image is read again.
- `after.png`: the cards show their images in the first frame, because the
  image loaded earlier is kept in memory for the session.

Without the delay, a frame-by-frame check after switching back to Browse found
12 of 31 card images with no `src` on the base branch.
