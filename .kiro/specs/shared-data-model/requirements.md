# Requirements: Shared data model (Wave 0)

## Summary

Lanes A (own-assets editor), B (series workspace) and C (public asset vault) are built in parallel on separate branches off `integration`. This spec fixes the shapes they share, so each lane can build and test against them without waiting for the others:

1. the **asset record**: one dict shape for every visual, sound or data asset (an upload, a vault result, or a generated visual), with its source, licence, author and credit;
2. the **series and episode schema** in `data/projects.db`;
3. the **vault search interface**, which the editor and the planner call;
4. the **`script.json` additions** that the editor, the series continuity and the credits card need;
5. the **integration seams** (routers, pages, nav entries, settings keys, gitignore lines), created once so the lanes do not edit the same lines.

The foundation coder implements this spec on `integration` before Wave 1 starts. Lanes may extend the shapes with optional fields. They must not rename or retype existing fields.

## Functional requirements

- **R1 Asset record.** `common/assets.py` defines `AssetRecord` (a `TypedDict`, total=False) and helpers. Every asset that can reach a video uses it, so `assets/attribution.json` `media` entries, vault results and editor uploads all have one shape. The existing attribution fields (`source`, `title`, `author`, `license`, `url`, `page_url`, `file`, `type`, `query`) keep their names and meaning.
- **R2 Licence normalisation.** `normalize_license(raw, url="")` maps any licence string or URL from the supported sources to one licence code from a fixed table. Each code carries `commercial_ok`, `attribution_required` and `allowed`. Anything it cannot map becomes `unknown`.
- **R3 Licence gate.** `license_allowed(code, commercial_only)` is the single check. `unknown`, all `nd` variants and `sampling+` are never allowed. `nc` variants are allowed only when `commercial_only` is false.
- **R4 Credits.** `credit_line(record)` returns one human-readable credit line. `credits_block(records)` returns the text for the video description. `apply_credits(script, records)` adds, replaces or removes a final credits card scene. The card appears only when at least one used record needs attribution.
- **R5 Series schema.** `common/db.py` gains three tables: `series`, `series_concepts` and `episodes`. They use the shapes in design.md and are created by the existing `SCHEMA` executescript (`CREATE TABLE IF NOT EXISTS`), so existing databases upgrade in place.
- **R6 Series store.** `series/store.py` provides CRUD for those tables with the validation rules in design.md. Lane B builds on these functions, and E wires them.
- **R7 Vault interface.** The `vault` package exposes `search`, `fetch`, `data_search`, `data_fetch` and `sources_status`, with the signatures in design.md. The foundation version already works for Wikimedia Commons, Internet Archive and NASA: it wraps the existing `media_pipeline/fetch_free_media.py` searchers, normalises their licences and applies the licence gate. Lane C adds the other sources behind the same functions.
- **R8 Script additions.** `script.json` accepts these optional fields: `scene.hold_sec`, `scene.asset`, the `video` visual type, `visual.focus` and `visual.ken_burns` for images, `voice.engine = "user"` with `voice.file`, `music` (a user track), `series`, `assets` (the records that scenes reference), `target_sec` and `edit`. It also accepts these new beats: `intro`, `recap`, `teaser`, `outro`, `credits`. Old scripts render unchanged.
- **R9 Hold time.** `audio_pipeline/make_voice_and_subs.build_narration` pads each scene with silence up to `hold_sec`, so a scene lasts at least that long. An empty narration with `hold_sec` is a silent card. This primitive is shared by the editor (image holds, filler cards), the credits card and the series intro and outro.
- **R10 Seams.**
  - `ui/server.py` includes three empty routers, `ui/routes_edit.py`, `ui/routes_series.py` and `ui/routes_vault.py`. Each router is owned by one lane.
  - The frontend gets 3 new pages: `edit` (The Stitching Room), `series` (The Grimoire) and `assets` (The Boneyard). Each has a placeholder component and a NAV entry.
  - `scripts/nav_check.py` and `scripts/ui_audit.py` list the new pages.
  - `common/settings.py` gains the `vault` defaults and the new env keys.
  - `.gitignore` gains `vault/cache/` and `projects/*/uploads/`.
- **R11 Credits in metadata.** `make_video.produce` gathers the used records: the pruned `media/attribution.json` entries, plus the entries in `script.assets` that some `scene.asset` or `music.asset` points at. It calls `apply_credits` with them before the voice step. `build_meta` appends `credits_block` to the description, so the upload description credits every used asset, including data charts, which have no media file.

## Non-functional requirements

- No new Python or npm dependency.
- No secret appears in a record, a cache file, a log line or an error message. API keys go in request headers or params only, and are scrubbed from any URL stored in a record.
- Everything written by the shared code stays inside the repo: `vault/cache/`, `media_pipeline/cache/`, `projects/<slug>/` and `data/`.
- Tests never touch the real `data/projects.db` (the `tests/conftest.py` fixture already redirects `db.DB_PATH`) and make no network calls (searchers are monkeypatched).

## Acceptance criteria

1. `normalize_license` maps each of these inputs to the code in brackets: "CC BY-SA 4.0" (`cc-by-sa`), "https://creativecommons.org/licenses/by/4.0/" (`cc-by`), "Public domain" (`pdm`), "CC0" and Openverse `cc0` (`cc0`), Openverse `by-nc` (`cc-by-nc`), "CC BY-ND 2.0" (`cc-by-nd`), "" (`unknown`), and "NASA media (generally public domain; see guidelines)" (`pd-us-gov`).
2. `license_allowed("cc-by-nc", commercial_only=True)` is False and `license_allowed("cc-by-nc", commercial_only=False)` is True. `license_allowed("unknown", False)`, `license_allowed("cc-by-nd", False)` and `license_allowed("sampling+", False)` are all False.
3. `credit_line` on a CC BY record contains the title, author, source label, licence label and page URL. On a `user-owned` record with no author it returns "".
4. `apply_credits` called twice on the same script leaves exactly one scene with `beat == "credits"`. Called with only CC0 and user-owned records, it leaves none.
5. A test DB created with the new `SCHEMA` has the 3 tables. `store.create_series` followed by `store.get_series` round-trips the bible. Creating a second series with the same name gives the id `<slug>-2`.
6. `store.add_episode` assigns the next number (1, 2, 3...). Linking one `project_id` to two episodes raises `ValueError`.
7. With the searchers monkeypatched, `vault.search("chess", kinds=("image",))` returns `AssetRecord`s that all have `license_code`, `commercial_ok`, `credit` and `source`. Records with an `unknown` licence appear only in the `blocked` count. A searcher that raises is listed in `skipped` with a reason and does not fail the call.
8. A second identical `vault.search` call within the TTL makes no searcher call. The cache file is under `vault/cache/`, and `git check-ignore` confirms it is ignored.
9. `build_narration` with scene texts `["hi", ""]` and hold times `[0, 2.0]` produces a second scene of at least 2.0 s.
10. `GET /api/edit/ping`, `GET /api/series/ping` and `GET /api/vault/ping` return `{"ok": true}` with the session token, and 401 without it.
11. Opening `#/edit`, `#/series` and `#/assets` shows each page's heading. `nav_check.py` covers 10 pages (90 transitions). `ui_audit.py` includes the 3 views. Haunt effects stay on, and the off switch still works.
12. Existing checks still pass: ruff, pytest, `tsc --noEmit`, the frontend build, and `smoke_test.py` (an old script renders unchanged).

## Out of scope

- The features themselves (A, B, C, D). Only the shapes, stubs and seams are in scope.
- A global, cross-project asset library table. Assets live in each project's `edit.json` and `attribution.json`. Revisit if series need shared asset packs.
- Migrating old `attribution.json` files. The new fields are optional, and readers default them.
- The Groq provider switch. It is a separate task, but its consequences for callers are noted in design.md.

## Assumptions

- `data/projects.db` stays the one index database. Series data is small and relational, so it belongs next to `projects` and `analytics`, not in YAML.
- New `script.json` fields are optional, so `/api/projects/write`, Batch and old projects are unaffected.
