# Optional mod translation checks

Before: `main` at `e46b710b7fec0a47f801e852af0e3dcc451378c1`.
After: implementation at `806e5726d9bca3c8e3a57ad70f3c936f4be23033`.

Both docs sites were built from their respective checkouts and served locally.
Screenshots use the same 1440 × 1100 viewport, light theme, and scroll position
at the top of each page. No game assets or account data were used.

- `cli-before.png` / `cli-after.png`: CLI reference, showing the new optional
  coverage command and the statement that normal lint/publishing allow missing
  languages.
- `agent-before.png` / `agent-after.png`: the starter prompt that modders give
  their agents, now linking the translation workflow and opt-in check.
- `guide-after.png`: new translation guide, including scope and runtime limits.

## Command behavior

A temporary `FrostBlade` mod contained only this manifest:

```toml
[mod]
id = "FrostBlade"
name = "Frost Blade"
version = "1.0.0"
```

On the proposed change, `rsmm lint FrostBlade` exited 0 with no errors/warnings.
`rsmm lint FrostBlade --translations` exited 1 and reported missing
`lang/EN.toml` and `lang/ZH-S.toml`. The tests also exercise a completed pair,
placeholder mismatches, empty entries, settings/overlay labels, default publishing,
and scaffolding without blank runtime overrides or fake registry translations.

These are authoring and documentation checks. No in-game localization was tested.
