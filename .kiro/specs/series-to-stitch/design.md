# Design: Series episode to Stitching Room

## Flow

```
Grimoire (series)                       Stitching Room (editor)                 Operating Table
POST /api/series/<id>/plan  ─▶ accept ─▶ handoff (Batch writes script.json, stamps "series")
EpisodeLog "Stitch With My Files" ─▶ POST /api/edit {series:"<id>:<n>"}
                                         _episode_seed: lines, title, bible length/aspect/style/mood
                                         uploads ─▶ plan ─▶ pins ─▶ Boneyard (/vault) ─▶ decisions
                                         POST /build (Stitch) ─▶ editor/build.py re-links the episode
                                                                                 GET /api/coldspots ─▶ fix
                                                                                 POST /api/projects/<slug>/render
series/log.sync sees the MP4 ─▶ episode status "rendered"
```

## Changes

| Commit | File | Change |
| --- | --- | --- |
| 8120d9b | `ui/routes_edit.py` | `_episode_seed(stamp)` validates `"<series id>:<n>"` and reads the episode's `script.json` (lines capped at `project.MAX_LINES`, 300 characters each). |
| 8120d9b | `editor/build.py` | After a Stitch, if the plan carries `series`, it stamps `script["series"]` and calls `series.log.after_write(id, n, slug, script)`, so the episode points at the edit. A log failure is printed and does not fail the Stitch. |
| 8120d9b | `components/series/EpisodeLog.tsx`, `lib/api-edit.ts` | The button, and the `series` field on create. |
| a0318b5 | `editor/fit.py` | `spoken_words`: numbers and hyphen or slash joins count per spoken part. |
| 47f6a80 | `series/planner.py` | The readiness check allows prerequisites taught in the same episode. |
| 5ba3836 | `pipeline/thumbnail.py` | Only image scenes feed the thumbnail background. |
| f64470f | `components/ColdSpots.tsx` | Ellipsized labels. |
| f2dcf80 | `scripts/e2e_check.py` | The end-to-end driver, with one line per step and a JSON summary. |

## Known limits

- The edit is re-planned with `script_from_text`, so an episode's attached data charts do not carry over.
- Groq's text-only model cannot describe photos (HTTP 400), so descriptions fall back to Gemini vision.
