"""The vault's source registry. The foundation registers the three keyless searchers that
media_pipeline/fetch_free_media.py already had; lane C adds openverse, smithsonian, loc, pixabay,
freesound, owid and worldbank here (terms in .kiro/specs/public-asset-vault/design.md).

A search function takes (query, count, kind) and returns raw dicts with at least url, page_url,
license, title and author; `vault.search` turns them into AssetRecords and applies the licence gate.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from media_pipeline import fetch_free_media as ffm

SearchFn = Callable[[str, int, str], list[dict[str, Any]]]


@dataclass(frozen=True)
class Source:
    name: str
    label: str
    kinds: tuple[str, ...]
    search_fn: SearchFn
    terms: str
    needs_key: str = ""  # .env name of the key it needs, "" for keyless
    commercial_api: bool = True  # False: the API itself is free for non-commercial use only
    min_interval: float = 0.3  # seconds between requests inside one process


# Late-bound, so tests can monkeypatch fetch_free_media.SOURCES / the search functions.
def _ffm(name: str) -> SearchFn:
    return lambda q, n, kind: ffm.SOURCES[name](q, n, kind)


SOURCES: dict[str, Source] = {
    "wikimedia": Source(
        "wikimedia", "Wikimedia Commons", ("image", "video"), _ffm("wikimedia"),
        "Each file carries its own licence (CC BY, CC BY-SA, CC0, public domain); credit per file.",
    ),
    "internetarchive": Source(
        "internetarchive", "Internet Archive", ("image", "video"), _ffm("archive"),
        "Rights vary per item; only items with a licence URL or public-domain rights are searched.",
    ),
    "nasa": Source(
        "nasa", "NASA Image Library", ("image", "video"), _ffm("nasa"),
        "Generally US public domain; no endorsement implied, no NASA logos or insignia.",
    ),
}  # fmt: skip

_last_call: dict[str, float] = {}
_blocked_until: dict[str, float] = {}  # source -> monotonic time; set after an HTTP 429
BACKOFF_429 = 600.0


def wait_turn(src: Source) -> None:
    """Per-process interval limiter.

    shortcut: the limiter is per process (the server and a render subprocess each count separately),
    upgrade to a file lock under vault/cache/ if LoC ever blocks us.
    """
    gap = src.min_interval - (time.monotonic() - _last_call.get(src.name, -1e9))
    if gap > 0:
        time.sleep(gap)
    _last_call[src.name] = time.monotonic()


def rate_limited(name: str) -> bool:
    return time.monotonic() < _blocked_until.get(name, 0.0)


def mark_rate_limited(name: str) -> None:
    _blocked_until[name] = time.monotonic() + BACKOFF_429
