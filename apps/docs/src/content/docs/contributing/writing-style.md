---
title: Writing style
description: Shared writing standards for mod descriptions, pull requests, documentation, and release notes, whether written by people or AI agents.
---

Write so a player can decide whether to install a mod, a contributor can follow
instructions, and a maintainer can review a change. These standards apply to
people and AI agents writing mod listings, READMEs, in-game text, issues, pull
requests, documentation, and release notes.

Before drafting, identify the reader, purpose, and format from the request and
existing context. Ask a focused question only when missing information would
change the content. State assumptions that affect a claim or recommendation.

## Principles

- **Lead with the point.** Say what changes, why it matters, or what the reader
  needs to do. Put background after that. Write for someone who has not seen
  the conversation that produced the work.
- **Use plain, concrete language.** Prefer familiar words and active verbs.
  Name the behavior instead of saying "improved," "enhanced," or "various
  fixes." Explain an unfamiliar acronym on first use; preserve exact game
  names, commands, API names, and identifiers.
- **Sound like a knowledgeable colleague.** Be professional, conversational,
  and measured. Avoid sales claims, dramatic capitals, and filler. Use precise
  warnings when they matter: a breaking change needs its impact and migration
  steps, not a softer label.
- **Support claims with evidence.** Link to the relevant code, issue, test
  result, or playtest notes. Distinguish intended behavior, automated checks,
  and observations in game. Say who observed the behavior and which version
  was tested when known. State what remains untested; never invent proof.
- **Keep it concise and complete.** Give each paragraph one point. Use short
  sentences for instructions and longer ones when context needs them. Remove
  repetition without cutting prerequisites, limitations, or next steps.
- **Make it useful later.** Use versions or dates when timing matters. Replace
  "just fixed," "recently," and "new discovery" with the lasting fact. Keep
  investigation history in work notes; write the final description around the
  result.
- **Format for reading.** Use sentence case for headings, short paragraphs,
  and a shallow hierarchy. Use numbered lists for steps, bullets for parallel
  points, and tables for comparisons. Use bold, italics, and status emoji
  sparingly; never rely on an emoji alone to convey status. Use one space
  between sentences, an Oxford comma, and consistent spelling. Match the
  language and terminology of the surrounding content.

## Mod descriptions and in-game text

Start with what the player experiences. Explain the changed mechanic, when it
applies, and any settings or actions the player needs. Include relevant
requirements, known conflicts, multiplayer scope, and limitations. Use the
actual shipped values and defaults. Do not call a mod "balanced," "safe," or
"multiplayer compatible" without evidence for that claim.

Keep tooltips and setting labels brief. State the effect and conditions using
the game's terms. Put installation details and implementation background in the
README or listing. Flavor text can add character, but the mechanical effect
must still be clear.

For illustration, if a mod changes a cooldown from 12 to 10 seconds:

| Vague | Specific |
| --- | --- |
| Improves the ability for a smoother experience. | Reduces the ability's cooldown from 12 to 10 seconds. |
| Fully tested and ready for everyone. | Automated checks passed. In-game and multiplayer behavior have not been tested. |

These are writing examples, not claims about an existing mod. Check the mod's
implementation and test record before using similar wording. Follow the
[mod authoring guide](/guides/modding/) for the build and release workflow.

## Pull requests and issues

Use a title that names the change or problem. In the body, describe the trigger,
the previous behavior, the resulting behavior, and why it matters. Include
implementation details only when they help a reviewer assess the change.
For example, "Preserve the selected mod after refreshing the library" tells a
reviewer more than "Improve library UX."

Follow the repository's PR template. A PR that impacts UX must begin with
rendered **Before** and **After** screenshots, as required by
[AGENTS.md](https://github.com/Ravenswatch-Modding/RavenswatchModManager/blob/main/AGENTS.md#pull-requests-that-impact-ux).
Put the explanation after the screenshots. A PR with no UX impact omits that
section.

Report the checks actually run and their results. Separate automated tests
from in-game observations, and identify anything not verified. Update the
title and description when the scope changes so they describe the final work.
For a bug report, include reproduction steps, expected and actual behavior,
relevant versions, and supporting logs with private information removed.

Writing a clear report does not change where it belongs. Mod authors follow
[When RSMM is missing something](/guides/agent-instructions/#when-rsmm-is-missing-something)
for RSMM bugs and capability requests. Security reports follow
[SECURITY.md](https://github.com/Ravenswatch-Modding/RavenswatchModManager/blob/main/SECURITY.md).

## Documentation and decisions

Explain the goal and prerequisites before the steps, then show how to check
the result. Use descriptive links to the source of a rule or command. Keep
examples consistent with the supported API and label hypothetical values.

For a design or decision, state the problem, constraints, options, chosen
approach, and rationale. Record tradeoffs and unresolved questions. Requirements
should describe the user's need and observable acceptance criteria. If action
is needed, name it and its owner when known; do not invent commitments or
deadlines.

## Release notes

Group changes by what players or contributors need to know. Name the version,
describe observable changes, and call out requirements, breaking changes,
known issues, and migration steps where relevant. Link to details rather than
repeating the PR. A passed build or lint check alone is not evidence that a mod
works in game.

## Before sharing

- [ ] The opening makes the purpose and outcome clear to the intended reader.
- [ ] Names, values, requirements, and examples match the actual contribution.
- [ ] Claims have evidence, and untested behavior is identified.
- [ ] Necessary actions, prerequisites, and limitations are easy to find.
- [ ] Links resolve to the intended sources, and required screenshots render.
- [ ] A final edit removed repetition, vague claims, typos, and needless formatting.
