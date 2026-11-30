# Contribution writing guide screenshots

Captured on November 30, 2026, at a 1440 × 1080 viewport with dark color scheme
and the default docs layout. Each page is at the top with the navigation scroll
at the top. The screenshots show the actual local Astro docs site.

The before images were captured from unmodified `main` at
`816527d7ec56f21894003811ba9e447343e96865`, before editing this worktree. The after
images use the proposed writing-guide changes with the same browser settings.

| Page | Before | After |
| --- | --- | --- |
| `/guides/agent-quick-start/` | `quick-start-before.png` | `quick-start-after.png` |
| `/guides/agent-instructions/` | `mod-agents-before.png` | `mod-agents-after.png` |
| `/contributing/contributing/` | `contributing-before.png` | `contributing-after.png` |

`writing-style-after.png` shows the new `/contributing/writing-style/` page.
That page did not exist on the base branch.

To reproduce, run `pnpm --filter docs dev --host 127.0.0.1`, open the paths above
at `http://127.0.0.1:4321`, set the viewport and color scheme, wait for the page
to finish loading, and capture the viewport. Use the base commit for the before
images and the PR branch for the after images.
