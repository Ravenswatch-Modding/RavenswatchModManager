# Language support preview (#462)

Before: `main` at `bb1e7f1d`. After: `feat/language-support-462`.

All captures use the desktop browser preview (`?preview=library`) at a 1904 × 921 viewport, Grimoire, 100% scale. The language was switched through the store's `updateSettings` action, the same path the dropdown uses.

- `language-before.jpeg` / `language-after.jpeg`: Settings → Appearance in English. The two radio cards become one dropdown with nine languages.
- `settings-de-after.jpeg`: the same page in German, to check that the longer strings fit.
- `library-ja-after.jpeg`: the Library in Japanese, to check the Japanese font fallback. "My mods" is the profile's own name, and mod names and summaries are mod data, so both stay in English.

Not tested in the native Tauri window. The option list is drawn by the OS there.
