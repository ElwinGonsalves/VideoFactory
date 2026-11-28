"""Judge Demo Mode (VF_DEMO_MODE=1): an access code, no publishing, no key editing, per-IP job limits.

Off by default, so local use is unchanged. server.py enforces it; this module holds the settings and the counters.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import threading

from common import settings


class QueueFull(Exception):
    """A second heavy job was submitted while one is queued or running."""


ENABLED = settings.env("VF_DEMO_MODE").lower() in ("1", "true", "yes")
CODE = settings.env("VF_DEMO_CODE")
MAX_SEC = int(settings.env("VF_DEMO_MAX_SEC") or 60)
JOBS_PER_HOUR = int(settings.env("VF_DEMO_JOBS_PER_HOUR") or 6)
MAX_UPLOAD_MB = int(settings.env("VF_DEMO_MAX_UPLOAD_MB") or 50)

if ENABLED and not CODE:
    print("VF_DEMO_MODE is on but VF_DEMO_CODE is empty: the gate stays closed for everyone.")

_SECRET = secrets.token_bytes(32)  # per process: cookies die with a restart
_hits: dict[str, list[float]] = {}
_lock = threading.Lock()

JOB_PATHS = re.compile(
    r"^/api/(projects/write|projects/[^/]+/render|analyze|ideas/.+|batch/(run|render-written)"
    r"|edit/[^/]+/(plan|build)|series/[^/]+/(plan|handoff)|smoke)$"
)
PUBLISH_PATHS = re.compile(
    r"^/api/(library/[^/]+/publish|schedule/(run|retry|release)/.+|schedule/daemon"
    r"|settings/(login|check|youtube-connect|youtube-client|test-platform))$"
)


def cookie_value() -> str:
    return hmac.new(_SECRET, b"vf-demo", hashlib.sha256).hexdigest()


def authed(cookie: str | None) -> bool:
    return bool(cookie) and hmac.compare_digest(str(cookie).encode(), cookie_value().encode())


def code_ok(supplied: str) -> bool:
    return bool(CODE) and secrets.compare_digest(supplied.encode(), CODE.encode())


def allow(ip: str, now: float) -> bool:
    """Sliding one-hour window, JOBS_PER_HOUR job starts per IP."""
    with _lock:
        hits = [t for t in _hits.get(ip, []) if now - t < 3600]
        ok = len(hits) < JOBS_PER_HOUR
        if ok:
            hits.append(now)
        _hits[ip] = hits
        return ok


def reset() -> None:
    _hits.clear()
