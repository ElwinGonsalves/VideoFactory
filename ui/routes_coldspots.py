"""/api/coldspots: the Ghost Critic's pre-render check (lane D). The rules and fixes are pure (pipeline/coldspots.py);
this router reads the files, keeps the undo copies and writes script.json.

Undo copies live in projects/<slug>/.coldspots/undo-<n>.json (n = 0..9, the oldest slot is reused) with
stack.json holding the order. A copy is the exact bytes of script.json before a fix, so Undo is byte-equal.
Nothing is ever deleted: Undo only moves the stack pointer; the slot is overwritten later.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, HTTPException

from common import PROJECTS, safe_replace
from pipeline import coldspots as cs

router = APIRouter(prefix="/api/coldspots")
log = logging.getLogger(__name__)
SPOT_ID = re.compile(r"^s\d{1,3}-[a-z_]{3,20}$")
UNDO_SLOTS = 10


def _project(slug: str) -> Path:
    if not slug or not all(c.isalnum() or c in "-_" for c in slug) or len(slug) > 60:
        raise HTTPException(400, "slug: letters, digits, - and _ only")
    proj = PROJECTS / slug
    if not (proj / "script.json").exists():
        raise HTTPException(404, "no script.json for that project")
    return proj


def _script(proj: Path) -> dict[str, Any]:
    try:
        data = json.loads((proj / "script.json").read_text(encoding="utf-8-sig"))
    except ValueError as exc:
        raise HTTPException(400, f"script.json is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise HTTPException(400, "script.json is not valid JSON: expected an object")
    return data


def _timing(proj: Path) -> dict[str, Any] | None:
    """timing.json when a voice run happened after the last script.json edit, else None (estimate)."""
    path = proj / "assets" / "timing.json"
    try:
        if path.stat().st_mtime < (proj / "script.json").stat().st_mtime:
            return None
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else {}


def _report(proj: Path, script: dict[str, Any]) -> dict[str, Any]:
    return {**cs.check(script, _timing(proj), slug=proj.name), "can_undo": bool(_stack(proj))}


def _busy(slug: str) -> None:
    from ui import server

    if any(j.meta.get("slug") == slug and j.status in ("queued", "running") for j in server.jobs.jobs.values()):
        raise HTTPException(409, "a render or stitch job is running for this project; wait for the render to finish")


def _write(path: Path, data: bytes) -> None:
    tmp = path.with_name(f".{path.name}.coldspots.tmp")
    try:
        tmp.write_bytes(data)
        safe_replace(tmp, path)
    except OSError as exc:
        log.error("could not save %s: %s", path, exc)
        raise HTTPException(503, "could not save script.json (the file is locked); retry") from exc


def _stack(proj: Path) -> list[int]:
    try:
        got = json.loads((proj / ".coldspots" / "stack.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [n for n in got if isinstance(n, int) and 0 <= n < UNDO_SLOTS] if isinstance(got, list) else []


def _push_undo(proj: Path, before: bytes) -> None:
    folder = proj / ".coldspots"
    folder.mkdir(exist_ok=True)
    stack = _stack(proj)
    free = [n for n in range(UNDO_SLOTS) if n not in stack]
    n = free[0] if free else stack.pop(0)  # all 10 used: overwrite the oldest
    _write(folder / f"undo-{n}.json", before)
    _write(folder / "stack.json", json.dumps([*stack, n]).encode())


@router.get("/{slug}")
def get_report(slug: str) -> dict[str, Any]:
    proj = _project(slug)
    return _report(proj, _script(proj))


@router.post("/{slug}/fix")
def fix(slug: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    proj = _project(slug)
    spot_id, kind = str(body.get("spot_id", "")), str(body.get("fix", ""))
    if not SPOT_ID.match(spot_id) or kind not in cs.FIX_KINDS:
        raise HTTPException(400, f"send {{spot_id, fix}}; fix is one of {', '.join(cs.FIX_KINDS)}")
    _busy(slug)
    path = proj / "script.json"
    before = path.read_bytes()
    script = _script(proj)
    spot = next((s for s in _report(proj, script)["spots"] if s["id"] == spot_id), None)
    chosen = next((f for f in (spot or {}).get("fixes", []) if f["kind"] == kind), None)
    if spot is None or chosen is None:
        raise HTTPException(409, "this cold spot changed; check again")
    try:
        new = cs.apply_fix(script, spot, chosen)
    except ValueError as exc:
        raise HTTPException(409, f"this cold spot changed; check again ({exc})") from exc
    _push_undo(proj, before)
    _write(path, json.dumps(new, indent=2, ensure_ascii=False).encode("utf-8"))
    out: dict[str, Any] = {"report": _report(proj, new), "script": new}
    target = new.get("target_sec")
    if isinstance(target, (int, float)) and (est := cs.estimate_sec(new)) > target:
        out["warning"] = f"About {est:.1f} s now, over the {target:g} s target."
    return out


@router.post("/{slug}/undo")
def undo(slug: str) -> dict[str, Any]:
    proj = _project(slug)
    _busy(slug)
    stack = _stack(proj)
    src = proj / ".coldspots" / f"undo-{stack[-1]}.json" if stack else None
    if src is None or not src.exists():
        raise HTTPException(404, "nothing to undo")
    _write(proj / "script.json", src.read_bytes())
    _write(proj / ".coldspots" / "stack.json", json.dumps(stack[:-1]).encode())
    script = _script(proj)
    return {"report": _report(proj, script), "script": script}
