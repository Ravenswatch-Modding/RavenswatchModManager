# UI consistency preview

Before screenshots: `main` at `1e35482acf3e464872762347553e973cec47b2c1`. After screenshots: this branch.

Captured with Playwright against local dev servers at 1280 x 900 (`about` is full page). API responses are mocked with the same example account, mods, and collection on both sides. The desktop shots use the Library preview (`?preview=library`) in a browser.

- `my-mods-*`: hidden mods are marked in My mods.
- `desktop-collection-*`: the collection page uses the mod page layout. `desktop-collection-hover-after` shows the per-mod install button.
- `signed-out-*`: the shared signed-out screen, shown on Account.
- `guides-*`: sort button labels.
- `about-*`, `support-*`, `desktop-about-*`, `desktop-library-*`: contribution requests removed.
