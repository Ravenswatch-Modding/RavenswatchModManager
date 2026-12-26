# Pause support checkout preview

Before: production rsmm.me/support on 2026-12-08 (`main` at `b557cc2a`), which shows the live Stripe checkout. A local server has no Stripe keys, so it can't show that state.
After: this branch on a local `next dev` server.

Both captured with headless Chrome at 1280 × 900.

- `support-before.png`: the contribution card with the Stripe checkout form.
- `support-after.png`: the same card with the paused notice and no form.
