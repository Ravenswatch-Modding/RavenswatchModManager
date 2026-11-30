# Always-visible Library config buttons

Before: `main` at `60b2cb754a5e67f41ab7256eda212e0f9c13fb09`.
After: the CSS change in this branch.

Both list screenshots use the built-in Library preview at 1280 × 960, with
the same sample mods, expanded sidebar, English locale, dark appearance, and
Load order sort. No row is hovered or focused.

- `before.jpg`: config buttons are hidden with the other row actions.
- `after.jpg`: configurable mods show their config buttons at rest.
- `config-open.jpg`: clicking Expanded Talents' config button opens its settings.

Also checked the 960 × 800 layout, hover reveal, and keyboard focus reveal for
the other actions. Mods without editable settings still have no config button.
The preview uses in-memory fixtures; native game integration was not exercised.
