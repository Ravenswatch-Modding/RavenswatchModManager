# Apply progress and Oxblood notifications

Before: `main` at `248f5f76`. After: `codex/382-apply-progress`, including the
Oxblood notification design.

The paired captures use the real app at 1440 × 900, Grimoire, cozy density,
100% scale, and identical Library sample mods. Native window APIs and the CLI
response are stubbed only by the capture harness; no game files are written and
no game is launched. The same delayed apply response is used for both branches.

- `before.png` / `after.png`: Launch Modded is applying, with the same 42-of-100
  file progress event. The base only changes the launch button label.
- `before-settings.png` / `after-settings.png`: Apply mods from Settings →
  Diagnostics → Commands, after confirming Run.
- `*-preparing.png`: no total is available yet.
- `after-finalizing.png` / `after-settings-finalizing.png`: committing and saving,
  with no percentage invented for the remaining work.
- `after-scaled-zh.png`: 960 × 600, 150% scale, Chinese, animations disabled.
- `before-update-popup.png` / `after-update-popup.png`: the real Update available
  dialog, showing CLI version 12 in the same Library preview.
- `before-notifications.png` / `after-notifications.png`: identical information,
  error, and success messages rendered by the real toast provider.

The update popup and notifications share the system Oxblood colour through the
first 48% of the gradient, fading to pitch. Both retain the grain texture and
specular edges; the blueprint grid is removed. Apply progress sits in the same
bottom-right notification stack, with the loading icon beside the phase label,
file count, and progress bar.

Verified that the bar clears after success and a failed command, remains visible
through Settings navigation, fits at the minimum window size, and honors both
system reduced motion and the in-app animation setting. Protocol and lifecycle
tests separately exercise real Python pipes, diagnostics, large stdout, malformed
events, overlapping requests, timeout, cancellation, and a fake-install
apply/restore round trip. The captures demonstrate UI states rather than native
Windows/Linux file operations.

Validation on this revision: 907 TypeScript tests and 3,022 fast Python tests
passed (1,144 Python tests skipped); desktop type checking, the production web
build, Biome, and Ruff passed. Browser checks confirmed the update dialog stays
centered and dismisses normally, and that all notification tones use the exact
Oxblood gradient and grain without the grid. All 13 dialog browser regression
tests passed. Native Windows/Linux smoke testing remains outstanding.
