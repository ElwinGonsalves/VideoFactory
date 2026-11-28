"""Library of Congress photos JSON API (20 requests/min; going over blocks for an hour, so 3.5 s between calls).

Rights differ per item. Only "No known restrictions on publication" maps to a usable code; any other rights
text stays as it is and normalises to "unknown", which the gate blocks.
"""

from __future__ import annotations

from typing import Any

from vault.http import get_json


def _rights(item: dict[str, Any]) -> str:
    for blob in (item, item.get("item") or {}):
        for key in ("rights_advisory", "rights"):
            val = blob.get(key)
            if val:
                return " ".join(val) if isinstance(val, list) else str(val)
    return ""


def search(query: str, count: int, kind: str, orientation: str | None = None) -> list[dict[str, Any]]:
    body = get_json("loc", "https://www.loc.gov/photos/", {"q": query, "fo": "json", "c": count})
    out = []
    for it in body.get("results") or []:
        images = [u for u in it.get("image_url") or [] if isinstance(u, str)]
        if not images or not it.get("url"):
            continue
        rights = _rights(it)
        contributors = it.get("contributor") or []
        out.append(
            {
                "source_id": str(it.get("id") or it["url"]).rstrip("/").rsplit("/", 1)[-1],
                "title": str(it.get("title") or ""),
                "author": ", ".join(contributors[:2]) if isinstance(contributors, list) else str(contributors),
                "license": "No known restrictions on publication" if "no known restrictions" in rights.lower()
                else (rights or "rights not stated"),
                "license_code": "pdm" if "no known restrictions" in rights.lower() else "unknown",
                "url": images[-1].split("#")[0],  # the last entry is the largest rendition
                "thumb_url": images[0].split("#")[0],
                "page_url": it["url"],
            }
        )  # fmt: skip
    return out
