# Mod detail card actions

Before: PR #480's base, `main` at `123d7e71d6fe701893023c3294a6ddb46825f2fb`.
After: PR head `0c861ae0b7254757e6050adadb102cd9a066b1b5`. The installed-card
captures were repeated at `8cca851bad3d9fc8998cc57065e7dd0ed2c449d1`, which only
adds the malformed-deep-link guard and its tests; the UI is identical.

Captured on December 2, 2026, in separate Chromium sessions. Desktop and website
captures use 1440 × 1000 viewports. Mobile website captures use 390 × 844.
All captures are signed out and in English. Desktop uses the Library browser
preview, expanded sidebar, Grimoire, 100% scale, and cozy density.

The website and uninstalled desktop card show the same public `carmilla-rework`
listing: version 0.4.6, 268.7 KB, 39 downloads, updated December 2, and MIT license.
The installed card shows the built-in fictional `expanded-talents` preview mod,
enabled at version 1.3.0. No game installation or native install action was run.

## Captures

| State | Before | After |
| --- | --- | --- |
| Website, default card | ![Before](website-before.png) | ![After](website-after.png) |
| Website, Details expanded | ![Before](website-before.png) | ![After](website-details-after.png) |
| Mobile website, default card | ![Before](website-mobile-before.png) | ![After](website-mobile-after.png) |
| Desktop, not installed | ![Before](desktop-before.png) | ![After](desktop-after.png) |
| Desktop, not installed, Details expanded | ![Before](desktop-before.png) | ![After](desktop-details-after.png) |
| Desktop, installed | ![Before](desktop-installed-before.png) | ![After](desktop-installed-after.png) |
| Desktop, installed, Details expanded | ![Before](desktop-installed-before.png) | ![After](desktop-installed-details-after.png) |

## Reproduction

Run these in each checkout, using the before/after port respectively:

```sh
NEXT_PUBLIC_API_URL=https://api.rsmm.me pnpm --filter www exec next dev --hostname 127.0.0.1 --port 3480
pnpm --filter desktop dev:vite --host 127.0.0.1 --port 1480
```

After ports: 3481 and 1481.

- Website: `/registry/carmilla-rework`, scrolled 600 px at the wide viewport.
- Mobile website: scroll until the action card begins 150 px below the viewport top.
- Desktop: `/mod/carmilla-rework?preview=library`, main pane scrolled 600 px.
- Installed desktop: `/mod/expanded-talents?preview=library`, main pane scrolled 150 px.
- Expand Details with keyboard focus and Enter. The focus ring is visible in the
  expanded captures and the mobile after capture. Space also closes Details.

Fonts and listing images finished loading before capture. The website's Next.js
development-tools indicator was hidden for the captures; product markup and
styles were not changed. The desktop preview banner remains visible.

These are browser-rendered UI captures. They do not verify operating-system
protocol registration, single-instance forwarding, or cold/warm navigation in a
packaged Windows/Linux build. Those still need a native smoke test.

## Review validation

- Desktop: 619 tests pass, including five new malformed-percent-encoding cases.
  All five regression cases failed with `URIError` before the guard was added.
- Website: 192 tests pass. The two `PAGE_UPDATED` checks for `/download` and
  `/privacy` fail identically on the base commit; they are pre-existing failures
  exposed by a full-history checkout.
- Schemas: 120 tests pass. API client: 29 tests pass.
- Website, desktop, and shared UI type checks pass.
- Biome checks on the two follow-up code files and `git diff --check` pass.
- Owner review is required for the shared desktop design-system CSS changes.
