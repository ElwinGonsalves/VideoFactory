"""The vault's source registry. Terms and limits behind each entry: .kiro/specs/public-asset-vault/design.md.

A search function takes (query, count, kind, orientation) and returns raw dicts with at least url, page_url,
license, title and author; `vault.search` turns them into AssetRecords and applies the licence gate.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from media_pipeline import fetch_free_media as ffm

SearchFn = Callable[[str, int, str, "str | None"], list[dict[str, Any]]]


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
    rate_limit: str = "not published; kept light"
    optional_key: str = ""  # a key that raises the limits but is not required (Smithsonian's api.data.gov key)


# Late-bound, so tests can monkeypatch fetch_free_media.SOURCES / the search functions.
def _ffm(name: str) -> SearchFn:
    return lambda q, n, kind, orientation=None: ffm.SOURCES[name](q, n, kind)


def _adapter(module: str) -> SearchFn:
    def run(q: str, n: int, kind: str, orientation: str | None = None) -> list[dict[str, Any]]:
        from importlib import import_module

        return import_module(f"vault.adapters.{module}").search(q, n, kind, orientation)

    return run


SOURCES: dict[str, Source] = {
    "openverse": Source(
        "openverse", "Openverse", ("image", "audio"), _adapter("openverse"),
        "Each result carries its own CC licence or public-domain mark; credit per item.",
        rate_limit="100/min, 1,000/day (anonymous)",
    ),
    "wikimedia": Source(
        "wikimedia", "Wikimedia Commons", ("image", "video"), _ffm("wikimedia"),
        "Each file carries its own licence (CC BY, CC BY-SA, CC0, public domain); credit per file.",
        rate_limit="no hard read limit; serial, polite requests",
    ),
    "nasa": Source(
        "nasa", "NASA Image Library", ("image", "video"), _ffm("nasa"),
        "Generally US public domain; no endorsement implied, no NASA logos or insignia. Third-party items are blocked.",
    ),
    "smithsonian": Source(
        "smithsonian", "Smithsonian Open Access", ("image",), _adapter("smithsonian"),
        "Only items marked CC0 are used.",
        optional_key="DATA_GOV_API_KEY", rate_limit="1,000/hour with a key; DEMO_KEY 30/hour, 50/day",
    ),
    "loc": Source(
        "loc", "Library of Congress", ("image",), _adapter("loc"),
        "Rights differ per item; only 'No known restrictions on publication' is used.",
        min_interval=3.5, rate_limit="20/min; going over blocks for 1 h",
    ),
    "internetarchive": Source(
        "internetarchive", "Internet Archive", ("image", "video"), _ffm("archive"),
        "Rights vary per item; only items whose licence URL is CC0, a public-domain mark, CC BY or CC BY-SA.",
    ),
    "pixabay": Source(
        "pixabay", "Pixabay", ("image", "video"), _adapter("pixabay"),
        "Pixabay Content License: commercial use, no attribution required; files are downloaded, never hotlinked.",
        needs_key="PIXABAY_API_KEY", min_interval=0.7, rate_limit="100 per 60 s per key; cache 24 h",
    ),
    "freesound": Source(
        "freesound", "Freesound", ("audio",), _adapter("freesound"),
        "The free API is for non-commercial use only; each sound is CC0, CC BY or CC BY-NC.",
        needs_key="FREESOUND_API_KEY", commercial_api=False, min_interval=1.1, rate_limit="60/min, 2,000/day",
    ),
}  # fmt: skip


def _no_media(q: str, n: int, kind: str, orientation: str | None = None) -> list[dict[str, Any]]:
    return []  # data sources answer vault.data_search, never the media search


DATA_SOURCES: dict[str, Source] = {
    "owid": Source(
        "owid", "Our World in Data", ("data",), _no_media,
        "OWID's own work is CC BY 4.0; third-party data keeps its licence, so a chart is used only when every "
        "origin is openly licensed. Cite the chart citation.",
    ),
    "worldbank": Source(
        "worldbank", "World Bank (WDI)", ("data",), _no_media,
        "World Development Indicators are CC BY 4.0; cite the World Bank and the indicator code.",
    ),
}  # fmt: skip

_last_call: dict[str, float] = {}
_blocked_until: dict[str, float] = {}  # source -> monotonic time; set after an HTTP 429
_locks: dict[str, threading.Lock] = {name: threading.Lock() for name in (*SOURCES, *DATA_SOURCES)}
BACKOFF_429 = 600.0
BACKOFF_BLOCKED = 3600.0


def wait_turn(src: Source) -> None:
    """Per-process interval limiter; the lock serialises a source's calls across the search pool.

    shortcut: the limiter is per process (the server and a render subprocess each count separately),
    upgrade to a file lock under vault/cache/ if LoC ever blocks us.
    """
    with _locks.setdefault(src.name, threading.Lock()):
        gap = src.min_interval - (time.monotonic() - _last_call.get(src.name, -1e9))
        if gap > 0:
            time.sleep(gap)
        _last_call[src.name] = time.monotonic()


def lookup(name: str) -> Source | None:
    return SOURCES.get(name) or DATA_SOURCES.get(name)


def rate_limited(name: str) -> bool:
    return time.monotonic() < _blocked_until.get(name, 0.0)


def mark_rate_limited(name: str, seconds: float = BACKOFF_429) -> None:
    _blocked_until[name] = time.monotonic() + seconds
