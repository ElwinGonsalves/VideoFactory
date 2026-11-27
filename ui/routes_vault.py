"""/api/vault: the public asset vault (The Boneyard). Owned by lane C; the foundation ships /ping and a
working /search so the editor and the planner can call real search from the start."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

import vault

router = APIRouter(prefix="/api/vault")


@router.get("/ping")
def ping() -> dict[str, bool]:
    return {"ok": True}


@router.get("/search")
def search(
    q: str = Query(..., max_length=200),
    kinds: str = "image",
    sources: str = "",
    commercial: bool | None = None,
    limit: int = 12,
    orientation: str | None = None,
) -> dict[str, Any]:
    """Comma lists for kinds and sources. Validation errors come back as 400 with the rule that failed."""
    try:
        return vault.search(
            q,
            kinds=tuple(k.strip() for k in kinds.split(",") if k.strip()),
            sources=[s.strip() for s in sources.split(",") if s.strip()] or None,
            commercial_only=commercial,
            limit=limit,
            orientation=orientation or None,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
