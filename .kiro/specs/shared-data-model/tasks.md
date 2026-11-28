# Tasks: Shared data model (Wave 0, foundation on `integration`)

Build these tasks in order on `integration`, one commit per task. Wave 1 branches start from the commit after task 8.

**As built:** tasks 1-7 landed in 142136e, task 8 in b8320ad and task 9 in d5ad6b5 (three commits rather than one per task). The checks are in those commit messages.

- [x] 1. `common/assets.py`: add `AssetRecord`, `LICENSES`, `normalize_license`, `license_allowed`, `make_record` (with key scrubbing), `credit_line`, `credits_block`, `apply_credits` and `chart_visual`. Add `tests/test_shared_model.py` covering the licence table and the credits functions. _(R1–R4; AC 1–4)_
- [x] 2. `common/db.py`: append the `series`, `series_concepts` and `episodes` tables and the index to `SCHEMA`. _(R5)_
- [x] 3. `series/__init__.py` and `series/store.py`: add the CRUD functions, `validate_bible`, the concept cycle check and `discard_planned`, with tests. _(R6; AC 5–6)_
- [x] 4. `vault/__init__.py`, `vault/sources.py` and `vault/cache.py`: implement `search`, `fetch`, `data_search` and `data_fetch` (both data functions raise `LookupError("no data sources yet")` until lane C adds them) and `sources_status`. Register the wikimedia, internetarchive and nasa sources through the existing searchers, plus the per-process interval limiter. Add tests with monkeypatched searchers. _(R7; AC 7–8)_
- [x] 5. Change `audio_pipeline/make_voice_and_subs.build_narration` to take `holds`, have `run_pipeline` pass `hold_sec`, and have `pipeline/visuals.validate_script` skip credits scenes. Test both. _(R8–R9; AC 9)_
- [x] 6. Add `assets.used_records(script, media_attribution)`. In `make_video.py`, call `apply_credits` with those records after `fetch_scene_media`, and have `build_meta` append `credits_block` to the description. `smoke_test.py` must still pass. _(R11; AC 12)_
- [x] 7. Add the seams:
  - the routers `ui/routes_{edit,series,vault}.py` with `/ping`, plus `GET /api/vault/search`, included in `server.py`;
  - the settings `vault` defaults and the new env keys, plus the `.env.example` lines (names only);
  - the `.gitignore` lines;
  - the router tests.

  _(R10; AC 10)_
- [x] 8. Frontend seams:
  - PAGES, NAV and the App PAGES map;
  - the placeholder pages `Edit.tsx`, `Series.tsx` and `Assets.tsx`;
  - `lib/types-shared.ts` and `lib/api-{edit,series,vault}.ts`;
  - a basic `components/vault/VaultSearch.tsx` with the fixed props contract;
  - the `nav_check.py` and `ui_audit.py` page lists.

  Check with `npm run build`, haunt-rules, `ui_audit` and `nav_check` on a test server (8780+, one browser run at a time). _(R10; AC 11)_
- [x] 9. Docs: in ARCHITECTURE.md, the asset record, the series tables, the vault interface and the new `script.json` fields. Then run ruff, pytest and tsc. _(AC 12)_
