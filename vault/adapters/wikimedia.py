"""Wikimedia Commons (moved from media_pipeline/fetch_free_media.py). Licence per file from extmetadata."""

from __future__ import annotations

import re
from typing import Any

from vault.http import get_json


def strip_html(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s or "").strip()


def search(query: str, count: int, kind: str, orientation: str | None = None) -> list[dict[str, Any]]:
    filetype = "bitmap|drawing" if kind == "image" else "video"
    body = get_json(
        "wikimedia",
        "https://commons.wikimedia.org/w/api.php",
        {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrnamespace": 6,
            "gsrsearch": f"{query} filetype:{filetype}",
            "gsrlimit": count * 2,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata|mime|size",
            "iiurlwidth": 1920,
        },
    )
    out = []
    for page in ((body.get("query") or {}).get("pages") or {}).values():
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        url = info.get("thumburl") if kind == "image" else info.get("url")
        if not url:
            continue
        title = page.get("title", "").removeprefix("File:")
        out.append(
            {
                "source": "wikimedia",
                "source_id": title,
                "title": title,
                "author": strip_html(meta.get("Artist", {}).get("value", "")),
                "license": meta.get("LicenseShortName", {}).get("value", "see page"),
                "license_url": meta.get("LicenseUrl", {}).get("value", ""),
                "url": url,
                "thumb_url": info.get("thumburl", ""),
                "page_url": info.get("descriptionurl", ""),
                "mime": info.get("mime", ""),
                "width": info.get("thumbwidth") or info.get("width") or 0,
                "height": info.get("thumbheight") or info.get("height") or 0,
                "description": strip_html(meta.get("ImageDescription", {}).get("value", "")),
                "type": kind,
            }
        )
    return out[:count]
