"""Public asset vault: one search over licence-checked public sources.

    vault.search("chess", kinds=("image",))  -> {"query", "results", "blocked", "skipped", "cached"}
    vault.fetch(record, dest_dir)            -> the record with file/bytes/size filled in
    vault.data_search("life expectancy")     -> {"query", "results": [{source, id, title, unit, url}], "skipped"}
    vault.data_fetch("worldbank", "SP.DYN.LE00.IN", "IND") -> a kind == "data" AssetRecord

A failing source is listed in `skipped` and never fails the search. Every result passes
common.assets.license_allowed; records that fail it are only counted in `blocked`.
"""

from __future__ import annotations

import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from importlib import import_module
from itertools import zip_longest
from pathlib import Path
from typing import Any

import requests

from common import assets, read_json, settings, sha256_text, write_json
from vault import cache
from vault.data import ENTITY, INDICATOR
from vault.http import SourceError
from vault.sources import (  # noqa: F401 - wait_turn is re-exported for callers and tests
    DATA_SOURCES,
    SOURCES,
    Source,
    mark_rate_limited,
    rate_limited,
    wait_turn,
)

SEARCH_KINDS = ("image", "video", "audio")
ORIENTATIONS = ("vertical", "horizontal", "square")
MAX_BYTES = 200 * 1024 * 1024
SOURCE_TIMEOUT = 20.0  # seconds per source, counted from the start of the search (sources run in parallel)
NC_API_REASON = "Freesound API terms allow non-commercial use only"


class UnusableFile(ValueError):
    """The download is not a readable image (the router answers 422)."""


def _prefs() -> dict[str, Any]:
    return settings.load().get("vault", {})


def _key_missing(src: Source) -> str:
    return f"{src.needs_key} is not set" if src.needs_key and not settings.env(src.needs_key) else ""


def _skip_reason(src: Source, kinds: tuple[str, ...], commercial_only: bool) -> str:
    if _prefs().get("sources", {}).get(src.name) is False:
        return "turned off in Settings"
    if _key_missing(src):
        return _key_missing(src)
    if not set(kinds) & set(src.kinds):
        return f"has no {'/'.join(kinds)}"
    if commercial_only and not src.commercial_api:
        return f"{NC_API_REASON} (turn off commercial-safe to use it)"
    if rate_limited(src.name):
        return "rate limited, paused for a few minutes"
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
        path = cache.search_path(src.name, kind, query, orientation, limit)
        raw = cache.get(path)
        if raw is not None:
            hits += 1
        else:
            try:
                raw = src.search_fn(query, limit, kind, orientation)
            except SourceError as exc:
                return answers, hits, f"{src.name}: {exc.reason}"
            except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
                status = getattr(getattr(exc, "response", None), "status_code", "") or ""
                if status == 429:
                    mark_rate_limited(src.name)
                why = f"{src.name}: {type(exc).__name__} {status}".strip()
                print(f"vault: {why}", file=sys.stderr)  # no exception text: it can hold a keyed URL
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


def cached_result(record_id: str, url: str, kind: str) -> assets.AssetRecord | None:
    """Rebuild a record from a search answer cached in the last 24 h, matched by id and url.

    The router uses this instead of trusting a posted record, so a page cannot post a faked licence.
    """
    source = record_id.partition(":")[0]
    src = SOURCES.get(source)
    if src is None or kind not in src.kinds or not url:
        return None
    for path in (cache.CACHE_DIR / "search" / source).glob("*.json"):
        for raw in cache.get(path) or []:
            if isinstance(raw, dict) and raw.get("url") == url:
                rec = _record(src, kind, raw, str(raw.get("query") or ""))
                if rec["id"] == record_id:
                    return rec
    return None


_EXT = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "GIF": ".gif", "TIFF": ".tif"}


def _check_and_name(cached: Path, kind: str) -> str:
    """The file name to copy as. Images must open in PIL (UnusableFile otherwise); unknown suffixes get a real one."""
    suffix = cached.suffix.lower()
    if kind == "image":
        try:
            from PIL import Image

            with Image.open(cached) as im:
                im.verify()
                fmt = im.format or ""
        except (OSError, ValueError, SyntaxError) as exc:
            raise UnusableFile("not a usable image") from exc
        if suffix not in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
            suffix = _EXT.get(fmt, ".jpg")
    elif suffix in ("", ".bin"):
        suffix = ".mp3" if kind == "audio" else ".mp4"
    return cached.stem + suffix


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

    PermissionError if the licence fails the gate, ValueError if the file is over 200 MB (UnusableFile if it is
    not a readable image), requests.RequestException if the download fails.
    """
    from media_pipeline.fetch_free_media import download_cached

    if commercial_only is None:
        commercial_only = bool(_prefs().get("commercial_only", True))
    rec = assets.make_record(**record)
    if not assets.license_allowed(rec["license_code"], commercial_only):
        raise PermissionError(f"licence {rec['license_code']} is not allowed")
    cached = download_cached(rec["url"], max_bytes=MAX_BYTES)
    name = _check_and_name(cached, rec["kind"])
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / name
    if not dest.exists():
        shutil.copy2(cached, dest)
    rec["file"] = dest.name
    _probe(rec, dest)  # type: ignore[arg-type]
    attr = dest_dir / "attribution.json"
    existing = read_json(attr) if attr.exists() else []
    if rec["url"] not in {e.get("url") for e in existing}:
        write_json(attr, [*existing, rec])
    return rec


def _data_module(name: str) -> Any:
    return import_module(f"vault.data.{name}")


def data_search(query: str, *, sources: list[str] | None = None, limit: int = 8) -> dict[str, Any]:
    query = (query or "").strip()
    if not 2 <= len(query) <= 100:
        raise ValueError("query: 2-100 characters")
    unknown = [s for s in sources or [] if s not in DATA_SOURCES]
    if unknown:
        raise ValueError(f"sources: unknown data source '{unknown[0]}'")
    limit = max(1, min(20, int(limit)))
    per: list[list[dict[str, Any]]] = []
    skipped: list[dict[str, str]] = []
    for name in sources or list(DATA_SOURCES):
        if _prefs().get("sources", {}).get(name) is False:
            skipped.append({"source": name, "reason": "turned off in Settings"})
            continue
        if rate_limited(name):
            skipped.append({"source": name, "reason": "rate limited, paused for a few minutes"})
            continue
        try:
            per.append(_data_module(name).search(query, limit))
        except SourceError as exc:
            skipped.append({"source": name, "reason": f"{name}: {exc.reason}"})
        except (requests.RequestException, ValueError, KeyError, TypeError, IndexError) as exc:
            skipped.append({"source": name, "reason": f"{name}: {type(exc).__name__}"})
    results = [r for row in zip_longest(*per) for r in row if r][:limit]
    return {"query": query, "results": results, "skipped": skipped}


def data_fetch(source: str, indicator_id: str, entity: str = "World") -> assets.AssetRecord:
    """One series as a data record. ValueError on bad input, LookupError when the entity has no (or too little)
    data, PermissionError when the data's licence is unclear, SourceError when the source fails."""
    if source not in DATA_SOURCES:
        raise ValueError("source: owid or worldbank")
    if not INDICATOR.match(indicator_id or ""):
        raise ValueError("id: 1-120 characters of letters, digits, . _ -")
    if not ENTITY.match(entity or ""):
        raise ValueError("entity: an ISO3 country code (e.g. IND) or World")
    payload = dict(_data_module(source).fetch(indicator_id, entity))
    lic = payload.pop("license", "CC BY 4.0")
    code = payload.pop("license_code", "wb-cc-by")
    rec = assets.make_record(
        id=f"{source}:{indicator_id}:{entity}", kind="data", origin="vault", source=source, source_id=indicator_id,
        title=f"{payload['title']} ({payload['entity']})",
        author=payload["citation"] if source == "owid" else "World Bank",
        license=lic, license_code=code, license_url="https://creativecommons.org/licenses/by/4.0/",
        url=payload["url"], page_url=payload["url"], data=payload,
    )  # fmt: skip
    if not assets.license_allowed(rec["license_code"], bool(_prefs().get("commercial_only", True))):
        raise PermissionError(f"licence unclear for this chart's data: {lic}")
    return rec


def sources_status() -> list[dict[str, Any]]:
    prefs = _prefs()
    out = []
    for src in (*SOURCES.values(), *DATA_SOURCES.values()):
        enabled = prefs.get("sources", {}).get(src.name) is not False
        missing = _key_missing(src)
        reason = (
            "turned off in Settings" if not enabled
            else missing or ("rate limited, paused for a few minutes" if rate_limited(src.name) else "")
            or ("using DEMO_KEY (low limits)" if src.optional_key and not settings.env(src.optional_key) else "")
        )  # fmt: skip
        out.append({"name": src.name, "label": src.label, "kinds": list(src.kinds), "enabled": enabled,
                    "ready": enabled and not missing and not rate_limited(src.name), "reason": reason,
                    "commercial_api": src.commercial_api, "terms": src.terms, "rate_limit": src.rate_limit,
                    "key_env": src.needs_key or src.optional_key,
                    "rate_limited": rate_limited(src.name)})  # fmt: skip
    return out
