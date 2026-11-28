# How we built it with Kiro

VideoFactory started as a single-engine Shorts renderer. For Kiroween it grew five features on top of it, built in waves on one integration branch:

- the Stitching Room (your own clips, photos, music and voice cut to 60 s or less);
- the Grimoire (a Shorts series with memory);
- the Boneyard (licence-gated public media and data from 10 sources);
- the Ghost Critic (pre-render cold spots with one-click fixes);
- the combined flow that joins them.

Kiro did the building. This page shows how, with the files you can open in the repo.

## Answers to the judging questions
Short, honest answers in the judges' order. The sections below hold the evidence.

1. **IDE, CLI, Web, Crew.** Only the Kiro IDE (agent workflows, specs, hooks, steering, MCP). The Kiro CLI, Kiro Web and Kiro Crew were not used. You asked for a Kiro CLI install to skip permission prompts. It was not done, and nothing was installed for it (see `.agents/tasks/kiroween/final-report.md`, not tracked). So there is no IDE-versus-CLI comparison to give.
2. **Custom agents.** There is no `.kiro/agents/` folder. What we used were workflow agents in the IDE: a planner, coder sessions and a reviewer. Lanes A to C ran in parallel in separate git worktrees, then D and E, then F. A reviewer step wrote `feat-<lane>-review.json` for each of foundation and A to F; all ended `APPROVED`, several after a second pass. See "The strategy" below. The submission-prep run used the same pattern (FEAT-001 to FEAT-006).
3. **Agent hooks.** Seven v1 hooks in `.kiro/hooks/` (table below). `scripts/hook_run.mjs` lets command hooks find Python from a fresh clone or a worktree. We tested the hook scripts by hand and in `tests/test_kiro_tools.py`. We did not observe the hooks firing inside the IDE during this build.
4. **Spec-driven development vs vibe coding.** 9 specs with numbered requirements and acceptance criteria, tasks that cite them, and a `spec-task-gate` hook. Designs were edited when code had to differ. Vibe coding was used for quick UI tweaks and small fixes, not for the five features. We have no controlled comparison.
5. **Steering.** 8 files with three inclusion modes (always, file match, manual). The one that mattered most was `haunt-safety.md`, scoped to `frontend/**`: it keeps a request like "make the effect scarier" inside the flash limit and the off switches. `tech.md` (exact Windows commands, port and one-heavy-run rules) saved the most repeated mistakes.
6. **MCP.** `scripts/vf_mcp.py` (7 read-only tools) and handanim, configured in `.kiro/settings/mcp.example.json`. The agent could look up series memory, vault records, cold spots and ffprobe output without a server or browser. We tested the server by hand over stdio. Loading it inside the IDE was not verified.
7. **Property-based testing.** `tests/test_properties.py` (hypothesis, 27 tests across 7 properties): the length fitter never exceeds the limit when the uncut estimate fits and keeps line order; a Cold Spot fix then Undo restores the file byte for byte; the licence gate never admits unknown, ND or unlisted licences; series numbers stay stable; `split_narration` keeps every word. Result: no counterexample found, so PBT caught no bug here. It guards the invariants against future changes.
8. **Kiro powers.** None used. There is no powers folder and no `skills-lock.json`. The packs under `.agent/skills/` are third-party agent skills for the app's own agents (installed by `scripts/install_skills.py`), not Kiro powers. Third-party tools used outside Kiro are listed in [CREDITS.md](../CREDITS.md).

**Category.** We recommend **Frankenstein** (9 engines, Lemo-Opuscar, 10 public sources and several LLM providers behind one licence gate and one router). **Costume Contest** is the alternative, for the Halloween UI and its safety switches. One category is entered.
## The strategy: specs as contracts, lanes in parallel, a reviewer that says no

| Wave | What | How Kiro ran it |
| --- | --- | --- |
| 0 | Shared data model: asset record, licence gate, series tables, vault interface, router and page seams | One spec (`.kiro/specs/shared-data-model/`) that every later lane depends on. Building the seams first let three lanes start without touching each other's files |
| 1 | A own-assets editor, B series workspace, C public asset vault | Three agent sessions at once, each in its own git worktree and branch (`kiroween/own-assets`, `kiroween/series`, `kiroween/vault`), each with its own test port (8781 to 8783) |
| 2 | D Ghost Critic, then E end-to-end | D off the merged A and C. E drove the whole flow through the real API and fixed what broke at the joins |
| 3 | F this showcase and the pitch | Hooks, MCP, steering, the spec refresh, and the pitch Short rendered by the app |

Each lane was a step in a Kiro agent workflow:

1. A parent session hands one concrete instruction to a step session.
2. The step implements it, verifies it and commits it.
3. A separate review step reads the diff against the spec and writes `feat-<lane>-review.json` with a verdict and findings.
4. The implementing step fixes every finding, and the review runs again.

A lane is done only when the verdict is `APPROVED`. All six reviews (foundation and A to E) ended approved. Several needed a second pass:

- **Lane A, pass 1, found B1.** Saving a changed script after planning kept stale matches, so Stitch could build the old plan. The fix sets the plan back to draft and returns 400 from `/build`. A test now covers it.
- **Lane C's review found spec drift.** `VaultSearch.onPick` had gained an options argument that `design.md` did not show. It is fixed in the spec now.
- **Lane D could not prove AC 8** (render after a fix) inside its own lane. The task stayed unticked with a note, and lane E proved it: 6 spots, `trim_hold` applied, the render passed ffprobe, and the check after the render reported measured timing.

Rules the workflow enforced on every lane, written into each prompt and into steering:

- **One heavy run at a time** across all lanes: renders, Playwright, `ui_audit.py`. A lane takes a `heavy.lock` directory, writes its name in `owner.txt`, and removes the lock when the run ends, also on failure.
- **Nothing gets deleted.** Every lane appended to `deletions.md` what it deleted, or would have deleted but left.
- **The owner's server on 8765 is never touched.**
- **Commits are atomic,** and each message records the commands run and their results.

## Specs (`.kiro/specs/`, 9 features)

| Spec | Requirements | Notes |
| --- | --- | --- |
| `shared-data-model` | R1 to R11 | The foundation contract. Tasks are ticked with the commits that built them |
| `own-assets-editor` | R1 to R13 | 12 tasks, from streamed uploads to `smoke_test.py --editor` |
| `series-workspace` | R1 to R11 | Concept map (Kahn layers), log, writer continuity, planner |
| `public-asset-vault` | R1 to R9 | A terms check per source, dated, in `design.md` and `docs/VAULT_SOURCES.md` |
| `cold-spot-detector` | R1 to R7 | Rule thresholds in design, plus an "As built" section with the reviewed deviations |
| `series-to-stitch` | R1 to R6 | Written from lane E's run: the joins and the 5 bugs the E2E exposed |
| `haunted-effects` | R1 to R8 | The flash limit, scare gates, off switches and reduced motion, as testable rules |
| `studio-ui-v3` | R1 to R5 | The Halloween studio UI |
| `kiro-showcase` | R1 to R7 | This lane |

**Requirements and acceptance criteria are numbered** (R1, AC 1), and every task cites the ones it satisfies, for example `_(R4, R5; AC 6)_`. The `spec-task-gate` hook (below) makes the agent map those numbers to real checks before ticking a task.

**When the code had to differ from the design,** the design was changed, never left stale. Example: `trim_hold` in the Ghost Critic became `max(speech, limit)`, because `hold_sec` turned out to be a minimum scene length.

## Steering (`.kiro/steering/`, 8 files)

| File | Inclusion | What it stops the agent from getting wrong |
| --- | --- | --- |
| `product.md` | always | Who the user is, the promises (60 s or less, credits, no deletes) and the UI's names. Pulls in `PRODUCT.md` with `#[[file:PRODUCT.md]]` |
| `tech.md` | always | The stack, the exact Windows commands, the port and heavy-run rules |
| `structure.md` | always | Where each feature lives, and the recipe for adding one |
| `video-factory.md` | always | The video rules: audio is the master clock, safe zones, the QA stills, the style router, Mode 2's approval stop |
| `studio-ui.md` | `frontend/**` | Design tokens, one pumpkin button per view, accessibility floor, test ports |
| `haunt-safety.md` | `frontend/**` | The flash gap (400 ms), scare limits and switches. This keeps an "improve the spooky effect" edit from breaking photosensitivity rules |
| `assets-licensing.md` | vault, editor, `common/assets.py`, project JSON | The single licence gate, records, credits and key hygiene |
| `pitch-playbook.md` | manual (`/pitch-playbook`) | How to remake the pitch Short with the product |

## Hooks (`.kiro/hooks/`, v1 schema)

We started with three IDE 0.x `.kiro.hook` files. Kiro 1.0 moved hooks to `.kiro/hooks/*.json`, which have PascalCase triggers, regex matchers and `command` or `agent` actions. So we rewrote them in the v1 schema and added the ones this project needed. The legacy files are still in the repo, set to disabled, and each names its replacement.

| Hook | Trigger | Action |
| --- | --- | --- |
| `asset-validation` | PostFileSave on `projects/<slug>/script.json` or `edit.json` | `scripts/check_assets.py`. Errors: an asset the licence gate refuses, a missing credit or landing page, a scene pointing at an unlisted asset, an API key left in a URL |
| `tests-on-save` | PostFileSave on `*.py` | `scripts/hook_tests.py`: ruff, then only the pytest files that cover the file (its `test_<stem>.py` and every test that imports it). Seconds instead of the 50 s full suite |
| `secret-guard-commit` | PreToolUse, `shell` | `scripts/secret_guard.py --staged`. Exit 2 blocks `git commit` or `git push` while a staged line holds a value from `.env` or a known key format. It names the variable, never the value |
| `secret-guard-turn-end` | Stop | The same scan over unstaged and untracked files |
| `haunt-safety` | PostFileSave on `haunt-rules.ts` or `Haunt.tsx` | Runs `frontend/scripts/haunt-rules.check.ts` |
| `spec-task-gate` | PostTaskExec | Agent prompt: lint, tests, tsc, cite each AC's check, update design.md if needed, atomic commit with results |
| `impeccable-design-detector`, `ui-audit-after-frontend-edit` | PostFileSave on `frontend/src` | Agent prompts: the design detector, and the 4-viewport Playwright audit |

**Experiment: the secret guard and the IDE payload.** The secret guard came out of the user pasting real API keys into chat on day one. They went into `.env` only, but a pasted key in a commit is the obvious next accident. So the guard checks the actual `.env` values, which catches any key shape: Groq, Pixabay, Freesound.

The first version blocked every shell command while a secret was staged. That would also block `git reset`, the command that fixes the leak. The awslabs [Kiro IDE hook payload reference](https://awslabs.github.io/aidlc-workflows/reference/kiro-ide-hook-payload/) also reports that the IDE can send a shell PreToolUse event without the command text. The final rule:

- block only when the command is visibly a commit or push;
- warn when the event carries no command text;
- always let other commands through.

## MCP (`.kiro/settings/mcp.example.json`)

| Server | Why |
| --- | --- |
| `videofactory` (`scripts/vf_mcp.py`, ours) | Read-only tools over the studio's own modules (see below) |
| `handanim` | Whiteboard-scene tools for the hand-drawn engine |

The `videofactory` tools:

- `list_styles`;
- `vault_search`, with licence and credit per result;
- `data_search` (OWID and the World Bank);
- `series_memory` (the bible, the concept map, the episode log, or the writer context for one episode);
- `coldspots` (the Ghost Critic report);
- `check_assets`;
- `probe_video` (ffprobe).

With these, the agent can plan episode 4 from what episodes 1 to 3 covered, pick a CC0 photo, and check the cut before rendering, without a server or a browser. The server is plain stdio JSON-RPC (MCP 2024-11-05) in one file, the same approach as the bundled handanim server, so it adds no SDK dependency. While a tool runs, stdout goes to stderr, so a stray print in the pipeline cannot corrupt the stream. All tools are read-only, which is why the example auto-approves them.

`.kiro/settings/mcp.json` is gitignored. The committed example has placeholder paths and no keys.

## Unusual public resources

The Boneyard combines:

- 8 media sources: Openverse, Wikimedia Commons, NASA, the Smithsonian (CC0 only), the Library of Congress, the Internet Archive, Pixabay and Freesound;
- 2 data sources: Our World in Data and the World Bank WDI.

All of them sit behind one licence gate (`common/assets.license_allowed`). Every record carries its licence code, author and landing page. Credits end up on the scene, on an end card, and in the upload description. Data scenes cite the indicator. The 12 Lemo-Opuscar film looks are our own code on top of Lemo-Opuscar's MIT renderer, credited wherever they appear.

## The pitch video was made by the product
- 16:9 trailer: slug `videofactory-pitch-yt`, style `news_breakdown`, 1920x1080, h264 + aac, 150.57 s. ffprobe and a full decode were clean (commit 51ae56c).
- It went in through `POST /api/projects/write` (mode `script`), then `PUT /api/projects/videofactory-pitch-yt`, then `/render`. Clips are app renders and screen captures from `scripts/pitch_capture.py`. The music bed was synthesised with ffmpeg and the voice is Edge-TTS.
- The MP4 is in `output/`, which is gitignored, so it is not in the repo. Upload it to YouTube yourself. Narration and recipe: [PITCH_SCRIPT.md](PITCH_SCRIPT.md).
- The earlier 58.8 s vertical Short (`videofactory-pitch`) is separate.

## Numbers
- 182 commits on `integration`, each recording the checks it ran.
- 343 pytest tests passed at the last recorded run (commit 51ae56c), including the 27 property-based tests. Browser checks: `series_check.py`, `coldspot_check.py`, `edit_flow_check.py`, `vault_flow_check.py`, `nav_check.py`, `ui_audit.py` (61 of 61 views clean at the earlier run), with effects on and with `vf-calm=1`. These were not re-run for this docs change.
- `scripts/e2e_check.py` drives the full flow through the real API and ffprobes the MP4.