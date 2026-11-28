# Tasks: Cold Spot detector (lane D, Wave 2)

- **Branch:** `feat/cold-spot-detector`.
- **Worktree:** `.worktrees/cold-spot-detector`, off `integration` after A and C are merged. B may still be in review; D does not depend on B.
- **Test server:** port 8784.
- **Renders and browser runs:** one at a time.

- [x] 1. `pipeline/coldspots.py`: `timing_for` (measured or estimated), the `RULES` with their constants, `check` with the Report shape, stable ids and warmth. Add the threshold-edge unit tests. _(R1ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œR3; AC 1ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œ5)_
- [x] 2. `apply_fix`: `drop_filler`, `set_cover`, `split_scene`, `trim_hold`, `cut_text`, `make_concrete` and `add_motion`, plus engine availability. Add the invariant tests. _(R4; AC 1ÃƒÆ’Ã†â€™Ãƒâ€ Ã¢â‚¬â„¢ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã‚Â¡ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã¢â‚¬Â¦ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œ3)_
- [x] 3. `ui/routes_coldspots.py` (check, fix with the stale and job-running 409s, undo with rotation), the `include_router` line in `server.py`, and the `.gitignore` line `projects/*/.coldspots/`. Add the `TestClient` tests. _(R4, R5; AC 6)_
- [x] 4. Studio: `punch_in` in `SceneView` and `types.ts`. Run `tsc --noEmit` and one QA still (one render at a time). _(R4)_
- [x] 5. Frontend: `components/ColdSpots.tsx` (header, timeline, list, the permanent disclaimer, effects-off and reduced-motion styling), embedded in the `Render.tsx` Editor above the Lever and in `Edit.tsx` step 5. Check with haunt-rules and `ui_audit` on 8784. _(R6, R7; AC 7, 9)_
- [ ] 6. E2E with E: run the check on the series episode before rendering, apply one fix, then render. Check the MP4 is valid. _(AC 8)_
  - **Deferred to lane E** (decided by the workflow parent). The check and fix were run on a copy of the series episode `payoff-matrix-explained-1`: 5 spots, `split_scene` applied, Undo byte-equal. The render after the fix was blocked by Kiro's safety check and was not retried. Lane E's E2E must render an episode after applying a Cold Spot fix and check the MP4 is valid.
- [x] 7. Docs: ARCHITECTURE (the Cold Spot rules table and the honesty note), and FIRST_VIDEO_GUIDE ("Check for cold spots"). Then run ruff, pytest and tsc. _(all)_
