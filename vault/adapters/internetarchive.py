"""Internet Archive (moved from fetch_free_media). Only items with a licenceurl are searched; a licence URL
that is not CC0, a public-domain mark, CC BY or CC BY-SA normalises to a blocked code."""

from __future__ import annotations

from typing import Any

from vault.http import get_json


def search(query: str, count: int, kind: str, orientation: str | None = None) -> list[dict[str, Any]]:
    mediatype = {"image": "image", "video": "movies", "audio": "audio"}[kind]
    body = get_json(
        "internetarchive",
        "https://archive.org/advancedsearch.php",
        {
            "q": f"({query}) AND mediatype:{mediatype} AND licenseurl:*",
            "fl[]": ["identifier", "title", "creator", "licenseurl"],
            "rows": count,
            "output": "json",
        },
    )
    exts = {"image": (".jpg", ".jpeg", ".png"), "video": (".mp4",), "audio": (".mp3",)}[kind]
    out = []
    for doc in (body.get("response") or {}).get("docs", []):
        ident = doc["identifier"]
        meta = get_json("internetarchive", f"https://archive.org/metadata/{ident}")
        files = [f for f in meta.get("files", []) if f.get("name", "").lower().endswith(exts)]
        if not files:
            continue
        files.sort(key=lambda f: int(f.get("size", 0) or 0))
        pick = files[len(files) // 2] if kind == "image" else files[0]
        creator = doc.get("creator", "")
        lic = doc.get("licenseurl", "")
        out.append(
            {
                "source": "internetarchive",
                "source_id": ident,
                "title": str(doc.get("title", ident)),
                "author": ", ".join(creator) if isinstance(creator, list) else str(creator),
                "license": str(lic),
                "license_url": str(lic),
                "url": f"https://archive.org/download/{ident}/{pick['name']}",
                "thumb_url": f"https://archive.org/services/img/{ident}",
                "page_url": f"https://archive.org/details/{ident}",
                "type": kind,
            }
        )
    return out
