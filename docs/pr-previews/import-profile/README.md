# Import profile preview

Before: `main` at `a76e6fa7d1eefa8f703597799a513a57358c1646`.
After: `5621a741e58b58b4a74ee87533e4f303581efd6e`.

Captured in Google Chrome at 1440 × 1000, in English, using the Library browser
preview (`/?preview=library`) and its sample mods. The sample installs were
slowed to half a second each so the progress state could be captured.

- `picker-before.png`: the profile picker offers New profile only.
- `picker-after.png`: the picker also offers Import profile.
- `review-after.png`: the code exported from **Nightmare runs**, pasted, with its
  mods listed before anything is downloaded.
- `progress-after.png`: the import while mods are downloading.
- `imported-after.png`: the new profile. **Hyper Aggro** is off, as in the original.
- `missing-after.png`: a code with two mods that could not be downloaded.

The captures show the browser UI with sample data. Importing was also checked in a
release build of the app, against the live store; see the pull request.
