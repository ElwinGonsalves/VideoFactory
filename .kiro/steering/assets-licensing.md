---
inclusion: fileMatch
fileMatchPattern: "{vault/**,editor/**,common/assets.py,projects/**/script.json,projects/**/edit.json,docs/VAULT_SOURCES.md}"
---
# Assets and licences

- **One gate.** `common/assets.license_allowed(code, commercial_only)` decides every licence. Unknown, ND and Sampling+ never pass. NC passes only with commercial-safe off. Do not add a second check anywhere else; extend `LICENSES` or `normalize_license` instead.
- **One record.** Every asset (upload, vault or generated) is an `AssetRecord` built by `make_record`:
  - it scrubs `key`, `token` and `client_id` from URLs;
  - it derives the licence flags and the credit;
  - a vault record without a landing page becomes `unknown`.
- **Credits.** A record that needs attribution gets a scene credit, the end credits card (`apply_credits`) and a line in the upload description (`credits_block`). `attribution.json` keeps the audit trail.
- **Never trust a posted record.** `/api/vault/fetch` rebuilds it from the last 24 h of search results.
- **Source terms** are in `docs/VAULT_SOURCES.md`. Freesound's free API is non-commercial, so Freesound appears only with commercial-safe off. Pixabay files are downloaded, never hotlinked.
- **Keys.** Pixabay, Freesound, Smithsonian and the LLM keys come from `.env`. Never log, print or store them in a record, `script.json` or a test fixture.
- **The user's files are never deleted.** The editor recommends drops and applies them only on approval, and "dropped" means left out of the cut.
- **After saving** a `script.json` or `edit.json`, the `asset-validation` hook runs `scripts/check_assets.py`. The same check is the `check_assets` MCP tool. Fix every ERROR before rendering.
