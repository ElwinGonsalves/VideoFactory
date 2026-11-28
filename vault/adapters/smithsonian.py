"""Smithsonian Open Access through api.data.gov. Only media whose usage.access is CC0 is returned.

The key goes in the X-Api-Key header (never in the URL). Without DATA_GOV_API_KEY the public DEMO_KEY is used,
which api.data.gov limits to 30 requests per hour and 50 per day per IP.
"""

from __future__ import annotations

from typing import Any

from common import settings
from vault.http import get_json


def key() -> str:
    return settings.env("DATA_GOV_API_KEY") or "DEMO_KEY"


def search(query: str, count: int, kind: str, orientation: str | None = None) -> list[dict[str, Any]]:
    body = get_json(
        "smithsonian",
        "https://api.si.edu/openaccess/api/v1.0/search",
        {"q": f'{query} AND online_media_type:"Images" AND media_usage:"CC0"', "rows": count},
        {"X-Api-Key": key()},
    )
    out = []
    for row in (body.get("response") or {}).get("rows") or []:
        content = row.get("content") or {}
        dnr = content.get("descriptiveNonRepeating") or {}
        media = next(
            (m for m in (dnr.get("online_media") or {}).get("media") or []
             if m.get("type") == "Images" and (m.get("usage") or {}).get("access") == "CC0" and m.get("content")),
            None,
        )  # fmt: skip
        if not media:
            continue
        names = (content.get("freetext") or {}).get("name") or []
        out.append(
            {
                "source_id": media.get("idsId") or media.get("id") or row.get("id", ""),
                "title": row.get("title") or (dnr.get("title") or {}).get("content", ""),
                "author": (names[0].get("content", "") if names else "") or dnr.get("data_source", ""),
                "license": "CC0",
                "url": f"{media['content']}&max=1920",
                "thumb_url": f"{media.get('thumbnail') or media['content']}&max=480",
                "page_url": dnr.get("record_link") or dnr.get("guid") or "",
                "width": media.get("width") or 0,
                "height": media.get("height") or 0,
                "description": dnr.get("data_source", ""),
            }
        )
    return out
