"""World Bank World Development Indicators (source 2). WDI is CC BY 4.0.

The indicator list (about 1,500 entries) is fetched once, cached 30 days and searched locally; a series is
fetched with mrv=24 and cached 7 days.
"""

from __future__ import annotations

from typing import Any

from vault import cache
from vault.data import MAX_POINTS, tokens
from vault.http import get_json

API = "https://api.worldbank.org/v2"


def indicators() -> list[dict[str, Any]]:
    path = cache.data_path("worldbank", "wdi-indicators")
    hit = cache.get(path, cache.DATA_LIST_TTL)
    if hit is not None:
        return hit
    body = get_json("worldbank", f"{API}/source/2/indicator", {"format": "json", "per_page": 2000})
    rows = [{"id": r["id"], "title": r.get("name", ""), "unit": r.get("unit", "")}
            for r in (body[1] if isinstance(body, list) and len(body) > 1 else []) or [] if r.get("id")]  # fmt: skip
    if rows:
        cache.put(path, rows)
    return rows


def search(query: str, limit: int = 8) -> list[dict[str, Any]]:
    want = tokens(query)
    scored = [(len(want & tokens(r["title"])), r) for r in indicators()]
    hits = sorted((s for s in scored if s[0]), key=lambda s: (-s[0], len(s[1]["title"])))[:limit]
    return [{"source": "worldbank", "id": r["id"], "title": r["title"], "unit": r["unit"],
             "url": f"https://data.worldbank.org/indicator/{r['id']}"} for _, r in hits]  # fmt: skip


def fetch(indicator: str, entity: str) -> dict[str, Any]:
    """{title, unit, entity, points, citation, url}. LookupError if the country has no or too little data."""
    iso = "WLD" if entity == "World" else entity
    path = cache.data_path("worldbank", "series", indicator, iso)
    body = cache.get(path, cache.DATA_SERIES_TTL)
    if body is None:
        body = get_json(
            "worldbank", f"{API}/country/{iso}/indicator/{indicator}", {"format": "json", "mrv": MAX_POINTS}
        )
        if isinstance(body, list):
            cache.put(path, body)
    rows = body[1] if isinstance(body, list) and len(body) > 1 and isinstance(body[1], list) else []
    if not rows:
        raise LookupError(f"no {indicator} data for {entity}")
    pts = sorted(((r["date"], float(r["value"])) for r in rows if r.get("value") is not None), key=lambda p: p[0])
    if len(pts) < 3:
        raise LookupError(f"not enough {indicator} data for {entity}")
    first = rows[0]
    iso2 = (first.get("country") or {}).get("id", "")
    title = (first.get("indicator") or {}).get("value", indicator)
    unit = title.rsplit("(", 1)[1].rstrip(")") if title.endswith(")") and "(" in title else ""
    return {
        "indicator": indicator,
        "title": title,
        "unit": unit,
        "entity": (first.get("country") or {}).get("value", entity),
        "points": [{"label": d, "value": v} for d, v in pts[-MAX_POINTS:]],
        "citation": f"World Bank, World Development Indicators ({indicator})",
        "url": f"https://data.worldbank.org/indicator/{indicator}" + (f"?locations={iso2}" if iso2 else ""),
    }
