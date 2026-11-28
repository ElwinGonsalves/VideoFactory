"""NASA Image and Video Library (moved from fetch_free_media). Third-party items are marked unclear (blocked)."""

from __future__ import annotations

import re
from typing import Any

from vault.http import get_json

# NASA hosts some copyrighted third-party media; its guidelines say those are marked with the holder's name.
_THIRD_PARTY = re.compile(r"©|\(c\)\s|copyright|courtesy of (?!nasa)", re.I)


def search(query: str, count: int, kind: str, orientation: str | None = None) -> list[dict[str, Any]]:
    body = get_json("nasa", "https://images-api.nasa.gov/search", {"q": query, "media_type": kind, "page_size": count})
    out = []
    for item in ((body.get("collection") or {}).get("items") or [])[:count]:
        data = (item.get("data") or [{}])[0]
        nasa_id = data.get("nasa_id", "")
        # images: the search answer already links the renditions; videos need the per-item manifest (~2.5 s each)
        files = (
            [lk.get("href", "") for lk in item.get("links") or []]
            if kind == "image"
            else get_json("nasa", item["href"])
        )
        want = ("~large.jpg", "~medium.jpg", "~orig.jpg") if kind == "image" else ("~mobile.mp4", "~medium.mp4")
        url = next((a for suffix in want for a in files if a.endswith(suffix)), None)
        if not url or not nasa_id:
            continue
        desc = str(data.get("description") or "")
        third_party = bool(_THIRD_PARTY.search(desc) or _THIRD_PARTY.search(str(data.get("photographer") or "")))
        thumb = next((a for a in files if a.endswith("~thumb.jpg")), "")
        out.append(
            {
                "source": "nasa",
                "source_id": nasa_id,
                "title": data.get("title", nasa_id),
                "author": data.get("photographer") or data.get("center") or "NASA",
                "license": "third-party copyright (see page)" if third_party else "NASA media (US public domain)",
                "license_code": "unknown" if third_party else "pd-us-gov",
                "url": url.replace("http://", "https://"),
                "thumb_url": thumb.replace("http://", "https://"),
                "page_url": f"https://images.nasa.gov/details/{nasa_id}",
                "description": desc[:400],
                "type": kind,
            }
        )
    return out
