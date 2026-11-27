# Requirements: Public Asset Vault (lane C, "The Boneyard")

## Summary

The vault is one licence-aware search over open public collections and open data. The editor (A) uses it to fill gaps and the planner (B) uses it for real-number charts.

- Every result carries its source, licence, author and landing page as an `AssetRecord` (shared-data-model).
- Credits are generated automatically: an on-screen credits card plus the video description.
- A commercial-safe filter is on by default.
- Assets whose licence is unclear are blocked.
- Results are cached on disk inside the repo, in a gitignored folder.

Each source's API terms and rate limits were checked on 2026-11-27 (see design.md). No source had to be dropped. Freesound's API is free only for non-commercial use, so it is turned off whenever the commercial-safe filter is on.

## Functional requirements

**R1 Sources.** The vault searches these sources:

| Source | Kinds | Key |
| --- | --- | --- |
| Openverse | images, audio | none |
| Wikimedia Commons | images, video | none |
| NASA Image and Video Library | images, video | none |
| Smithsonian Open Access | images, CC0 items only | `DATA_GOV_API_KEY`, or else the rate-limited `DEMO_KEY` |
| Library of Congress | images | none |
| Internet Archive | images, video, audio | none |
| Pixabay | images, video | `PIXABAY_API_KEY` |
| Freesound | audio | `FREESOUND_API_KEY`; `FREESOUND_CLIENT_ID` is stored for a later OAuth download, and only HQ previews are used now |

**R2 Data sources.** Two sources give real numbers for chart scenes:
- Our World in Data: chart search, CSV data and chart metadata, with the citation;
- the World Bank: WDI indicator search and country series.

Each data result becomes a `kind: "data"` record with at most 24 numeric points. The source is cited on the chart scene and in the credits.

**R3 Licences.**
- Every result's licence is normalised by `common.assets.normalize_license`.
- Results with `unknown`, ND or Sampling+ licences, or with no landing page, are **blocked**. They are never shown as usable; the UI shows only a count ("4 hidden: unclear licence").
- With the **commercial-safe filter** on (the default), NC licences are hidden, and so are sources whose API terms are non-commercial (Freesound).

**R4 Search UI.**
- **The Boneyard page** (`#/assets`) has a query, kind tabs (Images, Video, Audio, Data), source chips with a status for each (ready, key missing, rate-limited, off), the commercial-safe switch, and orientation for images and video.
- **Result cards** show a preview, title, author, a licence badge, the source, and "why this is safe" (the licence's commercial and attribution flags).
- **The shared search panel** offers the same search as a reusable component (`VaultSearch`). The editor and the series workspace embed it.

**R5 Source settings.**
- The Boneyard page lists each source with its terms summary, rate limit and key status, and lets the creator turn sources on or off.
- Keys are entered through the existing write-only secrets endpoint and are never shown again.

**R6 Fetch.** Picking a result downloads it once (cached by URL) and copies it into the project, recording the record in that project's `attribution.json` or `script.assets`. Pixabay files are always downloaded, because their API does not allow permanent hotlinking.

**R7 Cache.** Search responses are cached under `vault/cache/` (gitignored) for 24 h. Data indicator lists are cached for 30 days and series for 7 days. Downloads reuse `media_pipeline/cache/`. The page shows "cached" on a result set that came from the cache.

**R8 Existing photo fetch.** `media_pipeline.fetch_free_media.fetch_scene_media`, which gives image scenes an archive photo at render time, goes through `vault.search` with the current commercial-safe setting. Today's renders then get licence-checked photos too. Its public behaviour stays the same: it picks a photo per scene by a hash of the slug, and a failed search leaves the scene as it is.

**R9 Credits.** Credits use the shared `credit_line`, `credits_block` and `apply_credits`. The Boneyard shows a "Credits preview" for the records picked in the current project.

## Non-functional requirements

- **Rate limits.** Every source call respects that source's documented limit (design.md). An HTTP 429 response pauses that source for 10 minutes and never fails a search.
- **Keys stay out of output.** No API key appears in a record, a cache file, a log line, an error message or the browser. Keys go in headers where the API allows it (Freesound `Authorization: Token`, Smithsonian `X-Api-Key`) and in params only for Pixabay, which requires it.
- **Response time.** A search over all enabled sources answers within 25 s, because sources run in parallel with a thread pool of 4, each with a 20 s timeout. A cached search answers in under 200 ms.
- **No new dependencies.**

## Acceptance criteria

1. `GET /api/vault/sources` lists the 10 sources with `ready` and `reason`, and the terms summary. Without `PIXABAY_API_KEY`, Pixabay shows `ready: false, reason: "PIXABAY_API_KEY not set"`.
2. A live search for "chess" (images, commercial-safe on) returns results from at least 4 sources. Every result has a `license_code` where `license_allowed(code, True)` is true, plus `page_url` and `credit`. Running it again within 24 h returns `cached: true` and makes no network call (checked by request counting in a test with the HTTP layer mocked).
3. With commercial-safe off, an Openverse `by-nc` result appears, badged "Non-commercial". With it on, the result is hidden and counted in `blocked`.
4. A Freesound search with commercial-safe on is skipped, with the reason "Freesound API terms allow non-commercial use only". With it off and a key set, it returns CC0 or CC BY sounds with HQ preview URLs.
5. `data_search("life expectancy")` returns OWID and World Bank results. `data_fetch("worldbank", "SP.DYN.LE00.IN", "IND")` returns a data record with numeric points, a citation and `license_code: "wb-cc-by"`.
6. A rendered video that uses one Wikimedia CC BY photo and one World Bank chart ends with a credits card naming both, and its `meta.json` description contains a "Credits:" block with both lines and their landing URLs.
7. `git check-ignore vault/cache/x.json` succeeds. Searching the cache folder for the Pixabay key value finds nothing (test).
8. A simulated 429 from Library of Congress skips that source for 10 minutes. The search still returns the other sources' results.
9. The browser test covers searching on The Boneyard, the commercial switch, picking a result into an editor project, and the credits preview, with effects on and with effects off.

## Out of scope

- Uploading to or editing these collections.
- Freesound OAuth2 original-quality downloads. HQ previews are used now.
- Pixabay full-HD URLs, which need an approved account.
- Openverse API registration. Anonymous limits suffice: 100 per minute and 1,000 per day.
- Image recognition or deduplication across sources beyond identical URLs.
