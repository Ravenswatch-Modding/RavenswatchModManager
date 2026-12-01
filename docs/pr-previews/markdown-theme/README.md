# Website Markdown theme

Before: `main` at `7f5c1815`. After: the shared prose styling in this PR.

Both pairs use the same public Carmilla Rework description and a 1440 × 1000 viewport. A temporary local route mounted the actual `ListingDescription` client fallback and `MDEditor` components. Before captures use the unchanged base stylesheet. The temporary route is not included in the application.

| Surface | Before | After |
| --- | --- | --- |
| Client description | ![Before: client description](before-description.png) | ![After: client description](after-description.png) |
| Editor preview | ![Before: editor preview](before-editor.png) | ![After: editor preview](after-editor.png) |

Browser checks covered server-rendered prose, client-rendered prose, the editor preview, and the standalone preview used for release notes and guides. Appending the vendor stylesheet after the site stylesheet preserved the site fonts, colors, transparent background, bullets, and numbering. Mobile checks used a 390 × 844 viewport.
