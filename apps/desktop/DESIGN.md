# Desktop design system (Grimoire)

How the desktop app looks, and the rules screens follow to stay that way. The system itself lives in code. This file says what each piece is for, so a new screen can be built from the existing pieces instead of composing its own.

- `packages/ui/src/tokens.css` holds the shared desktop/web foundation; [the shared token guide](../../packages/ui/README.md) defines its roles and contrast contract. `packages/ui/src/styles.css` imports it and holds the desktop component classes. Read their comments before changing a rule.
- **The web registry is the master style for search and filters.** `packages/ui/src/registry.css` and the shared `RegistrySearchBar`, `RegistryFilterDialog`, and `RegistryResultsControls` components own their visuals on web and desktop. This includes the desktop global search/command palette. Where these patterns differ from the generic desktop defaults below, the registry takes precedence. Change the shared implementation rather than adding desktop-only size, radius, color, or surface overrides.
- `packages/ui/tailwind.preset.cjs` turns the tokens into Tailwind utilities.
- `apps/desktop/src/components/chrome.tsx` holds the React helpers (`Button`, `Panel`, `MonoTag`, …).
- `apps/desktop/src/desktop.css` gives desktop titles their white `--text-title` color, including headings in shared components.
- `apps/desktop/src/lib/appearance.ts` holds the font, scale, density and motion settings. It is the only code that writes the font and scale variables.

## Principles

1. **Dark only.** `color-scheme: dark` is set once at the root. There are no light variants.
2. **Depth comes from surface steps, not borders.** A border is spent only where something is inset or interactive.
3. **Emphasis comes from being the only saturated thing on screen.** A primary button is a flat crimson fill with no glow. Destructive actions stay quiet until hovered.
4. **Nothing moves on hover.** Hover changes colour, background or border. Press feedback is the only transform.
5. **Shared patterns stay shared.** The registry owns search/filter patterns across web and desktop; the desktop shell uses the Grimoire defaults for its remaining controls.
6. **Text clears WCAG AA on pitch.** Crimson is a fill and never text.

## Colour

| Token | Use | Never |
|---|---|---|
| `pitch` | The page | — |
| `oxblood` | Accent fills, hover and active washes | Text |
| `crimson` | Primary fill, active state, error border and fill | Text. `text-crimson` already resolves to the bright `--crimson-text` |
| `char` | Lines, ornament, disabled fills, scrollbar | Text |
| `ash` | Tertiary text: subtitles, hints, metadata, placeholders | — |
| `smoke` | Secondary text | — |
| `parchment` | Primary text | — |
| `text-title` | White titles and headings, scoped to the desktop app | Body copy and controls |
| `gilt` | Focus ring, selection, the `gilt` tone of buttons, tags and pills | Large fills |
| `moss`, `frost` | Telling groups apart in a list (chapter, rarity) | State. State colour is gilt or crimson |

- Desktop-specific colours use tokens. Shared registry patterns retain their canonical muted text and backdrop colours; third-party brand marks and mod-authored themed colours also keep their own values.
- Error text is `text-danger` at full opacity; existing `text-crimson` is a compatibility alias for the same `--text-danger` role. An opacity suffix dims it back towards failing contrast. `text-destructive` is a fill colour (3.05:1 on pitch) and is not used for text. Filled destructive actions keep `text-destructive-foreground`.
- A tinted fill (`bg-crimson/10`, `bg-oxblood/20`) marks state: error, conflict, hover, active. It is not used to make a box. Boxes come from the surfaces below.

## Surfaces

| Depth | Use | Background |
|---|---|---|
| Page | body | pitch + vignette |
| Card, panel, rail | `Panel` (`.grimoire-card`) | `--surface-1` |
| Raised: modal, popover, menu | `Panel variant="raised"` | `--surface-2` |
| Registry filters and global search | Shared registry dialog styles | `--surface-1`, registry border and backdrop |
| Inset: log body, output, wells | `Panel variant="inset"` | pitch / 0.5 |
| Sidebar | `.app-sidebar` | `--surface-1` + the update prompt's raster grain |
| Conflict / warning strip | `.ember-banner` | crimson wash |

- A container that needs its own background and border uses one of these, not a hand-composed `bg-pitch/60 border border-border`.
- **Modal behavior:** Use the shared `Dialog` from `@rsmm/ui`; the [shared dialog contract](../../packages/ui/README.md#dialog-behavior) owns focus containment, Escape, scroll locking, and restoration. `useDialog()` remains the prompt/confirmation adapter. Destructive confirmations focus Cancel, and Enter activates the focused button. Do not recreate modality with `<dialog open>` or `role="dialog"` on a backdrop.
- **Modal backdrop:** Generic desktop dialogs use `bg-pitch/80` behind a raised card, opened with `animate-fade-in`. Registry filters and global search use the registry's shared backdrop. The full-screen image viewer uses `bg-pitch/95`, because it replaces the screen rather than sitting over it.
- No `backdrop-blur` on surfaces. They are opaque, and the blur forced compositing layers that hid a WebKitGTK scroll artifact (see the `body` comment in `styles.css`).
- **Exception: the in-game overlay HUD** (`components/overlay-hud.tsx`). Its card is `bg-pitch/85` with `backdrop-blur-sm`, because it sits in its own window over the running game, which should stay faintly visible through it. Nothing in the main window follows it.
- **Exception: the startup update prompt and notifications** (`components/notification-surface.css`). They share an Oxblood surface: the system oxblood (`rgb(96, 26, 30)`) holds from the left edge through 48%, then fades to pitch on the right. Fine raster grain supplies texture, with no blueprint grid. Layered inset lighting gives the top left a narrow parchment reflection at 18% opacity and a softer crimson reflection at 8%, with faint bottom-right shading and a soft black drop shadow. There is no solid frame, and the lighting stays constant on hover. Copy uses parchment for contrast; the update prompt’s close button uses a parchment circle with an oxblood icon.

## Text

**Roles.** Desktop-specific titles and headings are white (`--text-title`). Registry dialogs retain their shared foreground heading color. Primary body text is `parchment`, secondary `smoke`, tertiary `ash`. The aliases `text-text-primary/-secondary/-tertiary` say the same thing by role. Desktop title colors are applied centrally, including legacy display titles still carrying `text-parchment`; mod-authored item colors keep their explicit theme.

**Faces.** Every face goes through four CSS variables, so the Appearance presets restyle the whole app.

| Class | For | Notes |
|---|---|---|
| `font-fraktur` | Headings | The display serif (Alegreya bold). The class name is historical |
| `font-serif-italic` | Nav labels, summaries, body copy in cards | Upright on purpose. Small slanted text was the hardest thing in the app to read |
| `font-serif` | Emphasised labels | Upright, weight 600 |
| `font-mono` | **Labels only**: tags, pills, field labels | Uppercased and tracked. An input with this class keeps its case |
| `font-data` | **Content**: paths, ids, log lines, CLI output, hashes, numbers | Case and spacing preserved |

**Size ramp.**

| Size | Use |
|---|---|
| `text-3xl` | Page title (`SectionHeader`) |
| `text-2xl` | Empty-state title |
| `text-xl` | Modal title, compact section title |
| `text-base` | Body |
| `text-sm` | Secondary and meta |
| `text-xs` | Tags and hints, and the floor |

**Scripts the faces lack.** Alegreya and Alegreya Sans cover Latin and Cyrillic. Chinese, Japanese and Korean get a fallback stack per language (`LOCALES[…].cjk` in `lib/i18n.ts`), appended after the preset faces, so Latin text keeps the chosen typeface. Each language has its own stack because Chinese and Japanese draw the same character differently, and a Chinese face looks wrong to a Japanese reader.

Sizes are rem, so they follow the UI scale (80–150%). No arbitrary sizes below `text-xs`, and no `px` type.

**Tracking.** `font-mono` brings its own `0.08em`. Headings and eyebrows take no extra `tracking-[…]`.

## Shape

- **Radius.**
  - `rounded` (= `rounded-sm`, 6px) for buttons, inputs, chips, icons and small boxes.
  - `rounded-md` (10px) for cards, panels and modals. `.grimoire-card` sets this already.
  - `rounded-lg` for the crest only.
  - `rounded-full` for pills, switches, counters and avatars.

  These are defaults for desktop-specific controls. Shared registry search fields and the global search panel use 8px corners. Registry filter chips use pill radii, filter dialogs use 16px corners, and their icon controls use 8px corners. Browse and global search retain these canonical registry shapes.
- **Borders.** `border-border` for structural lines. Card and button hairlines are built into their classes. `border-gilt/…` marks selected, and `border-crimson/…` marks error or primary.

## Spacing and layout

- **Shared spacing token.** `--app-spacing: 20px` in `apps/desktop/src/desktop.css` owns page gutters, sidebar section insets, sidebar header/account padding, Settings bottom padding, and section spacing on Browse, My mods, and Settings. Change this single value to adjust them together. The desktop Tailwind config exposes it as `px-app`, `pt-app`, `pb-app`, `py-app`, `gap-app`, and `space-y-app`; use these instead of literal pixel values or `space-y-6` for these layouts. The collapsed rail width derives from the token and retains 40px controls. `--app-spacing-sm: 10px` is the reusable spacing for related controls: navigation rows use `gap-app-sm`, and the Launch-to-Settings gap uses `pb-app-sm`.
- **Page frame.** `.rsmm-main` uses `--app-spacing` for top, left, and right padding at every viewport size and density, in both browser and native windows. The shared content wrapper fills the available width so Settings, My mods, Browse, and other pages use the same outer gutters. Screens don't add their own outer padding.
- **Bottom fade.** `--app-bottom-fade-height` sizes the footer overlay and the scroll clearance below every `.rsmm-main` page. Reserve the fade height plus 1rem after the last item at both densities; compact density must not reduce that clearance. Both values scale with Appearance.
- **Native window chrome.** A transparent, non-shrinking `h-12` drag region sits above the main content in both sidebar states, with window controls over its right edge. Main content uses the shared `pt-app` top padding beneath it. Keep this region in flow so update banners stay below it and remain clickable.
- **Sidebar footer.** Launch Modded, Settings, then Sign in/account. Launch uses `pb-app-sm`, Settings uses `pb-app`, and both signed-out and signed-in account strips use `py-app`. Settings and signed-out Sign in are direct navigation links. Settings → Diagnostics contains Game log (expanded by default), Commands (collapsed by default, including Command log as a subsection), Launcher log (collapsed by default), then Privacy. Each log and Commands has an independent disclosure; collapsing preserves filters, command output, and live log updates. The former Log and Commands routes and command-palette entries open the corresponding section in Diagnostics. The signed-in account menu contains Web account and Sign out. The collapsed rail keeps a visible launch icon and Settings gear, with names in their hover/focus tooltips. The launch disclosure appears only when expanded; Launch Vanilla is also available through the command palette. Its menu opens below Launch Modded with a half-rem gap. The Vanilla hover/focus row shares the full split control's width, 40px height, and icon/text alignment; its raised popover adds 4px of padding and a 1px border on each side, independent of density.
- **Sidebar controls.** Both states use 40px rows, a fixed 40px icon area, 18px icons, 8px corners, and `--app-spacing` for left/right section insets. Gaps between navigation rows use `--app-spacing-sm` (`gap-app-sm`). The collapsed rail includes those insets plus its 1px border so controls stay 40px wide. Use the shared `--icon-button-size` and `--icon-button-radius` tokens. The expanded header keeps the RSMM logo and label, followed by Search and Collapse. In the collapsed rail, Search sits below Library and the expand control replaces the logo on hover/focus (always visible on touch). Keep the shared rows and footer aligned through expansion; Sign in uses a bare Lucide icon, while signed-in accounts retain their avatar. Menu labels use regular weight (400), matching Sign in; Launch Modded retains its semibold label. The selected section’s label and icon use white (`--text-title`), with a background highlight and no visible border.
- **Icons.** All interface icons come from `lucide-react`, using its default 2px stroke. Use Lucide equivalents for navigation, window controls, ratings, status, and actions; do not draw SVG paths or use text glyphs as controls. Identity artwork, mod covers, portraits, and mod-supplied item images remain content. Provider buttons keep their text labels and use Lucide symbols (globe for Google, messages for Discord).
- **Sidebar brand.** Give the logo/search/collapse header `py-app` top and bottom padding in both sidebar states. Center the 36px RSMM logo in its 40px slot. Keep “Ravenswatch” at `text-lg` and “Mod Manager” at `text-sm text-ash`, both with a line-height of 1 (`leading-none`). Inactive sidebar icons use the shared `nav-icon` ash color in both states. Sign in uses Lucide's `UserRoundArrowLeft`; its unchanged official v1.20.0 definition is backported with `createLucideIcon` until the package is upgraded.
- **Browse toolbar.** Reuse the web registry's search, filter, sort, and view controls without restyling them. The shared search/filter bar is 40px tall and borderless, with an 8px radius and 32px search/clear controls. Filters occupies a full-height end segment separated by a 1px line in the page background color. Keep a visible focus outline when the search input is focused. Center the shared search bar within its available toolbar space using `.registry-search-slot` auto inline margins; retain its 640px maximum width. The desktop toolbar may wrap to fit the available content width.
- **Library toolbar.** The profile picker uses `--icon-button-size` for its minimum height (40px), retaining the 30px title at the default UI scale. The shared sort select uses the same minimum height and no vertical padding so it does not force the toolbar taller. It shares its first row with `RegistrySearchBar` and `RegistrySortControl`. A secondary **Install from ZIP** button follows the sort control and opens the native ZIP picker; keep it available and aligned to the far right in empty Library states too. Status and Category live in `RegistryFilterDialog`. Load order is the default sort. Category groups mods; Load order, Name, Author, and Version show a flat list. Library always shows the mod list. Each configurable mod opens its own settings dialog from its visible config button. Controls wrap when the available width requires it, and the mod list uses the full content width.
- **Profile picker.** A raised `grimoire-card` popover under the Library title. Each row is a crimson check slot, the profile name in parchment, and one metadata line in ash `text-sm` with tabular numbers: `{active} / {total} active · {playtime}`. Playtime is modded time launched from that profile, shown as `Not played yet`, `{m} min played` or `{h} h {m} min played`, never seconds or a live ticker. It is a quiet record, not a stat to chase, so it gets no pill, gilt or icon. It counts only while a game RSMM launched with mods is running, banks every minute, stays on the device, and is left out of share codes; imported and duplicated profiles start at zero. The website privacy policy states this, so changing where playtime goes needs a policy update in the same PR.
- **Language picker.** Settings → Appearance → Language is one `.select-grim` dropdown with a Lucide `ChevronDown`, the same control as the launcher log's level filter, capped at `max-w-sm`. It replaced two-column radio cards, which became a wall of cards once there were more than two languages. Each option reads `Native — English` (`Deutsch — German`), with the native name first and never translated, because people look for their own language written their way; English alone shows just `English`. Each option carries its `lang` tag. The explanatory sentence stays below in ash. Adding a language means a catalog in `src/locales/`, an entry in `LOCALES`, and registration in `coverage.test.ts`. The dropdown needs no change.
- **Browse listing grid.** Mods and collections on web and desktop use `.registry-grid` from `packages/ui/src/registry.css`, including the shared `RegistryGridSkeleton`. Do not add local grid breakpoints or gap utilities. It fits one to five columns to the available content width, accounting for the sidebar, with a 280px preferred minimum card width, 32px column gaps and 48px row gaps. The grid caps at 1920px; filtered results retain their track widths. Card content uses 24px above the body, 16px between sections, and 8px within tag/stat groups. These measurements are rem-based on a 4px scale and follow Appearance scaling. Artwork remains 16:9 with a centered cover crop. List spacing also lives in the shared `.registry-list` rule. `RegistryListingCard` owns the card and row markup for both listing types; collection adapters map `ownerName` to `author` and supply `modCount`. Web `ListingCard` only adapts data and routes. Use the shared card’s `footer` slot for desktop updated dates and web management controls, rather than copying the card body.
- **Global search.** The command palette uses `RegistrySearchBar` as the full-width, 40px top row of one 8px-radius panel, with results immediately below it. The shared registry dialog styles own its surface, border, and backdrop; its header has no nested input border or inset container. Result rows match the sidebar navigation's lightened hover and selected surfaces: char at 50%/55%, with a subtle parchment/gilt border. Keep command navigation, keyboard behavior, and desktop font/scale preferences intact.
- **Rhythm.**
  - `space-y-app` between sections on Browse, My mods, and Settings, including the Browse toolbar-to-results gap.
  - `space-y-3`/`space-y-4` inside a section.
  - `gap-2` inside a control group.
  - `gap-3` between controls.
  - `gap-4`/`gap-6` between columns.
- **Panels.** `Panel` pads `p-6`. Nested or dense panels use `p-3`–`p-5`. Compact density tightens card padding from the stylesheet, so a screen never hard-codes a dense variant.
- **Headers.** Page and panel headers use `SectionHeader` (`compact` inside a panel). Its right slot never shrinks, and the row wraps.
- **Breakpoints watch the viewport, not the content column.** At a 960px window the column is about 670px, yet `md:` fires. Prefer wrapping flex rows over breakpoint switches.

## Interaction

- **Release notes.** App updates never open release notes automatically. A static gilt dot on the Settings gear and its Release notes category indicates unread app notes. Opening Release notes shows the full history always expanded and clears both indicators; other Settings categories leave them unread. The read version persists across launches. All, Loader, CLI, and Desktop app filters use the same heading-style tabs as Browse’s Mods/Collections switch; every matching entry stays expanded. Use native list markers, aligned with the first line when text wraps.

- **Discord status.** Settings → Diagnostics → Privacy has a **Show on Discord** checkbox, off by default. It uses the same row markup as the two report switches, with the shared `DiscordIcon` in its brand colour. It is not part of the first-run privacy dialog, because nothing it sends reaches RSMM's servers. The activity (`components/discord-presence.tsx`) is `Managing mods` / `Playing modded` / `Playing vanilla`, plus an enabled-mod count and the elapsed time. It is never a profile or mod name, because those can be personal. It is in English, because the readers are the user's friends. Discord draws the app name and icon from the RSMM Discord application. Changing what friends see needs a privacy policy update in the same PR.
- **Focus.** `:focus-visible` draws a 2px gilt outline at a 2px offset, and nothing else draws a ring. A control may change its own border on focus (`.input-grim`, `.field-grim`, `.select-grim`). It never adds `focus:ring-*` and never adds `focus:outline-none`: that utility outranks `:focus-visible` and removes the only keyboard indicator. The one exception is a modal card that is `useModalChrome`'s programmatic focus target (`tabIndex={-1}`), whose own controls carry the ring.
- **Motion.**
  - 150ms `ease-grimoire` for state changes.
  - `animate-fade-in` for overlays.
  - `animate-page-in` for routes.
  - `animate-ink-stamp` for a toggle landing.

  Hover transforms are not used. If one is ever added, it must also be listed under `[data-motion="reduced"]` in `styles.css`. Durations collapse under both the in-app toggle and the OS reduced-motion setting.
- **Disabled.** `opacity-50` and `pointer-events-none`.

## Components

Shared notifications use the same compact raised toast surface as apply progress:
16px padding, a vertically centered 20px Lucide icon, and medium-weight primary
text. Success uses a gilt check circle, errors use a danger-colored alert circle,
and informational messages use a smoke info icon. The shared Oxblood gradient, grain and specular edges stay consistent
across tones and on hover; status comes from the icon shape and color. Messages wrap inside the viewport-clamped width, stack above
active apply progress, and retain their four-second lifetime and polite
announcements. Entry motion respects both reduced-motion preferences.

The apply status is a compact Sonner-style toast in the shared bottom-right
notification stack, inset by `--app-spacing`, with a 24rem width that clamps to
the viewport. It floats above the page without shifting content and is shared by
Launch Modded and Settings → Diagnostics → Apply mods. A raised surface, loading
icon centered vertically on the left, phase label as the main text, a right-aligned
file count, and a slim gilt progress bar directly below the text keep it readable
without interrupting the task. Other notifications stack above it instead of
covering it. It names the current phase and shows completed/total files only when the CLI supplies a
count. Preparation, cooking and finalization remain indeterminate; never imply
that a file phase's 100% means the whole apply has finished. It clears on every
completion or failure and respects both motion preferences.

When an apply ends, the same slot shows how it went, from either Launch Modded or
Settings → Diagnostics → Apply mods.

- **Success:** a gilt `CircleCheck`, **Mods applied** as the primary text, and the
  CLI's plan line (`Plan: 12 apply, 0 restore`).
- **Failure:** the danger `CircleAlert`, **Apply failed**, and the CLI's own
  `[FAIL]`/`[error]` lines (or its last line).

The CLI text is set in `font-data`. In both cases a small text button with a Lucide
`ChevronDown`, labelled **Show details**, expands the full apply output in an inset
`pre`, without progress records and capped at `max-h-48` with scrolling. A failure
has `role="alert"` and stays until it is dismissed with its × or until the next apply
starts, because it carries the reason a launch did not happen. A success has
`role="status"` and closes itself after eight seconds, unless its details are open.

Browse and Library list rows both use `RegistryListingCard` with `view="list"`.
The shared component owns thumbnails, title/author/summary, scope badges, spacing,
and row surfaces. Library supplies `listLeading` for load order and enable toggles,
`listBadges` for dependency/conflict warnings, `listMetadata` for the installed
version, and `actions` for configuration, overlays, and uninstall. Omitting
`listMetadata` preserves Browse's category, rating, and download columns. Library
omits `latestVersion` from the listing data so version appears only in its metadata
slot. Browse cards and rows, and Library rows, open `/mod/$slug` on activation.
There is no embedded detail panel. Toggles and action buttons operate independently
of row navigation. Do not add a second Library row layout.

Mod details in Browse, Library, and the browser preview use `RegistryDetailLayout`,
the same full-page frame as the web registry. Keep tags in the header, section
links in its sticky navigation, About in the unboxed reading column, and version
history in the registry disclosure. About text fills the reading column. Registry
mods use the shared `ModReport` control on the right of the section navigation.
The registry action sidebar groups install controls and always-visible metadata
in one card, with authors in the first metadata row. Desktop Install and the
website's Open in mod manager use `RegistryPrimaryAction`. Once installed, the
same slot becomes a secondary Installed button with the shared installed
checkmark. Activating it opens an uninstall confirmation using the update
popup's appearance. The larger enabled switch sits at the right of the page
header above the gallery, with an accessible name and no visible status text.
There is no separate uninstall button in the card. Authors and reviews use the
shared `UserAvatar` component for account photos. Reuse
`packages/ui/src/registry-detail.css`; desktop overrides only the shell gutters
and sticky offset. Do not restore separate About, Facts, or Tags panels.

List columns use named grid tracks in the shared registry stylesheet. Missing
category, rating, or download values leave their columns empty. Library reserves
separate version/update cells and overlay/config/uninstall action cells, including
empty slots for unavailable controls. Keep these slots in every row. Container
queries adapt the whole list together; individual values must not determine which
columns a row uses or whether its controls wrap.

Library config buttons stay visible whenever a mod has editable settings. On
devices with a precise pointer and hover support, other list action buttons
appear only while their row is hovered or has visible keyboard focus. Hide the
individual actions with opacity and pointer events so their column spacing stays
fixed and keyboard navigation still reaches them. Touch devices keep all actions
visible.
Config and uninstall use the borderless `registry-icon-button` treatment shared
with view controls. Uninstall turns crimson on hover; its hit area stays fixed.

| Pattern | Use |
|---|---|
| Button | `Button`, `variant` default / primary / gilt / danger, `size` sm / md |
| Text or icon action (dismiss ×, inline link-action) | A raw `<button type="button">` with no box: `text-ash hover:text-parchment transition-colors duration-150` |
| On/off | `InkSwitch` |
| Copy to clipboard | `CopyButton` |
| Tag | `MonoTag`, tone default / crimson / gilt |
| Metric | `StatPill`, tone default / gilt / crimson |
| Section divider | `Fleuron` — a single 1px line in the border color, without an ornament |
| Page / panel header | `SectionHeader` |
| Empty state | `EmptyState` |
| Card / panel | `Panel`, variant default / raised / inset |
| Cover art | `Cover`, `CoverPlaceholder` |
| Authored Markdown | `Markdown` |
| Browse and global search | `RegistrySearchBar` + shared registry styles; global search supplies combobox semantics and keyboard navigation |
| Other desktop search fields | `.input-grim` with a leading icon |
| Browse filters | `RegistryFilterDialog` + shared registry styles |
| Text field / textarea | `.field-grim`. Face, size and width come from the call site |
| Select | `.select-grim`, or `.select-inline` inside another control |
| Nav item | `.nav-link-grim` + `.nav-icon` |
| Screenshot viewer | `ScreenshotLightbox` (`components/screenshot-lightbox.tsx`) |
| Modal | A `fixed inset-0` overlay containing the backdrop above and a raised card. The card has `role="dialog"`, `aria-modal="true"` and a label, and calls `useModalChrome(focusRef, onClose)` for Escape and for moving focus in and back out |

The shadcn-style primitives in `packages/ui/src/components/` serve the website. Registry components in that package are shared with the desktop app; other desktop controls use the helpers above.

### Private games only

Registry mods carrying a protected private-only tag use a yellow Lucide `LockKeyhole` across the desktop app and web registry. Reuse the shared tag classifier so legacy aliases receive the same treatment. The restriction remains visible regardless of the ordinary two-tag card limit; raw restriction tags are not repeated in the ordinary tag list.

Grid cards and detail views keep the sentence-case gilt label and gilt wash, now with a lock. Desktop detail views use `PrivateGamesOnlyBadge`. List rows use the shared `RegistryContentIndicator`: a compact yellow lock followed by a pink Lucide Rose when the mod is NSFW. The NSFW tooltip title and accessible name are `NSFW`; its description explains the adult-content restriction. The rose uses `hsl(337 47% 70%)`, a content-rating color rather than an error color. The two indicators remain together beside the title, including when the title truncates.

The private-games explanation says the mod **may** give an unfair advantage. Hover, keyboard focus, or tap opens a black, borderless tooltip with a soft drop shadow (a deliberate exception to the usual raised-surface treatment). List and desktop-detail tooltips are portaled outside scrolling panels, clamped to the viewport, and flip above the badge when needed. Escape, blur, outside press, and resizing dismiss them. Scrolling dismisses hover tooltips; a focused indicator keeps its explanation anchored while visible. Activating an indicator does not open the surrounding mod card or row. Web list rows use a native stretched title link with the indicator and action buttons outside that link. Text and icon sizes follow the app's UI scale.

Sidebar tooltips use the same dark tooltip treatment with `--radius-sm`. Their labels and keyboard shortcuts use white (`--text-title`) at the standard 1rem size. The Search tooltip names both mods and commands and includes the Ctrl+K shortcut; the Browse search field filters the registry only.

## Layers

Overlay z-index, lowest to highest:

| z | Overlay |
|---|---|
| 30 | Native drag region |
| 40 | Window controls |
| 45 | Sidebar tooltips |
| 50 | Command palette |
| 60 | Notifications and apply progress |
| 70 | Dialogs |
| 75 | Mod config |
| 80 | Updater |
| 85 | AI disclosure |
| 90 | Screenshot viewer |

A new overlay takes its place in this order.

### Registry reviews

Mod and collection detail pages use `ListingReviews` and `ListingRatingSummary`
from `@rsmm/ui/reviews`, the same components used by the web registry. This entry
point owns the form, review list, author replies, loading/error states, and query
refresh behavior. The desktop adapter supplies its session, navigation, translated
strings, and delete-confirmation dialog. Keep styling and interactions in the
shared components; the API remains the single source of review data.

## How the design got here

The rules above are the result of a series of passes. Each one removed a way for screens to drift apart. Before reversing one of them, read the PR that introduced it.

1. **Grimoire theme (October 2026).** The banner and avatar were redrawn to fit a dark, bookish look (`8d9cbccd`). The system was then written down in this file, and the text field and screenshot viewer became shared pieces (#71). A design pass applied the result to every screen (#73). Pitch, oxblood, crimson and gilt and the surface steps date from here.
2. **Registry first (November 2026).** The public mod page was redesigned around media and downloads (`0ac51ea3`). The registry toolbar, centered search and shared cards followed (#120, #124). From this point the web registry owned search, filters and listings, and the desktop reused those components instead of keeping its own copies.
3. **One shell (#178, #250).** The sidebar, launch control and profile navigation were simplified. Spacing moved onto the `--app-spacing` token, and icons moved to Lucide. This removed one-off paddings and hand-drawn SVG controls.
4. **One list, one detail page (#196, #207, #216, #238, #249).** Grids, collection cards, Library rows and mod details became the shared `RegistryListingCard` and `RegistryDetailLayout`. Library adds its controls through slots and does not have a layout of its own.
5. **Profiles move into the Library (#191, #200, #201).** The separate Profiles route was removed. Profiles are now chosen and managed from the popover on the Library title, next to the mods they apply to.
6. **Diagnostics as one place (#233, #362).** Logs and commands were collected under Settings → Diagnostics as collapsible sections, so they no longer take up the main navigation.
7. **One token set (#363, #364).** Desktop and web now share `packages/ui/src/tokens.css` and a single dialog contract. Contrast and focus rules apply across both apps.
8. **Oxblood notifications (#426).** The update prompt, toasts and apply progress share one oxblood surface. Status is shown by the icon, not by a colour change of the whole surface.
9. **Profile playtime (#456).** Playtime was added to the existing picker row as plain metadata. It needed no new surface, colour or component. New data on an existing screen should fit the way this did: give it a place in a row that already exists, use the text roles, and add no new surface.
10. **Nine languages (#462).** German, French, Spanish, Portuguese (Brazil), Russian, Japanese and Korean joined English and Chinese. The radio cards became the Settings dropdown, matching the existing `.select-grim` controls, so the picker stays one row however many languages ship. As with playtime, the change added no new surface or component.

The pattern across these passes is to share what already exists, use colour only where it carries meaning, and never let a screen compose its own version of a shared part.

