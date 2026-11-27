"""Public asset vault: one search over licence-checked public sources.

    vault.search("chess", kinds=("image",))  -> {"query", "results", "blocked", "skipped", "cached"}
    vault.fetch(record, dest_dir)            -> the record with file/bytes/size filled in

A failing source is listed in `skipped` and never fails the search. Every result passes
common.assets.license_allowed; records that fail it are only counted in `blocked`.
"""

from __future__ import annotations

import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from itertools import zip_longest
from pathlib import Path
from typing import Any

import requests

from common import assets, read_json, settings, sha256_text, write_json
from vault import cache
from vault.sources import SOURCES, Source, mark_rate_limited, rate_limited, wait_turn

SEARCH_KINDS = ("image", "video", "audio")
ORIENTATIONS = ("vertical", "horizontal", "square")
MAX_BYTES = 200 * 1024 * 1024
SOURCE_TIMEOUT = 20.0  # seconds per source, counted from the start of the search (sources run in parallel)


def _prefs() -> dict[str, Any]:
    return settings.load().get("vault", {})


def _skip_reason(src: Source, kinds: tuple[str, ...], commercial_only: bool) -> str:
    if _prefs().get("sources", {}).get(src.name) is False:
        return "turned off in Settings"
    if src.needs_key and not settings.env(src.needs_key):
        return f"{src.needs_key} is not set"
    if not set(kinds) & set(src.kinds):
        return f"has no {'/'.join(kinds)}"
    if commercial_only and not src.commercial_api:
        return "its API is non-commercial only (turn off commercial-safe to use it)"
    if rate_limited(src.name):
        return "rate limited (HTTP 429); retrying in a few minutes"
    return ""


def _record(src: Source, kind: str, raw: dict[str, Any], query: str) -> assets.AssetRecord:
    sid = str(raw.get("source_id") or sha256_text(str(raw.get("url", "")))[:16])
    return assets.make_record(
        **{**raw, "id": f"{src.name}:{sid}", "kind": kind, "origin": "vault", "source": src.name,
           "source_id": sid, "query": raw.get("query") or query},
    )  # fmt: skip


def _from_source(
    src: Source, kinds: tuple[str, ...], query: str, orientation: str | None, limit: int
) -> tuple[list[tuple[str, list[dict[str, Any]]]], int, str]:
    """Raw answers per kind (cache first), cache hits, and an error text if the source failed."""
    answers: list[tuple[str, list[dict[str, Any]]]] = []
    hits = 0
    for kind in (k for k in kinds if k in src.kinds):
        # shortcut: orientation only splits the cache here; lane C passes it to sources that support it
        path = cache.search_path(src.name, kind, query, orientation, limit)
        raw = cache.get(path)
        if raw is not None:
            hits += 1
        else:
            try:
                wait_turn(src)
                raw = src.search_fn(query, limit, kind)
            except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
                status = getattr(getattr(exc, "response", None), "status_code", "") or ""
                if status == 429:
                    mark_rate_limited(src.name)
                why = f"{src.name}: {type(exc).__name__} {status}".strip()
                print(f"vault: {why} ({str(exc)[:160]})", file=sys.stderr)
                return answers, hits, why
            cache.put(path, raw)
        answers.append((kind, raw))
    return answers, hits, ""


def search(
    query: str,
    *,
    kinds: tuple[str, ...] = ("image",),
    sources: list[str] | None = None,
    commercial_only: bool | None = None,
    limit: int = 12,
    orientation: str | None = None,
) -> dict[str, Any]:
    query = (query or "").strip()
    if not 2 <= len(query) <= 100:
        raise ValueError("query: 2-100 characters")
    kinds = tuple(kinds or ())
    if not kinds or not set(kinds) <= set(SEARCH_KINDS):
        raise ValueError(f"kinds: some of {', '.join(SEARCH_KINDS)}")
    unknown = [s for s in sources or [] if s not in SOURCES]
    if unknown:
        raise ValueError(f"sources: unknown source '{unknown[0]}'")
    if orientation is not None and orientation not in ORIENTATIONS:
        raise ValueError(f"orientation: one of {', '.join(ORIENTATIONS)}")
    limit = max(1, min(40, int(limit)))
    if commercial_only is None:
        commercial_only = bool(_prefs().get("commercial_only", True))

    skipped: list[dict[str, str]] = []
    live: list[Source] = []
    for name in sources or list(SOURCES):
        reason = _skip_reason(SOURCES[name], kinds, commercial_only)
        if reason:
            skipped.append({"source": name, "reason": reason})
        else:
            live.append(SOURCES[name])

    per_source: list[list[assets.AssetRecord]] = []
    blocked, hits, calls = 0, 0, 0
    pool = ThreadPoolExecutor(max_workers=4)
    futures = {src.name: pool.submit(_from_source, src, kinds, query, orientation, limit) for src in live}
    deadline = time.monotonic() + SOURCE_TIMEOUT
    try:
        for src in live:
            try:
                answers, src_hits, error = futures[src.name].result(timeout=max(0.0, deadline - time.monotonic()))
            except FutureTimeout:
                answers, src_hits, error = [], 0, f"{src.name}: timed out after {SOURCE_TIMEOUT:g} s"
            calls, hits = calls + len(answers), hits + src_hits
            if error:
                skipped.append({"source": src.name, "reason": error})
            got: list[assets.AssetRecord] = []
            for kind, raw in answers:
                for item in raw:
                    rec = _record(src, kind, item, query)
                    if assets.license_allowed(rec["license_code"], commercial_only):
                        got.append(rec)
                    else:
                        blocked += 1
            per_source.append(got)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)  # a timed-out source finishes in the background

    results: list[assets.AssetRecord] = []
    seen: set[str] = set()
    for row in zip_longest(*per_source):  # round-robin, so one source cannot fill the page
        for rec in row:
            if rec and rec.get("url") and rec["url"] not in seen and len(results) < limit:
                seen.add(rec["url"])
                results.append(rec)
    return {"query": query, "results": results, "blocked": blocked, "skipped": skipped,
            "cached": calls > 0 and hits == calls}  # fmt: skip


def _probe(rec: dict[str, Any], path: Path) -> None:
    rec["bytes"] = path.stat().st_size
    if rec.get("kind") == "image":
        try:
            from PIL import Image

            with Image.open(path) as im:
                rec["width"], rec["height"] = im.size
        except (OSError, ValueError):
            pass
    elif rec.get("kind") in ("video", "audio"):
        try:
            from common import media_duration

            rec["duration_sec"] = round(media_duration(path), 3)
        except Exception:  # noqa: BLE001 - a missing ffprobe only loses the duration, not the asset
            pass


def fetch(record: assets.AssetRecord, dest_dir: Path, *, commercial_only: bool | None = None) -> assets.AssetRecord:
    """Download a search result into dest_dir and append it to dest_dir/attribution.json.

    PermissionError if the licence fails the gate, ValueError if the file is over 200 MB,
    requests.RequestException if the download fails.
    """
    from media_pipeline.fetch_free_media import download_cached

    if commercial_only is None:
        commercial_only = bool(_prefs().get("commercial_only", True))
    rec = assets.make_record(**record)
    if not assets.license_allowed(rec["license_code"], commercial_only):
        raise PermissionError(f"licence {rec['license_code']} is not allowed")
    cached = download_cached(rec["url"], max_bytes=MAX_BYTES)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / cached.name
    if not dest.exists():
        shutil.copy2(cached, dest)
    rec["file"] = dest.name
    _probe(rec, dest)  # type: ignore[arg-type]
    attr = dest_dir / "attribution.json"
    existing = read_json(attr) if attr.exists() else []
    if rec["url"] not in {e.get("url") for e in existing}:
        write_json(attr, [*existing, rec])
    return rec


def data_search(query: str, *, sources: list[str] | None = None, limit: int = 8) -> dict[str, Any]:
    raise LookupError("no data sources yet")


def data_fetch(source: str, indicator_id: str, entity: str = "World") -> assets.AssetRecord:
    raise LookupError("no data sources yet")


def sources_status() -> list[dict[str, Any]]:
    prefs = _prefs()
    out = []
    for src in SOURCES.values():
        enabled = prefs.get("sources", {}).get(src.name) is not False
        ready = not src.needs_key or bool(settings.env(src.needs_key))
        reason = "" if ready else f"{src.needs_key} is not set"
        out.append({"name": src.name, "label": src.label, "kinds": list(src.kinds), "enabled": enabled,
                    "ready": ready, "reason": reason if enabled else "turned off in Settings",
                    "commercial_api": src.commercial_api, "terms": src.terms,
                    "rate_limit": f"{src.min_interval:g} s between requests"})  # fmt: skip
    return out
