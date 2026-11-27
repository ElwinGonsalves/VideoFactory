# Requirements: Series workspace (lane B, "The Grimoire")

## Summary

A creator runs a Shorts series, for example "Game Theory in 60", and keeps its context in one place:

- a **series bible**: audience, tone, hook format, a locked style, a recurring intro and outro, and a glossary;
- an **episode log** that fills itself in from each script, with optional manual stats;
- a **concept map** of prerequisites, so the episodes follow a learning path;
- a **planner** that proposes the next episodes without repeats and fills gaps;
- **continuity**: episode numbers, a "previously" recap and a next-episode teaser.

Planned episodes go to the existing Batch and Schedule machinery, which writes, renders and schedules them.

## Functional requirements

**R1 Series.** The creator can:
- create a series with a name and a topic;
- list all series, with episode counts;
- open a series;
- rename it, or edit its topic.

The data uses the shared `series` table and `series/store.py` from shared-data-model.

**R2 Bible.** The creator can edit every bible field: audience, tone, hook format, locked style, aspect ratio, length (15–60 s), voice, music mood, language, intro, outro, glossary, platforms and notes.
- The locked style, aspect, voice, mood and length are applied to every episode the series writes.
- The intro and outro texts, when enabled, become spoken scenes at the start and end of each episode.

**R3 Glossary.** Glossary terms are used in three places:
- they are passed to the script writer as "use these exact terms; define a term the first time the series uses it";
- they are matched in scripts to fill each episode's key terms;
- the planner shows terms that no episode has defined yet as gaps.

**R4 Concept map.** Each concept has an id, a label, a summary and a list of prerequisite concepts. The creator can:
- add, edit and remove concepts and their prerequisite links;
- ask the language model to suggest a starter map from the topic and bible. The suggestion is a proposal, and the creator accepts it before it is saved.

Cycles are rejected, with the cycle named. The map shows layers in prerequisite order. Each concept shows its status:
- **covered:** an episode teaches it;
- **ready:** all its prerequisites are covered;
- **locked:** at least one prerequisite is not covered.

**R5 Episode log.**
- Each episode has a number, title, status (planned, written, rendered or published), linked project, brief, hook, concepts, topics, key terms, recap, teaser and stats.
- When an episode's script exists (written by the series, by Batch or by the editor, linked through the `series` stamp or by hand), the log fills itself in from the script: the hook, the key terms (glossary terms found, plus the script's emphasised terms), the topics and the concepts.
- Status follows the project: written, then rendered (an MP4 exists), then published (a `published` row exists).

**R6 Manual stats.**
- The creator can enter views, likes, average view percentage and notes for an episode.
- Views and likes are stored in the existing `analytics` table. When the weekly analytics sync has data, it is shown and marked "synced".

**R7 Next-episode planner.** The creator asks for N episodes, from 1 to 10. The planner proposes episodes that:
- teach "ready" concepts first, following the learning path;
- avoid repeats: no title, topic or concept the series already covered, using the existing `is_repeat` similarity check (threshold 0.6) plus concept ids;
- fill gaps: ready concepts that were skipped, and glossary terms never defined;
- follow the bible's hook format.

Each proposal has a title, a hook, a brief, the concepts it teaches, the key terms it introduces, and a "why now" reason. The creator accepts or discards each one. Accepted proposals become planned episodes with the next numbers.

Without a language model, the planner still works: it orders the ready concepts by the learning path and writes template briefs.

**R8 Continuity.** When an episode's script is written:
- its number is fixed (series order);
- a "previously" recap line (at most 14 words, from the previous episode's log) is added after the hook, except in episode 1;
- a teaser line (at most 14 words, naming the next planned episode, or else the top planner candidate) is added before the outro;
- the intro and outro from the bible are added;
- the script is stamped `series: {id, episode}`;
- the title gets a " #N" suffix while the bible's `number_in_title` is true, which is the default.

The recap and teaser used are saved in the episode log.

**R9 Hand-off to Batch and Schedule.** The creator selects planned episodes and chooses one of:
- "Write scripts";
- "Write and render";
- "Write, render and schedule", with a first upload time, an interval and the platforms.

This submits one existing batch job, with rows built from the episodes, and the existing Batch progress, Operating Table and Witching Hour (Schedule) show it. The rows carry the series stamp, so continuity is applied and the log is filled when each script is written.

**R10 Use public data.** In an episode, the creator can attach a real-number chart from the vault (`vault.data_search` and `data_fetch`). Its chart scene and citation go into the episode's brief, so the script uses those numbers, and the shared `apply_credits` credits the source.

**R11 Make from my assets.** From an episode, the creator can open the Stitching Room (lane A) with a new editor project. The project is pre-filled with the series' style, aspect and length, and the episode's title and brief. When it is built, it is linked to the episode. This is wired in Wave 2 E.

## Non-functional requirements

- **Store limits.** Every write goes through `series/store.py`, which validates the limits from shared-data-model.
- **Job size.** Planner and suggestion LLM calls run as jobs of kind `llm`, so the UI never blocks for longer than one request. Each job makes at most 2 LLM calls.
- **No new dependencies.** The concept map is drawn as SVG with no graph library. It shows up to 60 concepts; beyond that it falls back to a list.
- **Accessibility.** The concept map has a list view with the same information, keyboard-operable, and it is the default on narrow screens.

## Acceptance criteria

1. Creating "Game Theory in 60" with a bible (style `concept_explainer`, 9:16, 50 s, an intro "Game Theory in 60", and 5 glossary terms) round-trips through `GET /api/series/game-theory-in-60`.
2. A concept map with `nash-equilibrium` requiring `payoff-matrix` saves. Adding `payoff-matrix` requiring `nash-equilibrium` is rejected with "concept map has a cycle".
3. With episodes 1–2 covering `payoff-matrix` and `dominant-strategy`, the planner run with `--no-llm` for 3 episodes proposes only concepts whose prerequisites are covered, and none of the covered ones. A proposal whose title repeats episode 1 is filtered out (tested with a stub provider that returns a repeat).
4. An episode script written through the series writer has `series: {id, episode: 3}`, an intro scene, a recap scene that mentions episode 2's topic, a teaser scene, and the outro, in that order. Its narration stays under the bible's length when spoken (checked by the estimate of 2.6 words per second).
5. After that script is written, `GET /api/series/<id>/episodes` shows episode 3 as `written`, with its hook and the glossary terms found as `key_terms`, and `log_source: script`.
6. Manual stats of 1200 views and 80 likes appear on the episode, and the same values are in `analytics`.
7. "Write scripts" for planned episodes 3–5 starts one batch job. Its rows carry `series = <id>:<n>`, and the Batch page shows its progress. "Write, render and schedule" creates upload jobs at the chosen interval through the existing batch path.
8. An OWID or World Bank chart attached to episode 4 appears in its brief with the citation. The rendered episode's description includes the credit.
9. The browser test covers create series, edit bible, add concepts, plan 2 episodes, accept 1, and hand off "Write scripts", with effects on and with effects off.

## Out of scope

- Analytics fetched from platform APIs beyond the existing weekly yt-dlp sync.
- Several people working on one series, and sharing series between machines.
- Automatic renumbering of published episodes.
- Retention curves. Average view percentage is entered by hand.

## Assumptions

- Series are stored in `data/projects.db`, which is gitignored, so a series is local to this machine, the same as Library data.
- "Episode numbers" are series-order numbers, not platform playlist positions.
- An episode is linked to at most one project, and a project to at most one episode.
