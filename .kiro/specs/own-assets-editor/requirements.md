# Requirements: Own-assets editor (lane A, "The Stitching Room")

## Summary

A creator uploads their own images, video clips, music, an optional voiceover and a script. They choose a target length (60 s or less, the Shorts format), an aspect ratio and a style. The system turns these into a Short of that length:

- It matches assets to script lines. The creator's pins win.
- It fits the timing: trimmed clips, image hold times, Ken Burns, and generated visuals or vault assets for the gaps.
- It loops or trims the music, ducks it under the voice and cuts on the beat where it can.
- It checks the quality of every asset.
- It recommends assets to drop, with reasons. It drops only what the creator approves.

The existing pipeline does the voice, captions, mix, render, QA and metadata. design.md records what already exists and what is new.

## Functional requirements

**R1 Project.** The creator starts an editor project with a title. It gets a `projects/<slug>/` folder, using the existing `title_slug`, and a plan file at `projects/<slug>/edit.json`.

**R2 Uploads.**
- The creator can upload images (jpg, jpeg, png, webp), video clips (mp4, mov, webm, m4v), music (mp3, wav, m4a, ogg, flac), one voiceover (the same audio types) and a script (pasted text, or a .txt or .md file).
- Files are stored under `projects/<slug>/uploads/`, and each becomes an `AssetRecord` with `origin = upload` and licence `user-owned`.
- When uploading, the creator confirms that they own the files or may use them. An optional author or credit can be added per asset.

**R3 Voice.**
- The default is TTS, using the existing Edge-TTS/Kokoro voices.
- The creator can instead upload their own voiceover. It is transcribed with the existing faster-whisper path, and the captions come from that transcript.
- If there is a voiceover but no script, the transcript becomes the script.

**R4 Settings.** The creator chooses:
- the target length: 15–60 s in 5 s steps, default 45;
- the aspect ratio: 9:16, 16:9 or 1:1, default 9:16;
- a style from the Remotion-rendered styles, default `concept_explainer`. Generated gap visuals are drawn in that style.

**R5 Quality check.** Every asset is checked before it is matched:
- **Unsupported or unreadable files** (ffprobe or PIL fails, or the codec is not supported) are excluded, with a reason.
- **Low resolution:** an image whose short side is below 720 px gets a warning, and below 480 px a drop recommendation.
- **Aspect mismatch:** the crop loss for the target aspect is reported. A subject-aware crop focus is computed from faces, or else from the area with the most detail.
- **Clips:** a clip shorter than 1.0 s gets a drop recommendation.
- **Duplicates:** an identical file, or a near-duplicate image (perceptual hash distance of 6 or less), gets a drop recommendation.
- **Music:** a track shorter than 5 s gets a warning (it will loop). Music with no detectable beat gets a note ("beat sync off").
- **Voiceover:** a voiceover longer than 60 s blocks the build, with a message saying how long it is.

**R6 Description.** Every visual asset gets a short description. The system tries the language model's vision first, then falls back to the file name, the creator's note and the video's spoken words. The UI says which method ran.

**R7 Matching.**
- Visual assets are matched to script lines with the language model. Without a model, keyword overlap is used.
- Pins win: an asset the creator pinned to a line stays on that line.
- With "keep my order" on, unpinned visuals keep their upload order along the timeline.
- Assets left unmatched are not forced in. They become drop recommendations ("not needed for any line").

**R8 Length fit.** The result is never longer than the target and at most 60.0 s.
- **TTS narration longer than the target:** the speech rate goes up, but not past +15%. If it is still too long, the plan lists lines the creator could cut. Nothing is cut without approval.
- **Narration shorter than the target:**
  - scenes get hold time: at most +1.5 s per scene, only on scenes with an image or clip;
  - the plan may add one filler card, a generated visual in the chosen style, at most 3 s;
  - the result is not stretched to fill the target exactly. The plan aims for target − 3 s to target, as far as holds allow.
- **Clips:** each clip is trimmed to its scene. The window chosen is the most active part of the clip, and starts at a shot cut where there is one.
- **Images:** each image is held for its scene, with Ken Burns. The direction changes from scene to scene, and the motion centres on the subject focus.
- **Gaps:** a line with no asset gets the generated visual for that line. If the creator picks it, it gets a vault search result instead.

**R9 Music.**
- The creator's music track is looped or trimmed to the video length, ducked under the voice (sidechain) and faded out.
- With beat sync on, the first strong beat is aligned to the first cut, and scene cuts are moved by up to +0.35 s to land on the next beat. Cuts are only ever moved later, never earlier.
- With no music uploaded, the existing mood library is used.

**R10 Recommendations.**
- The plan lists recommendations: drop, replace or recrop. Each has a reason and a severity.
- The creator decides on each one: approve, keep, or (for replace) choose a vault asset.
- An approved drop only removes the asset from the plan. The uploaded file is never deleted.
- Recommendations still pending at build time count as "keep".

**R11 Review and build.**
- The review step shows the timeline: line, asset or generated visual, duration and source. It also shows the fit summary (estimated length against the target), the open recommendations, and a credits preview.
- "Stitch it" writes `script.json`. Rendering uses the existing render job, with one render at a time.

**R12 Credits.** Uploads with an author, and vault assets that need attribution, are credited through the shared `apply_credits` and `credits_block`.

**R13 Cold Spot hand-off.** The built `script.json` is a normal project, so lane D's Cold Spot check and the Operating Table work on it unchanged.

## Non-functional requirements

- **Limits and disk.** Per file:
  - image: 25 MB
  - video: 400 MB
  - audio: 60 MB

  Per project: 2 GB in total and at most 60 files. Uploads are streamed to disk in 1 MB chunks, never read whole into memory.
- **Low memory.** Clip proxies are made with FFmpeg, one at a time. Remotion receives only proxies: H.264, 30 fps, at the target size, already trimmed. This keeps render memory close to what a normal video uses.
- **No new dependencies.** Beat detection uses numpy and soundfile. Face detection uses the OpenCV Haar cascade that the clipper already uses. Perceptual hashing uses PIL.
- **Accessibility.** Drag-to-pin has a keyboard alternative: a "Pin to line" select. Every control has a label, and the Haunt rules apply.

## Acceptance criteria

1. Uploading 3 images, 2 clips, 1 mp3 and a 6-line script creates `edit.json` with 6 asset records. Each record has `license_code = "user-owned"`, a `sha16`-based id and quality results.
2. A 400×300 image gets a `low_res` drop recommendation. A 1080×1920 image for a 9:16 target gets no aspect warning. A 1920×1080 image for 9:16 reports a crop loss of 68% or more, and a focus point is set.
3. Uploading the same file twice gives one `duplicate` recommendation. Approving it removes the asset from `matches`, and both files still exist on disk.
4. An asset pinned to line 3 is on line 3 after planning, both with the language model and with it disabled (`--no-llm`).
5. With a 45 s target and TTS, the built video is at most 45.0 s by `ffprobe`. With a 60 s target, it is at most 60.0 s.
6. A 70 s uploaded voiceover is rejected with a message that names its length. A 40 s voiceover gives a video of about 40.5 s, and its captions match the spoken words.
7. With a 20 s music track and a 45 s video, the track loops, and the mix stays under the voice (the existing mix check: voice-to-music difference of at least 10 dB in the narration spans).
8. With beat sync on and a track with a clear tempo, at least 60% of scene cuts land within 60 ms of a detected beat. The unit test uses a synthetic click track.
9. A line with no asset renders the generated visual in the chosen style. The UI marks it "generated".
10. One end-to-end render from uploaded assets plus one vault asset gives a valid MP4 (`render.validate_mp4`, H.264 yuv420p and AAC), within the target length. The description includes the vault asset's credit.
11. The browser test covers upload, plan, approve one drop, build and render, with effects on and with effects off.

## Out of scope

- Non-Remotion styles (lemo, manim, explainroo, clipper) for editor projects. They do not read the `video` visual type. Lemo support is in the backlog.
- More than one visual per script line. A line that needs two shots is split into two lines by the creator.
- Video longer than 60 s, and the 16:9 long-form template.
- Audio from the creator's clips (clips are muted), and a separate sound-design layer. The existing SFX auto cues still apply.
- Image generation models. "Generated visuals" means the code-drawn visual types the existing studio renders.
- Deleting uploaded files from the app.

## Assumptions

- "Pick a target length" means a ceiling the plan aims just under, not a length to pad up to exactly.
- The creator's own clips are used without their audio, so a voiceover does not clash with clip sound. A later option could keep clip audio.
