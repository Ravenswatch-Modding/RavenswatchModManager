# Modular manifest authoring

Screenshots of the built RSMM docs, using a 1440 × 1100 viewport and dark theme.
Both builds use the repository's locked dependencies and the same MyMod example.

- `before.png`: base `origin/main` at `60b2cb75`, `/reference/mod-authoring/#manifesttoml`.
  The reference shows the single-file manifest and moves directly to version requirements.
- `after.png`: this branch, `/reference/mod-authoring/#split-content-across-files`.
  The new section shows the root include list, a separate item file, and composition rules.

The before image was captured from a separate, unchanged checkout of the base.
The after image was captured from the proposed documentation built locally.

## Review follow-ups

`after.png` was refreshed after adding the CLI v51 requirement and the fragment
validation rules. The docs use the same 1440 × 1100 viewport and dark theme.

`editor-before.png` and `editor-after.png` show the Items editor at 1440 × 1100
with the same temporary mod and a new item named `Shared_Charm`. That identity
already exists in `content/items.toml`, which the mod includes. Both captures
use the actual editor UI and save endpoint, with no mocked responses and no game
install. The missing item catalogue and card artwork reflect that setup.

- Before: unchanged `origin/main` at `291e2f1e`, extracted into a temporary
  directory. Saving succeeds and adds the conflicting inline item.
- After: the proposed branch. Saving reports the existing identity and leaves
  the manifest and fragment unchanged.

The fixture lives outside the repository's mods folder. No game files are used
or changed, and this check does not establish in-game behavior.

## Included hero saves

`abilities-before.png` and `abilities-after.png` show a combined save of a new
item and pending Red ability changes. `RedAbilities` already lives in
`content/hero.toml`. The base is unchanged `origin/main` at `291e2f1e`; the after
capture uses the proposed changes. Both use the same 1440 × 1100 viewport and
temporary mod.

The fixture supplies a synthetic Red catalogue and a successful graph-validation
result because no game install is available. The pending step is synthetic.
The editor UI, save endpoint, manifest lookup, and disk writes run unchanged.
Before, the save adds both the item and another hero block. After, it reports
that the hero is in an included file and leaves the root and fragment unchanged.
The fixture does not test ability compilation or in-game behavior.
