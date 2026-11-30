# Library configuration through per-mod dialogs

Before: `main` at `60b2cb754a5e67f41ab7256eda212e0f9c13fb09`.
After: the config visibility and view removal changes in this branch.

Both list screenshots use the built-in Library preview at 1280 × 960, with
the same sample mods, expanded sidebar, English locale, dark appearance, and
Load order sort. No row is hovered or focused.

- `before.jpg`: config buttons are hidden with the other row actions, and the
  toolbar offers List and Config views.
- `after.jpg`: configurable mods show their config buttons at rest, and the
  toolbar no longer has a view toggle.
- `config-open.jpg`: clicking Expanded Talents' config button opens its settings.

Also checked the 960 × 800 layout, hover reveal, and keyboard focus reveal for
the other actions. Mods without editable settings still have no config button.
Old `?view=config` links show the normal list. Per-mod dialogs retain saving,
keeping edits when closing, and discarding changes.
The preview uses in-memory fixtures; native game integration was not exercised.
