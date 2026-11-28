"""Freesound text search (60/min, 2,000/day). The free API is for non-commercial use only, so the registry
marks it commercial_api=False and vault.search skips it while commercial-safe is on.

The key goes in the Authorization header. Only HQ MP3 previews are used (original files need OAuth2).
"""

from __future__ import annotations

from typing import Any

from common import settings
from vault.http import get_json

FIELDS = "id,name,username,license,previews,duration,url,tags,description"
FILTER = 'license:("Creative Commons 0" OR "Attribution" OR "Attribution NonCommercial") duration:[0.5 TO 180]'


def search(query: str, count: int, kind: str, orientation: str | None = None) -> list[dict[str, Any]]:
    body = get_json(
        "freesound",
        "https://freesound.org/apiv2/search/text/",
        {"query": query, "fields": FIELDS, "filter": FILTER, "page_size": min(40, count)},
        {"Authorization": f"Token {settings.env('FREESOUND_API_KEY')}"},
    )
    out = []
    for s in body.get("results") or []:
        preview = (s.get("previews") or {}).get("preview-hq-mp3")
        if not preview:
            continue
        user = s.get("username") or ""
        out.append(
            {
                "source_id": str(s.get("id", "")),
                "title": s.get("name") or "",
                "author": user,
                "author_url": f"https://freesound.org/people/{user}/" if user else "",
                "license": s.get("license") or "",
                "license_url": s.get("license") or "",
                "url": preview,
                "page_url": s.get("url") or "",
                "duration_sec": round(float(s.get("duration") or 0), 2),
                "description": str(s.get("description") or "")[:400],
                "tags": list(s.get("tags") or [])[:8],
                "mime": "audio/mpeg",
            }
        )
    return out
