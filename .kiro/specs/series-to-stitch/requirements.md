# Requirements: Series episode to Stitching Room (lane E, Wave 2, the combined flow)

## Summary

Lanes A to D each built one part: the Stitching Room (A), the series workspace (B), the Boneyard (C) and the Ghost Critic (D). A creator making a game-theory series needs all four on one episode:

1. plan the episode in the series;
2. let the model write it;
3. stitch it from their own clips, photos, music or voice, filling gaps from the Boneyard;
4. check it for cold spots;
5. render it;
6. see the episode logged as rendered.

Before lane E, a written episode could only go through Batch, with media fetched automatically. This spec covers the joins between the parts and the fixes the end-to-end run exposed.

## Functional requirements

**R1 Open an episode in the Stitching Room.** WHEN the user picks **Stitch With My Files** on a written episode, THEN `POST /api/edit {series: "<series id>:<n>"}` SHALL create an edit seeded with:
- the episode's script lines;
- the episode title;
- the bible's length (15 to 60 s, rounded down to 5 s), aspect, style (when the editor can render it) and music mood.
An episode without a script answers 400 ("write it in the Grimoire first"), and an unknown episode answers 404.

**R2 Link back.** WHEN the Stitch of a seeded edit finishes, THEN the episode SHALL point at the edit's project, so the episode log follows the render (status `rendered`).

**R3 Length estimate.** The fit estimate SHALL count spoken words: numbers and joined words count as more than one. This stops "fits" plans from failing at Stitch. The estimate stays approximate; when it is low, Stitch still fails with the lines to cut.

**R4 Planner.** A model proposal that teaches a concept together with its prerequisite in one episode SHALL be kept. It must not be dropped and cascade the later proposals out.

**R5 Thumbnail.** WHEN scene 1 is an uploaded clip, THEN the thumbnail SHALL NOT use it as a background image.

**R6 Ghost Critic labels.** Scene labels on the timeline SHALL ellipsize on short scenes instead of clipping.

## Acceptance criteria

1. `scripts/e2e_check.py` passes against a test server, using the real LLM, vault and renderer. The run covers series, plan, accept, hand-off, the seeded edit, uploads, Boneyard fills, decisions, Stitch, a Cold Spot fix, render, ffprobe (H.264 + AAC) and the episode `rendered`.
2. The check after the render reports `timing: "measured"` (Cold Spot AC 8).
3. `pytest`, `ruff`, `tsc` and `vite build` pass. `ui_audit.py` reports 61/61 views clean.
4. `series_check.py`, `coldspot_check.py` and `edit_flow_check.py` pass with effects on and with `vf-calm=1`.
