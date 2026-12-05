# Issue #503: hide a version on the website

Base: `main` at `54031834d063221604078588b978aae0d84cd276`.
After: the working tree of `feat/hide-versions` on top of that base.

The screenshots show the real `/my-mods/sample-mod#versions` editor, served by
local Next.js (`next dev`) at a 1440 × 1000 viewport and cropped to the Versions
list. Playwright answered every API call with `page.route()`: a sample author
session and one sample mod with three versions, where v1.2.0 is hidden. No
account or production data was used. Both captures use the same data.

- `before-versions.png`: base page. Every version looks the same and the only
  action is delete.
- `after-versions.png`: v1.2.0 carries a "Hidden" badge and a note saying it is
  off the website but can still be downloaded by exact version. Each row has an
  eye button to hide or show the version.
- `after-hide-click.png`: after clicking "Hide" on v1.1.0. The request goes
  through `api.mods.setVersionHidden`, and the refreshed list marks v1.1.0 as
  hidden.
