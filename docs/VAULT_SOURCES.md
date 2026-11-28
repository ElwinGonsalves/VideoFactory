# The Boneyard: public sources, terms and limits

The public asset vault (`vault/`, page `#/assets`) searches open collections and open data, keeps the licence, author and landing page of every result, and builds the credits for you. This page records what each service allows and how the vault stays inside those terms.

**Checked on 2026-11-28** by reading each service's terms page and making one light live request per API (response headers noted where they report limits). No source had to be dropped.

## Media sources

| Source | Terms page | Rate limit (as checked) | What the vault does |
| --- | --- | --- | --- |
| Openverse (images, audio) | [api.openverse.org/v1](https://api.openverse.org/v1/) | anonymous 100/min burst, 1,000/day (`x-ratelimit-*` headers) | Asks only for CC0, PDM, BY, BY-SA, BY-NC, BY-NC-SA. ND never. NC is hidden while commercial-safe is on. |
| Wikimedia Commons (images, video) | [API etiquette](https://www.mediawiki.org/wiki/API:Etiquette) | no hard read limit; serial, polite, descriptive User-Agent | Licence per file from `extmetadata`; credit per file. |
| NASA Image and Video Library | [Media usage guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/) | not published; kept light | `pd-us-gov`. Items whose description or photographer names a third-party copyright ("©", "courtesy of" a non-NASA party) are blocked. Credit NASA as the media source, never as the source of a claim in the script; no logos or insignia, no endorsement implied. |
| Smithsonian Open Access | [api.data.gov rate limits](https://api.data.gov/docs/developer-manual/) | 1,000/hour per key; `DEMO_KEY` 30/hour and 50/day per IP (the live `DEMO_KEY` answer reported a limit of 10) | Only media whose `usage.access` is CC0. Key in the `X-Api-Key` header. Falls back to `DEMO_KEY` with the reason "using DEMO_KEY (low limits)". |
| Library of Congress | [Working within limits](https://www.loc.gov/apis/json-and-yaml/working-within-limits/) | JSON API 20/min, going over blocks for 1 h | 3.5 s between calls. Only "No known restrictions on publication" is usable; other rights text is blocked. On 2026-11-28 loc.gov answered this machine's automated requests with a bot-check page (HTTP 403). The vault never tries to get past it: it pauses LoC for 1 h and says so. |
| Internet Archive | [Terms of use](https://archive.org/about/terms.php) | not published; kept light | Only items with a `licenseurl`. CC0, PD mark, CC BY and CC BY-SA pass; NC passes with commercial-safe off; anything else is blocked. |
| Pixabay (images, video) | [API docs](https://pixabay.com/api/docs/) | 100 requests per 60 s per key (`X-RateLimit-*` headers) | Results cached 24 h as required. Files are always downloaded, never hotlinked. Every result is labelled "Pixabay". Thumbnails use the `cdn.pixabay.com` preview, because the temporary `pixabay.com/get/` URLs answered 429 to a page of thumbnails. The key is a query parameter (Pixabay requires it), so it is never in a cache key, cache file, record or log line. |
| Freesound (audio) | [API terms](https://freesound.org/help/tos_api/) | 60/min, 2,000/day | The free API licence is non-commercial (commercial use is negotiated case by case), so Freesound is skipped while commercial-safe is on, with the reason "Freesound API terms allow non-commercial use only". Key in the `Authorization: Token` header. HQ MP3 previews only (originals need OAuth2). `FREESOUND_CLIENT_ID` is stored for a later OAuth flow. |

## Data sources (chart scenes)

| Source | Terms page | Rate limit | What the vault does |
| --- | --- | --- | --- |
| Our World in Data | [FAQs: reuse and citation](https://ourworldindata.org/faqs) | not published; cached | OWID's own work is CC BY 4.0, but most chart data comes from third parties under their own licences. The vault reads every origin's licence from the indicator metadata; a chart is usable only when all of them pass the licence gate and OWID does not mark it non-redistributable. Example: "Life expectancy" (long run) includes an origin under "JSTOR terms", so it is blocked. The citation shown is OWID's `citationShort`. |
| World Bank (WDI) | [Data licences](https://datacatalog.worldbank.org/public-licenses) | not published; cached | World Development Indicators are CC BY 4.0 (`wb-cc-by`). The indicator list (1,498 entries) is cached 30 days and searched locally; a series is cached 7 days. Citation: "World Bank, World Development Indicators (<indicator>)". |

## Licence gate

`common/assets.license_allowed` is the only gate. Unknown, ND and Sampling+ licences never pass, and neither does a record without a landing page. With commercial-safe on (the default), NC licences and non-commercial APIs are hidden too. Hidden results are only counted ("4 hidden: unclear licence or non-commercial").

## Cache

`vault/cache/` (gitignored): search answers 24 h, data lists 30 days, data series 7 days. Downloads reuse `media_pipeline/cache/`. A corrupt cache file is ignored and overwritten; a full disk only skips the write.

## Credits

Every pick carries `credit`. When a video renders, `make_video` appends a credits card (beat `credits`, 2.5 s, up to 5 lines) for records that need attribution and writes a "Credits:" block into the description in `meta.json`. The Boneyard's Credits preview shows both before you render.

## Checking the sources

`scripts/vault_flow_check.py --url http://127.0.0.1:8783` runs the Boneyard flow in a browser with effects on and off. It makes a few live requests and then relies on the cache.
