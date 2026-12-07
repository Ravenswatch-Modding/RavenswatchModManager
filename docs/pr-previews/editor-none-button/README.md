# Hero editor "none" button tab preview

Before: `feat/additive-heroes` at `41f183d2`. After: `feat/additive-heroes.editor-buttons`.

Captured with `rsmm editor --tab hero` at a 1280 × 800 viewport, cropped to the top and saved 1000 px wide. Both load the same local mod, a frame hero with a written Power and `[content.frame.abilities] dash = "none"`, and open Buttons, then the Power tab.

- `before.jpg`: the Dash tab is styled like a written button, and the Buttons count says 2.
- `after.jpg`: the Dash tab is styled off, with the title `Set to "none": the button does nothing`, and the Buttons count says 1.
