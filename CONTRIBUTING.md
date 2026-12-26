# Contributing

**AI agent?** Read [Agent quick start](https://docs.rsmm.me/guides/agent-quick-start/) first.

Thanks for helping. Bug reports, mods, docs fixes and reverse-engineering findings
are all welcome.

- **Building a mod?** If it needs something RSMM doesn't have, or you hit a bug, you
  or your AI agent open an issue. The pull request steps below are for people
  developing RSMM itself.
- **Writing:** Follow [Writing style](apps/docs/src/content/docs/contributing/writing-style.md)
  for mod descriptions, PRs, docs, and release notes. It applies to people and AI agents.
- **Set up:** [Development setup](https://docs.rsmm.me/contributing/setup/) covers the
  Python CLI, the desktop app, the website and the loader.
- **How it fits together:** [Architecture](https://docs.rsmm.me/architecture/overview/).
  `CLAUDE.md` is a dense technical brief of the whole repo.
- **While you work:** `pnpm test:python:changed` runs only the Python tests your
  change affects (seconds instead of minutes).
- **Before you open a PR:**
  ```sh
  ruff check .                 # Python lint
  pnpm test:python:fast        # Python tests
  pnpm test:ts                 # TypeScript tests
  lua tests/lua/rsmm_spec.lua  # Lua SDK, if you touched src/loader/lib or src/loader/lua
  ```
  Edited `data/symbols.json`? Run `rsmm symbols gen`. CI runs all of the above, and
  a PR merges into `main` only once its `ci ok` check passes. Nobody pushes to `main`
  directly.
- **Keep PRs small** and say how you tested. In-game changes need a note on what you
  saw in game.

## Ground rules

- **No game files in the repo.** Commit code, manifests and your own assets only.
  Never commit anything extracted from Ravenswatch.
- **Nothing that unlocks paid content.** DLC heroes, outfits and other bought content
  stay behind their ownership check. PRs or mods that open them are closed.
- **Mods ship data, not code.** New capability goes into the SDK; mods consume it
  through a `manifest.toml` and high-level `R.*` calls. `rsmm lint` enforces this.
  A mod author asks for that capability in an issue.
- **Build generic surfaces.** A mod's request becomes an SDK capability any mod can use.
  Keep mod-specific names and cases out of RSMM; the mod adapts.
- **No hardcoded engine addresses.** RSMM developers add a symbol to
  `data/symbols.json` instead.

Be kind, see [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Security issues go through
[SECURITY.md](SECURITY.md), not public issues.
