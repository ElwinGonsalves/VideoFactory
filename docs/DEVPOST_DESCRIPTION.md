# Devpost description (paste-ready)

Category: **Frankenstein**. VideoFactory stitches 9 render engines, Lemo-Opuscar, 10 public media and data sources and several LLM providers behind one licence gate and one style router. Costume Contest would be the alternative, for the Halloween UI with its safety switches. We enter one category only.

## Inspiration
Faceless Shorts and explainer creators juggle ten tools, stock sites with unclear licences and edits that run too long. We wanted one local studio that does the whole job and keeps every credit.

## What it does
- **The Laboratory**: write from an idea or keep your exact script, pick one of 32 looks, render a captioned, music-ducked, -14 LUFS MP4 at 9:16, 16:9 or 1:1 with a thumbnail and titles.
- **Ideas and Batch**: learn a style from reference video links, approve pitches, run Excel, CSV or Google Sheets batches.
- **Stitching Room**: your own clips, photos, music and voice, matched to script lines and cut to 60 s or less. Nothing changes until you approve it, and approvals can be undone.
- **Grimoire**: a series with memory (bible, concept map, episode log), so episode two builds on episode one.
- **Boneyard**: licence-gated search over Openverse, Wikimedia Commons, NASA, the Smithsonian, Library of Congress, Internet Archive, Pixabay, Freesound, Our World in Data and the World Bank. Credits are written for you.
- **Ghost Critic**: a heuristic that flags cold spots before rendering, with one-click fixes and exact undo.
- **Publish and Schedule**: YouTube, Instagram and TikTok, unlisted by default.
- **Haunted UI**: bats and lightning, flash-limited, reduced-motion aware, one-click off.

## How we built it
Python and FastAPI, React and Vite, Remotion, Manim, handanim, Explainroo, FFmpeg, faster-whisper, Edge-TTS and Kokoro, Playwright. Kiro IDE drove the build: 9 specs with numbered requirements, 8 steering files, 7 hooks, our own MCP server (7 read-only tools), parallel planner, coder and reviewer workflow agents in separate git worktrees, and property-based tests (27, no counterexample found). We did not use Kiro CLI, Web, Crew or powers. Details: `docs/HOW_WE_BUILT_IT_WITH_KIRO.md`.

## Challenges
Keeping licences honest across ten sources. Keeping heavy renders from colliding across parallel lanes. Making hooks work from a fresh clone and a worktree. Haunted effects that never break photosensitivity limits.

## Accomplishments
A full series-to-render flow driven through the real API. A judge demo mode (access code, publishing off, per-visitor limits). A 2:30 trailer rendered by the app itself.

## What we learned
Specs with numbered acceptance criteria made reviews concrete. A reviewer step that can say no caught real bugs (stale plans after a script edit, spec drift). Steering scoped to file patterns kept the Halloween effects safe.

## What's next
Verify the hooks and MCP server inside the IDE, host a permanent demo, add more engines.

## Built with
Kiro, Python, FastAPI, React, TypeScript, Vite, Remotion, Manim, FFmpeg, faster-whisper, Edge-TTS, Kokoro, Playwright, Gemini, Groq, Ollama, Lemo-Opuscar, hypothesis, Hugging Face Spaces, Docker.

## Links
- Demo video: YouTube link TBD (add after upload).
- Hosted app and access code: add to the private Devpost field.
- Repo: add your public GitHub URL.
