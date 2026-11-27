# Design: Own-assets editor (lane A, "The Stitching Room")

## Overview

The editor does not add a render engine. It turns uploads plus a script into an ordinary `script.json`, which the existing `make_video.produce` renders through Remotion:

- matched photos become `image` scenes (Ken Burns already exists);
- matched clips become a new `video` scene type that plays a pre-cut proxy;
- unmatched lines keep the visual that `llm.tasks.script_from_text` generates in the chosen style;
- the creator's voiceover and music enter through two small, optional branches in the existing voice and mix steps.

The new code lives in a new `editor/` package (planning, quality, matching, fitting, beats, proxies) and in `ui/routes_edit.py` and `frontend/src/pages/Edit.tsx`. The plan lives in `projects/<slug>/edit.json`, which is the editor's source of truth until "Stitch it". After that, `script.json` is the source of truth, so Cold Spot fixes and the Operating Table edit it like any project.

**Stack (locked).**
- Python: FFmpeg via `common.run`, numpy + soundfile, PIL, OpenCV (Haar cascade), PySceneDetect, faster-whisper.
- Studio: Remotion's `OffthreadVideo` from the installed `remotion` package.
- UI: React + Tailwind with the `ui.tsx` primitives.
- No new dependencies.

## What already exists and is reused

The task asks to check the pipeline and the "Clip repurpose" path (`engines/clipper_engine.py`) before building. The audit found:

| Need | Already covered by | How the editor uses it | New work |
| --- | --- | --- | --- |
| Split the creator's script into scenes, word for word | `llm.tasks.split_narration` (8–20 words per scene, never rewrites) | called as is | none |
| A generated visual per line in the chosen style, with a fallback without an LLM | `llm.tasks.script_from_text` (the model picks only visuals; `normalize_visual` keeps them render-safe) | it builds the base script, so every line starts with a style-correct visual | none |
| TTS voice, cached per scene | `make_voice_and_subs.build_narration` / `synth_scene` | used for TTS mode | `holds` (foundation) |
| Word captions | `transcribe_words` (faster-whisper) | used as is for the creator's voiceover | user-voice branch in `run_pipeline` |
| Music loop, trim, fade, duck, −14 LUFS | `mix_music_and_sfx.mix`: `-stream_loop -1`, `atrim`, fades, `sidechaincompress`, `normalize` | used with the creator's track | `music_offset` parameter (for beat alignment) |
| Pick a music track | `choose_track(mood)` | still used when no music is uploaded | `make_video` branch: `script.music.file` wins |
| SFX on cuts | `sfx.auto_cues` | unchanged | none |
| Image Ken Burns | `SceneView.ImageView` (scale 1.04 to 1.16 with a fixed pan) | used | `focus` and `ken_burns` direction props |
| Length is set by the audio | `build_props` (timing.json is the clock) | unchanged | none |
| Render, QA stills, validate, thumbnail, metadata, Library row | `make_video.produce` | unchanged | none |
| Shot cuts in a clip | `clipper_engine.scene_cuts` (PySceneDetect) | imported for snapping a clip window | none |
| Face position in a clip | `clipper_engine.face_centers` (Haar cascade, median per shot) | imported for the clip crop focus | an image version, `editor/quality.face_focus`, using the same cascade |
| Crop to the target aspect | clipper's `crop=min(iw,ih*w/h)` expression | the same formula, with an x/y offset from the focus | the proxy maker |
| Best speech window | `clipper_engine.best_window` | not used: the clips are muted b-roll | none |
| Credits | `common.assets` (foundation) | used | none |

The clipper covers one source video only. It cuts it to the densest speech window and uses its own audio. It has no script, no images, no matching, no length target and no uploaded music, so the editor is not a clipper mode. It reuses the clipper's three helpers listed above.

## Data: `projects/<slug>/edit.json`

```jsonc
{
  "version": 1, "slug": "nash-equilibrium-explained", "title": "Nash equilibrium in 45 seconds",
  "status": "draft | planned | built",          // built = script.json written by "Stitch it"
  "script_text": "verbatim script",              // <= 8,000 chars; 8..400 words
  "lines": ["line 0 text", "..."],                // split_narration(script_text); editable before planning
  "target_sec": 45, "aspect": "9:16", "style": "concept_explainer",
  "voice": {"mode": "tts", "engine": "edge-tts", "voice": "en-US-AndrewNeural", "rate": "+5%"}
         // or {"mode": "upload", "asset": "upload:<sha16>"}
  "music": {"asset": "upload:<sha16>" | null, "mood": "documentary", "beat_sync": true, "volume": 0.22},
  "order_lock": false,                            // keep upload order for unpinned visuals
  "pins": {"upload:ab12...": 3},                  // asset id -> line index
  "assets": [ AssetRecord + {
      "role": "visual | music | voice",
      "note": "creator's caption, <= 200 chars",
      "stored": "projects/<slug>/uploads/<sha16>.<ext>",
      "quality": {"ok": true, "issues": [{"code": "low_res", "severity": "warn|drop|block", "text": "..."}],
                  "focus": {"x": 0.52, "y": 0.38}, "crop_loss": 0.68, "motion": 0.41,
                  "phash": "f0e1...", "bpm": 118.0, "beat_confidence": 0.62},
      "described_by": "vision | filename | transcript | note",
      "excluded": false }],
  "matches": [{"line": 0, "asset": "upload:ab12..." | null, "visual": {...generated visual...},
               "source": "pinned | llm | keyword | order | vault | generated", "score": 0.8, "why": "..."}],
  "recommendations": [{"id": "r1", "asset": "upload:..." | null, "line": null | 4,
                       "action": "drop | replace | recrop | cut_line", "code": "low_res | unreadable | unsupported |
                        too_short | duplicate | near_duplicate | unmatched | aspect_crop | over_length",
                       "reason": "Only 400x300 px; it will look blurry at 1080x1920.",
                       "severity": "info | warn | drop", "status": "pending | approved | rejected"}],
  "fit": {"estimated_sec": 43.2, "narration_sec": 38.9, "rate": "+5%", "holds": [0, 1.2, ...],
          "filler": false, "warnings": ["..."], "measured": false},
  "built_hash": "sha256 of script.json written at build", "built_at": "iso",
  "plan_notes": ["described from file names: the language model could not see images"]
}
```

`edit.json` is written atomically, with `common.write_json` going to a temp file plus `safe_replace`. Only the router and the `editor.cli` jobs write it. The router holds the job manager's `slug` key, so an edit request returns 409 while that project's plan or build job is running.

## Flow and modules

1. **Create.** `POST /api/edit {title}` calls `title_slug(title)` and writes `edit.json` with defaults from Settings.
2. **Upload.** `POST /api/edit/{slug}/assets` (multipart, one or more files, `role` optional; the role is inferred from the extension and from `voice` or `music` in the form) runs `editor/uploads.py`:
   - the file is streamed to `uploads/<random>.part` while it is hashed and its size counted;
   - the `.part` file is renamed to `<sha16><ext>`;
   - `ffprobe`, or PIL for images, reads its properties;
   - `make_record(origin="upload", source="upload", license="user-owned", ...)` creates the record;
   - the record is appended.

   Quick checks run here (readable, size, resolution, duration, exact duplicate). The response is the updated plan.
3. **Plan** (job, kind `llm`, `python -m editor.cli plan <slug> [--no-llm]`): `editor/plan.py` runs these steps.
   - **a. Quality** (`editor/quality.py`):
     - focus point: faces first (the same cascade as the clipper; for clips, `face_centers` on the first 6 s); otherwise the centroid of the Sobel edge magnitude on a 64 px thumbnail, clamped to 0.2..0.8;
     - `crop_loss = 1 - min(src_ratio, dst_ratio) / max(src_ratio, dst_ratio)`;
     - perceptual hash: an 8×8 average hash via PIL;
     - clip motion: the mean absolute frame difference at 2 fps on 160 px greyscale frames, normalised to 0..1 by dividing by 40 and clamping;
     - for music, `editor/beats.py` (below).
   - **b. Describe** (`editor/describe.py`):
     - images and the middle frame of each clip go to `get_provider().vision_json` in batches of 6, with the schema `{items: [{id, description ≤ 200, tags ≤ 6}]}`;
     - if that raises `LLMError` (Groq has no vision), each asset is described from its cleaned file name plus the creator's note, plus for clips the first 25 words of `transcribe_words` on the clip's audio, when it has an audio stream and lasts at most 120 s;
     - `described_by` records which method ran.
   - **c. Base script.** `script_from_text(script_text, style=..., aspect=..., mood=..., voice=...)`, with `grounding=False`, gives a generated visual per line. `lines` are replaced by its scene narrations, so the lines are exactly what TTS will speak.
   - **d. Match** (`editor/match.py`):
     1. Pinned assets go to their lines.
     2. If `order_lock` is on, the unpinned visuals are spread over the free lines in upload order. A line with a keyword hit takes that asset first; the order is never reversed.
     3. Otherwise one `generate_json` call asks for `{matches: [{line, asset, score 0..1, why ≤ 120}]}` over the line texts and asset descriptions. The result is filtered: no unknown ids, at most one asset per line, each asset used once, and pins win. A score below 0.35 counts as no match.
     4. Fallback without an LLM: Jaccard similarity of `llm.tasks._tokens` between the line and the description, with a threshold of 0.12, assigned greedily by score.
     5. Unmatched visuals get an `unmatched` drop recommendation.
   - **e. Fit estimate** (`editor/fit.py`). Narration length is estimated as words ÷ (2.6 × (1 + rate)), plus 0.25 s per gap, plus the credits card if needed.
     - If the estimate is over the target, the rate steps up by +5% at a time to +15%.
     - If it is still over, a `cut_line` recommendation is made for each line, the longest lines first, until the estimate fits. No line is cut unless the creator approves.
     - If it is under, holds are added: up to 1.5 s per image or clip scene, on the scenes with the most motion headroom first, until the estimate reaches target − 2 s.
     - If the result is still under target − 6 s, one filler card is planned: a generated visual repeating `cover_text`, held 3 s, inserted before the takeaway.
   - **f. Recommendations.** Quality, match and fit issues are merged into `recommendations`. Earlier decisions are kept when their `code` and `asset` match.
   - **g.** `status` becomes `planned`.
4. **Decide.** `POST /api/edit/{slug}/decisions {decisions: [{id, status: approved|rejected, replace_with?: AssetRecord}]}`:
   - an approved `drop` sets `excluded` and clears its matches;
   - an approved `cut_line` removes that line from `lines` and `matches`; the original text stays in `script_text`;
   - `replace` with a vault record calls `vault.fetch` into `projects/<slug>/uploads/vault/`, which is gitignored and is the source for the proxy maker, then pins it to the line;
   - an approved `recrop` keeps the asset and records that the creator accepted the computed crop.

   The fit estimate is recomputed synchronously (no LLM).
5. **Vault gap fill.** `POST /api/edit/{slug}/vault {line, record}` checks `license_allowed` with the current `commercial_only`, then calls `vault.fetch` into `projects/<slug>/uploads/vault/`, appends the record with `origin = vault` and pins it.
6. **Stitch it** (job, kind `render`, so it is serialised with renders: `python -m editor.cli build <slug>`). `editor/build.py`:
   1. Writes a draft `script.json` from `lines`, `matches` and generated visuals:
      - the visual is `image` with `src`, `focus` and `ken_burns`, or `video` with `src`, `trim_start: 0` and `motion` (the clip's measured motion, which lane D's low-motion rule reads), or the generated visual;
      - `scene.asset` is set; `voice`, `music`, `target_sec` and `edit` come from the plan; `cover_text` comes from the base script.
   2. Calls `make_voice_and_subs.run_pipeline` into `assets/` to measure real timing. With TTS, the TTS cache makes this second run in `produce` cheap.
   3. If the measured total is over the target, it raises the rate by +5% and goes back to step 2. It allows at most 2 extra passes, with the rate capped at +15%. If the video is still over, the build fails with the over-length lines listed, and `edit.json` gets a `cut_line` recommendation for each.
   4. Computes `hold_sec` per scene: the fit holds, plus the beat snap delay (below), clamped so the total stays at or under the target.
   5. Makes proxies with the final scene durations (`editor/proxies.py`):
      - **clips:** an FFmpeg window of `scene_dur + 0.5 s`, starting where the motion is highest (sliding sum over the 2 fps motion samples), snapped to a `scene_cuts` time within 1.0 s. The filter chain is `crop` (the clipper formula, offset from the focus), `scale=W:H`, `fps=30`, `-an`, `libx264 -crf 20 -preset veryfast yuv420p`. A clip shorter than its scene plays at `setpts` speed ×(clip/scene), down to 0.8×. Below that, the scene's `hold_sec` is reduced, or, if the line has narration, the extra time is covered by Ken Burns on the clip's last frame, exported as a jpg.
      - **images:** a PIL crop to the target aspect around the focus, with 12% extra margin for the Ken Burns travel, resized to 1.15 × the target width, JPEG quality 90.

      Each proxy is named `<scene>-<sha8>.<ext>` and goes into `assets/media/`. `assets/media/attribution.json` gets the used records, with `file` set to the proxy name.
   6. Writes the final `script.json`, with `script.assets` holding every record that a scene or the music references, and sets `edit.json` `status = built`, `built_hash`, and `fit.measured = true`.
7. **Render.** The existing `POST /api/projects/{slug}/render` starts `make_video.py`. The Edit page's last step calls it directly. In Wave 2, lane D puts the Cold Spot check between Stitch and Render.

### Changes in shared code (lane A owns these hunks)

- **`make_voice_and_subs.run_pipeline`.** When `voice.engine == "user"`, it skips TTS:
  1. FFmpeg converts `voice.file` to `narration.wav`, 48 kHz mono.
  2. `transcribe_words` makes the captions.
  3. `align_lines(texts, words)` gives each line's start and end. It walks the normalised words and matches each line's tokens with `difflib.SequenceMatcher` over a window of len(line) ± 40%. The end is the start of the next line minus 0.05 s.
  4. Each `hold_sec` adds silence by splitting the audio at line ends and inserting zeros, and every word time after the insert is shifted by the same amount.

  If there is no script (the plan copied the transcript into `lines`), the alignment is exact. The function rejects a file over 60.0 s with `ValueError("voiceover is 72.4 s; Shorts are 60 s at most. Trim it and upload again.")`.
- **`make_video.produce` music.** When `script.music.file` exists, it is used instead of `choose_track`. The attribution `music` field becomes that `AssetRecord`, with `music_attribution` built from `credit_line`.
- **`mix_music_and_sfx.mix`** gains `music_offset: float = 0.0`. When it is greater than 0, `-ss {offset}` goes before `-stream_loop -1 -i music`.
- **`studio`:**
  - `types.ts` gains the `video` type, plus the optional `focus` and `ken_burns` fields.
  - `SceneView` gets a `VideoView`: `<OffthreadVideo src={staticFile(src)} muted startFrom={trim_start*fps} style objectFit cover>` inside the same card frame as `ImageView`, with `loop` as the last resort.
  - `ImageView` reads `focus` (as `objectPosition` and the zoom origin) and `ken_burns` (in, out, left, right or none). The default stays the current motion.
- **`pipeline/visuals.CONCRETE`** gains `"video"`, so `validate_script` never turns a clip scene into a diagram.

### Beat detection (`editor/beats.py`)

1. FFmpeg decodes the first 90 s to 22,050 Hz mono.
2. A numpy STFT (frame 1024, hop 512, Hann window) gives the half-wave-rectified spectral flux, which is the onset envelope.
3. The tempo comes from the autocorrelation peak in the 60–180 BPM lag range. `beat_confidence` is the peak divided by the mean autocorrelation over that range, mapped to 0..1. Below 0.3, beat sync is off for the track, with a note.
4. The beat phase is the grid offset that maximises the summed envelope, and beat times are that grid. `music.offset_sec` is the first strong beat (the grid point with the highest envelope in the first 4 s).
5. Snapping: each scene cut, from timing, is delayed with `hold_sec` to the next beat when that beat is at most 0.35 s away. Otherwise the cut stays where it is.

A pure function `snap_cuts(cuts, beats, max_shift=0.35) -> list[float]` holds this logic and is unit tested.

## API (`ui/routes_edit.py`, prefix `/api/edit`)

| Method and path | Body or query | Result |
| --- | --- | --- |
| `POST /api/edit` | `{title}` | `edit.json` (201) |
| `GET /api/edit` | — | `[{slug, title, status, assets, mtime}]` (each project that has an edit.json) |
| `GET /api/edit/{slug}` | — | `edit.json` + `thumbs` (file URLs for previews) |
| `PUT /api/edit/{slug}` | any of `title, script_text, lines, target_sec, aspect, style, voice, music, order_lock, pins, assets[].note, assets[].role` | `edit.json` |
| `POST /api/edit/{slug}/assets` | multipart `files[]`, `role?`, `owner_ok=true` | `edit.json` |
| `POST /api/edit/{slug}/plan` | `{no_llm?: bool}` | job |
| `POST /api/edit/{slug}/decisions` | `{decisions: [...]}` | `edit.json` |
| `POST /api/edit/{slug}/vault` | `{line, record}` | `edit.json` |
| `POST /api/edit/{slug}/build` | `{force?: bool}` | job |

**Validation** (in the router; the cli re-validates `edit.json` on load):

| Field | Rule | Failure |
| --- | --- | --- |
| `slug` | the existing `_slug_ok` rule, and `edit.json` must exist (except for create) | 400 / 404 |
| `title` | required on create; 1..100 chars after strip | 400 "title: 1-100 characters" |
| `script_text` | ≤ 8,000 chars; when planning, 8..400 words unless a voice upload exists | 400, with the count |
| `lines` | list ≤ 40 of strings 1..300 chars | 400 |
| `target_sec` | int, 15..60, multiple of 5 | 400 "target_sec: 15-60 in 5 s steps" |
| `aspect` | 9:16 / 16:9 / 1:1 | 400 |
| `style` | in `ROUTES` with engine `remotion` (the `_routes` helper) | 400 "the editor renders with Remotion styles only" |
| `voice` | mode `tts` (engine edge-tts/kokoro, voice in `VOICE_IDS`, rate `^[+-]\d{1,2}%$` within ±15%) or mode `upload` (asset id present with role voice) | 400 |
| `music` | `asset` null or present with role music; `volume` 0.05..0.6; `beat_sync` bool; `mood` in MOODS | 400 |
| `pins` | asset ids that exist and are not excluded; line index inside `lines` | 400, naming the bad pin |
| files | extension allow-list from R2; size limits per kind; at most 60 files and 2 GB per project; `owner_ok` must be true | 415 / 413 / 400 "confirm you own or may use these files" |
| file name | never used as a path; stored as `<sha16><ext>`; the original name is kept only as `title` (≤ 120, control characters stripped) | — |
| `decisions` | ids exist; status in the enum; `replace_with` must pass `license_allowed` | 400 / 403 |
| `record` (vault) | must pass `license_allowed`; `page_url` required | 403 "licence <code> is not allowed" |

## Error handling

| Operation | Failure | Recoverable? | Caller gets | Logged |
| --- | --- | --- | --- | --- |
| Upload stream | over the size limit while streaming | yes | 413 `{detail, hint}`; the app's own `.part` file is removed | no |
| Upload probe | ffprobe or PIL cannot read the file | yes | the record is kept with `quality.issues = [unreadable, block]` and `excluded: true` | WARNING, file name only |
| Upload | disk full (`OSError` ENOSPC) | yes | 507 "disk is full: free space or delete old renders in Library" | ERROR |
| Plan: vision | `LLMError` or timeout | yes | falls back to file names; `plan_notes` says so | INFO in the job log |
| Plan: match | `LLMError`, or JSON that fails the schema | yes | keyword fallback; note | INFO in the job log |
| Plan: `script_from_text` | `LLMError` | yes | it already falls back to text-derived visuals | its own status line |
| Plan: job | any other exception | yes | job `failed`; `edit.json` unchanged (it is written only at the end) | traceback in the job log |
| Decide: vault fetch | download error | yes | 502 "could not download from <source>"; the plan is unchanged | WARNING |
| Build: voiceover longer than 60 s | `ValueError` | fatal for this build | job fails with that message; the UI shows it on the voice card | job log |
| Build: still over target after the rate cap | `ValueError` listing the lines | yes (the creator cuts lines) | job fails; `cut_line` recommendations added | job log |
| Build: FFmpeg proxy | non-zero exit on one asset | yes | that scene falls back to its generated visual; `plan_notes` lists it; the build continues | WARNING with the stderr tail |
| Build: TTS | Edge-TTS failure after retries | yes (retry) | job fails with the existing message | job log |
| Build after Cold Spot fixes (`script.json` hash ≠ `built_hash`) | — | yes | 409 "script.json was edited after Stitch; rebuild with force to overwrite those edits" | no |
| Render | the existing `make_video` failures | as today | as today | as today |

## Frontend (`frontend/src/pages/Edit.tsx` + `components/edit/*`)

The page is one page with a five-step stepper. It reuses the `StitchStepper` look, the `Panel`, `Field`, `Badge` and `Notice` primitives, and one pumpkin primary button per step.

1. **Bring the parts.** A drop zone with a keyboard-accessible "Choose files" button, plus an owner checkbox. Asset cards show a thumbnail, the role, quality badges (volt = ok, candle = warn, blood = drop/block) and a note field.
2. **The words.**
   - a script textarea, with a word count and an estimated length against the target;
   - a voice choice: TTS voice select with preview (the existing `/api/voice/preview`) or "use my voiceover";
   - target length (a slider 15–60 with step 5, plus a number readout), aspect and style (the Remotion styles from `/api/options` routes).
3. **The match board.**
   - **Lines:** each script line shows the asset assigned to it (or the generated visual, badged "generated") and a match source chip.
   - **Pinning:** drag an asset onto a line to pin it, or use the "Pin to line" select.
   - **Filling gaps:** a "Find in Boneyard" button opens lane C's vault search panel, filtered to images and videos.
   - **Ordering:** a "Keep my order" switch.
4. **The surgeon's notes.** The recommendations list, each with Approve or Keep (and Replace for `replace`), plus the fit meter (estimate against the target, and the holds) and a credits preview.
5. **Stitch it.** It runs the build job (progress through the existing Status Pill and Drawer), then shows "Check for cold spots" (Wave 2, lane D) and the Render lever.

Haunt rules apply unchanged. Drag uses pointer events with no motion during drag when reduced motion is set. Thumbnails use `fileUrl` with the token.

## Edge cases

- **All assets excluded:** the build makes an all-generated video, and the review shows a notice.
- **Only a voiceover:** the transcript becomes the script, and lines are re-split with `split_narration`.
- **A portrait video for 16:9:** a crop loss of 68% or more gives a `recrop` recommendation (info). Approving it keeps the asset with its focus crop.
- **A clip with no motion samples** (a single frame): it is treated as an image and its middle frame is exported.
- **A pin to a line that is later cut:** the pin is removed and the asset goes back to the unmatched pool.
- **Unicode file names:** they are never used on disk, so nothing breaks.
- **Re-planning after decisions:** decisions with the same `code` and `asset` are kept, so the creator is not asked twice.
- **9:16 safe zones:** image and video cards sit inside the existing `Card` within `SafeZone`, so captions stay clear.

## Testing

**Unit** (`tests/test_editor.py`, no network and no LLM):
- `align_lines` on synthetic words;
- `snap_cuts`, and beat detection on a generated 120 BPM click track (soundfile writes it to tmp);
- `crop_loss` and the focus clamp;
- the duplicate check on a perceptual hash of a resized copy;
- fit: the rate steps, the `cut_line` order, and holds never pushing the length over the target;
- match: pins win, `order_lock` monotonic, keyword fallback;
- decisions: drop excludes without deleting files (`tmp_path` assert);
- router validation with `TestClient` and the token.

**Integration:**
- `python -m editor.cli plan <fixture> --no-llm`, then `build`, then `make_video.py --no-llm`, on a fixture of 3 generated PNGs, a 4 s test clip made with FFmpeg `testsrc` and a sine-wave music file, all created in `tmp_path`. This test is marked `slow` and run by `smoke_test.py --editor`.
- The browser flow (Playwright, one at a time, effects on and off) is part of Wave 2 E.
