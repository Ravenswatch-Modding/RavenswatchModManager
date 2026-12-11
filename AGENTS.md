# Agent instructions

**Read [Agent quick start](apps/docs/src/content/docs/guides/agent-quick-start.md) first, every time** (also at https://docs.rsmm.me/guides/agent-quick-start/), unless it sent you here. It says which of the project's files your task needs. The rest of this file is for developing RSMM and reviewing its pull requests. If you are building a mod, it isn't for you.

## Writing contributions

Read and apply the shared [Writing style](apps/docs/src/content/docs/contributing/writing-style.md)
guide when writing contribution content, including mod descriptions, in-game text,
issues, PR titles and descriptions, documentation, and release notes. Review the
finished text against its checklist before sharing it. The guide also lives in
the published docs and the mod-authoring feed for agents working outside a clone.

## Build generic surfaces

When a change starts from one mod's need, build the capability any mod could use. Keep that mod's names and cases out of RSMM, and let the mod adapt to the new surface. [When RSMM is missing something](apps/docs/src/content/docs/guides/agent-instructions.md#when-rsmm-is-missing-something) gives the mod author's side.

## Pull requests that impact UX

Every PR that impacts user experience, including a draft PR, **MUST include before and after screenshots at the top of its description**, before the summary, rationale, or testing notes. This applies to visual changes, user-facing copy, interactions, and user flows.

- Capture the **Before** state from the PR's base branch and the **After** state from the proposed changes. Use comparable data, UI states, and viewport sizes so reviewers can see the effect of the change.
- Commit the screenshots on the PR's own branch under `docs/pr-previews/<name>/`, with a short `README.md` naming the base and after commits, the viewport, and what each image shows (see `docs/pr-previews/library-profiles/`). Do not create a separate branch to host them.
- Embed the actual screenshots in the PR description with clear **Before** and **After** labels. The images must render on GitHub; local file paths, placeholders, and text-only descriptions do not satisfy this requirement.
- For interaction or flow changes, show the affected states or steps. A recording may supplement the screenshots but does not replace them.
- Capture and upload the screenshots before opening the PR, including when opening it as a draft. If capture is blocked, report the blocker instead of opening a UX PR without the required images.

PRs with no UX impact do not require screenshots and should omit the screenshot section.

## Milestone pre-release branches

A big milestone can ship through a pre-release branch instead of `main` (Additive heroes: `feat/additive-heroes`, tracked in #587). Nothing on it reaches users until it merges into `main` after an in-game pass, so check the tracking issue and the open PRs before you branch.

- Cut a piece as `<branch>.<piece>` (`feat/additive-heroes.lend-omit`) from the pre-release branch, and open its PR **into that branch**, not `main`. The pre-release branch takes `main` by merge, not rebase, because child PRs target it.
- A PR stacked on another open PR targets that PR's branch. Retarget it once the first merges.
- To avoid overlap, read the tracking issue's assignees and comments, and run `gh pr list --state all --search "<issue number>"`, before you pick a piece. Say in the issue which piece you take.
- The work that changes the milestone's behaviour is checked in game before it merges. Say in the PR what was and wasn't played.

## Preview deployments

A PR gets Vercel previews of the sites it changes (www, api, docs) only when it has the `preview` label. Every push after that redeploys them, and a comment on the PR links each one. Each deployment costs Build CPU, so work locally first:

- Run the sites with `pnpm www:dev`, `pnpm api:dev` and `pnpm docs:dev`. The web editor runs locally at `/editor/` under `pnpm docs:dev`.
- Take UX screenshots with Playwright against the local server, not a preview.

Add the label only for what a local run cannot reproduce: sign-in, OAuth, or cookies shared between `rsmm.me` and `api.rsmm.me`. Add it with `gh pr edit <number> --add-label preview`, and remove it once the preview is no longer needed. A docs preview follows only `apps/docs` and `src/rsmm/cli/editor`. For an engine change the editor needs, run Actions > Deploy > Run workflow (docs, preview). Production deploys after merge, with or without the label; the production web editor downloads its engine from the `editor-bundle` branch, which the Deploy workflow updates after every green main, so an engine change needs no docs deploy.

## Review guidelines

Reviews here look for bugs a player or a maintainer would hit, not style. Biome, ruff, `rsmm lint` and the `ci ok` check already cover formatting, lint and generated-file drift, so leave those to CI. Read [SECURITY.md](SECURITY.md) before reviewing; its "Review focus" section lists the security triggers, and any hit there is P0 or P1.

Flag as P1 when a change:

- Hardcodes an engine address in the loader, the SDK or a mod instead of adding a symbol to `data/symbols.json` and going through `Sym::Name` / `ADDR["Name"]`, or edits `data/symbols.json` without the regenerated artifacts (`rsmm symbols gen`).
- Passes a probed or baked pointer to `R.engine.call` without validating the structure the callee walks. Every in-game loader crash so far was this. Expect `R.engine.call_safe` or an `R.ptr.*` validator in front of the call.
- Lets mod Lua reach engine internals: literal game VAs, `_internal`, `peek`/`poke`, `read_*`/`write_*`, `call_raw` or `engine.resolve` in a mod's `*.lua`. New capability belongs in the SDK (`src/loader/lib/rsmm.lua` and `src/loader/lua/rsmm/`), and each `R.*` submodule owns one concern.
- Ships a mod as a script. Any `*.py` in a mod other than `on_disable.py` is a defect; the capability goes into `rsmm.sdk` and the mod becomes a `manifest.toml`.
- Writes to `<game>/_Save/Profile_*.ob`, or replaces a cooked asset without the `.rsmm.bak` backup and the `.rsmm_state.json` entry that `rsmm restore --all` depends on.
- Adds a data file the frozen CLI needs without adding it to `BUNDLE` in `scripts/build-sidecar.py`.
- Adds a clone path to the `reward` or `melody` kinds. They are override-only on purpose.
- Registers a content kind as `confirmed` in `KIND_CONFIDENCE` without in-game proof, or flips a rating without updating the docs confidence table.

Flag as P2 when a test:

- Mutates a tracked file under `data/`, or runs `cmd_apply` without stubbing `rsmm.engine.find_iyg.main`.
- Uses `monkeypatch.setattr` on `rsmm.engine.paths.MODS_DIR` or `DEFAULT_GAME_DIR`. Use `monkeypatch.setenv("RSMM_MODS_DIR" / "RSMM_GAME_DIR", ...)`.
- Changes an `rsmm.lua` engine-call path without extending `tests/lua/rsmm_spec.lua`.

The core review audit opens a follow-up issue when a covered change merges without an owner's approval. Coverage comes from `.github/CODEOWNERS`, `.github/core-paths.txt` and the contract pins.
