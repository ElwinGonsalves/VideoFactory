"""/api/vault: the public asset vault (The Boneyard). Search, sources and settings, fetch into a project,
open data for charts, and a credits preview. Keys never leave the server: they are not in any answer."""

from __future__ import annotations

import sys
from typing import Any

import requests
from fastapi import APIRouter, Body, HTTPException, Query

import vault
from common import PROJECTS, assets, read_json, settings
from vault.http import SourceError

router = APIRouter(prefix="/api/vault")
TARGETS = {"uploads": ("uploads", "vault"), "media": ("assets", "media")}  # project-relative folders


@router.get("/ping")
def ping() -> dict[str, bool]:
    return {"ok": True}


@router.get("/sources")
def sources() -> dict[str, Any]:
    return {"sources": vault.sources_status(), "commercial_only": bool(vault._prefs().get("commercial_only", True))}


@router.put("/settings")
def put_settings(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    update: dict[str, Any] = {}
    if "commercial_only" in body:
        if not isinstance(body["commercial_only"], bool):
            raise HTTPException(400, "commercial_only: true or false")
        update["commercial_only"] = body["commercial_only"]
    if "sources" in body:
        given = body["sources"]
        known = {*vault.SOURCES, *vault.DATA_SOURCES}
        if not isinstance(given, dict) or not all(k in known and isinstance(v, bool) for k, v in given.items()):
            raise HTTPException(400, "sources: {name: true|false} with known source names")
        update["sources"] = given
    return settings.save_prefs({"vault": update})["vault"]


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


def _project(slug: str) -> Any:
    from ui.server import _slug_ok

    proj = PROJECTS / _slug_ok(str(slug or ""))
    if not proj.is_dir():
        raise HTTPException(404, f"no project '{slug}'")
    return proj


@router.post("/fetch")
def fetch(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    """Download a search result into a project. The posted record is never trusted: it is rebuilt from a
    cached search answer of the last 24 h, so its licence is the one the source gave."""
    proj = _project(body.get("slug", ""))
    target = body.get("target", "uploads")
    if target not in TARGETS:
        raise HTTPException(400, "target: uploads or media")
    commercial = body.get("commercial")  # the search panel's switch; absent = the saved setting
    if commercial is not None and not isinstance(commercial, bool):
        raise HTTPException(400, "commercial: true or false")
    posted = body.get("record") if isinstance(body.get("record"), dict) else {}
    rec = vault.cached_result(str(posted.get("id", "")), str(posted.get("url", "")), str(posted.get("kind", "")))
    if rec is None:
        raise HTTPException(400, "pick a result from a search (this one is not in the last 24 h of searches)")
    try:
        return dict(vault.fetch(rec, proj.joinpath(*TARGETS[target]), commercial_only=commercial))
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except vault.UnusableFile as exc:
        print(f"vault fetch {rec['source']}: unusable file", file=sys.stderr)
        raise HTTPException(422, f"the file from {assets.SOURCE_LABELS.get(rec['source'], rec['source'])} is "
                                 f"not a usable {rec['kind']}") from exc  # fmt: skip
    except ValueError as exc:
        raise HTTPException(413, str(exc)) from exc
    except requests.RequestException as exc:
        print(f"vault fetch {rec['source']}: {type(exc).__name__}", file=sys.stderr)
        raise HTTPException(502, f"could not download from {assets.SOURCE_LABELS.get(rec['source'])}") from exc


@router.get("/picks/{slug}")
def picks(slug: str) -> dict[str, Any]:
    """Records already fetched into a project (both targets), with their credits."""
    proj = _project(slug)
    recs: list[assets.AssetRecord] = []
    for parts in TARGETS.values():
        attr = proj.joinpath(*parts, "attribution.json")
        if attr.exists():
            recs += assets.used_records({}, [e for e in read_json(attr) if isinstance(e, dict)])
    return {"records": recs, **_credits(recs)}


@router.get("/data/search")
def data_search(q: str = Query(..., max_length=200), sources: str = "") -> dict[str, Any]:
    try:
        return vault.data_search(q, sources=[s.strip() for s in sources.split(",") if s.strip()] or None)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/data/fetch")
def data_fetch(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    try:
        return dict(vault.data_fetch(str(body.get("source", "")), str(body.get("id", "")),
                                     str(body.get("entity") or "World")))  # fmt: skip
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except SourceError as exc:
        raise HTTPException(502, f"{body.get('source')}: {exc.reason}") from exc


def _credits(recs: list[assets.AssetRecord]) -> dict[str, Any]:
    probe: dict[str, Any] = {"scenes": [{"narration": ""}]}
    assets.apply_credits(probe, recs)
    card = next((s["visual"]["items"] for s in probe["scenes"] if s.get("beat") == "credits"), [])
    return {"card": card, "description": assets.credits_block(recs)}


@router.post("/credits")
def credits(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    """Preview only: the card lines and the description block for these records."""
    given = body.get("records")
    if not isinstance(given, list) or len(given) > 200 or not all(isinstance(r, dict) for r in given):
        raise HTTPException(400, "records: a list of up to 200 asset records")
    try:
        recs = [assets.make_record(**{k: v for k, v in r.items() if k != "credit"}) for r in given]
    except (TypeError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return _credits(recs)
