# Design: Cold Spot detector (lane D, Wave 2, "the Ghost Critic")

## Overview

The detector is a small pure module, `pipeline/coldspots.py`, with two functions:

- `check(script, timing) -> Report`;
- `apply_fix(script, spot, fix) -> script`.

Around it sit a thin router, `ui/routes_coldspots.py`, and one React panel, `components/ColdSpots.tsx`, which the Render page and the editor's last step both embed. Its inputs are data the pipeline already produces:

- `script.json` scenes and visuals;
- `assets/timing.json` scene spans, after a voice run;
- the voice rate.

Nothing new is rendered or measured at check time.

The rules are simple, visible thresholds, so a creator can see why a spot was flagged. "Heuristic" is a promise to the user, not a disclaimer to hide: every message quotes the measured number and the threshold.

**Stack (locked).**
- Python stdlib plus `pipeline.visuals.ensure_concrete` and `llm.tasks.split_narration`, which reuses the clause splitting.
- FastAPI `APIRouter`.
- React + Tailwind primitives, with an SVG/CSS timeline.
- A small studio addition: `punch_in` in `SceneView`.
- No new dependencies.

## Timing

`timing_for(slug, script) -> (spans, source)`:

- **Measured.** When `projects/<slug>/assets/timing.json` exists, its mtime is ≥ the `script.json` mtime, and its scene count equals `len(script.scenes)`, the spans are its `scenes[].start/end`. The source is `"measured"`.
- **Estimated.** Otherwise each scene lasts `words / (2.6 × (1 + rate_fraction))`, at least 1.0 s when there is narration, then `max(that, hold_sec)`, plus a 0.25 s gap between scenes. `rate_fraction` comes from `voice.rate`, using the same parse as `_rate_to_fraction`. The source is `"estimated"`.

## Rules (`RULES`, thresholds as module constants)

| Rule | Severity | Trigger | Message example |
| --- | --- | --- | --- |
| `slow_hook` | frozen | the hook narration starts with a filler from `FILLERS` (case-insensitive, after stripping punctuation) | "Your first words are 'In this video'. Viewers decide in about a second; lead with the surprise." |
| `slow_hook` | chilly | first sentence > 14 words, or `cover_text` empty, or scene 0 is text-first and lasts > 3.5 s | "The first sentence is 22 words; hooks under 14 words land faster." |
| `long_scene` | chilly / frozen at ≥ 1.5× the limit | duration > `LIMIT[type]`: text-first 6 s, image 5 s, video 7 s, other concrete 8 s; or > 2× the median duration (only when the median is ≥ 2 s) | "Scene 4 holds a headline for 7.8 s; text-only scenes over 6 s lose viewers." |
| `text_heavy` | chilly / frozen when two limits are broken | words(heading + text + label) > 12; bullets > 4; bullet words > 18; on-screen words ÷ duration > 3.0 | "Scene 6 shows 6 bullets (31 words) for 4.2 s; viewers can read about 3 words per second." |
| `low_motion` | chilly / frozen > 7 s | a static visual (headline, quote, bullets, image with `ken_burns == "none"`, video with `motion < 0.08`) and duration > 4 s | "Scene 2 is a still quote for 5.1 s." |
| `pacing_dip` | chilly / frozen < 0.45× | speech rate < 0.65 × median speech rate (scenes with ≥ 3 words, and only when the video has ≥ 4 such scenes), or a silent stretch (hold beyond narration) > 1.5 s outside intro, credits and outro beats | "Scene 5 speaks 1.2 words/s against your 2.6 average; the energy drops here." |

**Static types.** `TEXT_FIRST` (from `pipeline.visuals`) plus the image and video cases above. Every other `CONCRETE` type animates in the studio (draw-ons, counters, charts), so it counts as moving.

**Exclusions.** Scenes with beat `credits` are never flagged. Intro and outro scenes are checked only for `text_heavy`.

**Report**:

```jsonc
{"slug": "...", "timing": "measured | estimated", "duration_sec": 47.9, "warmth": 82,
 "disclaimer": "Heuristic forecast from your script and timing. Not real viewer data.",
 "scenes": [{"index": 0, "start": 0.0, "end": 2.6, "type": "stat", "beat": "hook"}],
 "spots": [{"id": "s4-long_scene", "kind": "long_scene", "severity": "chilly", "scene": 4,
            "start": 18.2, "end": 26.0, "message": "...",
            "fixes": [{"kind": "split_scene", "label": "Split into two scenes", "changes_narration": true}]}]}
```

`warmth = max(0, 100 − 12 × frozen − 5 × chilly)`. The UI shows it as a summary next to the spot count, never as a retention number.

The spot id is `s<scene>-<kind>`, which is stable across runs. The fix endpoint re-runs `check` and acts only if that id still exists with that fix kind. A stale click gets 409.

## Fixes (`apply_fix`, pure, returning a new script)

- **`drop_filler`.** Removes the longest matching filler prefix and the following comma or space from `scenes[hook].narration`, then capitalises the first letter. When the remainder is under 3 words, the fix is not offered.
- **`set_cover`.** `cover_text` becomes the first 2–5 words of the hook that are not stopwords, clipped to 40 characters. It reuses `render.cover_text_for` when the first heading exists.
- **`split_scene`.**
  1. `split_narration(narration, min_words=3, max_words=max(4, words//2 + 2))` gives the pieces. Two pieces are kept: the first, and the rest joined.
  2. Scene A keeps the visual.
  3. Scene B gets `ensure_concrete({"type": "headline", "heading": first 6 words of B}, B, look, prev_type=A.type)`. If A is `video`, B instead gets a copy of the video with `trim_start = A.trim_start + A_duration_estimate`. If A is `image`, B gets the same image with the opposite `ken_burns` direction.
  4. `hold_sec` is split proportionally to the words. `asset` is copied to both halves.

  Not offered for scenes with fewer than 8 words.
- **`trim_hold`** (as built). `hold_sec` is a minimum scene length in `audio_pipeline`, not extra time after the voice, so the fix sets `hold_sec = max(speech_estimate, limit)`, rounded to 0.1 s, and removes `hold_sec` when that equals the speech. Offered only when the current hold is longer than both the speech and the new value, that is, when the hold is what makes the scene long.
- **`cut_text`.** `items = items[:3]`. `heading` is clipped to 6 words, adding "…" when it was clipped. `text` is clipped to 10 words.
- **`make_concrete`.** `visual = ensure_concrete(visual, narration, look)`, with `look` from `pipeline.router.route(style).look`.
- **`add_motion`.**
  - image: `ken_burns = "in"`;
  - video with low motion, or a text-first visual: `punch_in = true`.

  In `SceneView` (lane D's studio hunk), when `visual.punch_in` is true, the scene content is wrapped in a scale of 1.00 → 1.06 over the scene, starting from 0.98 and easing in the first 0.4 s. Under QA (`qaHideContent`) it changes nothing. It renders in Remotion styles only. For other engines (lemo, manim), the fix is offered as `make_concrete` instead.

**Fix availability per engine.** `make_concrete`, `cut_text`, `drop_filler`, `set_cover`, `split_scene` and `trim_hold` change only `script.json` fields that every engine reads. `add_motion` is limited to routes with engine `remotion` or `openmontage`.

## API (`ui/routes_coldspots.py`, prefix `/api/coldspots`; lane D adds the one `include_router` line to `server.py`)

| Method and path | Body | Result |
| --- | --- | --- |
| `GET /api/coldspots/{slug}` | — | the report |
| `POST /api/coldspots/{slug}/fix` | `{spot_id, fix}` | `{report, script}` |
| `POST /api/coldspots/{slug}/undo` | — | `{report, script}` (404 when there is nothing to undo) |

**Validation.**
- `slug` uses the existing `_slug_ok` rule, and the script must exist (404).
- `spot_id` must match `^s\d{1,3}-[a-z_]{3,20}$` and `fix` must be in `FIX_KINDS` (400).
- The spot and fix must both be present in a fresh check (409 "this cold spot changed; check again").
- A fix is refused while a render or editor build job for that slug is running (409, using the job manager's `slug` meta).

**Write path.**
1. Read `script.json`.
2. `apply_fix`.
3. Write the undo file `projects/<slug>/.coldspots/undo-<n>.json`, rotating `n` from 0 to 9 by mtime and overwriting the oldest.
4. Write `script.json` atomically (`write_json` to a temp file, then `safe_replace`).

The undo folder is added to `.gitignore` as `projects/*/.coldspots/`.

## Error handling

| Operation | Failure | Recoverable | Caller gets | Logged |
| --- | --- | --- | --- | --- |
| Check | `script.json` missing | yes | 404 | none |
| Check | `script.json` invalid JSON | yes | 400 "script.json is not valid JSON: <msg>" | none |
| Check | `timing.json` unreadable or with a mismatched scene count | yes | falls back to the estimate; `timing: "estimated"` with `timing_note` | none |
| Check | a scene with a missing or unknown visual type | yes | treated as headline (text-first), the same as `build_props` | none |
| Fix | stale spot or fix | yes | 409 | none |
| Fix | job running for the slug | yes | 409 "wait for the render to finish" | none |
| Fix | write fails (`OSError`, OneDrive lock) | yes | 503 "could not save script.json (the file is locked); retry"; `safe_replace` already retries 20× | ERROR |
| Undo | no undo file | yes | 404 "nothing to undo" | none |

## Frontend (`components/ColdSpots.tsx`)

- **Header:** the ghost critic mark (a small inline SVG ghost, decorative, `aria-hidden`), the title "Ghost Critic", the warmth and spot count, and the timing source chip ("measured" or "estimated").
- **Timeline:**
  - a horizontal strip of scene blocks, with width proportional to duration and labelled with the scene number and type icon;
  - cold spots as overlays (frosted blue-white pattern, `chilly` lighter, `frozen` stronger), each a button that focuses its list item;
  - on narrow screens the strip scrolls horizontally, and the list stays the primary view.
- **List:** each spot shows the severity badge (candle = chilly, blood = frozen, keeping the colour meanings from DESIGN.md), the message, a "Fix" button per fix (with "changes narration" noted where it applies), and Undo after a fix.
- **Disclaimer:** the permanent `Notice` "Heuristic forecast from your script. Not real viewer data." It is not dismissible.
- **Placement:** in `pages/Render.tsx` `Editor`, above the `Lever`, and in `pages/Edit.tsx` step 5 between Stitch and Render.
- **Effects:**
  - with effects off or reduced motion, there is no frost shimmer; a static hatched pattern is used instead, and the text label carries the meaning;
  - the ghost only "shivers" when effects are on and motion is allowed;
  - the shiver is a 2 s ease with no flash, which passes `haunt-rules` (≤ 3 flashes/s, no red flashes).

## Edge cases

- **A one-scene script:** the median rules are skipped. Only the absolute limits apply.
- **A Hindi or Hinglish script:** word counts still work, since they split on whitespace. The filler list is English-only, so no filler spot is raised for other languages; `voices.language_key` is checked.
- **Scenes added by series continuity** (intro, recap, teaser): checked like normal scenes, except for the exclusions above.
- **A fix that would push an editor project over its `target_sec`:** `split_scene` adds 0.25 s of gap. If `script.target_sec` is set and the new estimate is over it, the fix response includes a warning. The fix is still applied, because the creator clicked it.
- **The editor's `built_hash`:** after a fix, the editor's 409 on rebuild protects the fix (lane A).

## Testing

- **Unit** (`tests/test_coldspots.py`):
  - each rule's threshold edges (just under and just over);
  - the measured and estimated timing selection;
  - each fix's invariants: `split_scene` keeps the words, `cut_text` keeps the narration, `drop_filler` is not offered below 3 words;
  - stable spot ids;
  - warmth bounds;
  - undo rotation in `tmp_path`.
- **API:** `TestClient` for check, fix, stale fix 409, undo, and the job-running 409, with the job manager stubbed.
- **Studio:** `tsc --noEmit`, plus one QA still with `punch_in` (rendered one at a time).
- **Browser test in Wave 2 E:** Render page, check, one fix, undo, render enabled, with effects on and with effects off.

## As built (Wave 2 review and lane E)

- A slow hook caused by a first sentence of more than 14 words has no automatic fix. Rewording needs the creator, and LLM rewrites are out of scope.
- An image scene without `src` counts as a photo that `make_video` will fetch, not as a headline.
- `cut_text` also clips bullets to 6 words and the label to 4, so the fix clears the `text_heavy` spot in the common case.
- `pipeline/visuals.ensure_concrete` keeps `punch_in`. Without that, `add_motion` on a text-first scene would be lost in the render-time upgrade.
- Undo never deletes anything: `stack.json` holds the order of the 10 rotating `undo-<n>.json` slots.
- AC 8 (render after a fix) was proven in lane E's `scripts/e2e_check.py`; see tasks.md task 6.