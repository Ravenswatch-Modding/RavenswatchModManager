# Mod detail card actions

Before: PR #480's base, `main` at `123d7e71d6fe701893023c3294a6ddb46825f2fb`.
After: installed-card, header-switch, and uninstall-dialog UI at
`57596cddb5d5aa1e9b7f05358bf12ce24125993e`. The website, uninstalled desktop,
owner-header, and report captures remain from
`eae604a081a333b38f610534b643f159d8bd78d9`; those states are unchanged.

Website and uninstalled desktop before captures were taken on December 2, 2026,
in separate Chromium sessions. Installed desktop before captures and all after
captures were taken on December 3 in external Google Chrome, the system's
default browser. Desktop and website captures use 1440 × 1000 viewports. Mobile
website captures use 390 × 844. Comparison captures are signed out and in
English. Desktop uses the Library browser preview, expanded sidebar, Grimoire,
100% scale, and cozy density.

The website and uninstalled desktop card show the same public `carmilla-rework`
listing: version 0.4.6, 268.7 KB, 39 downloads, updated December 2, and MIT license.
The after captures replay the saved December 2 public listing response because
the live listing changed overnight. The public author profile supplies the
account avatar. The installed card shows the built-in fictional
`expanded-talents` preview mod, enabled at version 1.3.0. No game installation
or native install action was run.

## Captures

| State | Before | After |
| --- | --- | --- |
| Website | ![Before](website-before.png) | ![After](website-after.png) |
| Mobile website | ![Before](website-mobile-before.png) | ![After](website-mobile-after.png) |
| Desktop, not installed | ![Before](desktop-before.png) | ![After](desktop-after.png) |
| Desktop, installed | ![Before](desktop-installed-before.png) | ![After](desktop-installed-after.png) |
| Installed header | ![Before](desktop-installed-header-before.png) | ![After](desktop-installed-header-after.png) |
| Uninstall confirmation | ![Before](desktop-uninstall-before.png) | ![After](desktop-uninstall-after.png) |

The after cards show metadata at all times, with Created by first. The website
places Download manually below its primary action. Both platforms share the
primary action treatment and a text-only Report control on the right of the
section bar. The installed fixture is local-only, so it has no registry report
control.

For installed mods, a secondary Installed button occupies the Install button's
slot and opens the uninstall confirmation. The larger enable switch sits at the
right of the heading, above the images, with an accessible label and no visible
status text. The uninstall confirmation uses the update popup's surface and
standard copy sizes. Cancel receives initial focus. The filter modal and other
confirmation dialogs keep their existing appearance.

Additional after states:

- [Website owner header](website-owner-after.png): Edit listing appears at the
  top right, above the review summary. An isolated simulated owner session
  exercises the existing permission check; no account credentials were used.
- [Desktop report dialog](desktop-report-after.png): the shared form opened
  from the section bar. No production report was submitted.

## Capture positions

- Website: `/registry/carmilla-rework`, scrolled 600 px at the wide viewport.
- Mobile website: scroll until the action card begins 150 px below the viewport top.
- Desktop: `/mod/carmilla-rework?preview=library`, main pane scrolled 600 px.
- Installed desktop: `/mod/expanded-talents?preview=library`, main pane scrolled 80 px.
- Installed header and uninstall confirmation: the same installed mod at scroll position 0.
- Website owner header: the same wide website viewport, scrolled to the top.
- Desktop report: the same uninstalled desktop position, with Report open.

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
- Biome checks on all 36 changed TypeScript, TSX, CSS, and MJS files and
  `git diff --check` pass.
- Desktop dialog browser suite: 13 tests pass, including uninstall copy and
  styling, initial Cancel focus, generic confirmation appearance, and the
  unchanged filter surface.
- Browser checks cover full-width descriptions, aligned card and heading tops,
  the account avatar, the narrow layout, matching primary button styles, and
  the owner edit control.
- Report error, retry, success, trimmed details, and Escape focus restoration
  were checked with intercepted local responses. No production report was sent.
- Owner review is required for the shared desktop design-system changes.
