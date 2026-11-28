# Design: Public Asset Vault (lane C, "The Boneyard")

## Overview

The vault fills in the `vault/` package that the foundation created: the same `search`, `fetch`, `data_search`, `data_fetch` and `sources_status` functions, with the same record shape and the same licence gate. Lane C adds seven more sources, runs sources in parallel, applies per-source rate limits, adds the two data sources, gives the Boneyard page and the reusable `VaultSearch` panel their full form, and routes the existing render-time photo fetch through the vault.

The editor and planner call `vault.*` in-process (Python) or `/api/vault/*` (browser). Neither knows any source's API.

**Stack (locked).** `requests`, `concurrent.futures.ThreadPoolExecutor(max_workers=4)`, stdlib `csv` and `json`, plus `common.assets` and `media_pipeline.fetch_free_media.download_cached`. Frontend: React + Tailwind primitives. No new dependencies.

## Source terms (checked 2026-11-27, re-checked 2026-11-28)

**Re-check on 2026-11-28** (task 1). Pages read and one light live request per API:

| Source | Checked at | Result | Decision |
| --- | --- | --- | --- |
| Openverse | `x-ratelimit-*` headers on `api.openverse.org/v1/images/` | 100/min burst, 1,000/day anonymous: unchanged. `license_type=commercial` still returns ND items, so the request uses `license=cc0,pdm,by,by-sa,by-nc,by-nc-sa` and the gate hides NC | keep |
| Wikimedia Commons | [API etiquette](https://www.mediawiki.org/wiki/API:Etiquette) | unchanged | keep |
| NASA | [Media usage guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/) | unchanged for media: not copyrighted in the US, no endorsement, no logos, third-party items marked with the holder's name. New section on AI ("SI") products: do not attribute generated claims to NASA. We credit NASA as the media source only | keep |
| Smithsonian | [api.data.gov developer manual](https://api.data.gov/docs/developer-manual/) | key 1,000/hour; `DEMO_KEY` 30/hour and 50/day per IP (the live answer reported `X-Ratelimit-Limit: 10`) | keep, CC0 only |
| Library of Congress | [Working within limits](https://www.loc.gov/apis/json-and-yaml/working-within-limits/) | 20/min JSON, 1 h block: unchanged. loc.gov answered this machine's automated requests with a Cloudflare bot-check page (HTTP 403) | keep; the vault never bypasses the check, it pauses LoC for 1 h with the reason "loc.gov sent a bot-check page" |
| Internet Archive | [Terms](https://archive.org/about/terms.php) | unchanged; search ~7 s and each metadata call ~8 s | keep; skip the metadata call for rows the gate blocks, ask for at most 6 rows |
| Pixabay | [API docs](https://pixabay.com/api/docs/) | 100 per 60 s per key (headers), 24 h caching, no permanent hotlinking, show the source: unchanged. `webformatURL` is now a temporary `pixabay.com/get/` URL that answered 429 to a page of thumbnails | keep; thumbnails use `previewURL` (cdn.pixabay.com) |
| Freesound | [API terms](https://freesound.org/help/tos_api/) | free access licence; commercial use of the API "negotiated on a case by case basis" | keep, non-commercial only |
| Our World in Data | [FAQs](https://ourworldindata.org/faqs) | OWID's own work is CC BY 4.0, but most data is third-party under its own licence; the indicator metadata (`origins[].license`) states it. Example: "life-expectancy" includes an origin under "JSTOR terms" | keep; a chart is usable only when every origin's licence passes `license_allowed(..., True)` and it is not `nonRedistributable` |
| World Bank | WDI source endpoint (`/v2/sources/2`) and [data licences](https://datacatalog.worldbank.org/public-licenses) | WDI CC BY 4.0, 1,498 indicators | keep |

No source was dropped. The same table, for users, is in `docs/VAULT_SOURCES.md`.

The original table from 2026-11-27 follows.

| Source | Endpoint | Auth | Rate limit | Terms that matter | Decision |
| --- | --- | --- | --- | --- | --- |
| Openverse | `api.openverse.org/v1/images/`, `/v1/audio/` | none | anonymous: **100/min burst, 1,000/day** (read from the `x-ratelimit-*` headers on 2026-11-27); page size ≤ 20 | each result carries its own CC licence and `attribution`; `license_type=commercial` and `license=` filters | **keep** |
| Wikimedia Commons | `commons.wikimedia.org/w/api.php` | none; a descriptive User-Agent is required (the existing `HEADERS`) | no hard read limit; requests must be serial and polite | per-file licence in `extmetadata` (`LicenseShortName`, `LicenseUrl`, `AttributionRequired`, `Artist`) | **keep** (exists) |
| NASA Images | `images-api.nasa.gov/search` | none | not published; keep it light | NASA media is generally not copyrighted, but it may not imply endorsement, logos and insignia are restricted, and some items are third-party | **keep**: `pd-us-gov`; block items whose description says "©" or "courtesy of" a non-NASA party |
| Smithsonian Open Access | `api.si.edu/openaccess/api/v1.0/search` | api.data.gov key (`X-Api-Key`); `DEMO_KEY` works, at much lower limits | api.data.gov default: **1,000/hour per key** | use only media with `usage.access == "CC0"` | **keep**: CC0 only |
| Library of Congress | `www.loc.gov/photos/?fo=json` | none | **20 requests/min** for the JSON API; going over means a **1 h block** | rights differ per item; only "No known restrictions on publication" or public domain is usable | **keep**: at least 3.5 s between calls, 1 search call plus ≤ 3 item calls; anything else is unclear and blocked |
| Internet Archive | `archive.org/advancedsearch.php`, `/metadata/<id>` | none | not published; keep it light | `licenseurl` per item | **keep**: require a CC0, PD mark or CC BY/BY-SA `licenseurl`. This is stricter than today's `rights:*public*` match, which is now treated as unclear |
| Pixabay | `pixabay.com/api/`, `/api/videos/` | `key` param (`PIXABAY_API_KEY`) | **100 requests / 60 s** per key | results must be **cached 24 h**; **no permanent hotlinking**, so files are downloaded; "show your users where the images and videos are from" when showing results; Content License allows commercial use without attribution | **keep**: download always, label results "Pixabay" |
| Freesound | `freesound.org/apiv2/search/text/` | `Authorization: Token <FREESOUND_API_KEY>` | **60/min, 2,000/day** (downloads 30/min, 500/day) | the API is free **only for non-commercial purposes**; each sound is CC0, CC BY, CC BY-NC or Sampling+ | **keep, non-commercial only**: `commercial_api = False`, so it is skipped when commercial-safe is on; HQ previews only (OAuth2 is not needed) |
| Our World in Data | `ourworldindata.org/api/search?q=&type=charts`, `/grapher/<slug>.csv?useColumnShortNames=true&country=~<ISO3>`, `/grapher/<slug>.metadata.json` | none | not published; light use with caching | OWID's own data and charts are CC BY 4.0; the metadata gives `citation` for third-party sources, which we always show | **keep**: `owid-cc-by`, cite `chart.citation` and the chart URL |
| World Bank | `api.worldbank.org/v2/source/2/indicator?format=json&per_page=2000`, `/v2/country/<iso>/indicator/<id>?format=json&mrv=24` | none | not published; light use | most indicators are CC BY 4.0 | **keep**: `wb-cc-by`; WDI only (source 2, 1,498 indicators); the indicator list is cached for 30 days and searched locally |

No source is dropped. Pixabay's music has no public API, so Pixabay is images and video only.

## Module layout

```text
vault/__init__.py      public interface (foundation signatures, unchanged)
vault/sources.py       Source dataclass + SOURCES registry
vault/http.py          get_json(source, url, params, headers) with per-source min interval, 429 cooldown,
                       timeout 20 s, key scrubbing for errors
vault/cache.py         (foundation) + data TTLs
vault/adapters/openverse.py, wikimedia.py, nasa.py, smithsonian.py, loc.py, internetarchive.py,
              pixabay.py, freesound.py      -> search(query, kind, limit, orientation) -> list[raw dict]
vault/data/owid.py, worldbank.py            -> search(query, limit), fetch(id, entity) -> DataPayload
ui/routes_vault.py     API
frontend/src/pages/Assets.tsx, components/vault/VaultSearch.tsx, ResultCard.tsx, SourcesPanel.tsx,
              CreditsPreview.tsx, lib/api-vault.ts
```

```python
@dataclass(frozen=True)
class Source:
    name: str
    label: str
    kinds: tuple[str, ...]
    key_env: str | None  # None = keyless; the key may also be optional with a fallback (smithsonian DEMO_KEY)
    commercial_api: bool  # False = skip when commercial_only
    min_interval: float  # seconds between calls in this process
    terms: str  # one-line summary shown in the UI
    rate_limit: str  # e.g. "100/min"
    search: Callable[[str, str, int, str | None], list[dict]]
```

The adapters move Wikimedia, NASA and Internet Archive out of `fetch_free_media`. `fetch_free_media.SOURCES` keeps its names, and its functions now call the adapters, so `fetch()` and the CLI behave as before.

**What each adapter maps into a raw dict:**
- `source_id`, `title`, `author`, `license` (the source's own text) and `license_url`;
- `url`: the best download for 1080p, so Pixabay `largeImageURL` or `videos.large.url`, Openverse `url`, Smithsonian `content` deliver URL, and Freesound `previews["preview-hq-mp3"]`;
- `thumb_url`, `page_url`, `width` and `height` when known, `duration_sec` for audio and video, and `description`.

**Licence handling per source:**
- Openverse `license` plus `license_version` go into `normalize_license`.
- Smithsonian items are dropped unless the access value is CC0.
- LoC maps "No known restrictions" to `pdm`, and anything else stays as it is, which becomes `unknown` and is blocked.
- Pixabay always maps to `pixabay`.
- Freesound passes its licence URL.

**Request-side filters, so blocked items are not fetched for nothing:**
- Openverse: `license_type=commercial` when commercial-safe is on; `license=cc0,pdm,by,by-sa,by-nc,by-nc-sa` otherwise.
- Freesound: `filter=license:("Creative Commons 0" OR "Attribution")`, or adding `"Attribution NonCommercial"` when commercial-safe is off; `duration:[0.5 TO 180]`.
- Smithsonian: `q=<query> AND online_media_type:"Images"`.
- Pixabay: `safesearch=true`, `orientation` mapped (vertical, horizontal; square means all), `per_page=max(3, limit)`.
- Internet Archive: `licenseurl:*` in `q`.

## Search execution (`vault.search`)

1. Validate the input (the foundation rules). Resolve `commercial_only`.
2. Select the sources:
   - enabled in `settings.vault.sources`;
   - offering one of the requested `kinds`;
   - having their key, except Smithsonian, which falls back to `DEMO_KEY` with the reason "using DEMO_KEY (low limits)";
   - not cooling down after a 429;
   - not `commercial_api == False` when commercial-only.

   Every excluded source goes into `skipped` with its reason.
3. For each source and kind, a cache lookup. On a miss, the adapter is called through a thread pool of 4 and the result is written to the cache. Exceptions become `skipped`, with "network error", "HTTP 503", "bad response" or "rate limited, paused 10 min".
4. `make_record` and the gate. Then a round-robin merge, de-duplication by `url`, and truncation to `limit`.

LoC calls run in the pool too, but the source's own lock serialises them with at least 3.5 s between calls.

**Data search.**
- **OWID:** `/api/search?q=&type=charts` gives `[{slug, title, subtitle, source}]`.
- **World Bank:** the cached WDI list is filtered locally by token overlap with the query (`llm.tasks._tokens`), with up to 8 hits sorted by overlap, then by name length.
- **Fetch:**
  - OWID: the CSV for one `entity` (ISO3 code or "World"), keeping the last 24 rows (year, value) as numeric points; `citation` from the metadata `chart.citation`; `url` = `originalChartUrl`.
  - World Bank: `mrv=24` gives the non-null values in ascending year order; `citation` = "World Bank, World Development Indicators (<id>)"; `url` = `https://data.worldbank.org/indicator/<id>?locations=<iso2>`.
  - The `entity` is validated as ISO3 `^[A-Z]{3}$` or "World". For World Bank, ISO3 is accepted directly, and "World" maps to `WLD`.

## API (`ui/routes_vault.py`, prefix `/api/vault`)

| Method and path | Params or body | Result |
| --- | --- | --- |
| `GET /api/vault/sources` | — | `sources_status()` + `commercial_only` |
| `PUT /api/vault/settings` | `{commercial_only?: bool, sources?: {name: bool}}` | the settings (through `settings.save_prefs`) |
| `GET /api/vault/search` | `q, kinds=image,video, sources?, commercial?=1, limit?=12, orientation?` | the search result |
| `POST /api/vault/fetch` | `{slug, record, target: "uploads" \| "media", commercial?: bool}` (`commercial` is the panel's switch, passed as `onPick`'s optional second argument; absent = the saved setting; the licence gate always runs) | the fetched record. `uploads` is `projects/<slug>/uploads/vault/` (the editor); `media` is `projects/<slug>/assets/media/` (render-time) |
| `GET /api/vault/data/search` | `q, sources?` | data search |
| `POST /api/vault/data/fetch` | `{source, id, entity}` | the data record |
| `POST /api/vault/credits` | `{records: [...]}` | `{card: [lines], description: str}` (a preview) |

**Validation.**
- Search inputs follow the foundation rules (400 with the message).
- `slug` uses the existing `_slug_ok` rule, and the project must exist (404).
- The posted `record` is never trusted. The server re-derives it with the adapter's `lookup(source_id)` where the source has one (Openverse `/v1/images/<id>/`, Pixabay `id=`, Freesound `/sounds/<id>/`, Smithsonian `/content/<id>`). Otherwise it must be a record from a cached search of the last 24 h, matched by `id` and `url`. Anything else gets 400 "pick a result from a search". This stops a page from posting a faked licence.
- Then `license_allowed` is checked against the current setting (403).
- The data `id` is limited to 1..120 characters of `[A-Za-z0-9._-]`, and the source to `owid` or `worldbank` (400).

## Error handling

| Operation | Failure | Recoverable | Caller gets | Logged |
| --- | --- | --- | --- | --- |
| Adapter call | timeout or connection error | yes | the source is in `skipped`: "network error" | WARNING `vault <source>: <class>` (no URL params) |
| Adapter call | HTTP 429 | yes | `skipped`: "rate limited, paused 10 min"; the cooldown is set | WARNING |
| Adapter call | HTTP 401/403 (bad key) | yes | `skipped`: "key rejected: check <KEY_NAME> in Settings"; `sources_status.reason` the same | WARNING |
| Adapter call | other 4xx/5xx, JSON error | yes | `skipped`: "HTTP <code>" / "bad response" | WARNING |
| All sources skipped | — | yes | 200 with empty results and the skipped list; the UI shows the reasons | none |
| Cache | corrupt file | yes | ignored, then refetched and overwritten | INFO |
| Cache | disk full on write | yes | search still returns; not cached | WARNING |
| Fetch | licence not allowed | no (for that record) | 403 | none |
| Fetch | download fails | yes | 502 "could not download from <source>" | WARNING |
| Fetch | file > 200 MB | no (for that record) | 413 | none |
| Fetch | not a real image, video or audio (ffprobe or PIL fails after download) | no | 422 "the file from <source> is not a usable image"; the copy in the project is not created | WARNING |
| Data fetch | entity not in the series | yes | 404 "no <indicator> data for <entity>" | none |
| `fetch_scene_media` through the vault | every source fails | yes | the scene stays as it was (today's behaviour) | stderr line, as today |

## Frontend

- **`VaultSearch`** (`components/vault/VaultSearch.tsx`) takes the props `{kinds: Kind[]; onPick(record: AssetRecord, opts?: {commercial: boolean}): void; commercialOnly?: boolean; compact?: boolean; initialQuery?: string}`. It is used:
  - on the Boneyard page, full size;
  - in the editor's "Find in Boneyard" overlay, inside `Overlay.tsx` (focus trap, Escape);
  - in the series episode "Attach data" overlay, with `kinds=["data"]`.

  The panel has a search field, kind tabs and source chips (status dot: volt = ready, candle = key missing or DEMO_KEY, blood = rate-limited, muted = off), plus the commercial-safe switch. Results are a responsive grid of `ResultCard`s: image or video poster, title, author, licence badge, source label (required for Pixabay), and a "Use" button. A footer shows "N hidden: unclear licence or non-commercial", with an explanation popover.
- **Boneyard page:** `VaultSearch`, plus `SourcesPanel` (per-source terms, rate limit, key status, an on/off switch, and "Add key", which goes to the existing secrets endpoint), plus a `CreditsPreview` for a chosen project.
- **Wording:** each licence badge has a plain-language title, for example "CC BY: credit required, commercial OK". The theme stays playful but clear: "Exhume" on the search button, with the aria-label "Search". Audio results have a native `<audio controls preload="none">`. Under reduced motion, nothing animates.

## Changes made while building (2026-11-28)

- **Fetch re-derivation** uses only the 24 h search cache (`vault.cached_result(id, url, kind)`), not per-source `lookup` calls. Every result shown came from a search, so it is in the cache; one rule is simpler than two.
- **LoC** makes the search call only (no item calls); rights come from `rights_advisory` in the search answer.
- **Openverse and Freesound** always request NC licences too; the gate hides them with commercial-safe on and counts them in `blocked` (AC 3).
- **Data source registry**: `owid` and `worldbank` are in `vault.sources.DATA_SOURCES`, so they share the rate limiter and appear in `sources_status` (10 sources).
- **Extra route** `GET /api/vault/picks/{slug}`: the records already fetched into a project and their credits, so the Boneyard's Credits preview survives a reload.
- **Fetch target folders**: `uploads` is `projects/<slug>/uploads/vault/`, `media` is `projects/<slug>/assets/media/`. Downloads with a `.bin` suffix (Smithsonian, Pixabay) get a real extension from PIL; a file PIL cannot read answers 422.
- **Search cache key** gains `RAW_VERSION`, bumped when an adapter's raw shape changes.
- **Not done**: ffprobe validation of downloaded audio and video (only images are checked), Freesound OAuth originals, Pixabay full-HD URLs.

## Edge cases

- The same photo on Openverse and Wikimedia (different URLs): both may appear. URL de-duplication only catches identical files. The badge shows both sources' licences, so this is harmless.
- Openverse returns a `by-sa` image from Flickr whose landing page has disappeared: it is still usable. The credit keeps `page_url` as the source gave it.
- Pixabay without a key: it is skipped with the reason, and nothing breaks.
- Smithsonian on `DEMO_KEY` at its limit: it gets a 429 and the cooldown.
- An OWID chart with several series per entity (for example, by sex): the adapter keeps the first value column and names it in the record's `title`.
- World Bank values that are null for recent years: they are dropped. A series with fewer than 3 points returns 404 "not enough data".
- A query with non-ASCII text is passed URL-encoded. Pixabay `lang` stays `en`.

## Testing

- **Unit** (`tests/test_vault.py`, HTTP mocked by monkeypatching `vault.http.get_json`):
  - each adapter's mapping from a recorded sample payload (small fixtures in `tests/fixtures/vault/*.json`, written by hand from the live responses; no keys in them);
  - the gate and blocked count per source;
  - the Freesound commercial skip;
  - the 429 cooldown;
  - the cache hit with no call;
  - key scrubbing in cache files and error messages;
  - OWID CSV parsing, World Bank null handling and the local indicator search;
  - `/api/vault/fetch` rejecting a faked record.
- **Live check** (`scripts/vault_check.py`, run by hand and in Wave 2, not in pytest): one query per source and one data fetch per data source. It prints `source: ok N | skipped reason` and never the keys.
- **Browser test** in Wave 2 E, one at a time.
