# Tasks: Own-assets editor (lane A)

- **Branch:** `feat/own-assets-editor`.
- **Worktree:** `.worktrees/own-assets-editor`, off `integration` after the shared-data-model foundation.
- **Test server:** port 8781.
- **Renders and browser runs:** one at a time across all lanes. Ask the parent before starting one.

- [ ] 1. `editor/uploads.py` and `POST /api/edit`, `GET /api/edit[/{slug}]`, `PUT /api/edit/{slug}` and `POST /api/edit/{slug}/assets`: streamed upload, the size, type and count limits, `make_record` for uploads, and the exact-duplicate check. Add the validation tests. _(R1, R2, R4; AC 1, 3)_
- [ ] 2. `editor/quality.py`: probe, low resolution, crop loss, focus (face, then edges), perceptual hash for near-duplicates, clip motion profile, and music length. Add the unit tests. _(R5; AC 2)_
- [ ] 3. `editor/beats.py`: onset envelope, tempo, confidence, phase, `offset_sec` and `snap_cuts`. Add the click-track tests. _(R9; AC 8)_
- [ ] 4. `editor/describe.py` (vision with the file-name and transcript fallback) and `editor/match.py` (pins, `order_lock`, LLM matching with the filter, keyword fallback, and `unmatched` recommendations). Add the tests with the LLM monkeypatched. _(R6, R7; AC 4)_
- [ ] 5. `editor/fit.py` and `editor/plan.py`, plus `python -m editor.cli plan`, `POST /plan` and `POST /decisions` (drop, cut_line, replace, recrop). Add the tests: lengths stay at or under the target, and files are never deleted. _(R8, R10; AC 3, 5)_
- [ ] 6. Shared hunks:
  - the `voice.engine == "user"` branch in `run_pipeline`, with `align_lines` and the 60 s guard;
  - `mix(music_offset=)`;
  - the `make_video` user-music branch with its credit;
  - `"video"` in `CONCRETE`.

  Add the tests. `smoke_test.py` must still pass. _(R3, R9, R12; AC 6, 7)_
- [ ] 7. Studio: the `video` type in `types.ts`, `VideoView` (OffthreadVideo, muted, cover, loop as a last resort), and the `ImageView` `focus` and `ken_burns` props. Run `npx tsc --noEmit` in `studio/` and render one QA still of each. _(R8)_
- [ ] 8. `editor/proxies.py` and `editor/build.py`, plus `python -m editor.cli build` and `POST /build` (kind `render`, the 409 on a hash mismatch): the measure, rate, holds, beat snap and proxies sequence, the final `script.json`, and `attribution.json`. _(R8, R9, R11, R12)_
- [ ] 9. `POST /api/edit/{slug}/vault` gap fill through `vault.fetch`, with the licence gate. _(R8; AC 10)_
- [ ] 10. Frontend:
  - `lib/api-edit.ts`;
  - `pages/Edit.tsx` with the 5 steps;
  - `components/edit/` (AssetCard, MatchBoard, Recommendations, FitMeter);
  - the keyboard pin alternative.

  Run `npm run build` and `ui_audit` on 8781 (one browser run at a time). _(R11; AC 11)_
- [ ] 11. Integration fixture test (`smoke_test.py --editor`): upload, plan with `--no-llm`, build and render. Check the MP4 is valid and within the target. _(AC 5, 9, 10)_
- [ ] 12. Docs: ARCHITECTURE (editor flow, `edit.json`, the new script fields), FIRST_VIDEO_GUIDE ("Make a Short from your own clips"), and DEBUGGING notes (vision fallback, voiceover length). Then run ruff, pytest and tsc. _(all)_
