# Design: Shared data model (Wave 0)

## Overview

This design adds one record shape for assets (`common/assets.py`), three tables for series (`common/db.py`, with CRUD in `series/store.py`), and one search interface for public assets (the `vault/` package). It also adds a few optional `script.json` fields and the empty routers and pages that each Wave 1 lane fills in.

Everything extends code that already exists:

- `attribution.json` already stores `source`, `title`, `author`, `license`, `url`, `page_url` and `file` for archive photos, so the asset record is a superset of that entry.
- `fetch_free_media.py` already searches Wikimedia, Internet Archive and NASA, so the first vault implementation wraps those searchers instead of rewriting them.
- `build_narration` already makes an empty scene 1 s of silence, so `hold_sec` generalises that rule.

**Stack (locked).** Python 3.11+, FastAPI `APIRouter`, `sqlite3`, `requests` and numpy, all already installed. Frontend: React 19 + TypeScript + Tailwind v4 with the primitives in `components/ui.tsx`. No new dependencies.

**Ownership.** Each new file has one owner, so the three lanes never edit the same lines:

| File | Created by | Then owned by |
| --- | --- | --- |
| `common/assets.py` | foundation | foundation (lanes may add optional fields only) |
| `common/db.py` series tables, `series/store.py` | foundation | B |
| `vault/` package | foundation (3 sources) | C |
| `ui/routes_edit.py`, `frontend/src/pages/Edit.tsx`, `frontend/src/lib/api-edit.ts` | foundation (stub) | A |
| `ui/routes_series.py`, `frontend/src/pages/Series.tsx`, `frontend/src/lib/api-series.ts` | foundation (stub) | B |
| `ui/routes_vault.py`, `frontend/src/pages/Assets.tsx`, `frontend/src/lib/api-vault.ts` | foundation (stub) | C |
| `hooks.ts` PAGES, `Shell.tsx` NAV, `App.tsx` PAGES map, `nav_check.py`, `ui_audit.py` | foundation | nobody in Wave 1 |

## 1. Asset record (`common/assets.py`)

```python
class AssetRecord(TypedDict, total=False):
    id: str              # "upload:<sha16>" | "<source>:<source_id>" | "gen:<slug>:<n>"; stable, unique
    kind: str            # image | video | audio | data   (audio covers music, sfx and voice)
    origin: str          # upload | vault | generated
    source: str          # upload | openverse | wikimedia | nasa | smithsonian | loc | internetarchive
                         # | pixabay | freesound | owid | worldbank | generated
    source_id: str       # id inside that source (Commons file title, NASA nasa_id, Pixabay id...)
    title: str           # <= 200 chars
    author: str          # <= 200 chars, "" when unknown
    author_url: str
    license: str         # the licence text as the source gave it (kept for audit; old field name)
    license_code: str    # one code from LICENSES below
    license_url: str
    commercial_ok: bool
    attribution_required: bool
    credit: str          # credit_line(record), filled by make_record()
    url: str             # download URL (never contains an API key)
    thumb_url: str       # preview URL for search results (Pixabay allows temporary display only)
    page_url: str        # landing page, required for every vault record
    file: str            # file name inside the project's assets/media/ once fetched; old field name
    mime: str
    width: int
    height: int
    duration_sec: float
    bytes: int
    description: str     # source caption, the user's note, or the LLM description (<= 400 chars)
    tags: list[str]
    query: str           # the search that found it (old field name)
    type: str            # legacy alias of kind for image/video (old field name; written for old readers)
    fetched_at: str      # ISO-8601 UTC
    data: dict[str, Any] # kind == "data" only: DataPayload below
```

`DataPayload` (charts with real numbers):

```python
{"indicator": "SP.POP.TOTL", "title": "Population, total", "unit": "people", "entity": "India",
 "points": [{"label": "2021", "value": 1414203896.0}, ...],   # <= 24 points, numeric values only
 "citation": "World Bank, World Development Indicators (SP.POP.TOTL)", "url": "https://data.worldbank.org/..."}
```

A data record converts to a chart scene visual with `assets.chart_visual(record)`, which returns `{"type": "chart", "heading", "label": unit, "data": points[-8:], "credit": citation}`. The existing chart visual reads `data`, `heading` and `label`. The credit is added for the credits block.

**Helpers** (pure, unit tested):

- `make_record(**fields) -> AssetRecord`. It requires `id`, `kind`, `origin` and `source`. It clips strings, fills `license_code` with `normalize_license(license, license_url)`, fills `commercial_ok` and `attribution_required` from the table, `credit` with `credit_line`, `type` from `kind`, and `fetched_at`. It removes any query parameter named `key`, `api_key`, `token` or `client_id` from `url`, `thumb_url` and `page_url`. A missing required field raises `ValueError` (a programming error, so it stays fatal).
- `normalize_license(raw, url="") -> str`. Checks run in this order:
  1. A creativecommons.org URL path (`/licenses/by-sa/4.0/` gives `cc-by-sa`, `/publicdomain/zero/` gives `cc0`, `/publicdomain/mark/` gives `pdm`).
  2. Openverse short codes (`cc0`, `pdm`, `by`, `by-sa`, `by-nc`, `by-nd`, `by-nc-sa`, `by-nc-nd`, `sampling+`, `nc-sampling+`).
  3. Free text, case-insensitive and ignoring the version: "cc0", "public domain" or "no known restrictions" gives `pdm`; "cc by-nc-sa" gives `cc-by-nc-sa`, and so on; "pixabay" gives `pixabay`; "nasa" or "us government work" gives `pd-us-gov`; "attribution" with "creative commons" gives `cc-by`.
  4. Anything else gives `unknown`.
- `license_allowed(code, commercial_only) -> bool`. True only if the code's `allowed` is true and, when `commercial_only` is set, `commercial_ok` is also true.
- `credit_line(record) -> str`:
  - attribution required: `“{title}” by {author or 'unknown author'}, {SOURCE_LABEL} ({LICENSE_LABEL}) {page_url}`;
  - attribution not required: `{title}, {SOURCE_LABEL} ({LICENSE_LABEL})`;
  - `user-owned` with an empty author: `""`; with an author: `{title} by {author}`.
- `credits_block(records) -> str`. It starts with `"Credits:"`, then one `- <credit_line>` per record with a non-empty credit, de-duplicated by `id`, keeping order. The block is capped at 4,000 characters (YouTube's description limit is 5,000). Past the cap it adds `- and N more (see attribution.json)`.
- `apply_credits(script, records) -> bool`. It removes every scene with `beat == "credits"`. Then, if any record has `attribution_required`, it appends this scene:

  ```json
  {"beat": "credits", "narration": "", "hold_sec": 2.5, "visual": {"type": "bullets", "heading": "Credits", "items": ["Photo: Ada L. / CC BY 4.0 / Wikimedia", "..."]}}
  ```

  The card holds at most 5 short lines (`{kind label}: {author} / {licence label} / {source label}`, each at most 60 characters, plus "+N more in description"). It returns True if it changed the script. `pipeline/visuals.validate_script` skips scenes with `beat == "credits"`, so the card stays readable text and is not turned into a diagram.
- `used_records(script, media_attribution) -> list[AssetRecord]` gathers what to credit (see Edge cases). Old attribution entries without `license_code` go through `make_record`, so they get one.

**Licence table** (`LICENSES: dict[str, License]`, where each `License` has `label`, `commercial_ok`, `attribution_required` and `allowed`):

| code | label | commercial_ok | attribution_required | allowed | note |
| --- | --- | --- | --- | --- | --- |
| `cc0` | CC0 | yes | no | yes | |
| `pdm` | Public domain | yes | no | yes | includes LoC "No known restrictions" |
| `pd-us-gov` | US public domain (NASA) | yes | no (credit given anyway) | yes | NASA: no endorsement implied, no logos or insignia |
| `cc-by` | CC BY | yes | yes | yes | |
| `cc-by-sa` | CC BY-SA | yes | yes | yes | the video becomes an adaptation under BY-SA; noted in the credit |
| `cc-by-nc` | CC BY-NC | no | yes | yes | needs commercial_only off |
| `cc-by-nc-sa` | CC BY-NC-SA | no | yes | yes | needs commercial_only off |
| `cc-by-nd`, `cc-by-nc-nd` | CC BY-ND / CC BY-NC-ND | — | — | **no** | we crop and re-time, which is an adaptation |
| `sampling+`, `nc-sampling+` | Sampling+ | — | — | **no** | retired licence with unclear terms |
| `pixabay` | Pixabay Content License | yes | no (credited anyway) | yes | no standalone redistribution, so it is only used inside videos |
| `owid-cc-by` | CC BY 4.0 (Our World in Data) | yes | yes | yes | data, cite the chart citation |
| `wb-cc-by` | CC BY 4.0 (World Bank) | yes | yes | yes | data |
| `user-owned` | Your own asset | yes | no | yes | the uploader declares ownership in the editor |
| `unknown` | Unclear licence | — | — | **no** | blocked always |

**Invariant ownership.** `common/assets.license_allowed` is the only licence gate. Every layer calls it: vault results are filtered before they are returned, `vault.fetch` re-checks before downloading, and the editor refuses a vault record that fails it. It is enforced in the shared module so no lane can bypass it with its own rule.

## 2. Series schema (`common/db.py` + `series/store.py`)

These statements are appended to `SCHEMA`:

```sql
CREATE TABLE IF NOT EXISTS series (
    id TEXT PRIMARY KEY,                    -- kebab slug of name, -2/-3 on clashes
    name TEXT NOT NULL,
    topic TEXT NOT NULL DEFAULT '',
    bible TEXT NOT NULL DEFAULT '{}',       -- JSON SeriesBible
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS series_concepts (
    series_id TEXT NOT NULL,
    id TEXT NOT NULL,                       -- kebab id, unique within the series
    label TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    prereqs TEXT NOT NULL DEFAULT '[]',     -- JSON list of concept ids in the same series
    position INTEGER NOT NULL DEFAULT 0,    -- display order
    PRIMARY KEY (series_id, id)
);
CREATE TABLE IF NOT EXISTS episodes (
    series_id TEXT NOT NULL,
    number INTEGER NOT NULL,                -- 1-based, unique within the series
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'planned', -- planned | written | rendered | published
    project_id TEXT UNIQUE,                 -- projects/<slug>; NULL while planned
    brief TEXT NOT NULL DEFAULT '',         -- what the planner asked this episode to cover
    hook TEXT NOT NULL DEFAULT '',
    concepts TEXT NOT NULL DEFAULT '[]',    -- concept ids taught
    topics TEXT NOT NULL DEFAULT '[]',      -- free-text topics covered
    key_terms TEXT NOT NULL DEFAULT '[]',
    recap TEXT NOT NULL DEFAULT '',         -- "Previously..." line used in this episode
    teaser TEXT NOT NULL DEFAULT '',        -- "Next time..." line used in this episode
    stats TEXT NOT NULL DEFAULT '{}',       -- manual {avg_view_pct, notes}; views/likes live in analytics
    assets TEXT NOT NULL DEFAULT '[]',      -- AssetRecords attached to the episode (vault charts, photos)
    log_source TEXT NOT NULL DEFAULT 'plan',-- plan | script | manual: who last filled the log fields
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (series_id, number)
);
CREATE INDEX IF NOT EXISTS episodes_project ON episodes(project_id);
```

SQLite does not enforce the `series_id` references (foreign keys are off in `connect()`), so `series/store.py` checks that the series exists on every write. Views and likes keep living in the existing `analytics` table, keyed by `project_id`, so the weekly yt-dlp sync and manual stats share one source. `episodes.stats` holds only what `analytics` cannot: `avg_view_pct` and `notes`. Manual views and likes go through `db.set_stats`.

**SeriesBible** (the JSON in `series.bible`). `store.validate_bible` checks it, and each field is optional with a default:

| field | type and limits | default |
| --- | --- | --- |
| `audience` | str ≤ 300 | "" |
| `tone` | str ≤ 200 | "" |
| `hook_format` | str ≤ 300 | "" |
| `style` | a key of `pipeline.router.ROUTES` (locked for every episode) | settings default style |
| `aspect_ratio` | 9:16 / 16:9 / 1:1 | "9:16" |
| `length_sec` | int 15..60 | 50 |
| `voice` | id in `common.voices.VOICE_IDS` or "" | "" (style default) |
| `music_mood` | chill / documentary / upbeat / dramatic | "documentary" |
| `language` | key of `common.voices.LANGUAGES` | "english" |
| `intro` | `{enabled: bool, text: str ≤ 80}` | `{enabled: false, text: ""}` |
| `outro` | `{enabled: bool, text: str ≤ 120}` | `{enabled: false, text: ""}` |
| `glossary` | list ≤ 100 of `{term: str ≤ 60, definition: str ≤ 240}`; terms unique, case-insensitive | [] |
| `platforms` | subset of youtube / instagram / tiktok | ["youtube"] |
| `number_in_title` | bool (adds " #N" to episode titles) | true |
| `notes` | str ≤ 2000 | "" |

Unknown keys are dropped. A value of the wrong type or out of range raises `ValueError("<field>: <rule>")`, and the router turns it into a 400 with that text.

**`series/store.py` API** (sync, short transactions, every function opens `db.connect()`):

```python
create_series(name: str, topic: str = "", bible: dict | None = None) -> dict   # name 1..80 chars
get_series(series_id: str) -> dict | None          # {"id","name","topic","bible","created_at","updated_at"}
list_series() -> list[dict]                        # + "episodes": count, "last_episode": int | None
update_series(series_id, *, name=None, topic=None, bible=None) -> dict   # bible replaces whole (validated)
set_concepts(series_id, concepts: list[dict]) -> list[dict]   # replace all; ids unique; prereqs must exist;
                                                              # cycle -> ValueError("concept map has a cycle: a -> b -> a")
get_concepts(series_id) -> list[dict]
add_episode(series_id, title, **fields) -> dict    # number = max + 1 unless `number` given and free
update_episode(series_id, number, **fields) -> dict  # allowed: title,status,project_id,brief,hook,concepts,
                                                     # topics,key_terms,recap,teaser,stats,assets,log_source
list_episodes(series_id) -> list[dict]             # ordered by number; JSON columns decoded
discard_planned(series_id, numbers: list[int]) -> int   # only status == planned; trailing numbers close up
episode_for_project(project_id) -> dict | None
```

Limits: `title` ≤ 120, `brief` ≤ 2000, `hook` ≤ 300, `recap` and `teaser` ≤ 160, `topics`, `key_terms` and `concepts` ≤ 20 items of ≤ 80 characters, and `status` must be in the enum. The store fails with these errors:

- unknown series or episode: `KeyError`, which the router turns into a 404;
- invalid field, or a `project_id` already linked to another episode: `ValueError`, which becomes a 400;
- a busy database: `sqlite3.OperationalError`. It propagates, and the router returns 503 with the existing hint.

The store does not log; the routers log failures through the existing unhandled-error handler.

## 3. Vault interface (`vault/`)

```text
vault/__init__.py   search, fetch, data_search, data_fetch, sources_status (the public interface)
vault/sources.py    SOURCES registry: name -> Source(kinds, needs_key, commercial_api, search_fn, terms)
vault/cache.py      JSON cache under vault/cache/ (gitignored)
```

```python
def search(query: str, *, kinds: tuple[str, ...] = ("image",), sources: list[str] | None = None,
           commercial_only: bool | None = None, limit: int = 12, orientation: str | None = None) -> dict
# -> {"query", "results": [AssetRecord], "blocked": int, "skipped": [{"source", "reason"}], "cached": bool}

def fetch(record: AssetRecord, dest_dir: Path) -> AssetRecord
# downloads (via media_pipeline.fetch_free_media.download_cached, so files land in media_pipeline/cache/ first),
# copies into dest_dir, fills file/bytes/width/height/duration_sec, appends to dest_dir/attribution.json

def data_search(query: str, *, sources: list[str] | None = None, limit: int = 8) -> dict
# -> {"query", "results": [{"source", "id", "title", "unit", "url"}], "skipped": [...]}

def data_fetch(source: str, indicator_id: str, entity: str = "World") -> AssetRecord   # kind == "data"

def sources_status() -> list[dict]
# -> [{"name", "label", "kinds", "enabled", "ready", "reason", "commercial_api", "terms", "rate_limit"}]
```

**Input validation**, in `search` itself, so the router and in-process callers get the same rules:

| input | rule | on failure |
| --- | --- | --- |
| `query` | required; stripped; 2..100 chars (Pixabay's limit) | `ValueError("query: 2-100 characters")` |
| `kinds` | non-empty subset of image / video / audio | `ValueError` |
| `sources` | names in `SOURCES`; None means all enabled ones | unknown name: `ValueError` |
| `limit` | 1..40 | clamped, no error |
| `orientation` | None / vertical / horizontal / square | `ValueError` |
| `commercial_only` | bool; None means `settings.load()["vault"]["commercial_only"]` (default True) | — |

**Behaviour.**

- In the foundation, sources run one after another, each with its own timeout of 20 s. Lane C moves them onto a thread pool of 4.
- A source that is disabled in settings, lacks its key, does not offer the requested kind, or is excluded because its API terms are non-commercial while `commercial_only` is on, is listed in `skipped` with a reason. It is not an error.
- A source whose request fails (network error, HTTP 4xx or 5xx, bad JSON) is also listed in `skipped`, with `"<source>: <error class> <status>"`, and is logged at WARNING to stderr. The search continues with the other sources.
- If every source is skipped, `results` is empty. The caller shows the `skipped` reasons; nothing raises.
- Each raw result goes through `make_record`. Records failing `license_allowed` are counted in `blocked` and never returned.
- Results are merged round-robin across sources (so one source cannot fill the page) and de-duplicated by `url`.

**`fetch` failures.**

- A licence that fails the gate: `PermissionError("licence <code> is not allowed")`. Fatal for that asset; the router returns 403.
- A download error: `requests.RequestException`, which propagates. The router returns 502 "could not download from <source>". The editor marks the gap as still empty, which is recoverable: the user can pick another asset.
- A file larger than 200 MB (checked by `Content-Length`, and again while streaming): `ValueError`, which becomes a 413.

**Cache.** The key is `sha256(source, kind, query.lower(), orientation, limit)`. The file is `vault/cache/search/<source>/<key>.json` and holds `{"fetched_at", "results": [raw]}`. The TTL is 24 h for every source: Pixabay requires caching for 24 h, and the same TTL keeps the other APIs light. Data indicator lists are cached for 30 days and data series for 7 days. A corrupt cache file is ignored and overwritten. The cache never stores API keys, because records are scrubbed by `make_record` and raw responses are stored after dropping any field whose name contains "key" or "token".

**Rate limits.** Each source has a minimum interval between requests inside one process: LoC 3.5 s, Freesound 1.1 s, Pixabay 0.7 s, and the rest 0.3 s. An HTTP 429 response skips that source for the rest of the call and for the next 10 minutes (kept in memory).

> `shortcut: the limiter is per process (the server and a render subprocess each count separately), upgrade to a file lock under vault/cache/ if LoC ever blocks us.`

**Foundation sources.** `wikimedia`, `internetarchive` (the existing `archive` searcher, renamed in records) and `nasa` come from `fetch_free_media.SOURCES`. Lane C adds `openverse`, `smithsonian`, `loc`, `pixabay`, `freesound`, `owid` and `worldbank` to `vault/sources.py`. The API terms behind each source are in `.kiro/specs/public-asset-vault/design.md`.

## 4. `script.json` additions

All of these are optional. An old script works unchanged.

```jsonc
{
  "target_sec": 45,                         // editor/series: the ceiling the fit aimed for (15..60)
  "edit": "projects/<slug>/edit.json",      // the editor plan that built this script
  "series": {"id": "game-theory-in-60", "episode": 4},
  "assets": [ /* AssetRecord */ ],          // every record a scene.asset or music.asset points at (uploads, vault
                                            // photos, data charts); the credits source of truth for this script
  "voice": {"engine": "user", "file": "projects/<slug>/uploads/<sha16>.wav"},   // or the existing edge-tts/kokoro shape
  "music": {"file": "projects/<slug>/uploads/<sha16>.mp3", "asset": "upload:<sha16>", "offset_sec": 0.0,
            "beat_sync": true, "volume": 0.22},   // replaces choose_track(); credited from attribution.json
  "scenes": [{
    "beat": "intro | hook | recap | concept | case_study | takeaway | teaser | outro | credits | other",
    "narration": "...",
    "hold_sec": 3.0,                         // scene lasts at least this long (silence padded); 0..10
    "asset": "upload:<sha16>",               // the AssetRecord shown in this scene, if any
    "visual": {
      "type": "video", "src": "assets/<slug>/media/<file>.mp4",   // NEW type, Remotion only (lane A)
      "trim_start": 0.0, "credit": "..."
    }
    // image visuals also accept "focus": {"x": 0.5, "y": 0.4} (0..1) and
    // "ken_burns": "in | out | left | right | none"
  }]
}
```

The new keys have these owners:

- **foundation:** `hold_sec` in `build_narration`, and the skipping of credits scenes in `validate_script`;
- **lane A:** `voice.engine == "user"` (in `run_pipeline`), `music` (in `make_video`), and `video` and `focus`/`ken_burns` (in `studio/SceneView.tsx` and `pipeline/visuals.CONCRETE`);
- **lane B:** the `series` stamp (written by the series writer). Readers ignore it if it is absent.

**`hold_sec` in `build_narration`.** Its signature gains `holds: list[float] | None = None`, aligned with `texts`. After a scene's audio, the function appends silence of `max(0, hold - len(audio)/48000)`. An empty text with a hold uses the hold instead of the fixed 1 s. `run_pipeline` passes `[float(s.get("hold_sec") or 0) for s in scenes]`, clamped to 0..10. The TTS cache is unchanged, because padding is applied after synthesis.

## 5. Seams for the lanes

- **Routers.** Each of `ui/routes_edit.py`, `ui/routes_series.py` and `ui/routes_vault.py` holds `router = APIRouter(prefix="/api/<edit|series|vault>")` with one `GET /ping`. `routes_vault.py` also gets the working `GET /api/vault/search` (query params `q, kinds, sources, commercial, limit, orientation`, returning the `search()` dict), so lanes A and B can call real search in Wave 1. `server.py` calls `app.include_router(...)` for each, at the end of the module. The token middleware already covers every `/api/` path. A router that needs the job manager imports it lazily inside the handler (`from ui import server; server.jobs.submit(...)`) to avoid a circular import.
- **Pages.** `hooks.ts` PAGES becomes `[...existing, 'edit', 'series', 'assets']`. The NAV entries are:
  - `edit`: label "The Stitching Room", plain "Edit", icon `Scissors`, blurb "Cut your own clips to length";
  - `series`: label "The Grimoire", plain "Series", icon `BookOpen`, blurb "Plan a Shorts series";
  - `assets`: label "The Boneyard", plain "Assets", icon `Bone`, blurb "Licence-safe public media".

  `MOBILE_MAIN` is unchanged, so the new pages sit in the More sheet. Each placeholder page renders the shared page header with its label and a one-line "coming in this build" notice.
- **Search panel.** `frontend/src/components/vault/VaultSearch.tsx` is a basic, working panel with this fixed props contract: `{kinds: ('image'|'video'|'audio'|'data')[]; onPick(record: AssetRecord): void; commercialOnly?: boolean; compact?: boolean; initialQuery?: string}`. It has a query field, a results grid, a licence badge and a "Use" button. A and B embed it as it is. C restyles and extends it without changing the props.
- **API helpers.** `frontend/src/lib/api-<edit|series|vault>.ts` each export typed wrappers over `api()` from `lib/api.ts`. Shared TS types for `AssetRecord` and `SeriesBible` go in `frontend/src/lib/types-shared.ts` (foundation), so A, B and C import the same types.
- **Settings.** `DEFAULTS["vault"] = {"commercial_only": True, "sources": {}}`. In `sources`, a name mapped to False disables that source, and a missing name means enabled. `SECRET_KEYS` gains `PIXABAY_API_KEY`, `FREESOUND_API_KEY` and `DATA_GOV_API_KEY`. `ENV_KEYS` gains `FREESOUND_CLIENT_ID`; it is not secret, but it is never logged either.
- **Gitignore.** Add `vault/cache/` and `projects/*/uploads/`. Uploaded user files stay on disk and are never committed.
- **Checks.** `scripts/nav_check.py` PAGES gets the 3 new pages, which makes 90 transitions. `scripts/ui_audit.py` gets the 3 views.

## LLM contract for the lanes

The configured provider becomes Groq, with Gemini kept in `fallback_providers`; that switch is a separate task. Callers must assume:

- `grounded_research` raises `GroundingUnavailable`, so scripts are ungrounded and numeric claims stay `verified: false`;
- `vision_json` may raise `LLMError`, because the Groq text model has no vision.

Every LLM call in A, B and D needs a deterministic fallback, and the UI says which path ran ("described from file names; the language model could not see images").

## Edge cases

- The same upload twice (same bytes) gets the same `upload:<sha16>` id, and the second copy is reported as a duplicate. The editor recommends dropping it.
- A vault record with an empty `page_url` is treated as `unknown` provenance and blocked. Every source must give a landing page.
- A licence text such as "CC BY-SA 3.0 IGO" maps to `cc-by-sa`, and the original text stays in `license`.
- Wikimedia's `Artist` field often contains HTML. It is stripped by the existing `_strip_html`, then clipped.
- **Records no scene uses.** `apply_credits` is passed only records that are used. `make_video` gathers them with `assets.used_records(script, media_attribution)`: the pruned `media/attribution.json` entries, plus the `script.assets` entries whose `id` is a `scene.asset` or `music.asset`, de-duplicated by `id`. Writers (the editor, the series writer) must put every record they reference into `script.assets`.

## Testing

All of these are unit tests in `tests/test_shared_model.py`, with no network:

- the licence mapping table (acceptance criterion 1) and the gate (criterion 2);
- `credit_line`, `credits_block` (cap and de-duplication) and `apply_credits` idempotence;
- the store: create, slug clash, bible validation errors, episode numbering, the duplicate `project_id` error, a concept cycle error, and `discard_planned` closing up the numbers;
- `vault.search` with monkeypatched searchers: blocked count, the skipped reason when a searcher raises, a cache hit, and key scrubbing;
- `build_narration` holds, with `synth_scene` monkeypatched to return a short wav;
- router pings with and without the token, using FastAPI `TestClient`, as in the existing `tests/test_security.py`.

The integration test is `smoke_test.py`: an old script renders unchanged.
