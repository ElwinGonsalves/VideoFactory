# Tasks: Cold Spot detector (lane D, Wave 2)

- **Branch:** `kiroween/cold-spot`.
- **Worktree:** `.worktrees/feat-cold-spot`, off `integration` after A and C are merged. B may still be in review; D does not depend on B.
- **Test server:** port 8784.
- **Renders and browser runs:** one at a time.

- [x] 1. `pipeline/coldspots.py`: `timing_for` (measured or estimated), the `RULES` with their constants, `check` with the Report shape, stable ids and warmth. Add the threshold-edge unit tests. _(R1–R3; AC 1–5)_
- [x] 2. `apply_fix`: `drop_filler`, `set_cover`, `split_scene`, `trim_hold`, `cut_text`, `make_concrete` and `add_motion`, plus engine availability. Add the invariant tests. _(R4; AC 1–3)_
- [x] 3. `ui/routes_coldspots.py` (check, fix with the stale and job-running 409s, undo with rotation), the `include_router` line in `server.py`, and the `.gitignore` line `projects/*/.coldspots/`. Add the `TestClient` tests. _(R4, R5; AC 6)_
- [x] 4. Studio: `punch_in` in `SceneView` and `types.ts`. Run `tsc --noEmit` and one QA still (one render at a time). _(R4)_
- [x] 5. Frontend: `components/ColdSpots.tsx` (header, timeline, list, the permanent disclaimer, effects-off and reduced-motion styling), embedded in the `Render.tsx` Editor above the Lever and in `Edit.tsx` step 5. Check with haunt-rules and `ui_audit` on 8784. _(R6, R7; AC 7, 9)_
- [x] 6. E2E with E: run the check on the series episode before rendering, apply one fix, then render. Check the MP4 is valid. _(AC 8)_
  - Lane D ran the check and fix on a copy of `payoff-matrix-explained-1` (5 spots, `split_scene` applied, Undo byte-equal); its render was deferred to lane E.
  - **Done in lane E** (`scripts/e2e_check.py`, run 4): 6 spots on `payoff-matrix-101-mapping-choices-2`, `trim_hold` on `s0-pacing_dip` left 5, the render passed ffprobe (h264 + aac, 41.64 s), and the check after the render reported `timing: "measured"`.
- [x] 7. Docs: ARCHITECTURE (the Cold Spot rules table and the honesty note), and FIRST_VIDEO_GUIDE ("Check for cold spots"). Then run ruff, pytest and tsc. _(all)_
