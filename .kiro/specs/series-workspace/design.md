# Design: Series workspace (lane B, "The Grimoire")

## Overview

The series workspace is a planning layer on top of the existing production line. It does not render or schedule anything itself:

- **Storage:** the shared `series`, `series_concepts` and `episodes` tables, through `series/store.py`.
- **Writing:** episode scripts go through the existing Batch path. `batch/run.py` writes, renders and schedules rows one at a time. The workspace adds an optional `series` column to batch rows, so the Batch writer applies the series' locked settings, its continuity scenes and its log update.
- **Planning:** the planner is a deterministic learning-path engine over the concept map. The language model writes titles, hooks and briefs on top of it, and the planner always works without a model.

The new code is in:
- `series/`: `writer.py` (briefs and continuity), `log.py` (log from scripts), `planner.py`, `concepts.py` (graph maths) and `cli.py` (jobs);
- `ui/routes_series.py`;
- `frontend/src/pages/Series.tsx` and `components/series/*`.

**Stack (locked).** Python stdlib, plus `common.db`, `llm.providers.get_provider` (JSON output), `llm.tasks.write_script` and `llm.tasks.is_repeat`. Frontend: React + Tailwind, with the concept map drawn as hand-written SVG. No new dependencies.

## Reused pieces

| Need | Existing code | Use |
| --- | --- | --- |
| Write an episode script from a brief | `llm.tasks.write_script` (style templates, art direction, normaliser) | called by Batch's `build_script` with the series brief |
| Many episodes, one at a time, with progress | `batch/run.py`, `/api/batch/run`, the Batch page | the hand-off builds rows and calls the same `batch_run` function |
| Upload times and scheduling | `sheet.upload_times`, `jobs.add_job` in `render_row` (`auto_publish`) | rows set `auto_publish` and `schedule_at` |
| Repeat detection | `llm.tasks.is_repeat(title, case_study, history, 0.6)`, `db.known_topics` | the planner filter |
| Top performers in prompts | `db.top_performers`, `history_block` | the planner prompt includes the series' best episodes |
| Views and likes | `analytics` table, `db.set_stats`, the weekly sync | the episode stats |
| Status of a project | `paths.find(slug, "mp4")`, the `published` table | the episode status |

## Batch integration (the only change outside `series/`)

- **`batch/sheet.py`.** `COLUMNS` gains an optional last column, `series`, with the value `<series_id>:<n>`. `validate_rows` accepts it when the series exists and the episode number is 1..999. On failure it reports the row error "series: unknown series <id>" or "series: use <id>:<number>". Old sheets have no `series` column and are unaffected.
- **`batch/run.build_script(d)`.** When `d.get("series")` is set:
  1. `ctx = series.writer.context(series_id, n)` loads the bible, the episode, the previous episode and the next one.
  2. `d` is overridden with the bible's style, aspect, mood, voice, language and `length - continuity_seconds(ctx)`.
  3. `brief = series.writer.episode_brief(ctx, d["content"])` builds the brief.
  4. `write_script` runs as today.
  5. `series.writer.apply_continuity(script, ctx)` adds the continuity scenes and stamps `script["series"]`.
- **`batch/run.write_row(d)`.** After `write_json`, it calls `series.log.after_write(series_id, n, slug, script)`. That function links `project_id`, sets the status to `written`, and fills the log fields with `log_source = "script"`. If it fails, the error is logged in the batch output (`[batch] series log: <error>`) and does not fail the row, because the script is already safe on disk.

Lane B owns these edits. They are additive: about 15 lines in `sheet.py` and about 10 in `run.py`.

## `series/writer.py`

**`episode_brief(ctx, content) -> str`** builds a compact prompt block, at most 3,500 characters, containing:

- the series name and topic;
- the audience, tone and `hook_format` ("Hook format: …; open with it in the first 3 s");
- the episode number;
- the concepts to teach, with summaries, and the prerequisites already covered ("viewers already know: …");
- the glossary terms to use exactly. Terms not yet defined in an earlier episode are marked "define on first use";
- the planner's brief (`content`);
- any attached data charts: "Use these real numbers and cite them: <title>, <entity>, <last 5 points>, <citation>";
- "Do not repeat these earlier episodes: <titles and hooks of the last 10>".

**`continuity_seconds(ctx)`** estimates the words of the intro, recap, teaser and outro at 2.6 words per second, rounded up. `write_script` is asked for the remaining length, so the whole episode fits the bible's length.

**`apply_continuity(script, ctx) -> dict`** works on a copy and inserts these scenes, each with a headline or bullets visual that `validate_script` may upgrade:

| Scene | Where | Narration |
| --- | --- | --- |
| `intro` (when enabled) | before the hook | the bible intro text. Visual: headline = series name, text = "Episode N" |
| `recap` (episode > 1 and a previous log exists) | after the hook | "Previously: {prev.hook or prev.title}", trimmed to 14 words |
| `teaser` | before the takeaway (the last scene) | "Next time: {next.title}" from the next planned episode, or else from the top `planner.frontier` concept; trimmed to 14 words. Left out when neither exists |
| `outro` (when enabled) | last | the bible outro text |

It also does the following:
- sets `script["series"] = {"id", "episode"}`;
- sets the title to `"{title} #{n}"` when `number_in_title` is on and the title does not already end with `#n`;
- replaces the visual of the first scene with `beat in ("case_study", "concept")` with `assets.chart_visual(record)` for each attached data record (`episode.assets` with `kind == "data"`), and sets `scene.asset`;
- appends those records to `script.assets`.

It returns the script, with `recap` and `teaser` recorded for the log.

## `series/log.py`

**`extract(script, bible, concepts) -> dict`** is deterministic and unit tested:

- **hook:** the narration of the first scene whose beat is not intro or recap, clipped to 300 characters.
- **key_terms:** the glossary terms found in the narration (case-insensitive, whole words), in order of appearance, plus up to 4 repeated capitalised phrases (2 to 4 words, used at least twice, not at the start of a sentence). At most 12 terms.
- **concepts:** the episode's planned concepts, plus every concept whose label tokens (minus stopwords) all appear in the narration.
- **topics:** the headings of concept and case-study visuals, up to 5. When there are none, the first clause of each of those scenes.

**`after_write(series_id, n, slug, script)`** updates the episode. **`sync(series_id)`** runs on every `GET /api/series/{id}/episodes`:

- for each linked episode, it re-runs `extract` when `script.json`'s mtime is newer than the episode's `updated_at`, but only when `log_source != "manual"`. A hand-edited log is never overwritten;
- it derives the status: published if there is a `published` row, rendered if `paths.find(slug, "mp4")` finds a file, otherwise written;
- it reads views and likes from `analytics`.

A missing `script.json` (the project folder was moved) leaves the log as it is and adds `"missing": true` to the response row.

**Auto-linking.** `sync` also links unlinked scripts whose `series` stamp names this series. This covers scripts written by the editor or by hand.

## `series/concepts.py` and the planner

**`concepts.py`:**
- `layers(concepts) -> list[list[id]]` uses Kahn's algorithm, which is also the cycle check that `store.set_concepts` calls. On a cycle it raises `ValueError("concept map has a cycle: a -> b -> a")`.
- `status(concepts, covered) -> {id: covered | ready | locked}`.
- `frontier(concepts, covered) -> [ids]` lists the ready concepts in layer order, then by position.

**`planner.plan(series_id, count, provider=None, use_llm=True) -> list[Proposal]`:**

1. It builds the state:
   - `covered`: the concepts of every episode not in `planned` status, plus planned episodes the creator has accepted, which count as covered for ordering;
   - `gaps`: the frontier, plus glossary terms that no episode's `key_terms` include;
   - `history`: titles, briefs and hooks of every episode, plus `db.known_topics()`.
2. It simulates coverage forward, so proposal k may teach a concept unlocked by proposals before it, and builds an ordered `slots` list of up to `count` concept groups (1–2 concepts each, from the frontier).
3. If the LLM is used, it makes one `generate_json` call with the schema `{episodes: [{title ≤ 80, hook ≤ 160, brief ≤ 600, concepts: [id], key_terms: [str], why_now ≤ 160}]}`. The prompt contains the bible, `history_block` over the series' top performers, the slots, the gaps and the "never repeat" list.
4. It filters the result:
   - concepts must be unknown-free and must be ready at that position in the simulation;
   - `is_repeat(title, brief[:80], history)` must be false;
   - duplicates within the batch are dropped.
5. It fills the missing slots deterministically: title "{concept label}: explained", hook "Why does {label} matter?", a brief from the concept summary and prerequisites, and why_now "next on the learning path".
6. Each proposal is `{id: "p<k>", title, hook, brief, concepts, key_terms, why_now, source: "llm" | "path"}`.

**`suggest_concepts(series_id, provider=None)`** makes one `generate_json` call: `{concepts: [{id kebab ≤ 40, label ≤ 60, summary ≤ 200, prereqs: [id]}] ≤ 30}`. It normalises ids, drops prerequisites that point to unknown ids, and breaks cycles by dropping the edge that closes them. The result is only a proposal.

**Jobs.**
- `python -m series.cli plan <id> --count N [--no-llm]` writes `data/series/<id>/proposals.json`.
- `python -m series.cli suggest-concepts <id>` writes `data/series/<id>/concepts.suggested.json`.

`data/` is gitignored. Both files are overwritten on each run. The API reads them back.

## API (`ui/routes_series.py`, prefix `/api/series`)

| Method and path | Body | Result |
| --- | --- | --- |
| `GET /api/series` | — | `list_series()` |
| `POST /api/series` | `{name, topic?, bible?}` | the series (201) |
| `GET /api/series/{id}` | — | series + concepts + `status` per concept + `next` (frontier and gaps) |
| `PUT /api/series/{id}` | `{name?, topic?, bible?}` | the series |
| `PUT /api/series/{id}/concepts` | `{concepts: [...]}` | the concepts (400 on a cycle) |
| `POST /api/series/{id}/concepts/suggest` | — | job |
| `GET /api/series/{id}/concepts/suggested` | — | the proposal, or 404 |
| `GET /api/series/{id}/episodes` | — | `sync` + `list_episodes`, with stats merged in |
| `PUT /api/series/{id}/episodes/{n}` | `{title?, brief?, hook?, concepts?, key_terms?, topics?, stats?: {views?, likes?, avg_view_pct?, notes?}, assets?}` | the episode. Any log field sets `log_source = manual`; views and likes go to `db.set_stats` |
| `POST /api/series/{id}/episodes/{n}/link` | `{slug}` | links an existing project (400 if it is linked elsewhere, 404 if there is no `script.json`) |
| `POST /api/series/{id}/plan` | `{count: 1..10, use_llm?: bool}` | job |
| `GET /api/series/{id}/proposals` | — | the proposals, or 404 |
| `POST /api/series/{id}/proposals/accept` | `{ids: ["p1", ...]}` | the episodes created, numbered in proposal order |
| `POST /api/series/{id}/episodes/discard` | `{numbers: [..]}` | count (planned episodes only) |
| `POST /api/series/{id}/episodes/{n}/data` | `{source, indicator_id, entity}` | calls `vault.data_fetch` and appends the record to `episode.assets` |
| `POST /api/series/{id}/handoff` | `{numbers: [..], mode: scripts \| render \| schedule, start?, interval?, platforms?}` | the batch job |

**Hand-off** builds one raw row per episode:

```python
{
    "input_mode": "idea",
    "title": ep.title,
    "content": ep.brief or ep.title,
    "style": bible.style,
    "aspect_ratio": bible.aspect_ratio,
    "music_mood": bible.music_mood,
    "voice": bible.voice,
    "language": bible.language,
    "length": bible.length_sec,
    "platforms": platforms or bible.platforms,
    "auto_publish": mode == "schedule",
    "schedule_at": "",
    "series": f"{id}:{n}",
}
```

It then calls `ui.server.batch_run({"mode": "scripts" if mode == "scripts" else "render", "raw": rows, "start", "interval"})`, imported lazily, so the rows get the same validation, upload-time maths and job as a spreadsheet. Episodes that are not `planned` (already written) are refused with a 400 listing their numbers, unless `mode` is `render` or `schedule`. For those modes, already-written episodes are skipped, and the response tells the creator to use the Operating Table to render them.

**Validation.**
- `id` must match `^[a-z0-9-]{1,60}$` (400).
- `n` is an int from 1 to 999 (400).
- Bodies are checked by the store limits (400 with the field name).
- `count` 1..10, `numbers` ≤ 20 items, `mode` from the enum, and `interval` from `sheet.INTERVALS` (400).
- The `start` ISO time is checked by `batch_run`.
- `stats.views` and `likes` are ints 0..10^10, `avg_view_pct` is 0..100, and `notes` ≤ 500 characters.

## Error handling

| Operation | Failure | Recoverable | Caller gets | Log |
| --- | --- | --- | --- | --- |
| Any store call | unknown series or episode | yes | 404 | none |
| Store write | invalid field, cycle, duplicate link | yes | 400 with the message | none |
| Store | DB locked | yes | 503 (existing hint) | console |
| Plan or suggest job | `LLMError` (Groq quota, network) | yes | job ok; proposals filled by the path, with `source: "path"` and a note in the job log | job log INFO |
| Plan job | a series with no concepts | yes | job ok; proposals from the topic alone (LLM), or one generic proposal, plus the hint "add concepts for a learning path" | job log |
| Accept | the proposals file is missing or older than the last episode change | yes | 409 "plan again: the series changed since this plan" | none |
| Hand-off | batch validation fails (bad style in an old bible) | yes | 400 with the batch row errors | none |
| Batch `build_script` with a series | the series was deleted mid-batch | yes (per row) | that row FAILS with "series: unknown series", and the batch continues | batch log |
| `after_write` | DB error | yes | the row still succeeds; `[batch] series log: …` | batch log WARNING |
| `data_fetch` | the source is down | yes | 502 "could not reach <source>" | WARNING |
| `sync` | `script.json` missing or corrupt | yes | the row is flagged `missing: true`, the log is unchanged | none |

## Frontend (`pages/Series.tsx`, `components/series/*`)

- **Index view** (`#/series`): series cards (name, topic, episode count, last episode, style chip) and "Start a series", the one pumpkin primary.
- **Series view** (`#/series/<id>`, using the hooks `sub` route segment), with tabs:
  1. **Bible:** a form over the bible fields. The style uses the Laboratory style list from `/api/options`. The glossary is an editable table.
  2. **Concept map:** an SVG with layered columns (from `layers`), nodes coloured by status (volt = covered, candle = ready, muted = locked) and arrows for prerequisites, plus a list view with the same data. "Suggest a map" runs a job and shows the result for review. Accept replaces the map.
  3. **Episodes:** the log table (number, title, status badge, hook, key terms, views and likes, a "synced" or "manual" chip), an inline stats editor, "Link project", and "Make from my assets", which is wired in Wave 2.
  4. **Plan next:** count stepper, "Plan" (a job; progress in the Drawer), proposal cards with why-now, concepts and key terms, and Accept or Discard on each. The selected planned episodes get the hand-off bar: "Write scripts", "Write and render", or "Write, render and schedule" (start and interval inputs, the same as Batch).

Copy fits the theme: "Bind to the Grimoire", "The next incantation". Labels stay plain enough to understand, per PRODUCT.md. Effects follow the Haunt rules, and the SVG map does not animate under reduced motion.

## Edge cases

- **Episode 1:** no recap. No next planned episode and an empty frontier: no teaser.
- **Changed bible style:** episodes already written keep their style. Only new rows use the new one.
- **Discarding planned episodes 3–4 of 5:** episode 5 becomes 3. Written episodes keep their numbers.
- **Batch rows with series stamps out of order** (episode 5 written before 4): the recap uses episode 4's planned title and brief hook. Continuity is best effort and says so in the job log.
- **A creator hand-edits a script after it was written:** `sync` refreshes the log unless the log was edited manually.
- **Glossary with non-ASCII terms:** term matching uses casefold and `\b` boundaries on Unicode words.

## Testing

- **Unit** (`tests/test_series.py`):
  - `layers`, `status`, `frontier` and the cycle message;
  - `extract` on a fixture script;
  - `apply_continuity` order and word limits, including the episode 1 and no-next cases;
  - `continuity_seconds`;
  - the planner with `use_llm=False`, and with a stub provider returning a repeat and an unready concept (both filtered out);
  - `episode_brief` length cap;
  - hand-off row building;
  - the `sheet.validate_rows` series column;
  - `build_script` with the series context and `write_script` monkeypatched.
- **API:** `TestClient` flows (create, bible, concepts, plan job file, accept, hand-off) with the job manager stubbed, so no subprocess runs.
- **Integration, Wave 2 E:** a real Groq-written episode through the hand-off, rendered once.
