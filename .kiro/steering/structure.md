---
inclusion: always
---
# Where things live

| Path | What |
| --- | --- |
| `make_video.py` | One project, from `script.json` to MP4: voice, music, engine, QA, thumbnail and metadata |
| `pipeline/` | Router (style to engine), visuals, render, QA, thumbnail, `coldspots.py` (the Ghost Critic rules and fixes) |
| `audio_pipeline/` | Voice, captions, music bed and ducking (audio is the master clock) |
| `editor/` | The Stitching Room: uploads, quality, beats, describe, match, fit, plan, build, proxies |
| `series/` | The Grimoire: store (SQLite), concept map, log, writer (continuity), planner |
| `vault/` | The Boneyard: `adapters/` (one per source), `data/` (OWID, World Bank), HTTP limits, cache |
| `common/assets.py` | The asset record, the licence table and gate, credits. The single licence gate lives here |
| `llm/` | Provider chain and tasks (write-script, metadata, vision) |
| `ui/server.py`, `ui/routes_*.py`, `ui/studio.py` | FastAPI: the API, the jobs, the studio status |
| `frontend/src/` | Studio UI: `pages/`, `components/` (`Haunt.tsx`, `ColdSpots.tsx`, `edit/`, `series/`, `vault/`), `lib/api*.ts` |
| `studio/` | Remotion compositions (`SceneView` and the visual types) |
| `engines/` | Engine adapters. Vendored clones are gitignored and recreated by `scripts/bootstrap.py` |
| `projects/<slug>/` | `script.json`, `edit.json`, `uploads/`, `assets/` (generated, gitignored), `qa/` |
| `output/<slug>/` | The rendered MP4, thumbnail and `meta.json` (gitignored) |
| `scripts/` | Doctor, smoke and E2E checks, browser checks, hook scripts (`check_assets`, `hook_tests`, `secret_guard`), the MCP server (`vf_mcp.py`) |
| `tests/` | pytest; `conftest.py` isolates the DB |
| `docs/` | ARCHITECTURE, FIRST_VIDEO_GUIDE, DEBUGGING, VAULT_SOURCES, HOW_WE_BUILT_IT_WITH_KIRO, DEMO_SCRIPT |
| `.kiro/` | specs (one folder per feature), steering, hooks (v1 `*.json`; the legacy `*.kiro.hook` files are disabled), `settings/mcp.example.json` |

A new feature gets a spec folder first (requirements, design, tasks), a router in `ui/routes_<feature>.py` included in `server.py`, and a page in `frontend/src/pages/` added to the nav.
