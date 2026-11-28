# Tasks: Series episode to Stitching Room (lane E)

- **Branch:** `integration`, worked on directly in `.worktrees/integration`, from base `d40fd6c`.
- **Test server:** port 8785.
- **Renders and browser runs:** one at a time, under `heavy.lock`.

- [x] 1. `scripts/e2e_check.py`: drive the whole flow through the API and ffprobe the MP4. _(AC 1, 2)_
- [x] 2. `POST /api/edit {series}` with `_episode_seed`, the re-link in `editor/build.py`, and the EpisodeLog button. Add the tests. _(R1, R2)_
- [x] 3. `editor/fit.spoken_words`. Add the tests. _(R3)_
- [x] 4. The planner prerequisite fix. Add the tests. _(R4)_
- [x] 5. The thumbnail fix for an uploaded first clip. Add the tests. _(R5)_
- [x] 6. The ellipsized Ghost Critic labels; `ui_audit` went from 57/61 to 61/61. _(R6; AC 3)_
- [x] 7. Docs: the combined flow in ARCHITECTURE and FIRST_VIDEO_GUIDE. Run ruff, pytest, tsc and the browser checks with effects on and calm. _(AC 3, 4)_
