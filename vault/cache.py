"""JSON cache for vault searches under vault/cache/ (gitignored). Raw answers only, with key/token fields dropped."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from common import ROOT, sha256_text, write_json

CACHE_DIR = ROOT / "vault" / "cache"
SEARCH_TTL = 24 * 3600  # Pixabay requires 24 h caching; the same TTL keeps the other APIs light


def _clean(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items() if "key" not in k.lower() and "token" not in k.lower()}
    if isinstance(obj, list):
        return [_clean(v) for v in obj]
    return obj


def search_path(source: str, kind: str, query: str, orientation: str | None, limit: int) -> Path:
    key = sha256_text(source, kind, query.strip().lower(), orientation or "", str(limit))
    return CACHE_DIR / "search" / source / f"{key}.json"


def get(path: Path, ttl: float = SEARCH_TTL) -> list[dict[str, Any]] | None:
    """Cached raw results, or None if missing, expired or corrupt (a corrupt file is simply overwritten later)."""
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
        if time.time() - float(body["fetched_at"]) <= ttl and isinstance(body["results"], list):
            return body["results"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def put(path: Path, results: list[dict[str, Any]]) -> None:
    write_json(path, {"fetched_at": time.time(), "results": _clean(results)})
