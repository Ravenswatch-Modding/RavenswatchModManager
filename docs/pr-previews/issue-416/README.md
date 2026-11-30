# Native window controls

Before: `main` at `aa56a9568bf6e8c4a39b3c096d33fc1d6bd8382c`.
After: `1e73016def74cf11f712429942a2c400a4ff0eef`, with native main-window decorations enabled.

The branch subsequently incorporated `main` at `60b2cb75`. Its desktop changes
adjust compact-density scroll clearance and the mod-detail sticky navigation;
the captured cozy-density Library and Settings states retain the same layout.

## Captures

The three pairs show Library with its sidebar expanded, Library with its sidebar
collapsed, and Settings → General. Both versions were compiled as real Tauri
windows on the same macOS host, configured at 1200 × 780, with the same Grimoire
appearance, 100% text scale, cozy density, and Library sample data. Captures are
at the display's 2× pixel density. No native window APIs were mocked and no
window chrome was drawn or composited into the images.

The purple control at the top left of the After images is macOS's window-sharing
indicator, displayed by the screenshot tool in place of the usual traffic-light
buttons while capturing. It belongs to the operating system, not RSMM. The
native accessibility tree exposes close, fullscreen/zoom, and minimize controls
before capture starts. Windows and Linux use their own system decorations;
these images are macOS development previews, not Windows/Linux screenshots or
an expansion of RSMM's supported platforms.

## Reproduction setup

- Use separate checkouts for the base commit and proposed branch.
- Install the workspace dependencies with lifecycle scripts disabled.
- Start each desktop Vite server on its own port. For fixtures only, a temporary
  Vite pre-transform removes ` || inTauri()` from the development-only guard in
  `src/lib/browser-preview.ts`. Open `/?preview=library`. The application UI and
  all window APIs remain the actual implementation.
- Use a temporary Tauri config with a separate application identifier, the
  corresponding dev-server URL, a 1200 × 780 main window, an empty external-bin
  list, and `plugins.updater: { pubkey: "" }` for this macOS-only preview. Keep
  `decorations` from each checkout's real config (false before, true after).
  The updater override is needed because the shipping updater configuration is
  intentionally supplied only for Windows and Linux.
- Build in debug mode without the `custom-protocol` feature. On macOS, put the
  compiled executable in a temporary `.app` bundle with the preview identifier
  so native automation can identify its window.
- Dismiss the sample-data CLI health/update notices through their normal UI
  controls before capturing. Capture each whole window in the three states.
  The temporary build/configuration files are not part of the shipped change.

## Validation

Desktop type checking and all 549 tests passed, including regression coverage
for preventing native destruction until sidecars and overlays are cleaned up,
and for ignoring repeated close requests during cleanup. Changed-source Biome
checks and the focused design detector passed. Both native preview builds opened
and rendered the compared states.

Native minimize/zoom/close interaction smoke testing remains unverified: the
macOS automation capture session replaced the normal controls with its sharing
indicator and did not reliably execute the system menu actions. Windows/Linux
smoke testing is still required, including close with live sidecars/overlays,
resize, maximize/restore, title-bar dragging, and window-state restoration.
