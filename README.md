# VideoFactory

**A haunted lab that stitches nine video engines into one app that writes, edits, critiques and schedules your Shorts.**

| | |
| --- | --- |
| Hackathon | Kiroween, category **Frankenstein** |
| Live demo | https://elwing010-videofactory.hf.space (access code in the Devpost form, for judges) |
| Demo video | https://www.youtube.com/watch?v=ikG0_0AGQUc |
| How Kiro built it | [docs/HOW_WE_BUILT_IT_WITH_KIRO.md](docs/HOW_WE_BUILT_IT_WITH_KIRO.md) and the [`.kiro/`](.kiro) folder (specs, hooks, steering, MCP) |
| Licence | MIT ([LICENSE](LICENSE)); third-party credits in [CREDITS.md](CREDITS.md) |

## Try the live demo

1. Open https://elwing010-videofactory.hf.space directly (the embedded view on huggingface.co does not load the app) and enter the access code.
2. **Start Judge Demo** opens a finished Short in Dracula's Vault. Six sample videos made by VideoFactory are preloaded.
3. Write a script from any topic in **The Laboratory**: a language model is connected on the server, no key needed.
4. Try **The Stitching Room**, **The Boneyard**, **The Grimoire** and the **Ghost Critic** (below).

The demo runs on CPU with publishing off, one render at a time and 6 jobs per hour per visitor, so a render can take several minutes. Hosting setup: [docs/DEPLOY.md](docs/DEPLOY.md).

## What it is

Video and Shorts production with a web UI. Type a topic (or paste reference videos to learn a style from), approve the ideas you like, and get a captioned, music-ducked, -14 LUFS H.264/AAC MP4 at 9:16, 16:9 or 1:1, with a code-rendered thumbnail and AI titles/hashtags, ready to upload (unlisted by default) to YouTube, Instagram or TikTok, now or on a schedule.

No Pexels and no paid APIs required. Voices come from Edge-TTS (free) or Kokoro (local, GPU), captions from faster-whisper (local, GPU), music from a bundled royalty-free library with Archive.org/Wikimedia fallbacks, sound effects are synthesized locally, footage comes from Wikimedia Commons, Archive.org and NASA (keyless), rendering from Remotion, Manim, handanim or explainroo (local). Writing (ideas, scripts, metadata) uses the Gemini or Groq free tiers, OpenRouter free models, Ollama for fully offline, or any OpenAI-compatible endpoint; if one fails (bad key, used-up quota) the next one with a key takes over. Uploads use browser cookies via social-auto-upload, or the official APIs once your apps are approved.

## Start in under 5 minutes

Needs Python 3.10+, Node 20+ and FFmpeg on PATH.

```powershell
git clone https://github.com/ElwinGonsalves/VideoFactory video-factory
cd video-factory
.\start.ps1            # macOS/Linux: ./start.sh
```

The first run creates `.venv`, installs Remotion and builds the studio UI (the minimum, a few minutes), then opens http://127.0.0.1:8765. Later runs start straight away. `.\start.ps1 -Full` also installs the optional extras (CUDA libraries for Kokoro and Whisper, the Explainroo/OpenMontage/clipper engines, the uploader, the music library, agent skills); `.\start.ps1 -Port 8766 -NoBrowser` picks another port.

Copy `.env.example` to `.env` to set keys (all optional; `GEMINI_API_KEY` or `GROQ_API_KEY` is needed to write scripts). The first-run guide offers **Judge Demo Mode**, which needs no API key: a sample Short, a sample Style Blueprint and a sample Batch preview. To write your own scripts, paste a free Gemini key in step 2 (or later in **Settings**), or point it at Ollama. Full walkthrough: [docs/FIRST_VIDEO_GUIDE.md](docs/FIRST_VIDEO_GUIDE.md).

Checks:

```powershell
.\.venv\Scripts\python.exe scripts\doctor.py       # health check
.\.venv\Scripts\python.exe scripts\smoke_test.py   # 5 s end-to-end render with checks
```

## The studio

- **The Laboratory (Create)**: from an idea or your exact script, pick a look from Style Picker cards (real frames from each engine), then render. "How it's made" sets the engine, captions, transitions and sound effects.
- **The Séance (Ideas)**: brainstorm from a topic, or learn a style's "DNA" from reference videos and approve the pitches you like.
- **The Stitching Room (Edit)**: your own clips, photos, music, optional voiceover and script, matched line by line and cut to 60 s or less. Change any line's picture (upload or search free images), write your own direction for a line, and approve or reject each suggested drop or cut.
- **The Grimoire (Series)**: a Shorts series with memory: a series bible, an episode log, a concept map of prerequisites, a next-episode planner and continuity (recap, teaser, episode numbers). Episodes hand off to Batch or the Stitching Room.
- **The Boneyard (Assets)**: licence-checked search over public media and datasets (see the module table).
- **Ghost Critic**: before rendering, marks likely drop-off points (slow hook, long scene, too much text, low motion, pacing dip) with one-click fixes and exact Undo. A rule of thumb, labelled as such, not real viewer data.
- **The Horde (Batch)**: drop an Excel/CSV sheet or paste a Google Sheets link; rows are checked before anything renders.
- **Dracula's Vault (Library)**: the video in a phone frame, QA frames, fact-check notes, download, publish, metadata, delete.
- **Witching Hour (Schedule)**: pre-flight checks, then a staggered builder for an overnight queue.
- **The Apothecary (Settings)**: keys, voices, platform logins, alerts, spend limit, and the switches for the Halloween effects and jump scares.
- **Haunted UI**: bats, ghosts you banish with a wand or a spoken spell, lightning and jump scares. At most 3 flashes per second, it follows the system's reduced-motion setting, and everything can be switched off.
- **Studio Status Pill → Activity Drawer**: what is rendering now (a 5-node stepper: Script → Voice → Music+SFX → Render → QA), what is scheduled next, and recent results with Open in Library / Retry.
- **Stitched Engines**: live health of every engine in the pipeline.

The previous UI is still at `/classic`.

## Frankenstein architecture

video-factory is a creature stitched from independent open-source organs. Each does one job and is swapped or skipped without touching the others:

| Organ | Engine | Job |
| --- | --- | --- |
| Brain | Groq / Gemini free tiers, OpenRouter, Ollama, OpenAI-compatible (fallback chain) | Ideas, scripts, titles, reading reference frames |
| Voice box | Edge-TTS or Kokoro | Narration |
| Ears | faster-whisper | Word-level captions (audio is the master clock) |
| Heart | FFmpeg | Music ducking, SFX, -14 LUFS, H.264 encode |
| Skeleton | Remotion | Concept, Vox, whiteboard and long-form compositions |
| Left hand | Explainroo | Rough.js whiteboard engine |
| Right hand | Manim | Math and algorithm animation |
| Eyes | WatchVideo + PySceneDetect | Reading reference videos into a Style Blueprint |
| Hands | Playwright (social-auto-upload) | Cookie-based uploads |
| Spine graft | [Lemo-Opuscar by Lemomo (LemoLab)](https://github.com/lemomo-ai/lemo-opuscar) | Renderer for the 12 `lemo_*` code-drawn film styles (newsreel, woodcut, shadow puppet, neon, pixel RPG and more) |

`pipeline/router.py` picks the organs for a style, `make_video.py` runs them in order, and `pipeline/qa.py` checks the stills for clipping and Shorts safe zones before the final render. The studio parses each job's log into the 5-node stepper (`ui/studio.py`).

## How Kiro built it

The full story, with the review loop, the parallel lanes and the experiments, is in [docs/HOW_WE_BUILT_IT_WITH_KIRO.md](docs/HOW_WE_BUILT_IT_WITH_KIRO.md).

- **Specs**: `.kiro/specs/` has one folder per feature (9 in all), each with requirements, design and tasks: the shared data model, the Stitching Room, the Grimoire, the Boneyard, the Ghost Critic, the series-to-Stitch flow, the haunted effects, the studio UI and the showcase. Every task cites the requirements and acceptance criteria it meets.
- **Steering**:
  - always on: `product.md`, `tech.md`, `structure.md` and `video-factory.md` (audio first, safe zones, the QA-stills loop, approval before rendering ideas);
  - by file match: `studio-ui.md`, `haunt-safety.md` (flash limit, scare gates, off switches) and `assets-licensing.md` (the single licence gate);
  - manual: `pitch-playbook.md`.
- **Hooks** (v1 `.kiro/hooks/*.json`):
  - licence check on every `script.json` or `edit.json` save;
  - ruff plus the covering tests on every Python save;
  - a secret guard that blocks a commit holding a `.env` value;
  - the Haunt safety check;
  - a gate after each spec task;
  - the design detector and the 4-viewport UI audit.
- **MCP**: our read-only `videofactory` server (`scripts/vf_mcp.py`: Boneyard and data search, series memory, Ghost Critic, asset check, ffprobe) and the handanim whiteboard server. See `.kiro/settings/mcp.example.json`; `bootstrap.py --mcp` writes your local copy.
- **Design process**: the visual system is in [DESIGN.md](DESIGN.md), product context in [PRODUCT.md](PRODUCT.md).

## What is in here

| Module | Entry point | Does |
| --- | --- | --- |
| Web UI | `start.ps1` → `ui/server.py`, React app in `frontend/` | Status Pill + Activity Drawer · Create · Ideas · Batch · Library (player, QA, metadata, publish) · Schedule (pre-flight, builder) · Settings (keys, platform logins, alerts, spend limit) |
| Orchestrator | `make_video.py` | voice → music + SFX → route → visual QA → render → thumbnail + metadata |
| Language model | `llm/` | Gemini / Ollama / OpenAI-compatible: ideas, scripts, titles, hashtags, reading reference frames |
| Analyzer | `analyzer/analyze_reference.py` | Reference links → contact sheets, transcript, shot pacing, vision → `style_blueprint.json` → 5 ideas → approval |
| Voice + captions | `audio_pipeline/make_voice_and_subs.py` | Edge-TTS / Kokoro → `narration.wav`, faster-whisper → word-level `captions.json` |
| Music + SFX | `audio_pipeline/mix_music_and_sfx.py`, `sfx.py` | Mood pick from `manifest.json`, `sidechaincompress` ducking, scene-change SFX, -14 LUFS |
| Media | `media_pipeline/fetch_free_media.py` | Render-time archive photos through the vault + `attribution.json`, hash cache, textures |
| Public asset vault | `vault/`, page `#/assets` (The Boneyard) | One licence-checked search over Openverse, Wikimedia Commons, NASA, Smithsonian, Library of Congress, Internet Archive, Pixabay and Freesound, plus Our World in Data and World Bank numbers for charts; commercial-safe filter on by default; unclear licences blocked; credits card and description credits generated automatically |
| Studio | `studio/` | Remotion: `ConceptExplainer`, `VoxEditorial`, `WhiteboardDraw`, `UniversalCustom`, `Thumbnail`; frame-0 cover, maps, transitions |
| Visual QA | `pipeline/qa.py` | Pixel checks for Shorts safe zones, clipping, empty frames, cover contrast |
| Engines | `engines/` | Manim, handanim (+ MCP), explainroo, long-to-short clipper (optional speaker tracking), OpenMontage, Lemo-Opuscar (`engines/lemo_film/` page + 12 looks) |
| Scheduler | `scheduler/run_scheduler.py` | `schedule.yaml` + APScheduler + `state.sqlite`, retries, shared daily caps |
| Publisher | `publisher/publish.py` | Cookie (social-auto-upload) or official API per platform, YouTube unlisted by default |

## Docs

- [FIRST_VIDEO_GUIDE.md](docs/FIRST_VIDEO_GUIDE.md): first render, the UI, keys, cookie login, test upload
- [ARCHITECTURE.md](docs/ARCHITECTURE.md): data flow, folder map, every JSON/YAML schema, UI security
- [DEBUGGING.md](docs/DEBUGGING.md): FFmpeg, TTS, GPU, Remotion, LLM, yt-dlp, engines, ducking, cookies
- [CONNECT_ACCOUNTS.md](docs/CONNECT_ACCOUNTS.md): YouTube and Instagram official APIs step by step, plus Telegram and Discord alerts
- [SCHEDULER.md](docs/SCHEDULER.md): pre-flight, builder, gate, caps, running at startup, inspecting state
- [BATCH_SHEETS.md](docs/BATCH_SHEETS.md): Excel / CSV / Google Sheets batches
- [ADDING_STYLES.md](docs/ADDING_STYLES.md): blueprints from reference videos, scene types, transitions, engines, skills
- [VAULT_SOURCES.md](docs/VAULT_SOURCES.md): the Boneyard's public sources, their terms and rate limits (checked 2026-11-28), the licence gate and how credits are built
- [DESIGN.md](DESIGN.md): the visual system

## Development

```powershell
.\.venv\Scripts\ruff.exe check . ; .\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe -m pytest
cd studio; npx tsc --noEmit; cd ..\frontend; npm run build   # tsc + vite build
```

## Licenses

Our code: MIT. Brand profile from [claude-code-video-toolkit](https://github.com/digitalsamba/claude-code-video-toolkit) (MIT, see `studio/LICENSE-claude-code-video-toolkit`). Remotion is free for individuals and teams of up to 3 people; larger companies need a [company license](https://www.remotion.dev/license). Music tracks come from the YouTube Audio Library via [short-video-maker](https://github.com/gyoridavid/short-video-maker) and are free to use, including in monetized videos; fallback tracks keep their own CC0 / public-domain / CC BY licenses, credited in the upload description. The `lemo_*` styles use [Lemo-Opuscar by Lemomo (LemoLab)](https://github.com/lemomo-ai/lemo-opuscar), cloned at setup and never copied in: its renderer code is MIT and runs from the clone; its style guides (CC BY-NC 4.0) are read at runtime only, as art direction for your own videos. Offering video-factory as a commercial service would need LemoLab's commercial licence (see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#lemo-opuscar-engine)). Map outlines: [Natural Earth](https://www.naturalearthdata.com/) (public domain). Archive and Boneyard media keep each item's own license, author and landing page, recorded in `attribution.json`; items that need attribution get an end credits card and a "Credits:" block in the upload description. Unclear licences are never used. Freesound's free API is non-commercial, so Freesound sounds only appear with commercial-safe off. Chart numbers cite Our World in Data or the World Bank (CC BY 4.0). See [docs/VAULT_SOURCES.md](docs/VAULT_SOURCES.md).
