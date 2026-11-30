# Landing page introduction

Before: `main` at `aa56a956`. After: `codex/421-landing-page`.

Real website rendered with the same production registry data (40 mods, 3,975
mod downloads) and release fallback state. Desktop captures are 1440 × 1000;
paired phone and tablet captures are 390 × 1000 and 768 × 1000. Additional after
captures cover 320px and 1100px widths. No horizontal overflow at those widths.
The hero reuses the existing, committed 2160 × 1350 app screenshot unchanged.

Checked that the intro no longer contains a search input, Browse mods reaches
`/registry`, and both download paths retain `/download` when no supported asset
is resolved. Platform-specific downloads still use the existing OsDownload
component, covered by its platform tests. The existing typography, navigation,
registry cards and later homepage sections are retained.

The mechanical design scan found only an existing markdown blockquote border
outside this change. No new detector findings.
