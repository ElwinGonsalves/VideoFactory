# Requirements: Kiro showcase and pitch (lane F, Wave 3)

## Summary

This is the Kiroween entry, due 2 December. The judges score impact, how well Kiro was used, design, innovation and presentation. This lane makes the Kiro work visible and checkable in the repo: specs, steering, hooks and MCP that do real work on this codebase. It also produces the pitch Short with the product itself.

## Functional requirements

**R1 Specs.** Every feature has `.kiro/specs/<feature>/requirements.md`, `design.md` and `tasks.md`, and they match what was built:
- shared data model;
- own-assets editor;
- series workspace;
- public asset vault;
- cold-spot detector;
- series episode to Stitching Room;
- haunted effects;
- studio UI v3;
- this showcase.
Deviations found in review are written into the design, and finished tasks are ticked with where they were proven.

**R2 Steering.**
- Always included: what the product is and who it is for (`product.md`), the stack and commands (`tech.md`), and where code lives (`structure.md`).
- Included by file match: the studio UI rules, the Haunt safety rules, and the asset licence rules.
- Manual: a pitch and demo playbook, run as a slash command.

**R3 Hooks** in the v1 schema (`.kiro/hooks/*.json`):
- asset validation when a project's `script.json` or `edit.json` is saved;
- ruff and the covering tests when a Python file is saved;
- a secret guard before git commit or push and at the end of a turn;
- the Haunt safety check when the effects change;
- a gate after each spec task;
- the design review hooks.
The legacy `.kiro.hook` files were removed after their v1 `*.json` replacements landed.

**R4 MCP.** A VideoFactory MCP server gives the agent read-only access to:
- the styles;
- Boneyard search with licences;
- data search;
- a series' memory;
- the Ghost Critic report;
- the asset check;
- ffprobe of a render.
It needs no new dependency. `.kiro/settings/mcp.json` stays gitignored, and the committed example has placeholders only.

**R5 Pitch Short.**
- Made through the app's own Create (From Script) and Render flow.
- One of the 12 credited Lemo-Opuscar styles.
- 9:16, 60 s or less.
- Checked with ffprobe.

**R6 Docs.** `docs/HOW_WE_BUILT_IT_WITH_KIRO.md` and `docs/DEMO_SCRIPT.md` (a shot list for screen-recording the full flow).

**R7 Safety.** No secret goes into any committed Kiro file. The Halloween effects and their safety rules keep working.

## Acceptance criteria

1. `pytest -q` passes, including `tests/test_kiro_tools.py`.
2. Each hook script, run by hand, gives the documented result.
3. The MCP server answers `initialize`, `tools/list` and `tools/call` over stdio.
4. ffprobe of the pitch MP4 shows H.264, AAC, 1080x1920 and a duration of 60 s or less.
5. `secret_guard.py --worktree` reports the tree clean before each commit.
