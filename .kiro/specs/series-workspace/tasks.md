# Tasks: Series workspace (lane B)

- **Branch:** `feat/series-workspace`.
- **Worktree:** `.worktrees/series-workspace`, off `integration` after the shared-data-model foundation.
- **Test server:** port 8782.
- **Renders and browser runs:** one at a time across all lanes.

- [x] 1. `series/concepts.py`: `layers` (Kahn's algorithm, with the cycle message), `status` and `frontier`. Wire the cycle check into `store.set_concepts`. Add the tests. _(R4; AC 2)_
- [ ] 2. `series/log.py`: `extract`, `after_write` and `sync` (mtime refresh, `log_source` guard, status derivation, auto-link by the `series` stamp, the analytics merge). Add the tests. _(R5, R6; AC 5, 6)_
- [ ] 3. `series/writer.py`: `context`, `episode_brief` (with the data-chart block), `continuity_seconds` and `apply_continuity` (intro, recap, teaser, outro, the `#N` title suffix, chart visuals, `script.assets`). Add the tests. _(R2, R3, R8, R10; AC 4)_
- [ ] 4. `series/planner.py`: the forward coverage simulation, the LLM proposal with its filter, the path fallback, and `suggest_concepts`. Add `series/cli.py` with the `plan` and `suggest-concepts` jobs writing to `data/series/<id>/`. Add the tests with a stub provider. _(R4, R7; AC 3)_
- [ ] 5. Batch integration: the `series` column in `sheet.COLUMNS` and `validate_rows`; `build_script` using the series context and continuity; `write_row` calling `after_write` (failures logged, not fatal). Update the existing batch tests. _(R9; AC 7)_
- [ ] 6. `ui/routes_series.py`: every endpoint in design.md, including hand-off through `batch_run`, accept with the stale-plan 409, `data` through `vault.data_fetch`, and stats through `db.set_stats`. Add the `TestClient` tests with the job manager stubbed. _(R1–R10; AC 1, 6, 7, 8)_
- [ ] 7. Frontend:
  - `lib/api-series.ts`;
  - `pages/Series.tsx` (index and series view, with the `sub` route);
  - `components/series/`: BibleForm, GlossaryTable, ConceptMap (SVG plus list view), EpisodeLog, StatsEditor, PlanBoard and HandoffBar.

  Run `npm run build` and `ui_audit` on 8782 (one browser run at a time). _(R1–R9; AC 9)_
- [ ] 8. Docs: ARCHITECTURE (series tables in use, the batch `series` column, continuity), BATCH_SHEETS (the `series` column), and FIRST_VIDEO_GUIDE ("Start a Shorts series"). Then run ruff, pytest and tsc. _(all)_
