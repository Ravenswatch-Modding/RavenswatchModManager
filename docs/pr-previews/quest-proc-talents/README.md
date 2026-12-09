# Quest and proc talents preview

Before: `feat/additive-heroes` at `b7ca60c1`. After: this branch.

Captured with Chrome DevTools against `rsmm editor --tab hero`, both sides reading the same small test mod (`Nyx`, one power button). The after side's mod also sets the new keys. Viewport 1280 wide; full-page shots, so their heights differ, and the after shot draws at a larger device scale.

- `talents-before.png`: the Talents section. A talent card offers icon, starter, show_counter, unlock_rank, add_stats and actions, and nothing that counts or procs.
- `talents-after.png`: the same section with two talents. `Power Hunger` has a `quest` (count, by, times, and a reward with its add_stats). `Power Echo` has a `proc` (on, by, cooldown, hits).
