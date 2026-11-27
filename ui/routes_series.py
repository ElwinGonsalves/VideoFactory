"""/api/series: the series workspace (The Grimoire). Owned by lane B; the foundation ships only /ping.

The CRUD lives in series/store.py: KeyError -> 404, ValueError -> 400, sqlite3.OperationalError -> 503.
"""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/api/series")


@router.get("/ping")
def ping() -> dict[str, bool]:
    return {"ok": True}
