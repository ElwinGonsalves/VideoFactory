"""Pixabay images and videos (100 requests per 60 s per key; results cached 24 h as the API asks).

The key is a required query parameter. It is never stored: cache keys hash only (source, kind, query,
orientation, limit), raw results carry no key, and vault.http errors never include the URL. Search
results may be shown from Pixabay URLs, but files are always downloaded before use (no hotlinking).
"""

from __future__ import annotations

from typing import Any

from common import settings
from vault.http import get_json

ORIENT = {"vertical": "vertical", "horizontal": "horizontal"}  # square: Pixabay has no such filter, so "all"


def _video_pick(videos: dict[str, Any]) -> dict[str, Any]:
    """The smallest rendition whose long side reaches 1920 px, else the largest one."""
    sizes = [v for v in (videos.get(k) or {} for k in ("tiny", "small", "medium", "large")) if v.get("url")]
    good = [v for v in sizes if max(v.get("width") or 0, v.get("height") or 0) >= 1920]
    return (good or sizes[-1:] or [{}])[0]


def search(query: str, count: int, kind: str, orientation: str | None = None) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"key": settings.env("PIXABAY_API_KEY"), "q": query, "per_page": max(3, min(200, count)),
                              "safesearch": "true", "lang": "en"}  # fmt: skip
    if orientation in ORIENT:
        params["orientation"] = ORIENT[orientation]
    url = "https://pixabay.com/api/" if kind == "image" else "https://pixabay.com/api/videos/"
    body = get_json("pixabay", url, params)
    out = []
    for h in body.get("hits") or []:
        user = h.get("user") or ""
        common = {
            "source_id": str(h.get("id", "")),
            "title": (h.get("tags") or "").split(",")[0].strip().capitalize() or f"Pixabay {h.get('id')}",
            "author": user,
            "author_url": f"https://pixabay.com/users/{user}-{h.get('user_id')}/" if user else "",
            "license": "Pixabay Content License",
            "license_url": "https://pixabay.com/service/license-summary/",
            "page_url": h.get("pageURL") or "",
            "tags": [t.strip() for t in (h.get("tags") or "").split(",") if t.strip()][:8],
        }
        if kind == "image":
            out.append({**common, "url": h.get("largeImageURL") or h.get("webformatURL") or "",
                        # previewURL is on cdn.pixabay.com; webformatURL (pixabay.com/get/) answers 429 to bursts
                        "thumb_url": h.get("previewURL") or "",
                        "width": h.get("imageWidth") or 0, "height": h.get("imageHeight") or 0})  # fmt: skip
        else:
            pick = _video_pick(h.get("videos") or {})
            out.append({**common, "url": pick.get("url", ""), "thumb_url": pick.get("thumbnail", ""),
                        "width": pick.get("width") or 0, "height": pick.get("height") or 0,
                        "duration_sec": float(h.get("duration") or 0)})  # fmt: skip
    return out
