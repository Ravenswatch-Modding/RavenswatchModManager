# Loader breaking-change warning preview

Before screenshots: `feat/breaking-change-notices.update-warning` at `90acf02b`.
After screenshots: `feat/breaking-change-notices.desktop` at `e43bc7c2`.

Captured in the browser Library preview (`/?preview=library`) at 1568 × 751. For both states the preview's `update-loader` command answered with the same local stub, which was never committed: a check reports loader v69 with v70 available and two breaking items (`R.events.on` with a load error, replaced by `R.on`, and `run:end` as a no-op, removed), and an install reports v70 installed.

- `settings-before.jpg` / `settings-after.jpg`: Settings > General > Updates after the app's start-up check. Before, the start-up check reports v70 as available. After, it leaves the update uninstalled and lists the breaking changes under the loader row.
- `install-before.jpg` / `install-after.jpg`: the result of clicking **Check for updates**. Before, v70 installs at once. After, the app asks "Install this loader update?" and shows the list first.

The screenshots show the browser UI only. No loader was downloaded or planted.
