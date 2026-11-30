# Landing page video and featured mods

Before: `main` at `aa56a9568bf6e8c4a39b3c096d33fc1d6bd8382c`.
After: `codex/421-landing-page`. Captured November 30, 2026.

The hero uses the user-provided gameplay clip behind a dark gradient and
features Blood Wolf, Camera control and SHREKwatch. Each image is 16:9, inset by
8px with rounded corners, with a centered parchment title and category on the
site's dark brown raised surface. A subtle rim catches light at the upper left
and darkens at the lower right. Blood Wolf sits in front by default; hovering
an individual card raises it. The whole stack opens `/registry`, with no separate
Browse mods button. The heading is centered on phones and the stack is narrower.
The homepage and download page use the same oversized `DownloadOptions` control.
See [media provenance](../../../apps/www/public/media/README.md).

## Captures

Both states use the live production registry (41 mods) and the release lookup
fallback. Live download totals drift slightly between the base dev server and
the proposed production build. Reduced motion keeps the video at its poster
frame for comparable screenshots; base-only Next.js development UI is hidden.

- `before.png` / `after.png`: 1440 × 1000 homepage.
- `before-390.png` / `after-390.png`: 390 × 1000 homepage.
- `before-768.png` / `after-768.png`: 768 × 1000 homepage.
- `after-320.png` and `after-1100.png`: additional responsive coverage.
- `before-download-390.png` / `after-download-390.png`: shared download control.
- `after-hover.png`: Camera control raised above Blood Wolf.
- `after-linux-dialog.png`: Linux package chooser opened from the homepage.
- `after-video.png`: the new gameplay clip playing behind the hero.

## Validation

- Production Next.js build, type check, changed-file Biome checks and all 192
  website tests passed. The build retains the existing version-badge JSON
  named-import warning.
- Browser checks at 320, 390, 768, 1100 and 1440px found no horizontal overflow.
  Confirmed the curated titles/categories, 16:9 images, per-card hover, keyboard
  navigation to the registry and matching download button sizing on both pages.
- Checked autoplay, looping, pause/resume, offscreen pause/resume, reduced-motion
  and data-saving opt-in with no initial video request. Verified WebM-only
  transfer during normal playback, MP4 fallback when WebM fails and the still
  fallback when both formats fail. The full 8.27-second, 30 fps clip is encoded
  at 720p: 1.71 MB AV1 WebM (91.9% smaller than the original), with a 3.10 MB
  fast-start H.264 fallback.
- Checked the Linux dialog, Escape dismissal and focus return. Release lookup
  was unavailable locally: Windows used GitHub's latest-release fallback and
  the Linux chooser showed unavailable-package links. Actual installer downloads
  and native desktop smoke tests were not exercised for this website change.
