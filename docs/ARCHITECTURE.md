# Architecture

video-factory turns a prompt, a `script.json`, a scheduled job, or reference videos into a finished MP4 plus thumbnail and upload metadata. Rendering, voice, captions, music and media are local or keyless. The only network services are Edge-TTS, the open archives, and the language model you choose (Gemini free tier by default, Ollama for fully offline).

## Data flow

```text
                     ┌──────────── ui/server.py (127.0.0.1, token) ───────────┐
                     │ Create · Ideas · Batch · Library · Schedule · Settings  │
                     └──────────────┬─────────────────────────────────────────┘
                                    │ runs each action as a logged subprocess (ui/jobs.py)
 reference URLs ──► analyzer/analyze_reference.py ──► contact sheets, transcript, scenes.csv
                     (yt-dlp, ffmpeg, faster-whisper, PySceneDetect)
                                    │ llm.tasks.read_reference_frames (vision)
                                    ▼
                    analyzer/blueprints/<style>.json ──► llm.tasks.generate_ideas ──► ideas.json (5)
                                    │                                  user approval (Ideas tab)
 prompt ──► llm.tasks.write_script ─┴──────────────► projects/<slug>/script.json ◄── schedule.yaml
                                    │
                           make_video.py (orchestrator)
   1 audio_pipeline/make_voice_and_subs.py  Edge-TTS | Kokoro (GPU) ─► narration.wav 48 kHz
                                            faster-whisper (GPU)     ─► captions.json, timing.json
   2 audio_pipeline/mix_music_and_sfx.py    mood track + sfx.auto_cues ─► mixed_master.wav (-14 LUFS)
   3 pipeline/router.py                     style ─► engine, composition, transition, look
   4 pipeline/render.py + pipeline/qa.py    cover + 4 stills, pixel checks ─► qa/report.json
   5 Remotion (studio/) or engines/*        ─► output/<id>/<id>.mp4 (H.264 yuv420p + AAC, faststart)
     lemo_* styles: engines/lemo_opuscar_engine.py copies engines/lemo_film/ + film.json to assets/lemo/,
     node engines/lemo_opuscar/core/render/video.mjs ─► silent.mp4, engines.mux_audio adds our audio + captions
   6 pipeline/thumbnail.py + llm.tasks      ─► output/<id>/<id>.thumb.jpg, .meta.json
                                    │
   publisher/publish.py ── cookie (social-auto-upload) | api (official_apis.py) ──► YouTube / Instagram / TikTok
                       └── publisher/post_log.py: daily caps + post history (scheduler/state.sqlite)
```

Audio is the master clock: scene start/end times in `timing.json` come from the synthesized narration, and every engine sizes its video to `mixed_master.wav`.

## Folder map

| Path | Role |
| --- | --- |
| `make_video.py` | One-command orchestrator for a project folder |
| `common/` | Paths, hashing, JSON IO, subprocess/ffprobe helpers, CUDA DLL registration; `settings.py` for `.env` + `config/settings.json` |
| `llm/` | `providers.py` (Gemini, Ollama, OpenAI-compatible), `tasks.py` (ideas, scripts, metadata, frame reading), `cli.py` |
| `ui/` | `server.py` (FastAPI), `jobs.py` (subprocess jobs + logs), `studio.py` (pill/drawer progress, engine health, demo assets), `static/` (the old UI, served at `/classic`) |
| `frontend/` | The studio UI: Vite + React + TypeScript + Tailwind, built to `frontend/dist` and served at `/` |
| `analyzer/` | Reference analysis, blueprints, idea generation, approval |
| `audio_pipeline/` | TTS, word captions, music library + fallbacks, ducking + loudness, `sfx.py` |
| `media_pipeline/` | Keyless archive fetcher, URL-hash cache, offline textures |
| `pipeline/` | Router, render/QA/validation, `qa.py` pixel checks, `thumbnail.py` |
| `studio/` | Remotion: 4 video compositions + `Thumbnail`, shared components, `scripts/stills.mjs` |
| `engines/` | Manim, handanim, explainroo, clipper (speaker tracking), OpenMontage, Lemo-Opuscar (`lemo_opuscar_engine.py`); shared caption burn-in |
| `engines/lemo_film/` | Our MIT film page for the Lemo-Opuscar renderer: `index.html`, `film.js` (clock, hook card, captions), `kit.js` (layouts per visual type inside the safe zone of each aspect; all 12 looks checked at 9:16, 16:9 and 1:1), `looks/<id>.js` (one file per `lemo_*` style) |
| `scheduler/` | `schedule.yaml` + APScheduler daemon + `state.sqlite` |
| `publisher/` | `publish.py`, `official_apis.py`, `post_log.py`; vendored `social-auto-upload` |
| `scripts/` | `doctor.py`, `smoke_test.py`, `bootstrap.py`, `setup_repos.ps1/.sh`, `seed_music.py`, `install_skills.py`, `fetch_geo.py` |
| `.agent/skills/` | 69 SKILL.md files from 12 zero-API packs |
| `.kiro/` | `steering/` (rules Kiro follows), `specs/studio-ui-v3/` (requirements, design, tasks), `hooks/` (UI audit, lint + test); `settings/mcp.json` (local, from `mcp.example.json`) wires the handanim MCP server |
| `projects/<id>/` | `script.json` (committed); `assets/`, `qa/`, `props.json` (ignored) |
| `output/<id>/` | `<id>.mp4`, `<id>.thumb.jpg`, `<id>.meta.json` (ignored). `common/paths.py` resolves them and falls back to the v1 flat layout |
| `data/projects.db` | Library index, idea history, published URLs, analytics, Gemini token log (ignored) |
| `prompts/` | `script_templates.py`: `ScriptTemplateRegistry` with per-style beats |
| `batch/` | `sheet.py` (xlsx/csv/Google Sheets), `run.py` (one video at a time) |
| `config/` | `settings.json` preferences, `secrets/` OAuth files (ignored) |

Gitignored and recreated by `python scripts/bootstrap.py`: `.venv`, `node_modules`, vendored repos (`engines/openmontage`, `engines/explainroo`, `engines/clipper`, `engines/lemo_opuscar`, `publisher/social-auto-upload`), music MP3s, textures, the SFX library, caches, logs, `.env`, `config/`, cookies.

## v2 additions

**Project ids.** `common/slugs.py` builds 3 to 5 word kebab-case ids from the video **title only** and de-duplicates with `-2`, `-3`.

**Script templates** (`prompts/script_templates.py`). `REGISTRY.for_style(style, blueprint)` returns the native beats and visual hints: `concept`/`case_study` (Hook, Mechanism, Case Study, Takeaway Loop), `vox_documentary` (Cold Open, Archival/Map Context, Turning Point, Editorial Synthesis), `whiteboard`/`hand_drawn` (Problem Sketch, Step-by-Step Draw Cues, Recap), `stickman` (Character Setup, Escalation, Punchline), `long_form` (16:9, Hook, Intro, chapters, Summary & CTA) and `reference_blueprint` (beats read from `analyzer/blueprints/<style>.json`).

**Create modes.** *From Idea* calls `llm.tasks.write_script`. *From Script* calls `script_from_text`: `split_narration` cuts the user's text into scenes without changing a word and the model only returns visuals. `script.json` gains `grounded`, `sources` and `claims` (`{text, scene, verified, sources}`). Without Google Search grounding (free tier) every numeric claim is `verified: false`; `facts_to_verify` lists the unverified ones.

**Concrete visuals.** `pipeline/visuals.py` upgrades text-only scenes (headline, bullets, quote) per look, and the Remotion templates draw an illustration for every type even if the validator was bypassed. Visual types: `stat`, `counter`, `chart`, `flow`, `diagram`, `sketch`, `cutout`, `timeline`, `stickman`, `image` (Ken Burns), `map`, plus text-first `headline`, `bullets`, `quote`. New optional fields: `icon` (name from `studio/src/components/visuals/icons.tsx`), `draw_cues`, `events`, `pose` (idle, point, shrug, run, celebrate, panic, think), `bubble`. `pipeline/qa.py` adds a *center is mostly empty* check on the middle 55% of every non-cover frame.

**SFX.** `audio_pipeline/sfx_library/manifest.json` maps `whoosh`, `pop`, `paper_flip`, `chalk_draw`, `riser` (and the other clips) to locally synthesized CC0 WAVs with a measured peak. Cue level is the voice peak minus 12 dB, on scene cuts, reveals (stat, counter, chart, map, timeline, cutout, sketch, diagram) and a riser before the first case-study/turning-point scene.

**Storage.** Files live in `output/<id>/`; `data/projects.db` is the index (`projects`, `published`, `analytics`, `llm_usage`). The Library API is paginated (`GET /api/library?q=&style=&aspect=&page=`), one project at a time in the Inspector (`GET /api/library/<id>`), `GET /api/projects/<id>/stream` serves HTTP 206 and `GET /api/projects/<id>/download` is an attachment. `scripts/migrate_output.py [--root <repo>]` moves v1 files (safe to rerun).

**Errors and CORS.** Every API failure is `{detail, hint}`. CORS allows only `http://127.0.0.1:<port>` and `http://localhost:<port>`; the token is still required. The page times requests out (30 s, uploads 120 s) and turns network errors into "Server not reachable" messages.

**Scheduler guard** (`scheduler/guard.py`, `scheduler/builder.py`): keep-awake, Safe-Publish Gate (`needs_review`), pre-upload session checks with per-platform pause (`auth`, `platform_pause` tables in `state.sqlite`), and the relative-spacing builder.

**Spend guard** (`llm/usage.py`): tokens per call, estimated Rs from per-model prices and a USD to INR rate, monthly stop limit that pauses batches. **Alerts** (`common/notify.py`): Telegram and Discord.

## v3 studio UI

`frontend/` is a React app (hash routes `#/create`, `#/ideas`, `#/batch`, `#/library`, `#/schedule`, `#/settings`). `ui/server.py` serves `frontend/dist/index.html` at `/` with the session token injected, `/assets/*` and `/styles/*` from the build, and the old UI at `/classic`. Visual rules: `DESIGN.md`. Spec: `.kiro/specs/studio-ui-v3/`.

- `GET /api/studio`: one 2 s poll for the header Status Pill and the Activity Drawer: `now`, `running`, `queued`, `upcoming` slots from the schedule, `recent` jobs, `daemon`, and the 5 pipeline `nodes`. `ui/studio.py:parse_progress` maps `make_video.py`'s `[N/6]` markers and Remotion's `Rendered n/m` onto Script, Voice, Music+SFX, Render and QA.
- `GET /api/engines?refresh=`: health of the 9 stitched engines (cached 60 s). A down engine's detail names the checkout it was checked in.
- `GET /api/options`: styles, templates, voices and `lemo.available` (the Create page disables the Lemo-Opuscar cards when it is false).
- `GET /api/onboarding`: key status, engine summary and what Judge Demo Mode can show (`demo_assets()`, real files only).
- `GET /api/demo/batch`: the sample workbook validated like an upload.

Rendering inside OneDrive: `pipeline/render.py:public_dir()` mirrors `studio/public` to `~/.video-factory/remotion-public` and passes `--public-dir` (Remotion's bundler fails on OneDrive reparse points).

## Lemo-Opuscar engine

The 12 `lemo_*` styles render through [Lemo-Opuscar by Lemomo (LemoLab)](https://github.com/lemomo-ai/lemo-opuscar), cloned by `python scripts/bootstrap.py --engines` into the gitignored `engines/lemo_opuscar/`. Bootstrap runs only `npm install --no-audit --no-fund` and the `chromium-headless-shell` install inside the clone; it never runs the clone's `setup.sh` or its Python tiers. `pipeline/router.py` maps each style to `Route("lemo_opuscar", None, "phrase_box", theme=<lemo style folder>)`. The adapter writes `film.json` (scenes, visuals, timing, captions, look, a seed from the slug), copies our page from `engines/lemo_film/` and the scene photos next to it, and runs the clone's MIT `core/render/video.mjs`. Our audio pipeline, captions, thumbnail, metadata and Library stay in charge. After the film render, `qa()` takes the same cover + 4 QA stills as Remotion with `core/render/still.mjs`, each with a `?qa=bg` twin (ground and post effects only), and runs `pipeline/qa.py` on them into `qa/report.json`; captions are burned in later, so they are not in those stills, and `--strict-qa` fails the job after the mp4 is written. `stills()` also renders the style cards (`scripts/render_style_cards.py --lemo`). The engine is the 9th organ in Stitched Engines (optional); it counts as alive only when the renderer, its `node_modules` and the `chromium-headless-shell` revision named in its `playwright-core/browsers.json` are all installed.

**Licence.** The clone's code (`core/`, renderer, `lib.js`) is MIT and its fonts are OFL; we call it from the clone and do not vendor it. Its Markdown (`STYLE.md`, guides) and image prompts are CC BY-NC 4.0. They are never copied into this repo, logged or stored in `script.json`. For `lemo_*` styles, `llm/tasks.py:_lemo_direction` reads up to 2,500 characters of that style's `STYLE.md` at runtime and sends it only to the user's own LLM provider, as art direction for the user's own film. `style.json` metadata is JSON data under MIT. Every place the styles appear (Create cards, tab hints, docs, and as a tooltip on style names in Library, Render, Ideas and Activity) carries the credit line "Lemo-Opuscar by Lemomo (LemoLab)" linked to https://github.com/lemomo-ai/lemo-opuscar. If video-factory is ever offered as a commercial service, the runtime use of `STYLE.md` needs LemoLab's commercial licence.

## Studio (Remotion)

| Composition | Theme | Look | Default transition |
| --- | --- | --- | --- |
| `ConceptExplainer` | concept | dark gradient with drifting glow, glass cards, animated bars | fade (whip_pan for case_study, hard_cut for kinetic_type) |
| `VoxEditorial` | vox | paper-grain texture, white-bordered print photos, yellow highlighter, serif heads | paper_slide |
| `WhiteboardDraw` | whiteboard | grid board, sketch borders, stroke-dashoffset pen reveals | pen_draw |
| `UniversalCustom` | `props.theme` | any of the above or `minimal` | fade |
| `Thumbnail` | any | blurred video frame or sharp archive photo, scrim, accent edge, hook text | (still) |

Shared components (`studio/src/components/`): `SafeZone`, `Captions` (word_highlight / phrase_box / minimal_editorial), `SceneView` (headline, stat, bullets, chart, image, quote, flow, map), `MapView` (d3-geo Natural Earth projection over `public/geo/countries.geojson`, highlighted countries fill in one by one, auto-zoom for up to 4 countries), `Cover` (frame-0 hook card), `Transition`, `Background`, `primitives`.

**Frame 0 cover.** When `coverText` is set (from `cover_text`, else the first heading, max 5 words), frames 0–15 show a full-contrast hook card inside the safe zone, then dissolve over 0.25 s. Scene 0 never fades in, so the cover sits on a finished frame. Feeds and auto-thumbnails pick up this image.

**Safe zones** (`studio/src/format.ts`): 9:16 keeps 22% bottom, 15% right, 6% top/left free; other ratios 5%. Scene content stays above a 230 px caption band.

**Stills** are rendered by `studio/scripts/stills.mjs`: one bundle and one browser for all QA frames and the thumbnail.

## Visual QA (`pipeline/qa.py`)

Each QA frame is rendered twice: normally and with `qaHideContent` (background only). The pixel difference is exactly the content. Checks: content inside the 9:16 unsafe bands (>0.2% of the band), content touching the frame edge, an almost-empty frame, and cover contrast (luma std-dev ≥ 45). Results go to `projects/<slug>/qa/report.json`, with `<frame>.overlay.png` painting problems magenta. `--strict-qa` stops before the final render if anything fails.

## LLM layer (`llm/`)

`get_provider()` reads Settings. All three providers support JSON-schema output, retries with backoff on 429/5xx, and clear errors naming the setting to fix. Gemini tries the newer `interactions` endpoint, then `generateContent`, then each fallback model (`gemini_fallback_models`), and remembers the one that worked. Vision (`vision_json`) works with Gemini, OpenAI-compatible vision models, and Ollama vision models.

| Task | Input | Output (validated) |
| --- | --- | --- |
| `read_reference_frames` | contact sheets + what the first 3 s say | blueprint hook visuals, on-screen text, style notes, caption/transition picks |
| `generate_ideas` | blueprint + transcript/pacing notes + niche | 5 × {title, hook, angle, case_study, style, music_mood, why_it_works} |
| `write_script` | brief, style, aspect, duration, language | script.json (6–9 scenes, cover_text, facts_to_verify) |
| `write_metadata` | script narration | 3 titles, 3 hooks, thumbnail_text, description, ≤8 hashtags (#shorts first for YouTube), tags ≤480 chars, pinned comment |

Normalizers clip every string, coerce chart values to numbers, drop invalid visuals to headlines, and keep only ISO-A3 country codes, so model output can never break a render.

**Groq as the main brain.** Set `llm.provider: "groq"` and `llm.groq_model` (default `openai/gpt-oss-120b`; List Models in Settings shows what the key can use). Groq has JSON mode but no web grounding and its text models have no vision. `ChainProvider.grounded_research` therefore skips Groq and tries the next provider that can ground (Gemini in `fallback_providers`). If none can, it raises `GroundingUnavailable`, and the script is written ungrounded with every number marked unverified. `vision_json` callers need a deterministic fallback.

## Shared data model (Kiro spec `shared-data-model`)

- **Asset record** (`common/assets.py`). One dict for every upload, vault result and generated asset. It keeps the old `attribution.json` fields (`source`, `title`, `author`, `license`, `url`, `page_url`, `file`, `type`, `query`) and adds `id`, `kind`, `origin`, `license_code`, `commercial_ok`, `attribution_required`, `credit`, size/duration fields, `description` and a `data` payload for charts. `make_record` strips `key`/`api_key`/`token`/`client_id` from stored URLs. `license_allowed(code, commercial_only)` is the only licence gate: unknown, ND and Sampling+ never pass, and NC passes only with commercial-safe off. `apply_credits` adds one silent 2.5 s credits card when a used record needs attribution, and `build_meta` appends `credits_block` to the description.
- **Series tables** in `data/projects.db`: `series` (bible JSON), `series_concepts` (prerequisites), `episodes` (the log). They are created with `CREATE TABLE IF NOT EXISTS`, so an old database upgrades in place. Views and likes stay in `analytics`. CRUD and validation live in `series/store.py`.
- **Vault** (`vault/`): `search`, `fetch`, `data_search`, `data_fetch`, `sources_status`. Sources run on 4 threads with a 20 s budget. A failing or slow source is listed in `skipped`, never raised. Results are cached for 24 h in `vault/cache/` (gitignored). The registry is `vault/sources.py`; terms and limits per source are in [VAULT_SOURCES.md](VAULT_SOURCES.md).

## Public asset vault, the Boneyard (Kiro spec `public-asset-vault`)

- **Sources.** Media: Openverse, Wikimedia Commons, NASA, Smithsonian (CC0 only), Library of Congress, Internet Archive, Pixabay (`PIXABAY_API_KEY`) and Freesound (`FREESOUND_API_KEY`; its API is non-commercial, so it is skipped while commercial-safe is on). Data: Our World in Data and World Bank WDI (`vault/data/`). One adapter per source in `vault/adapters/`.
- **Network.** Every call goes through `vault/http.get_json`: a per-source minimum interval behind a lock (LoC 3.5 s, Freesound 1.1 s, Pixabay 0.7 s, others 0.3 s), a 20 s timeout, a 10 min pause after HTTP 429, a 1 h pause when loc.gov answers with its bot-check page. Errors carry a reason, never the URL, so a keyed URL never reaches a log, a cache file or the browser. Keys go in headers where the API allows it (Freesound, Smithsonian); Pixabay requires a query parameter, which is kept out of cache keys and records.
- **Licence gate.** Every result goes through `make_record` and `license_allowed`. Blocked records are only counted. `POST /api/vault/fetch` never trusts the posted record: it rebuilds it from the 24 h search cache by `id` and `url`, so a page cannot post a faked licence. The body's optional `commercial` (the search panel's switch, handed to callers as `onPick(record, {commercial})`) decides whether NC licences pass; without it the saved setting applies. OWID charts pass only when every data origin's licence passes the gate.
- **Render time.** `fetch_free_media.fetch` (used by `fetch_scene_media`) searches through `vault.search` with the current commercial-safe setting and downloads through `vault.fetch`, so archive photos in rendered videos carry `license_code` and `credit`.
- **API** (`ui/routes_vault.py`): `GET sources`, `PUT settings`, `GET search`, `POST fetch`, `GET picks/{slug}`, `GET data/search`, `POST data/fetch`, `POST credits`, all under `/api/vault`.
- **UI.** `#/assets` (The Boneyard): the full `VaultSearch` (kind tabs, source chips, commercial-safe switch, shape, data rows), picks into a project's `uploads/vault/`, a credits preview, and a sources panel with on/off switches and write-only key fields.
- **Seams**: `ui/routes_{edit,series,vault}.py` (`/api/<area>/ping`, `GET /api/vault/search`), the pages `#/edit`, `#/series` and `#/assets`, `frontend/src/lib/types-shared.ts`, and `components/vault/VaultSearch.tsx` with fixed props.

## Own-assets editor (Kiro spec `own-assets-editor`, page `#/edit`, "The Stitching Room")

The editor adds no render engine. It turns uploads plus a script into an ordinary `script.json`, which `make_video.produce` renders through Remotion. It is not a clipper mode: `engines/clipper_engine.py` cuts one source video to its densest speech window with its own audio and has no script, images, matching, length target or uploaded music. The editor reuses its `scene_cuts` (to start a clip window on a shot cut).

```
upload (ui/routes_edit.py -> editor/uploads.py)   streamed to projects/<slug>/uploads/<sha16><ext>, AssetRecord (user-owned)
plan   (python -m editor.cli plan <slug>)          quality -> describe -> script_from_text -> match -> fit -> recommendations
decide (POST /api/edit/<slug>/decisions)           drop = excluded (files stay), cut_line, recrop; fit recomputed, no LLM
stitch (python -m editor.cli build <slug>)         measure voice -> rate passes -> holds + beat snap -> proxies -> script.json
render (POST /api/projects/<slug>/render)          the normal make_video job
```

- **`projects/<slug>/edit.json`** is the editor's source of truth until Stitch: `script_text`, `lines`, `target_sec` (15-60, 5 s steps), `aspect`, `style` (Remotion styles only), `voice` (`{mode: tts, engine, voice, rate}` or `{mode: upload, asset}`), `music` (`{asset, mood, beat_sync, volume}`), `order_lock`, `pins` (asset id -> line), `assets` (AssetRecord + `role`, `note`, `stored`, `quality`, `described_by`, `excluded`), `matches` (one per line: `asset` or null, `source`, `visual` = the generated visual), `recommendations` (`action` drop/recrop/cut_line, `code`, `reason`, `severity`, `status`), `fit`, `built_hash`. It is written atomically (temp file + replace) by the router and the cli only. Edits return 409 while a plan or stitch job runs for that project, and Stitch returns 409 when `script.json` changed after the last Stitch (Cold Spot fixes); `force` overwrites. A save that changes the script lines or the style after planning sets `status` back to `draft` and clears `matches` and `fit` (they index the old lines), so Stitch returns 400 until Plan it runs again; recommendations stay so their approve/reject decisions carry over. A save with the same script text keeps the planned lines.
- **Quality** (`editor/quality.py`): unreadable files are kept but excluded; images under 720 px short side warn, under 480 px get a drop recommendation; crop loss `1 - min(src, dst) / max(src, dst)` with a focus point (OpenCV Haar faces when the installed OpenCV still has them, else the Sobel detail centroid clamped to 0.2-0.8); an 8x8 average hash flags near-duplicates (6 bits or fewer); clips under 1 s get a drop recommendation; a 2 fps motion profile picks the most active clip window; music under 5 s warns; a voiceover over 60 s blocks.
- **Describe and match**: vision through `get_provider().vision_json` in batches of 6, else the cleaned file name + the creator's note + a clip's first 25 spoken words. Pins always win; "Keep my order" spreads unpinned visuals along the timeline in upload order; otherwise one `generate_json` call (filtered: known ids only, one asset per line, score 0.35 or more), with keyword Jaccard (0.12) as the fallback. Unmatched visuals become "not needed for any line" drop recommendations.
- **Fit** (`editor/fit.py`, then measured in `editor/build.py`): the target is a ceiling. TTS speeds up in +5% steps to +15% (2 measured passes at most); still over, the build fails and lists the lines to cut. Under it, holds of up to 1.5 s go to photo/clip scenes, and one 3 s filler card (a generated visual of the cover text) is added when the result is still 6 s or more short. Beat sync (`editor/beats.py`: spectral flux, autocorrelation with a 120 BPM prior, a comb refinement of period and phase) starts the track at its first strong beat (`music.offset_sec`, `mix(music_offset=)`) and delays cuts by up to 0.35 s onto the next beat, only with time left under the target.
- **Proxies** (`editor/proxies.py`): photos become EXIF-rotated JPEGs at most 1.15x the frame; clips become muted H.264 yuv420p 30 fps files of the scene length (slowed to 0.8x at most, then the last frame holds). Both keep the source aspect: the card in `SceneView` crops with `objectFit: cover` at the focus point (`ImageView` also aims Ken Burns there, direction from `ken_burns`, cycling in/left/out/right).
- **Shared hunks**: `run_pipeline` with `voice.engine == "user"` converts the recording to 48 kHz, transcribes it with faster-whisper, aligns each line (`align_lines`, difflib over a window of the line's length +/- 40%), cuts the audio at line starts, pads `hold_sec` with silence and shifts the captions to match. `make_video` uses `script.music.file` instead of `choose_track` and credits it with `credit_line`. `pipeline/visuals.CONCRETE` includes `video`.

## Series workspace (The Grimoire, Kiro spec `series-workspace`)

A planning layer on the series tables. It renders and schedules nothing itself: episodes go through Batch.

- `series/concepts.py`: prerequisite layers (Kahn's algorithm, which is also the cycle check `store.set_concepts` uses: "concept map has a cycle: a -> b -> a"), per-concept status (covered, ready, locked) and the frontier (ready concepts in learning-path order).
- `series/planner.py`: `plan(series_id, count)` simulates coverage forward, so proposal k may teach what earlier proposals unlock. One language-model call writes titles, hooks and briefs; answers with unknown, covered or not-ready concepts (a concept may build on the one before it in the same episode), or that repeat an earlier episode (`is_repeat`, threshold 0.6), are dropped, and empty slots are filled from the path. With no model (or Groq and Gemini both failing) the path alone writes template proposals. `suggest_concepts` proposes a starter map and breaks any cycle. `python -m series.cli plan|suggest-concepts <id>` runs them as `llm` jobs and writes `data/series/<id>/` (gitignored).
- `series/writer.py`: `episode_brief` (audience, tone, hook format, concepts and what viewers already know, glossary terms with "define on first use", attached data charts with citations, the last 10 episodes not to repeat; at most 3,500 characters), `continuity_seconds` (the intro, recap, teaser and outro at 2.6 words per second) and `apply_continuity` (intro, "Previously: ..." after the hook, "Next time: ..." before the last scene, outro, the `series` stamp, the `#N` title suffix, chart visuals from attached data records, and claim scene indexes moved to match).
- `series/log.py`: `extract` reads the hook, the glossary terms found plus repeated capitalised phrases, the concepts and the topics from a script. `after_write` links the project and marks the episode written. `sync` (every `GET /api/series/<id>/episodes`) links scripts stamped with this series, refreshes the log when `script.json` is newer (never when `log_source` is `manual`), derives written/rendered/published from the files and the `published` table, and merges views and likes from `analytics`.
- **Batch hook-up**: a row with `series = <id>:<n>` uses the bible's style, aspect, mood, voice, language and length (minus the continuity seconds), the episode brief, and the continuity scenes; after `script.json` is written the episode log is filled (a log failure prints `[batch] series log: ...` and the row still succeeds). The Grimoire's hand-off builds such rows and calls `batch_run`, so validation, upload times and the job are the same as a spreadsheet's.
- `ui/routes_series.py` serves `/api/series`; `pages/Series.tsx` and `components/series/*` are the UI. `scripts/series_check.py` walks the main flow in a browser with effects on and calm.

## Cold Spot detector (the Ghost Critic, Kiro spec `cold-spot-detector`)

A check before rendering that marks where viewers are likely to drop off, with one-click fixes.

**Honesty note.** This is a heuristic forecast from `script.json` and its timing. It is not real viewer data, and the UI and the API say so every time (`disclaimer`). Each message quotes the measured value and the threshold. The 0-100 "warmth" score (`100 - 12 x frozen - 5 x chilly`) only sums up the spots; it is not a retention number. The check never blocks the Render lever.

- `pipeline/coldspots.py` is pure: `check(script, timing)` and `apply_fix(script, spot, fix)` do no I/O, no network and no language-model calls. A 40-scene check takes well under 300 ms.
- **Timing.** `assets/timing.json` counts as measured when it is newer than `script.json` and has the same number of scenes, or one more for make_video's credits card. Otherwise each scene is estimated: words / (2.6 x (1 + voice rate)), at least 1 s when there is narration, then `max(that, hold_sec)`, plus a 0.25 s gap. The report says which one it used.
- **Exclusions.** Credits scenes are never flagged. Intro and outro scenes are checked only for text_heavy. An image without `src` counts as a photo, because make_video fetches one.

| Rule | Fires when | Severity | Fixes |
| --- | --- | --- | --- |
| `slow_hook` | the hook (first `beat: hook` scene, else scene 1) opens with a filler ("in this video", "hey guys", "welcome", "today we", "let's talk about", "so,"; English only); the first sentence is over 14 words; there is no cover line; scene 1 is text-first and over 3.5 s | frozen for a filler, else chilly | `drop_filler` (only if 3+ words remain), `set_cover`, `make_concrete` |
| `long_scene` | over the type's limit: text-first 6 s, image 5 s, video 7 s, other 8 s; or over 2x the median scene (median of 2 s or more) | frozen at 1.5x the limit | `split_scene` (8+ words), `trim_hold` |
| `text_heavy` | heading + text + label over 12 words; over 4 bullets; over 18 bullet words; over 3 on-screen words per second | frozen when 2 limits are broken | `cut_text` |
| `low_motion` | a still (headline, bullets, quote, image with `ken_burns: none`, clip with `motion` under 0.08, without `punch_in`) over 4 s | frozen over 7 s | `make_concrete`, `add_motion` (Remotion and OpenMontage only) |
| `pacing_dip` | words per second under 0.65x the median (scenes of 3+ words, 4+ such scenes), or more than 1.5 s without voice | frozen under 0.45x | `split_scene`, `trim_hold` |

- **Fixes** are deterministic. `split_scene` cuts at the sentence boundary nearest the middle (else a clause, else the middle word) and keeps every word. The second half reuses a clip (with `trim_start` moved on), flips a photo's Ken Burns direction, or gets a concrete visual from `ensure_concrete`. `trim_hold` lowers `hold_sec` to the limit. `cut_text` keeps 3 bullets of at most 6 words, a 6-word heading and a 4-word label. `add_motion` sets `ken_burns: "in"` on a photo, or else `punch_in: true`. `SceneView` then scales the scene from 0.98 to 1.00 over 0.4 s, then to 1.06 by the end; `ensure_concrete` keeps the flag. `drop_filler` and `split_scene` change the narration, and the UI says so.
- **API** (`ui/routes_coldspots.py`): `GET /api/coldspots/<slug>` returns the report. `POST .../fix {spot_id, fix}` re-checks first and answers 409 when that spot or fix no longer exists, or while a job for the slug is running. `POST .../undo` returns 404 when there is nothing to undo. Before each fix, the exact bytes of `script.json` go to `projects/<slug>/.coldspots/undo-<n>.json` (10 slots, the oldest reused, order in `stack.json`; gitignored). Undo is byte-equal and deletes nothing. `script.json` is written through a temp file and `safe_replace`; a locked file gives 503.
- **UI** (`components/ColdSpots.tsx`): on the Operating Table under the scenes, with the spot count beside the Render lever, and in the Stitching Room step 5 after a stitch. With effects off, the frost is a static hatch with a text label. The frost shimmer and the ghost's single 2 s shiver run only with effects on and motion allowed. Fixes wait while the editor has unsaved edits. `scripts/coldspot_check.py` tests the check, one fix, Undo and the enabled lever, with effects on and calm.

## Combined flow: a series episode from your own files

The four features meet in one path. `scripts/e2e_check.py --url <test server>` drives it through the API with the real LLM, vault and renderer.

```
Grimoire   POST /api/series, PUT .../concepts, POST .../plan (llm job), POST .../proposals/accept
Batch      POST /api/series/<id>/handoff {mode: scripts}    write_script (Groq first) + continuity -> projects/<A>/script.json, episode linked to A
Stitching  POST /api/edit {series: "<id>:<n>"}              edit.json seeded from A's narration lines + the bible (length, aspect, style, mood)
           POST /api/edit/<B>/assets, .../plan, PUT pins, POST .../vault (Boneyard photo on a line), .../decisions
           POST /api/edit/<B>/build                         script.json stamped {series: {id, episode}}; episode re-linked from A to B
Critic     GET /api/coldspots/<B>, POST .../fix              estimated timing before the render
Render     POST /api/projects/<B>/render                    make_video; Cold Spot timing becomes measured; the log shows "rendered"
```

- The seed (`ui/routes_edit._episode_seed`) refuses an episode without a script (400) and an unknown one (404). The edit keeps its own slug; project A stays on disk and is no longer the episode's project.
- The re-link happens in `editor/build.py` through `series.log.after_write`. A log failure prints `series log: ...` and Stitch still succeeds.
- In the UI, a written episode on the Episodes tab has **Stitch With My Files**, which opens the seeded edit.
- The editor's length estimate counts spoken words (`editor/fit.spoken_words`: "Study-Study gives (3,3)" is 5). Stitch still measures the real voice and fails with the lines to cut when the estimate was low.

## JSON / YAML contracts

### `projects/<slug>/script.json`

```jsonc
{
  "title": "string (<=100 chars)",
  "cover_text": "2-5 word frame-0 hook ('' disables the cover)",
  "description": "string", "tags": ["..."],
  "style": "concept_explainer | case_study | kinetic_type | ui_demo | vox_documentary | editorial_map | news_breakdown | whiteboard | hand_drawn | sketch | explainroo | handanim | math_science | algorithm | clip_repurpose | hybrid_or_custom | openmontage | reference_blueprint | long_form | lemo_oscilloscope_math | lemo_transit_map | lemo_newsreel | lemo_chalkboard | lemo_watercolor | lemo_risograph | lemo_woodcut | lemo_shadow_puppet | lemo_pop_art | lemo_neon_tubes | lemo_ascii_crt | lemo_pixel_rpg",
  "aspect_ratio": "9:16 | 16:9 | 1:1",
  "music_mood": "chill | documentary | upbeat | dramatic",
  "caption_style": "word_highlight | phrase_box | minimal_editorial | none",
  "transition": "hard_cut | fade | whip_pan | paper_slide | pen_draw",          // optional; route/blueprint default
  "sfx": "auto | none | [{ \"file\": \"x.wav\", \"at\": 1.2, \"volume\": 0.6 }]", // default auto
  "platforms": ["youtube", "instagram", "tiktok"],
  "visibility": "unlisted | private | public",
  "voice": { "engine": "edge-tts | kokoro", "voice": "en-US-AndrewNeural | af_heart | ef_dora", "rate": "+5%" },
  "facts_to_verify": ["claims with numbers, shown in the Library"],
  "metadata": { "title": "...", "description": "...", "hashtags": [], "tags": [] },  // Library edits, kept on re-render
  "blueprint": "analyzer/blueprints/x.json", "approval": "approved", "idea": { },     // from approve_ideas
  "scenes": [
    {
      "beat": "hook | concept | case_study | takeaway | other",
      "narration": "spoken text for this scene",
      "visual": {
        "type": "headline | stat | bullets | chart | image | quote | flow | map",
        "heading": "...", "text": "...", "value": "7M+", "label": "...",
        "items": ["..."], "data": [{ "label": "2007", "value": 7 }],
        "countries": ["USA", "IND"],
        "src": "assets/<slug>/media/file.jpg", "credit": "author / license"
      },
      "media_query": "apollo 11 launch"   // openmontage engine fetches a keyless archive image
    }
  ],
  "manim": { "file": "engines/manim_scenes/example_scene.py", "scene": "ConceptGraph" },
  "handanim": { "file": "engines/handanim_scenes/whiteboard_scene.py" },
  "explainroo": { "project": "projects/<slug>/explainroo", "workers": 2, "quality": "fast", "watermark": false },
  "clip": { "source": "url-or-file", "min_sec": 15, "max_sec": 45, "speaker_tracking": false },
  "openmontage": { "pipeline": "documentary-montage", "theme": "vox" },
  "lemo": { "look": "newsreel" }   // optional; lemo_* routes set it from the style
}
```

Optional fields from the shared data model (old scripts are unchanged):

- `target_sec` and `edit`;
- `series: {id, episode}`;
- `assets: [AssetRecord]`, which lists every record a `scene.asset` or `music.asset` points at;
- `voice: {engine: "user", file}` and `music: {file, asset, offset_sec, beat_sync, volume}`;
- per scene: `hold_sec`, where 0 to 10 s of silence pads the scene, implemented in `build_narration`;
- per scene: `asset`, and the beats `intro`, `recap`, `teaser`, `outro` and `credits`. `validate_script` leaves `credits` scenes alone;
- visual type `video` (`src`, `trim_start`) and the image options `focus: {x, y}` and `ken_burns`.

### `assets/timing.json`, `assets/captions.json`

```json
{ "total_duration_sec": 4.978, "engine": "edge-tts", "voice": "en-US-AndrewNeural", "rate": "+0%",
  "scenes": [{ "index": 0, "start": 0.0, "end": 2.122, "text": "..." }], "narration": "narration.wav" }
```

```json
[{ "word": "Why", "start": 0.0, "end": 0.22 }]
```

### `audio_pipeline/music_library/manifest.json` and `assets/attribution.json`

```json
{ "tracks": [{ "file": "documentary/Hopeless - Jimena Contreras.mp3", "mood": "documentary", "upstream_mood": "sad",
  "bpm": null, "license": "...", "source": "...", "title": "...", "artist": "..." }] }
```

```json
{ "music": { "...manifest track..." }, "sfx": ["subtle_whoosh", "pop"],
  "media": [{ "source": "wikimedia", "title": "...", "author": "...", "license": "...", "url": "...", "page_url": "...", "file": "..." }] }
```

Music source order: local library → Archive.org public-domain search → Wikimedia Commons (CC0 / public domain / CC BY, never NC/ND) → any local mood. Downloads are added to the manifest.

### `output/<id>/<id>.meta.json`

```json
{ "slug": "concept-001", "file": "output/concept-001/concept-001.mp4", "aspect_ratio": "9:16",
  "title": "...", "title_variants": ["...", "...", "..."], "hook_variants": ["..."],
  "description": "...", "hashtags": ["#shorts", "#business"], "tags": ["..."], "pinned_comment": "...",
  "thumbnail_text": "...", "thumbnail": "output/concept-001/concept-001.thumb.jpg",
  "platform_targets": ["youtube"], "visibility": "unlisted", "music_attribution": "Music: ...",
  "facts_to_verify": ["..."], "qa_ok": true, "metadata_source": "llm | user | script" }
```

Upload description = description + hashtags + music credit (`publisher.publish.full_description`).

### `analyzer/blueprints/<style>.json`

BUILD_SPEC Module A's `style_blueprint.json`, plus measured `median_shot_sec`, `words_per_minute`, `sources`, `created`, and after the vision step `on_screen_text` and `visual_style_notes`. Work folder `analyzer/work/<date>-<style>/` holds `ref<N>/{media,frames,audio,transcript.json,scenes.csv}`, `analysis.json`, `ideas.json`, `IDEAS.md`, `approval.json`.

### `scheduler/schedule.yaml` and `scheduler/state.sqlite`

See `docs/SCHEDULER.md`. Tables: `jobs`, `uploads`, `events`, and `posts` (shared with `publisher/post_log.py`: every successful post from any path, used for daily caps).

### Settings

| File | Holds | In git |
| --- | --- | --- |
| `.env` | `GEMINI_API_KEY`, `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OLLAMA_HOST`, per platform: `YOUTUBE_CLIENT_ID/SECRET/ACCESS_TOKEN`, `INSTAGRAM_CLIENT_ID/SECRET/USER_ID/ACCESS_TOKEN`, `TIKTOK_CLIENT_KEY/SECRET/ACCESS_TOKEN`; `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `DISCORD_WEBHOOK_URL` | no (`.env.example` is) |
| `config/settings.json` | `llm` (provider, models, `grounding`, `gemini_tier`, `spend_limit_inr`, `usd_inr`, `prices`), `defaults`, `publish` (method/account per platform), `scheduler` (`keep_awake`, `safe_publish`, `pre_check_minutes`), `analytics` (`weekly`, `channel_url`), `clipper` | no |
| `config/secrets/` | `youtube_client_secret.json`, `youtube_token.json` | no |

## Caching

| What | Key | Location |
| --- | --- | --- |
| TTS per scene | sha256(engine, voice, rate, text) | `audio_pipeline/cache/*.wav` |
| Music loudness | sha256(file bytes) | `audio_pipeline/cache/music_lufs.json` |
| Archive media | sha256(url) | `media_pipeline/cache/` |
| Vault searches (24 h), data lists (30 d), data series (7 d) | sha256(version, source, kind, query, orientation, limit); never a key | `vault/cache/` (gitignored) |
| Remotion bundle | webpack cache | `studio/node_modules/.cache` |

## UI security

Binds to `127.0.0.1`. A random token per launch is embedded in the page and required on every `/api` call and media file; other websites cannot read it (same-origin policy), and a Host-header check blocks DNS rebinding. With `--host 0.0.0.0`, the page itself also requires the token (printed link). Secrets are write-only from the browser (masked on read), keys are allow-listed and single-line, file serving is restricted to `output/`, `projects/`, `analyzer/work/` and `studio/public/assets/`, and all job inputs are validated before they reach a subprocess argument list (never a shell).
