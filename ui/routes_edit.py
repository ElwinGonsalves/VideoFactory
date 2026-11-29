"""/api/edit: the own-assets editor (The Stitching Room).

Only this router and the `editor.cli` jobs write edit.json. While a plan or build job runs for a project, edits to
it return 409. The session-token middleware in ui/server.py covers every /api/ path. Handlers import the job
manager lazily (`from ui import server`) to avoid a circular import.
"""

from __future__ import annotations

import errno
from typing import Any

from fastapi import APIRouter, Body, File, Form, HTTPException, UploadFile

from common import sha256_file
from editor import project

router = APIRouter(prefix="/api/edit")


@router.get("/ping")
def ping() -> dict[str, bool]:
    return {"ok": True}


def _slug(slug: str) -> str:
    if not slug or not all(c.isalnum() or c in "-_" for c in slug) or len(slug) > 60:
        raise HTTPException(400, "slug: letters, digits, - and _ only")
    if not project.exists(slug):
        raise HTTPException(404, "no editor project with that name")
    return slug


def _busy(slug: str) -> None:
    from ui import server

    if any(j.meta.get("slug") == slug and j.status in ("queued", "running") for j in server.jobs.jobs.values()):
        raise HTTPException(409, "a plan or stitch job is running for this project; wait for it to finish")


def _view(plan: dict[str, Any]) -> dict[str, Any]:
    from editor.uploads import thumb_rel

    thumbs = {a["id"]: t for a in plan.get("assets", []) if (t := thumb_rel(plan["slug"], a))}
    script = project.project_dir(plan["slug"]) / "script.json"
    stale = bool(plan.get("built_hash")) and script.exists() and sha256_file(script) != plan["built_hash"]
    return {**plan, "thumbs": thumbs, "script_edited": stale}


def _episode_seed(stamp: Any) -> dict[str, Any]:
    """Plan fields for an edit of a written series episode ("<series id>:<n>"): its script lines and the bible's
    length, aspect, style and mood. The finished Stitch re-links the episode to the edit (editor/build.py)."""
    import re

    from common import PROJECTS, read_json
    from series import store

    m = re.match(r"^([a-z0-9-]{1,60}):(\d{1,3})$", str(stamp or ""))
    if not m:
        raise HTTPException(400, "series: '<series id>:<episode number>'")
    sid, n = m[1], int(m[2])
    series = store.get_series(sid)
    try:
        ep = store.get_episode(sid, n)
    except KeyError as exc:
        raise HTTPException(404, f"no episode {n} in series {sid}") from exc
    path = PROJECTS / str(ep.get("project_id") or "") / "script.json"
    if not ep.get("project_id") or not path.exists():
        raise HTTPException(400, f"episode {n} has no script yet: write it in the Grimoire first")
    scenes = read_json(path).get("scenes") or []
    lines = [" ".join(str(s.get("narration") or "").split())[:300] for s in scenes]
    data = {r["id"]: r for r in ep.get("assets") or [] if r.get("kind") == "data" and r.get("id")}
    # keyed by line text: a cut or edited line simply loses its chart (editor/build.draft)
    charts = [{"text": t, "visual": s["visual"], "record": data[s["asset"]]}
              for s, t in zip(scenes, lines, strict=True) if t and s.get("asset") in data and s.get("visual")]  # fmt: skip
    b = (series or {}).get("bible") or {}
    out: dict[str, Any] = {"lines": [x for x in lines if x][: project.MAX_LINES], "series": {"id": sid, "episode": n},
                           "target_sec": max(15, min(60, int(b.get("length_sec") or 45) // 5 * 5))}  # fmt: skip
    if charts:
        out["charts"] = charts
    out["script_text"] = "\n\n".join(out["lines"])
    if b.get("aspect_ratio") in project.ASPECTS:
        out["aspect"] = b["aspect_ratio"]
    if b.get("style") and project.remotion_style(str(b["style"])):
        out["style"] = b["style"]
    return {"title": ep["title"], **out, "mood": b.get("music_mood")}


@router.post("", status_code=201)
def create(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    from common.slugs import title_slug

    seed = _episode_seed(body["series"]) if body.get("series") else {}
    ep_title = seed.pop("title", "")
    title = project.clean_title(body.get("title") or ep_title)
    if not title:
        raise HTTPException(400, "title: 1-100 characters")
    slug = title_slug(title)
    project.project_dir(slug).mkdir(parents=True, exist_ok=True)
    plan = project.new_plan(slug, title)
    if (mood := seed.pop("mood", None)) in project.MOODS:
        plan["music"]["mood"] = mood
    return _view(project.save(slug, {**plan, **seed}))


@router.get("")
def list_edits() -> list[dict[str, Any]]:
    out = []
    for p in sorted(project.PROJECTS.glob("*/edit.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            plan = project.load(p.parent.name)
        except ValueError:
            continue
        out.append({"slug": plan["slug"], "title": plan["title"], "status": plan.get("status", "draft"),
                    "assets": len(plan.get("assets", [])), "mtime": p.stat().st_mtime})  # fmt: skip
    return out


@router.get("/{slug}")
def get_edit(slug: str) -> dict[str, Any]:
    return _view(project.load(_slug(slug)))


@router.put("/{slug}")
def update(slug: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    _busy(_slug(slug))
    plan = project.load(slug)
    try:
        new = project.validate_update(plan, body)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if "lines" not in body and new.get("script_text") == plan.get("script_text"):
        new["lines"] = plan.get("lines", [])  # an unchanged save (textarea blur) keeps the planned lines
    if new.get("lines") != plan.get("lines") or new.get("style") != plan.get("style"):
        # matches and fit index the old lines and style; Plan it must run again before Stitch (recommendations
        # stay so the plan run remembers approved/rejected decisions)
        new.update(status="draft", matches=[], fit={})
    elif (
        any(k in body for k in ("script_text", "lines", "target_sec", "aspect", "style", "voice", "directions"))
        and new.get("status") == "built"
    ):
        new["status"] = "planned"  # the stitched script is out of date
    if "lines" in body or "script_text" in body:
        n = len(new.get("lines", []))
        new["pins"] = {k: v for k, v in (new.get("pins") or {}).items() if v < n}
        new["directions"] = {k: v for k, v in (new.get("directions") or {}).items() if int(k) < n}
    if "pins" in body and new.get("matches"):  # show a pin at once; the next plan run re-matches the rest
        by_asset = {v: k for k, v in new["pins"].items()}
        new["matches"] = [{**m, "asset": by_asset[m["line"]], "source": "pinned", "score": 1.0, "why": "pinned by you"}
                          if m["line"] in by_asset else ({**m, "asset": None, "source": "generated"} if m.get("asset") in new["pins"] else m)
                          for m in new["matches"]]  # fmt: skip
    return _view(project.save(slug, new))


@router.post("/{slug}/assets")
def upload(slug: str, files: list[UploadFile] = File(...), role: str = Form(""), owner_ok: str = Form(""),
           author: str = Form("")) -> dict[str, Any]:  # fmt: skip
    from editor.uploads import UploadError, save_stream

    _busy(_slug(slug))
    if owner_ok.lower() not in ("true", "1", "on", "yes"):
        raise HTTPException(400, "confirm you own or may use these files")
    if role and role not in ("music", "voice", "visual"):
        raise HTTPException(400, "role: music, voice or visual")
    plan = project.load(slug)
    try:
        for f in files:
            save_stream(plan, f.file, f.filename or "upload", role_hint=role or None, author=author)
    except UploadError as exc:
        project.save(slug, plan)  # files that made it in before the bad one stay
        raise HTTPException(exc.status, str(exc)) from exc
    except OSError as exc:
        if exc.errno == errno.ENOSPC:
            raise HTTPException(507, "disk is full: free space or delete old renders in Library") from exc
        raise
    if plan.get("status") == "built":
        plan["status"] = "planned"
    return _view(project.save(slug, plan))


@router.post("/{slug}/plan")
def plan_job(slug: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    from ui import server

    _busy(_slug(slug))
    plan = project.load(slug)
    words = len(" ".join(plan.get("lines") or [plan.get("script_text", "")]).split())
    voice_up = (plan.get("voice") or {}).get("mode") == "upload"
    if not voice_up and not 8 <= words <= 400:
        raise HTTPException(400, f"script_text: 8-400 words when planning (this one has {words})")
    args = ["-m", "editor.cli", "plan", slug] + (["--no-llm"] if body.get("no_llm") else [])
    return server.jobs.submit("llm", f"plan edit: {plan['title'][:50]}", args, {"slug": slug}).public()


@router.post("/{slug}/decisions")
def decisions(slug: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    from editor.plan import apply_decisions

    _busy(_slug(slug))
    items = body.get("decisions")
    if not isinstance(items, list) or not items:
        raise HTTPException(400, "decisions: a non-empty list of {id, status}")
    plan = project.load(slug)
    try:
        plan = apply_decisions(plan, [d for d in items if isinstance(d, dict)])
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if plan.get("status") == "built":
        plan["status"] = "planned"
    return _view(project.save(slug, plan))


@router.post("/{slug}/vault")
def vault_fill(slug: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    """Fill one line with a Boneyard result: licence gate, download into uploads/vault/, pin it to the line."""
    import requests

    import vault
    from common import assets, settings
    from editor import quality
    from editor.plan import pin_vault

    _busy(_slug(slug))
    rec, line = body.get("record"), body.get("line")
    if not isinstance(rec, dict) or not isinstance(line, int):
        raise HTTPException(400, "send {line, record}")
    if not rec.get("page_url"):
        raise HTTPException(403, "licence unknown is not allowed (the result has no source page)")
    commercial = body.get("commercial")  # the search panel's switch; absent = the saved setting
    if commercial is not None and not isinstance(commercial, bool):
        raise HTTPException(400, "commercial: true or false")
    if commercial is None:
        commercial = bool(settings.load().get("vault", {}).get("commercial_only", True))
    try:
        clean = assets.make_record(**{**rec, "origin": "vault"})
    except ValueError as exc:
        raise HTTPException(400, f"record: {exc}") from exc
    if clean.get("kind") not in ("image", "video"):
        raise HTTPException(400, "record: only photos and clips can fill a line")
    if not assets.license_allowed(clean["license_code"], commercial):
        raise HTTPException(403, f"licence {clean['license_code']} is not allowed")
    plan = project.load(slug)
    dest = project.project_dir(slug) / "uploads" / "vault"
    try:
        got = dict(vault.fetch(clean, dest, commercial_only=commercial))
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(413, str(exc)) from exc
    except requests.RequestException as exc:
        raise HTTPException(502, f"could not download from {clean.get('source')}") from exc
    path = dest / got["file"]
    got["stored"] = project.rel(path)
    try:
        got.update(quality.probe(path, got["kind"]))
    except ValueError as exc:
        raise HTTPException(415, f"the downloaded file is not usable: {exc}") from exc
    try:
        plan = pin_vault(plan, line, got)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    entry = project.asset(plan, got["id"])
    entry["role"] = "visual"
    entry["quality"] = quality.check(entry, path, plan["aspect"], project.project_dir(slug) / "uploads" / ".work")
    if plan.get("status") == "built":
        plan["status"] = "planned"
    return _view(project.save(slug, plan))


@router.post("/{slug}/build")
def build_job(slug: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    from ui import server

    _busy(_slug(slug))
    plan = project.load(slug)
    if plan.get("status") not in ("planned", "built"):
        raise HTTPException(400, "plan the edit first (Plan it), then Stitch it")
    script = project.project_dir(slug) / "script.json"
    if (plan.get("built_hash") and script.exists() and not body.get("force")
            and sha256_file(script) != plan["built_hash"]):  # fmt: skip
        raise HTTPException(409, "script.json was edited after Stitch; rebuild with force to overwrite those edits")
    args = ["-m", "editor.cli", "build", slug] + (["--force"] if body.get("force") else [])
    return server.jobs.submit("render", f"stitch {slug}", args, {"slug": slug}).public()
