# Remove Stripe preview

Before: production rsmm.me/support on 2026-12-08 (`main` at `61829982`), with card checkout paused.
After: this branch on a local `next dev` server, with no `RSMM_FUNDING_SNAPSHOT` set.

Both captured with headless Chrome at 1280 × 900.

- `support-before.png`: the contribution card with the paused notice.
- `support-after.png`: the card says contributions are closed; the meter shows the annual goal.
