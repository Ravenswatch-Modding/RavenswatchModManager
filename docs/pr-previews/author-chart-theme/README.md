# Author analytics theme and layout

Base: `main` at `eb5dcbe21ecdfe7479b7130885e8616dd56c860b`, including #484.
After: `e7b4e040793b23e3c5fc7f247cf3b147418c2dc6`.

The screenshots render the real `/my-mods/analytics-preview#analytics` editor in
local Next.js with a read-only sample API and sample author session. `stats.json`
is illustrative data: 40 lifetime downloads, 13 in the last 30 days, four versions
and six active days. No account or production analytics were used.

Before captures use the unmodified base `mod-stats.tsx`; After captures use the
implementation in this PR. Desktop pairs use 1440 × 1000 viewports, and mobile
pairs use 375 × 900. All pairs use the same data, fonts, scroll target and theme.

- `before-desktop.png` / `after-desktop.png`: the analytics card and daily
  disclosure replaced with a full-width chart with “40 downloads total” in regular body text.
- `before-mobile.png` / `after-mobile.png`: narrow editor layout.
- `before-daily.png`: the base branch’s expanded daily list, removed in After.
- `after-tooltip.png`: first version, with 9 recent and 15 earlier downloads.

For reproduction, serve `stats.json` from the editor's existing stats endpoint
in a local fixture API, alongside a sample author session and editable mod
record. Start the website with `NEXT_PUBLIC_API_URL` pointing at that local API,
open the analytics anchor, wait for fonts and data, then capture these viewports.
Keep fixture writes disabled. Restore the base component byte-for-byte for the
Before pair; the application changes belong to the stats component.

The final layout was checked at 375 and 1440 pixels with no horizontal overflow.
The chart fills the content width with a dynamic total in regular body text above it. The
summary column, card background, border, and daily list are absent. Tooltips still show each version’s recent and
earlier download counts. Website TypeScript and targeted Biome checks passed.
