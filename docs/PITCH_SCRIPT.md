# Pitch script (16:9, YouTube)

A trailer for VideoFactory, made by VideoFactory. Slug `videofactory-pitch-yt`, style `news_breakdown`, 1920x1080, voice en-US-AndrewNeural at the default rate, grounding off. The 58 s vertical Short (`projects/videofactory-pitch`) is separate.

## Narration (one paragraph per scene, pasted verbatim into From Script)

This trailer was written, voiced, cut and rendered by the app you are about to see.

Meet VideoFactory: one haunted studio that turns an idea into a finished video.

Create starts with a topic. Type an idea, or paste your own script.

Pick a look from the style picker, from clean explainers to woodcut and newsreel.

Found a video you love? Paste its link, and the SÃ©ance learns its style.

It reads pacing, captions and structure into a Style Blueprint you can reuse.

Batch turns a spreadsheet into videos, and checks every row before anything renders.

The Schedule is the Witching Hour: pre-flight checks, then staggered uploads.

Everything lands in Dracula's Vault, with a phone preview, quality frames and metadata.

The Grimoire plans whole series, with a bible, a concept map and continuity between episodes.

Episode two remembers episode one, so your whole channel stays coherent.

Bring your own clips, photos and music to the Stitching Room.

A match board pairs each file with a line, and the surgeon's notes explain every cut.

Nothing changes until you approve it, and every approval comes with an Undo.

Missing a shot? The Boneyard searches public archives and shows each licence badge.

Flip the commercial-safe switch, and the credits are written for you.

Before rendering, the Ghost Critic forecasts where viewers will drop off.

One click fixes a cold spot, and an exact undo puts the file back.

Nine engines sit behind one button, from Remotion and Manim to hand-drawn whiteboards.

Twelve lemo styles add woodcut, newsreel, pixel RPG and shadow puppet looks.

Lemo-Opuscar by Lemomo, LemoLab, is credited on every one of them.

These clips are real app renders, each made in a different style.

The Laboratory's How it's made panel shows which engine and steps made each video.

Publishing reaches YouTube, Instagram and TikTok, and defaults to unlisted so nothing goes live by accident.

The Halloween interface has bats, lightning and ghosts, but safety comes first.

Flashes are rate-limited, a calm switch turns everything off, and jump scares stay off by default.

VideoFactory was built with Kiro: specs wrote the plan, and steering set the rules.

Hooks guard secrets and run tests, and property-based tests hunt the edge cases.

We stand on open source: Remotion, FFmpeg, Edge-TTS, Manim, handanim and many more.

Every project is listed in CREDITS.md. VideoFactory: stitch your next video tonight.

## Visuals per scene

`shot-*` are Playwright screenshots of this app, `clip-*` are 4.5 s muted cuts of renders the app made earlier, the rest are code-drawn visuals. Missing screenshots fall back to a drawn visual.

| Scene | Visual |
|---|---|
| 1 | clip-puppet-a |
| 2 | flow: One studio |
| 3 | shot-create (fallback diagram) |
| 4 | shot-style (fallback diagram) |
| 5 | shot-seance (fallback flow) |
| 6 | diagram: Style Blueprint |
| 7 | shot-batch (fallback flow) |
| 8 | shot-schedule (fallback timeline) |
| 9 | shot-library (fallback diagram) |
| 10 | shot-series (fallback diagram) |
| 11 | timeline: Series memory |
| 12 | shot-edit (fallback cutout) |
| 13 | diagram: Match board |
| 14 | flow: You decide |
| 15 | shot-assets (fallback timeline) |
| 16 | diagram: Licence gate |
| 17 | shot-ghost (fallback diagram) |
| 18 | flow: Cold Spot |
| 19 | shot-engines (fallback diagram) |
| 20 | clip-puppet-b |
| 21 | diagram: Credit |
| 22 | clip-payoff-a |
| 23 | shot-lab (fallback flow) |
| 24 | shot-publish (fallback diagram) |
| 25 | shot-haunt (fallback diagram) |
| 26 | flow: Safety switches |
| 27 | diagram: Built with Kiro |
| 28 | flow: Kiro workflow |
| 29 | diagram: Credits |
| 30 | diagram: Credits |

## Music

An ffmpeg `lavfi` sine-chord bed with a slow pulse, synthesized by `scripts/pitch_capture.py` into `projects/videofactory-pitch-yt/uploads/music/own-bed.wav` at volume 0.18. No library or third-party audio. Voice is Edge-TTS (Andrew).

## Reproduce

1. `.venv\Scripts\python.exe ui\server.py --port 8791 --no-browser` (never 8765).
2. `.venv\Scripts\python.exe scripts\pitch_capture.py media` for screenshots, clips and the bed. It needs `output/videofactory-pitch/*.mp4` and `output/payoff-matrix-101-mapping-choices-2/*.mp4`; absent clips are skipped.
3. `.venv\Scripts\python.exe scripts\pitch_capture.py project` calls `POST /api/projects/write` (mode script), then `PUT /api/projects/videofactory-pitch-yt` with the visuals, music and asset records.
4. Check `GET /api/coldspots/videofactory-pitch-yt` (forecast about 151 s), then `POST /api/projects/videofactory-pitch-yt/render`.
5. Validate: `ffprobe`, `ffmpeg -v error -i <mp4> -f null -` (no output).

## Result

- Render job `2b23a483a3` (log `ui/logs/2b23a483a3.log`): [1/6] voice + captions (news_breakdown, 16:9) ... [6/6] thumbnail + metadata, exit 0. Forecast 151.2 s.
- ffprobe: h264 1920x1080 yuv420p + aac, duration 150.57 s. Full decode (`ffmpeg -v error -i <mp4> -f null -`): no output.
- MP4: `output/videofactory-pitch-yt/videofactory-pitch-yt.mp4` (gitignored, not committed).
- Visual QA (step 4) flagged the cover and one early frame as content touching the frame edge. Not re-rendered.
- Not done: no screen recordings and no new style-sample renders. Clips are cut from existing renders. Ghost Critic and Laboratory screenshots timed out, so those scenes use drawn visuals. The Séance and style scenes show the Create page.

