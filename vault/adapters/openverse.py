"""Openverse images and audio (anonymous: 100/min burst, 1,000/day). Licence per item."""

from __future__ import annotations

from typing import Any

from common.assets import normalize_license
from vault.http import get_json

# ND is never usable (we crop and re-time); NC comes back and the gate hides it while commercial-safe is on.
LICENSES = "cc0,pdm,by,by-sa,by-nc,by-nc-sa"
ASPECT = {"vertical": "tall", "horizontal": "wide", "square": "square"}


def search(query: str, count: int, kind: str, orientation: str | None = None) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"q": query, "page_size": min(20, count), "license": LICENSES, "mature": "false"}
    if kind == "image" and orientation:
        params["aspect_ratio"] = ASPECT[orientation]
    path = "images" if kind == "image" else "audio"
    body = get_json("openverse", f"https://api.openverse.org/v1/{path}/", params)
    out = []
    for it in body.get("results") or []:
        duration = it.get("duration")
        out.append(
            {
                "source_id": it.get("id", ""),
                "title": it.get("title") or "",
                "author": it.get("creator") or "",
                "author_url": it.get("creator_url") or "",
                "license": f"{it.get('license', '')} {it.get('license_version') or ''}".strip(),
                "license_code": normalize_license(it.get("license") or "", it.get("license_url") or ""),
                "license_url": it.get("license_url") or "",
                "url": it.get("url") or "",
                "thumb_url": it.get("thumbnail") or "",
                "page_url": it.get("foreign_landing_url") or "",
                "width": it.get("width") or 0,
                "height": it.get("height") or 0,
                **({"duration_sec": round(duration / 1000, 2)} if isinstance(duration, int | float) else {}),
                "tags": [t.get("name", "") for t in (it.get("tags") or [])[:8] if isinstance(t, dict)],
            }
        )
    return out
