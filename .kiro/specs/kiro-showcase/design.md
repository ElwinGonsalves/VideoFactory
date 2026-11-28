# Design: Kiro showcase and pitch

## Hooks: thin JSON, real scripts

Each command hook calls a small, tested script in `scripts/`. Hook output reaches the agent: stdout on exit 0, stderr otherwise. So the scripts print short, actionable lines and never print a secret.

| Hook file | Trigger, matcher | Action |
| --- | --- | --- |
| `asset-validation.json` | PostFileSave, `projects/<slug>/(script\|edit).json` | `scripts/check_assets.py`, which reads the saved path from `file_path` in the event JSON on stdin |
| `tests-on-save.json` | PostFileSave, `\.py$` | `scripts/hook_tests.py` (saved path from stdin `file_path`, as above): ruff, then only the covering tests (`tests/test_<stem>.py` and test files that import the module) |
| `secret-guard.json` | PreToolUse `shell`, and Stop | `scripts/secret_guard.py --staged` (exit 2 blocks a `git commit` or `git push` while a `.env` value or key format is staged) and `--worktree` |
| `haunt-safety.json` | PostFileSave, `haunt-rules.ts` or `Haunt.tsx` | `node --experimental-strip-types frontend/scripts/haunt-rules.check.ts` |
| `spec-task-gate.json` | PostTaskExec | Agent prompt: lint, tests and tsc, map the cited ACs to checks, then an atomic commit with the results |
| `studio-ui-review.json` | PostFileSave, `frontend/src` | Agent prompts: the Impeccable detector and the 4-viewport UI audit (v1 forms of the legacy hooks) |

**Secret guard.** It compares added lines with the actual `.env` values, so it catches any key shape. The IDE's PreToolUse payload can lack the command text. In that case the guard warns instead of blocking, so the command that unstages the leak is never blocked itself.

## MCP: `scripts/vf_mcp.py`

- Stdio JSON-RPC 2.0, MCP `2024-11-05`, one JSON message per line. This follows the pattern of the bundled handanim server, with no SDK dependency.
- Tools call the same modules the studio uses: `vault.search`, `vault.data_search`, `series.store` and `series.writer.context`, `ui.routes_coldspots.get_report`, `scripts.check_assets.check`, `scripts.e2e_check.probe`.
- `stdout` is redirected to `stderr` while a tool runs, so a stray print cannot corrupt the protocol stream.
- Every tool is read-only, which is why the example config lists them in `autoApprove`.

## Pitch

1. `POST /api/projects/write` with `mode=script` (the Create page's From Script path), style `lemo_shadow_puppet`, 9:16, `duration` 58, mood `dramatic`, grounding off.
2. Review the scenes, and swap weak visuals through `PUT /api/projects/<slug>` (the Operating Table's save).
3. Render with `POST /api/projects/<slug>/render`.
4. ffprobe the MP4 and look at a contact sheet of frames.
