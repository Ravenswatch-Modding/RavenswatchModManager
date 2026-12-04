# Legal pages preview

Before screenshots: `main` at `28d82fd381743f57e9c79409bc7c2ac1a21745da`.
After screenshots: the working tree of `fix/privacy-legal` that this PR commits.

Both sets were captured from the same local `next dev` server (`apps/www`, `NEXT_PUBLIC_API_URL=https://api.rsmm.me`) in the same browser window at the same viewport, signed out. The before set was taken with this branch's changes stashed.

- `privacy-before.jpeg` / `privacy-after.jpeg`: the privacy policy, moved from a boxed card into the registry detail layout (tab row, reading column, contact card with an "On this page" list).
- `legal-before.jpeg` / `legal-after.jpeg`: the legal notice in the same layout, with the reworded liability section.
- `terms-before.jpeg` / `terms-after.jpeg`: `/terms` did not exist before (404); after, the new Terms of Service.
- `signup-before.jpeg` / `signup-after.jpeg`: the sign-up form, with the new Terms and Privacy Policy notice below it.

The sign-in provider buttons are missing from both sign-up screenshots because the production API refuses CORS from `localhost:3123`; this affects before and after equally. The page width at which the side card moves above the text was not checked.
