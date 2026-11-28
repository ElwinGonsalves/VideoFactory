# Tasks: Public Asset Vault (lane C)

- **Branch:** `kiroween/vault`.
- **Worktree:** `.worktrees/feat-vault`, off `integration` after the shared-data-model foundation.
- **Test server:** port 8783.
- **Browser runs:** one at a time across all lanes.
- **Live API checks:** keep them light, and never print keys.

- [x] 1. Re-check each source's terms and limits (the links in design.md). Update the terms table with the date. Drop a source only if its terms forbid this use, and record why. _(R1)_
- [x] 2. `vault/http.py`: per-source minimum interval with a lock, the 429 cooldown, the 20 s timeout, scrubbed errors. Extend the `Source` registry with `commercial_api`, `terms` and `rate_limit`. Add the tests. _(NFR; AC 8)_
- [x] 3. Adapters: move wikimedia, nasa and internetarchive into `vault/adapters/` (with the stricter IA `licenseurl` rule and the NASA third-party filter), and have `fetch_free_media.SOURCES` delegate to them. Existing tests must pass. _(R1, R3)_
- [x] 4. Adapters: openverse (images and audio), smithsonian (CC0 only, `DEMO_KEY` fallback), loc (rights rule, ≥ 3.5 s), pixabay (images and video, always downloaded) and freesound (`commercial_api = False`, HQ preview). Add the fixture-based mapping tests. _(R1, R3; AC 3, 4)_
- [x] 5. Parallel `search` (a pool of 4), the round-robin merge, skipped reasons, and the cache TTLs. Add the cache and key-scrubbing tests. _(R3, R7; AC 2, 7)_
- [x] 6. Data: `vault/data/owid.py` and `worldbank.py` (WDI list cache, local search, series fetch, citation), plus `data_search` and `data_fetch`. Add the tests. _(R2; AC 5)_
- [x] 7. `fetch_scene_media` goes through `vault.search`, with the commercial setting and records that carry `license_code` and `credit`. `smoke_test.py` must still pass. _(R8)_
- [x] 8. `ui/routes_vault.py`: sources, settings, search, fetch (with the server-side re-derivation of the record), data search and fetch, and credits preview. Add the `TestClient` tests. _(R4–R6, R9; AC 1, 6)_
- [x] 9. Frontend:
  - `lib/api-vault.ts`;
  - the full `VaultSearch` (same props);
  - `ResultCard`, `SourcesPanel` and `CreditsPreview`;
  - `pages/Assets.tsx`.

  Run `npm run build` and `ui_audit` on 8783 (one browser run at a time). _(R4, R5; AC 9)_
- [x] 10. `scripts/vault_check.py`, the live per-source check. Run it once, then note the results in the lane report. _(AC 2)_
- [x] 11. Docs:
  - ARCHITECTURE (vault sources, licence gate, cache);
  - README credits and sources;
  - DEBUGGING (429s, keys, DEMO_KEY);
  - `.env.example` key names.

  Then run ruff, pytest and tsc. _(all)_

## Results (2026-11-28)

- Task 10, `scripts/vault_check.py`: openverse, wikimedia, nasa, smithsonian (DEMO_KEY), pixabay and freesound ok 4 each; internetarchive ok 2 (2 blocked); worldbank 24 points; owid `gdp-per-capita-worldbank` 24 points (`life-expectancy` blocked: a JSTOR-terms origin). loc skipped: loc.gov answers this machine with a bot-check page.
- Task 9: `scripts/vault_flow_check.py` passes with effects on and off; `ui_audit.py` on 8783: 61/61 views clean.
- Task 11: ruff, pytest and tsc results are in the commit messages.
