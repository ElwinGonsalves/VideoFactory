---
inclusion: always
---
# Tech stack and commands

## Stack

- **Python 3.10+** in `.venv`:
  - FastAPI UI server (`ui/server.py` plus `ui/routes_*.py`);
  - pipeline, editor, series, vault and scheduler modules;
  - SQLite in `data/projects.db`.
- **Rendering:**
  - Remotion in `studio/` (React and TypeScript);
  - Lemo-Opuscar films (`engines/lemo_film/`, run through the clone's MIT renderer);
  - Manim, handanim, Explainroo and the clipper;
  - FFmpeg for mixing, mux and H.264 + AAC encoding.
- **Voice and captions:** Edge-TTS or Kokoro, the user's own voice track (aligned with faster-whisper), and captions burned in.
- **Language model:** a provider chain in Settings, with Groq first on this machine, then Gemini, then Ollama offline. Keys live in `.env` only.
- **Studio UI:** `frontend/`, built with Vite, React 19, Tailwind v4, lucide-react and framer-motion (see `studio-ui.md`).

## Commands (run from the repo root, Windows paths)

| Goal | Command |
| --- | --- |
| Lint | `.venv\Scripts\ruff.exe check .` |
| Tests | `.venv\Scripts\python.exe -m pytest -q` (tests isolate the DB; never touch `data/projects.db`) |
| Frontend build (tsc first) | `cd frontend; npm run build` |
| Studio type check | `cd studio; npx tsc --noEmit` |
| Haunt rules | `node --experimental-strip-types frontend/scripts/haunt-rules.check.ts` |
| Health | `.venv\Scripts\python.exe scripts\doctor.py` |
| End-to-end render | `.venv\Scripts\python.exe scripts\smoke_test.py` |
| Full flow (series, editor, vault, critic, render) | `.venv\Scripts\python.exe scripts\e2e_check.py --url http://127.0.0.1:<port> --clip <mp4> --music <mp3>` |
| Asset licence check | `.venv\Scripts\python.exe scripts\check_assets.py projects\<slug>` |
| Test server | `.venv\Scripts\python.exe ui\server.py --port <8766 or 8780+> --no-browser` |

## Rules

- **Port 8765 belongs to the owner.** Never start, stop or test on it.
- **Heavy runs go one at a time:** renders, `smoke_test.py`, Playwright, `ui_audit.py` and `nav_check.py`.
- **Paths contain spaces**, so quote them.
- **Never add a dependency** for a few lines; the MCP server is plain JSON-RPC for that reason.
- **Never commit:** `.env`, `.kiro/settings/mcp.json`, cookies, `config/`, rendered MP4s. The `secret-guard` hook checks this.
- **Record the checks you ran,** and their results, in the commit message.
