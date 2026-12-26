# Website wordmark previews

Before: `597475ecd1ac95107fb141e2452d3c382c4316c1` from `main`.
After: `33c3f7dcf99c1ed32998382d5393282efb5ad22a`.

Captured with Playwright against the local `/support` page after fonts loaded,
using the same signed-out state and page content. The desktop viewport is
1868 × 955; the mobile viewport is 390 × 844. Both use full-page captures.

| Before | After | Shows |
| --- | --- | --- |
| [Desktop](before-desktop.png) | [Desktop](after-desktop.png) | Shared header and footer titles change from UnifrakturCook to the same Alegreya 800 style as “Running costs.” |
| [Mobile](before-mobile.png) | [Mobile](after-mobile.png) | Footer title at phone width; the header retains its existing logo-only treatment. |

Checked widths of 320, 390, 768, 1024, and 1868 pixels. Both wordmarks match
the page heading's computed font family and weight, no blackletter font face
is loaded, and no horizontal overflow or browser runtime errors were found.
