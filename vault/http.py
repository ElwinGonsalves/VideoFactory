"""One HTTP helper for every vault source: per-source interval, 20 s timeout, 429 cooldown, scrubbed errors.

Errors raised here never carry the request URL or its params, because Pixabay's key travels in the query
string. Callers see a SourceError whose message is safe for logs and for the browser.
"""

from __future__ import annotations

import sys
from typing import Any

import requests

from media_pipeline.fetch_free_media import HEADERS
from vault import sources as registry

TIMEOUT = 20


class SourceError(requests.RequestException):
    """A source failed; `reason` is the user-facing skip reason (no URL, no key)."""

    def __init__(self, reason: str, status: int = 0) -> None:
        super().__init__(reason)
        self.reason, self.status = reason, status


def _reason(name: str, status: int, body: str) -> str:
    src = registry.lookup(name)
    if status == 429:
        registry.mark_rate_limited(name)
        return "rate limited, paused 10 min"
    if status == 403 and "<html" in body[:400].lower() and name == "loc":
        # loc.gov answers automated clients with a Cloudflare challenge page; we never try to get past it
        registry.mark_rate_limited(name, registry.BACKOFF_BLOCKED)
        return "loc.gov sent a bot-check page, paused 1 h"
    if status in (401, 403) and src and src.needs_key:
        return f"key rejected: check {src.needs_key} in Settings"
    return f"HTTP {status}"


def get_json(name: str, url: str, params: dict[str, Any] | None = None, headers: dict[str, str] | None = None) -> Any:
    """GET a JSON (or, with `.csv` URLs, text) answer from source `name`, waiting its turn first."""
    src = registry.lookup(name)
    if src is not None:
        registry.wait_turn(src)
    try:
        res = requests.get(url, params=params, headers={**HEADERS, **(headers or {})}, timeout=TIMEOUT)
    except requests.Timeout:
        print(f"vault {name}: Timeout", file=sys.stderr)
        raise SourceError("timed out") from None  # `from None`: the chained error would print the keyed URL
    except requests.RequestException as exc:
        print(f"vault {name}: {type(exc).__name__}", file=sys.stderr)
        raise SourceError("network error") from None
    if not res.ok:
        why = _reason(name, res.status_code, res.text)
        print(f"vault {name}: HTTP {res.status_code}", file=sys.stderr)
        raise SourceError(why, res.status_code)
    if url.endswith(".csv"):
        return res.text
    try:
        return res.json()
    except ValueError:
        print(f"vault {name}: bad response", file=sys.stderr)
        raise SourceError("bad response") from None
