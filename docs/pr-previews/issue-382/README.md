# Apply progress in the desktop shell

Before: `main` at `aa56a956`. After: `codex/382-apply-progress`.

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

Verified that the bar clears after success and a failed command, remains visible
through Settings navigation, fits at the minimum window size, and honors both
system reduced motion and the in-app animation setting. Protocol and lifecycle
tests separately exercise real Python pipes, diagnostics, large stdout, malformed
events, overlapping requests, timeout, cancellation, and a fake-install
apply/restore round trip. The captures demonstrate UI states rather than native
Windows/Linux file operations.
