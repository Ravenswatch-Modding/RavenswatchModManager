<!-- AI agent? Read https://docs.rsmm.me/guides/agent-quick-start/ first.
A mod never needs a PR here: open an issue instead. -->

<!-- Every PR that impacts UX, including a draft, MUST begin with before/after
screenshots, before "What and why". Follow AGENTS.md. Embed actual images that
render on GitHub and replace the placeholders before opening the PR.
For PRs with no UX impact, remove this section. -->

## Before / after

| Before | After |
| --- | --- |
| <!-- Embed screenshot from the base branch. --> | <!-- Embed screenshot from the proposed changes. --> |

## What and why

<!-- Follow https://docs.rsmm.me/contributing/writing-style/.
Describe the problem, the resulting behavior, and why it matters to someone
who has not seen the conversation. Link the issue if there is one. -->

## How I tested it

<!-- Commands you actually ran and their results. For in-game changes, say what
was observed and by whom. Identify anything untested. -->

- [ ] Title and description follow the writing style guide; claims match the evidence
- [ ] `ruff check .` and `pnpm test:python:fast` pass
- [ ] `rsmm symbols gen` run if `data/symbols.json` changed
- [ ] No game files, no hardcoded engine addresses, nothing that unlocks paid content
- [ ] Adds `R.*` surface or a manifest op? Name the mod that consumes it
- [ ] Removes or changes an `R.*` path, event, manifest key, loader flag or json_bridge command? Add the `breaking` label and an entry in `data/changelog_pending.json`
