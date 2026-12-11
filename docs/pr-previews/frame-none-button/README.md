# Frame hero "none" button preview

Before: `feat/additive-heroes` at `a1df15c8`. After: `feat/additive-heroes.frame-gaps` at `967c7d89`.

Captured with `rsmm editor --tab hero` at a 1280 × 800 viewport, saved at 800 × 500. Both load the same local mod, a frame hero with `[content.frame.abilities] power = "none"`, and open Buttons, then the Power tab.

- `before.jpg`: clicking Power throws `Cannot use 'in' operator to search for 'combo' in none`, so the card stays on Attack.
- `after.jpg`: the Power tab opens and says the button is set to "none" and does nothing.
