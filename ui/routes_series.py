"""/api/series: the series workspace (The Grimoire). Owned by lane B.
The CRUD lives in series/store.py: KeyError -> 404, ValueError -> 400, sqlite3.OperationalError -> 503.
Planning and map suggestions run as `llm` jobs (python -m series.cli); hand-off goes through /api/batch/run.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Callable
from typing import Any, TypeVar

from fastapi import APIRouter, Body, HTTPException

from common import PROJECTS, db, read_json, write_json
from series import cli, planner, store
from series import concepts as cm
from series import log as series_log

router = APIRouter(prefix="/api/series")
T = TypeVar("T")
SERIES_ID = re.compile(r"^[a-z0-9-]{1,60}$")
MODES = ("scripts", "render", "schedule")
LOG_FIELDS = ("hook", "concepts", "key_terms", "topics")


def _call(fn: Callable[..., T], *a: Any, **k: Any) -> T:
    try:
        return fn(*a, **k)
    except KeyError as exc:
        raise HTTPException(404, str(exc.args[0]) if exc.args else "not found") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except sqlite3.OperationalError as exc:
        raise HTTPException(503, f"the series database is busy ({exc})") from exc


def _sid(series_id: str) -> str:
    if not SERIES_ID.match(series_id):
        raise HTTPException(400, "series id: lowercase letters, digits and dashes (1-60)")
    if _call(store.get_series, series_id) is None:
        raise HTTPException(404, f"unknown series {series_id}")
    return series_id


def _n(n: int) -> int:
    if not 1 <= n <= 999:
        raise HTTPException(400, "episode number: 1 to 999")
    return n


def _job(title: str, args: list[str]) -> dict[str, Any]:
    from ui import server

    return server.jobs.submit("llm", title, ["-m", "series.cli", *args]).public()


def _saved(series_id: str, name: str) -> dict[str, Any]:
    path = cli.out_dir(series_id) / name
    if not path.exists():
        raise HTTPException(404, "nothing yet: run it first")
    return read_json(path)


@router.get("/ping")
def ping() -> dict[str, bool]:
    return {"ok": True}


# ------------------------------------------------------------------ series + bible
@router.get("")
def list_series() -> list[dict[str, Any]]:
    return _call(store.list_series)


@router.post("", status_code=201)
def create_series(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    return _call(store.create_series, body.get("name", ""), body.get("topic") or "", body.get("bible"))


@router.get("/{series_id}")
def get_series(series_id: str) -> dict[str, Any]:
    sid = _sid(series_id)
    series = _call(store.get_series, sid) or {}
    concepts = _call(store.get_concepts, sid)
    episodes = _call(store.list_episodes, sid)
    covered = {c for e in episodes for c in e["concepts"]}
    defined = {t.casefold() for e in episodes for t in e["key_terms"]}
    gaps = [g["term"] for g in series["bible"]["glossary"] if g["term"].casefold() not in defined]
    return {**series, "concepts": concepts, "layers": cm.layers(concepts), "status": cm.status(concepts, covered),
            "next": {"frontier": cm.frontier(concepts, covered), "gaps": gaps}}  # fmt: skip


@router.put("/{series_id}")
def update_series(series_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    sid = _sid(series_id)
    return _call(store.update_series, sid, name=body.get("name"), topic=body.get("topic"), bible=body.get("bible"))


# ------------------------------------------------------------------ concept map
@router.put("/{series_id}/concepts")
def set_concepts(series_id: str, body: dict[str, Any] = Body(...)) -> list[dict[str, Any]]:
    return _call(store.set_concepts, _sid(series_id), body.get("concepts"))


@router.post("/{series_id}/concepts/suggest")
def suggest_concepts(series_id: str) -> dict[str, Any]:
    sid = _sid(series_id)
    return _job(f"suggest a concept map: {sid}", ["suggest-concepts", sid])


@router.get("/{series_id}/concepts/suggested")
def suggested_concepts(series_id: str) -> dict[str, Any]:
    return _saved(_sid(series_id), "concepts.suggested.json")


# ------------------------------------------------------------------ episodes
@router.get("/{series_id}/episodes")
def episodes(series_id: str) -> list[dict[str, Any]]:
    return _call(series_log.sync, _sid(series_id))


def _stats(ep: dict[str, Any], stats: Any) -> dict[str, Any]:
    """Views and likes go to analytics (shared with the weekly sync); the rest stays on the episode."""
    if not isinstance(stats, dict):
        raise HTTPException(400, "stats: {views, likes, avg_view_pct, notes}")
    for key in ("views", "likes"):
        v = stats.get(key)
        if v is not None and (not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 10**10):
            raise HTTPException(400, f"stats.{key}: a whole number from 0")
    pct = stats.get("avg_view_pct")
    if pct is not None and (isinstance(pct, bool) or not isinstance(pct, (int, float)) or not 0 <= pct <= 100):
        raise HTTPException(400, "stats.avg_view_pct: 0 to 100")
    notes = stats.get("notes", (ep["stats"] or {}).get("notes", ""))
    if not isinstance(notes, str) or len(notes) > 500:
        raise HTTPException(400, "stats.notes: at most 500 characters")
    out = {**(ep["stats"] or {}), "avg_view_pct": pct if "avg_view_pct" in stats else ep["stats"].get("avg_view_pct"),
           "notes": notes}  # fmt: skip
    if "views" in stats or "likes" in stats:
        slug = ep["project_id"]
        if not slug:
            raise HTTPException(400, "link a project to this episode first, then add its views and likes")
        with db.connect() as conn:
            row = conn.execute("SELECT views, likes FROM analytics WHERE project_id=?", (slug,)).fetchone()
        old = dict(row) if row else {"views": None, "likes": None}
        db.set_stats(slug, stats.get("views", old["views"]), stats.get("likes", old["likes"]))
        with db.connect() as conn:
            out["entered_at"] = conn.execute("SELECT fetched_at FROM analytics WHERE project_id=?", (slug,)).fetchone()[
                0
            ]
    return out


@router.put("/{series_id}/episodes/{n}")
def update_episode(series_id: str, n: int, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    sid, n = _sid(series_id), _n(n)
    ep = _call(store.get_episode, sid, n)
    fields = {k: body[k] for k in ("title", "brief", *LOG_FIELDS, "assets") if k in body}
    if any(k in body for k in LOG_FIELDS):
        fields["log_source"] = "manual"
    if "stats" in body:
        fields["stats"] = _stats(ep, body["stats"])
    return _call(store.update_episode, sid, n, **fields)


@router.post("/{series_id}/episodes/{n}/link")
def link_project(series_id: str, n: int, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    from ui import server

    sid, n = _sid(series_id), _n(n)
    slug = server._slug_ok(str(body.get("slug") or ""))
    path = PROJECTS / slug / "script.json"
    if not path.exists():
        raise HTTPException(404, f"no script.json for {slug}")
    other = _call(store.episode_for_project, slug)
    if other and (other["series_id"], other["number"]) != (sid, n):
        raise HTTPException(400, f"{slug} is already episode {other['number']} of {other['series_id']}")
    return _call(series_log.after_write, sid, n, slug, read_json(path))


@router.post("/{series_id}/episodes/discard")
def discard(series_id: str, body: dict[str, Any] = Body(...)) -> dict[str, int]:
    numbers = body.get("numbers")
    if (
        not isinstance(numbers, list)
        or not numbers
        or len(numbers) > 20
        or not all(isinstance(x, int) for x in numbers)
    ):
        raise HTTPException(400, "numbers: a list of 1 to 20 episode numbers")
    return {"discarded": _call(store.discard_planned, _sid(series_id), numbers)}


@router.post("/{series_id}/episodes/{n}/data")
def attach_data(series_id: str, n: int, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    import requests

    import vault

    sid, n = _sid(series_id), _n(n)
    ep = _call(store.get_episode, sid, n)
    source, indicator = str(body.get("source") or ""), str(body.get("indicator_id") or "")
    if not source or not indicator:
        raise HTTPException(400, "source and indicator_id are required")
    try:
        rec = vault.data_fetch(source, indicator, str(body.get("entity") or "World"))
    except LookupError as exc:
        raise HTTPException(404, f"{source} data is not available yet ({exc})") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except requests.RequestException as exc:
        print(f"WARNING series data: {source} {type(exc).__name__}", flush=True)
        raise HTTPException(502, f"could not reach {source}") from exc
    kept = [a for a in ep["assets"] if a.get("id") != rec["id"]]
    return _call(store.update_episode, sid, n, assets=[*kept, dict(rec)])


# ------------------------------------------------------------------ planner
@router.post("/{series_id}/plan")
def plan(series_id: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    sid = _sid(series_id)
    count = body.get("count", 3)
    if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= 10:
        raise HTTPException(400, "count: 1 to 10 episodes")
    args = ["plan", sid, "--count", str(count), *([] if body.get("use_llm", True) else ["--no-llm"])]
    return _job(f"plan {count} episode(s): {sid}", args)


@router.get("/{series_id}/proposals")
def proposals(series_id: str) -> dict[str, Any]:
    """The last plan; an empty one (not a 404) before the first run, so the page loads without a failed request."""
    sid = _sid(series_id)
    path = cli.out_dir(sid) / "proposals.json"
    if not path.exists():
        return {"created_at": None, "basis": "", "proposals": [], "notes": [], "stale": False}
    saved = read_json(path)
    return {**saved, "stale": saved.get("basis") != planner.basis(_call(store.list_episodes, sid))}


@router.post("/{series_id}/proposals/accept")
def accept(series_id: str, body: dict[str, Any] = Body(...)) -> list[dict[str, Any]]:
    sid = _sid(series_id)
    ids = body.get("ids")
    if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
        raise HTTPException(400, 'ids: the proposals to accept, like ["p1"]')
    path = cli.out_dir(sid) / "proposals.json"
    saved = read_json(path) if path.exists() else None
    if not saved or saved.get("basis") != planner.basis(_call(store.list_episodes, sid)):
        raise HTTPException(409, "plan again: the series changed since this plan")
    chosen = [p for p in saved["proposals"] if p["id"] in set(ids)]
    if len(chosen) != len(set(ids)):
        raise HTTPException(400, "ids: not in this plan")
    made = [_call(store.add_episode, sid, p["title"], brief=p["brief"], hook=p["hook"], concepts=p["concepts"],
                  key_terms=p["key_terms"], log_source="plan") for p in chosen]  # fmt: skip
    # the rest of the plan stays acceptable: it already assumed the earlier proposals were taught
    rest = [p for p in saved["proposals"] if p["id"] not in set(ids)]
    write_json(path, {**saved, "proposals": rest, "basis": planner.basis(_call(store.list_episodes, sid))})
    return made


# ------------------------------------------------------------------ hand-off to Batch / Schedule
@router.post("/{series_id}/handoff")
def handoff(series_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    from batch import sheet
    from ui import server

    sid = _sid(series_id)
    numbers, mode = body.get("numbers"), body.get("mode")
    if (
        not isinstance(numbers, list)
        or not numbers
        or len(numbers) > 20
        or not all(isinstance(x, int) for x in numbers)
    ):
        raise HTTPException(400, "numbers: a list of 1 to 20 episode numbers")
    if mode not in MODES:
        raise HTTPException(400, f"mode: one of {', '.join(MODES)}")
    interval = str(body.get("interval") or "1h")
    if interval not in sheet.INTERVALS:
        raise HTTPException(400, f"interval: one of {', '.join(sheet.INTERVALS)}")
    platforms = body.get("platforms")
    if platforms is not None and (not isinstance(platforms, list) or not set(platforms) <= set(store.PLATFORMS)):
        raise HTTPException(400, f"platforms: some of {', '.join(store.PLATFORMS)}")
    bible = (_call(store.get_series, sid) or {})["bible"]
    by_n = {e["number"]: e for e in _call(store.list_episodes, sid)}
    unknown = [x for x in numbers if x not in by_n]
    if unknown:
        raise HTTPException(404, f"no episode {', '.join(map(str, unknown))} in this series")
    in_flight = {s for j in server.jobs.jobs.values() if j.kind == "batch" and j.status in ("queued", "running")
                 for s in j.meta.get("series", [])}  # fmt: skip
    for x in sorted(set(numbers)):
        if f"{sid}:{x}" in in_flight:  # still "planned" until its batch writes it
            raise HTTPException(409, f"episode {x} is already handed off: its batch is still running")
    written = [x for x in numbers if by_n[x]["status"] != "planned"]
    if written and mode == "scripts":
        raise HTTPException(400, f"episode {', '.join(map(str, written))} already has a script")
    todo = [by_n[x] for x in sorted(set(numbers)) if x not in written]
    if not todo:
        raise HTTPException(400, "every chosen episode is already written: render them on the Operating Table")
    rows = [{"input_mode": "idea", "title": ep["title"], "content": ep["brief"] or ep["title"], "style": bible["style"],
             "aspect_ratio": bible["aspect_ratio"], "music_mood": bible["music_mood"], "voice": bible["voice"],
             "language": bible["language"], "length": str(bible["length_sec"]),
             "platforms": ",".join(platforms or bible["platforms"]), "auto_publish": "yes" if mode == "schedule" else "no",
             "schedule_at": "", "series": f"{sid}:{ep['number']}"} for ep in todo]  # fmt: skip
    checked = server._batch_results(rows)
    bad = [
        f"episode {ep['number']}: {'; '.join(r['errors'])}" for ep, r in zip(todo, checked, strict=True) if not r["ok"]
    ]
    if bad:
        raise HTTPException(400, " | ".join(bad))
    job = server.batch_run({"mode": "scripts" if mode == "scripts" else "render", "raw": rows,
                            "start": body.get("start") or "", "interval": interval})  # fmt: skip
    skipped = (
        f"episode {', '.join(map(str, written))} already written: render them on the Operating Table" if written else ""
    )
    # raw + results let the Batch page show this run's progress exactly like a spreadsheet run
    return {**job, "rows": [r["series"] for r in rows], "skipped": skipped, "raw": rows, "results": checked,
            "mode": "scripts" if mode == "scripts" else "render"}  # fmt: skip
