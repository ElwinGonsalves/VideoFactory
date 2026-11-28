"""Our World in Data charts: search, CSV series and metadata with the citation.

OWID's own work is CC BY 4.0, but most chart data comes from third parties under their own terms. The
indicator metadata lists each origin's licence; a chart is usable only when every origin's licence is one the
shared gate allows and OWID does not flag the data as non-redistributable. Anything else is "unknown".
"""

from __future__ import annotations

import csv
import io
from typing import Any

from common.assets import license_allowed, normalize_license
from vault import cache
from vault.data import MAX_POINTS
from vault.http import get_json

SITE = "https://ourworldindata.org"


def search(query: str, limit: int = 8) -> list[dict[str, Any]]:
    path = cache.data_path("owid", "search", query)
    hits = cache.get(path, cache.SEARCH_TTL)
    if hits is None:
        body = get_json("owid", f"{SITE}/api/search", {"q": query, "type": "charts"})
        hits = [{"source": "owid", "id": r["slug"], "title": r.get("title", ""), "unit": "",
                 "subtitle": r.get("subtitle", ""), "url": f"{SITE}/grapher/{r['slug']}"}
                for r in body.get("results") or [] if r.get("slug")]  # fmt: skip
        cache.put(path, hits)
    return hits[:limit]


def _licence(full: dict[str, Any]) -> tuple[str, str]:
    """(license text, code) for the chart's data from its origins."""
    names = sorted({str((o.get("license") or {}).get("name") or "not stated") for o in full.get("origins") or []})
    if full.get("nonRedistributable"):
        return "not redistributable (OWID)", "unknown"
    if names and all(license_allowed(normalize_license(n), True) for n in names):
        return "; ".join(names), "owid-cc-by"
    return "; ".join(names) or "not stated", "unknown"


def fetch(slug: str, entity: str) -> dict[str, Any]:
    """DataPayload plus `license`/`license_code`. LookupError if the entity has no or too little data."""
    path = cache.data_path("owid", "series", slug)
    raw = cache.get(path, cache.DATA_SERIES_TTL)
    if raw is None:
        meta = get_json("owid", f"{SITE}/grapher/{slug}.metadata.json")
        col = next(iter((meta.get("columns") or {}).values()), {})
        full = get_json("owid", col["fullMetadata"]) if col.get("fullMetadata") else {}
        text = get_json("owid", f"{SITE}/grapher/{slug}.csv", {"useColumnShortNames": "true"})
        lic, code = _licence(full)
        raw = {"chart": meta.get("chart") or {}, "col": {k: col.get(k) for k in ("titleShort", "unit", "shortUnit",
               "citationShort")}, "license": lic, "license_code": code, "csv": text}  # fmt: skip
        cache.put(path, raw)
    rows = list(csv.reader(io.StringIO(raw["csv"])))
    if len(rows) < 2 or len(rows[0]) < 4:
        raise LookupError(f"no {slug} data")
    head = rows[0]
    want = (lambda r: r[0] == "World") if entity == "World" else (lambda r: r[1] == entity)
    pts = []
    for r in rows[1:]:
        if len(r) >= 4 and want(r):
            try:
                pts.append((r[2], float(r[3])))
            except ValueError:
                continue
    if not pts:
        raise LookupError(f"no {slug} data for {entity}")
    if len(pts) < 3:
        raise LookupError(f"not enough {slug} data for {entity}")
    chart, col = raw["chart"], raw["col"]
    name = next((r[0] for r in rows[1:] if len(r) >= 4 and want(r)), entity)
    title = chart.get("title") or col.get("titleShort") or slug
    return {
        "indicator": slug,
        "title": title if len(head) == 4 else f"{title} ({head[3]})",  # several series: name the first one
        "unit": col.get("shortUnit") or col.get("unit") or "",
        "entity": name,
        "points": [{"label": d, "value": v} for d, v in pts[-MAX_POINTS:]],
        "citation": f"{col.get('citationShort') or chart.get('citation') or 'Our World in Data'}",
        "url": chart.get("originalChartUrl") or f"{SITE}/grapher/{slug}",
        "license": raw["license"],
        "license_code": raw["license_code"],
    }
