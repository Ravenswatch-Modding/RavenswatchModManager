# Library settings and local ZIP installation

Before: `main` at `60b2cb754a5e67f41ab7256eda212e0f9c13fb09`.
After: the config visibility, view removal, and local ZIP import changes in this branch.

Both list screenshots use the built-in Library preview at 1280 × 960, with
the same sample mods, expanded sidebar, English locale, dark appearance, and
Load order sort. No row is hovered or focused.

- `before.jpg`: config buttons are hidden with the other row actions, and the
  toolbar offers List and Config views.
- `after.jpg`: configurable mods show their config buttons at rest, and
  **Install from ZIP** replaces the view toggle as a secondary action.
- `config-open.jpg`: clicking Expanded Talents' config button opens its settings.
- `empty.jpg`: Install from ZIP stays aligned to the far right for an empty profile.

Also checked the 960 × 800 layout, hover reveal, and keyboard focus reveal for
the other actions. Mods without editable settings still have no config button.
Old `?view=config` links show the normal list. Per-mod dialogs retain saving,
keeping edits when closing, and discarding changes.

The preview uses in-memory fixtures. Local ZIP selection requires the native
app; the browser shows a message explaining this. Automated tests cover
cancellation, profile selection, refresh races, successful imports, rejected
archives, and preserving existing files. Native Windows/Linux picker operation
and game integration were not exercised.
