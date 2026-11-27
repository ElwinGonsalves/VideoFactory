"""/api/edit: the own-assets editor (The Stitching Room). Owned by lane A; the foundation ships only /ping.

A handler that needs the job manager imports it lazily (`from ui import server; server.jobs.submit(...)`)
to avoid a circular import. The session-token middleware in ui/server.py already covers every /api/ path.
"""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/api/edit")


@router.get("/ping")
def ping() -> dict[str, bool]:
    return {"ok": True}
