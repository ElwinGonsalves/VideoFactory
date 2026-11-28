"""CRUD for the series, series_concepts and episodes tables, with the validation rules from
.kiro/specs/shared-data-model/design.md.

Errors: an unknown series or episode raises KeyError (404), an invalid field ValueError (400). A busy
database raises sqlite3.OperationalError, which the router turns into 503.
"""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from common import db, settings
from common.slugs import base_slug, unique_slug
from series import concepts as concept_maths

STATUSES = ("planned", "written", "rendered", "published")
ASPECTS = ("9:16", "16:9", "1:1")
MOODS = ("chill", "documentary", "upbeat", "dramatic")
PLATFORMS = ("youtube", "instagram", "tiktok")
LOG_SOURCES = ("plan", "script", "manual")
JSON_COLS = ("concepts", "topics", "key_terms", "stats", "assets")
TEXT_LIMITS = {"title": 120, "brief": 2000, "hook": 300, "recap": 160, "teaser": 160}
EPISODE_FIELDS = ("title", "status", "project_id", "brief", "hook", *JSON_COLS[:3], "recap", "teaser",
                  "stats", "assets", "log_source")  # fmt: skip
KEBAB = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _str(value: Any, field: str, limit: int) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field}: must be text")
    if len(value) > limit:
        raise ValueError(f"{field}: at most {limit} characters")
    return value


def _str_list(value: Any, field: str, items: int = 20, limit: int = 80) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ValueError(f"{field}: must be a list of text")
    if len(value) > items or any(len(v) > limit for v in value):
        raise ValueError(f"{field}: at most {items} items of {limit} characters")
    return value


def _toggle(value: Any, field: str, limit: int) -> dict[str, Any]:
    if not isinstance(value, dict) or not isinstance(value.get("enabled", False), bool):
        raise ValueError(f"{field}: must be {{enabled, text}}")
    return {"enabled": bool(value.get("enabled", False)), "text": _str(value.get("text", ""), f"{field}.text", limit)}


def validate_bible(bible: dict[str, Any] | None) -> dict[str, Any]:
    """Complete and check a SeriesBible. Unknown keys are dropped; a bad value raises ValueError("<field>: ...")."""
    from common import voices
    from pipeline.router import ROUTES

    b = bible or {}
    if not isinstance(b, dict):
        raise ValueError("bible: must be an object")
    out: dict[str, Any] = {}
    for key, limit in (("audience", 300), ("tone", 200), ("hook_format", 300), ("notes", 2000)):
        out[key] = _str(b.get(key, ""), key, limit)
    out["style"] = b.get("style") or settings.load()["defaults"]["style"]
    if out["style"] not in ROUTES:
        raise ValueError("style: not a known style")
    choices = (("aspect_ratio", ASPECTS, "9:16"), ("music_mood", MOODS, "documentary"))
    for key, allowed, default in choices:
        out[key] = b.get(key) or default
        if out[key] not in allowed:
            raise ValueError(f"{key}: one of {', '.join(allowed)}")
    length = b.get("length_sec", 50)
    if not isinstance(length, int) or isinstance(length, bool) or not 15 <= length <= 60:
        raise ValueError("length_sec: whole seconds from 15 to 60")
    out["length_sec"] = length
    out["voice"] = b.get("voice") or ""
    if out["voice"] and out["voice"] not in voices.VOICE_IDS:
        raise ValueError("voice: not a known voice")
    out["language"] = b.get("language") or "english"
    if out["language"] not in voices.LANGUAGES:
        raise ValueError("language: not a supported language")
    out["intro"] = _toggle(b.get("intro", {}), "intro", 80)
    out["outro"] = _toggle(b.get("outro", {}), "outro", 120)
    glossary = b.get("glossary", [])
    if not isinstance(glossary, list) or len(glossary) > 100:
        raise ValueError("glossary: a list of at most 100 terms")
    seen: set[str] = set()
    out["glossary"] = []
    for g in glossary:
        if not isinstance(g, dict):
            raise ValueError("glossary: each entry is {term, definition}")
        term = _str(g.get("term", ""), "glossary.term", 60).strip()
        if not term or term.lower() in seen:
            raise ValueError(f"glossary: term '{term}' is empty or repeated")
        seen.add(term.lower())
        out["glossary"].append({"term": term, "definition": _str(g.get("definition", ""), "glossary.definition", 240)})
    platforms = b.get("platforms", ["youtube"])
    if not isinstance(platforms, list) or not platforms or not set(platforms) <= set(PLATFORMS):
        raise ValueError(f"platforms: some of {', '.join(PLATFORMS)}")
    out["platforms"] = list(dict.fromkeys(platforms))
    number = b.get("number_in_title", True)
    if not isinstance(number, bool):
        raise ValueError("number_in_title: true or false")
    out["number_in_title"] = number
    return out


# ------------------------------------------------------------------ series
def _series_row(row: sqlite3.Row) -> dict[str, Any]:
    return {**dict(row), "bible": json.loads(row["bible"] or "{}")}


def _require_series(conn: sqlite3.Connection, series_id: str) -> None:
    if conn.execute("SELECT 1 FROM series WHERE id=?", (series_id,)).fetchone() is None:
        raise KeyError(f"no series '{series_id}'")


def create_series(name: str, topic: str = "", bible: dict[str, Any] | None = None) -> dict[str, Any]:
    name = _str(name, "name", 80).strip()
    if not name:
        raise ValueError("name: 1 to 80 characters")
    topic = _str(topic, "topic", 300)
    checked = validate_bible(bible)
    with db.connect() as conn:
        taken = {r["id"] for r in conn.execute("SELECT id FROM series")}
        sid = unique_slug(base_slug(name), taken)
        ts = db.now()
        conn.execute(
            "INSERT INTO series (id, name, topic, bible, created_at, updated_at) VALUES (?,?,?,?,?,?)",
            (sid, name, topic, json.dumps(checked), ts, ts),
        )
    return get_series(sid) or {}


def get_series(series_id: str) -> dict[str, Any] | None:
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM series WHERE id=?", (series_id,)).fetchone()
        return _series_row(row) if row else None


def list_series() -> list[dict[str, Any]]:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT s.*, COUNT(e.number) AS episodes, MAX(e.number) AS last_episode FROM series s "
            "LEFT JOIN episodes e ON e.series_id = s.id GROUP BY s.id ORDER BY s.updated_at DESC"
        )
        return [_series_row(r) for r in rows]


def update_series(
    series_id: str, *, name: str | None = None, topic: str | None = None, bible: dict[str, Any] | None = None
) -> dict[str, Any]:
    sets: dict[str, Any] = {}
    if name is not None:
        sets["name"] = _str(name, "name", 80).strip()
        if not sets["name"]:
            raise ValueError("name: 1 to 80 characters")
    if topic is not None:
        sets["topic"] = _str(topic, "topic", 300)
    if bible is not None:
        sets["bible"] = json.dumps(validate_bible(bible))
    with db.connect() as conn:
        _require_series(conn, series_id)
        sets["updated_at"] = db.now()
        conn.execute(f"UPDATE series SET {', '.join(f'{k}=?' for k in sets)} WHERE id=?", [*sets.values(), series_id])
    return get_series(series_id) or {}


# ------------------------------------------------------------------ concepts
def set_concepts(series_id: str, concepts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Replace the whole concept map. Ids are unique kebab ids, prereqs must exist and must not form a cycle."""
    if not isinstance(concepts, list) or len(concepts) > 200:
        raise ValueError("concepts: a list of at most 200")
    clean: list[dict[str, Any]] = []
    for i, c in enumerate(concepts):
        if not isinstance(c, dict):
            raise ValueError("concepts: each entry is {id, label, summary, prereqs}")
        cid = str(c.get("id") or base_slug(str(c.get("label") or "")))
        if not KEBAB.match(cid) or len(cid) > 60:
            raise ValueError(f"concepts: id '{cid}' must be kebab-case")
        label = _str(c.get("label", ""), "concepts.label", 80).strip()
        if not label:
            raise ValueError(f"concepts: '{cid}' needs a label")
        clean.append({"id": cid, "label": label, "summary": _str(c.get("summary", ""), "concepts.summary", 400),
                      "prereqs": _str_list(c.get("prereqs", []), "concepts.prereqs"), "position": i})  # fmt: skip
    ids = [c["id"] for c in clean]
    if len(set(ids)) != len(ids):
        raise ValueError("concepts: ids must be unique")
    graph = {c["id"]: c["prereqs"] for c in clean}
    for c in clean:
        missing = [p for p in c["prereqs"] if p not in graph]
        if missing:
            raise ValueError(f"concepts: '{c['id']}' needs unknown prerequisite '{missing[0]}'")
    concept_maths.layers(clean)  # raises "concept map has a cycle: a -> b -> a"
    with db.connect() as conn:
        _require_series(conn, series_id)
        conn.execute("DELETE FROM series_concepts WHERE series_id=?", (series_id,))
        conn.executemany(
            "INSERT INTO series_concepts (series_id, id, label, summary, prereqs, position) VALUES (?,?,?,?,?,?)",
            [(series_id, c["id"], c["label"], c["summary"], json.dumps(c["prereqs"]), c["position"]) for c in clean],
        )
    return get_concepts(series_id)


def get_concepts(series_id: str) -> list[dict[str, Any]]:
    with db.connect() as conn:
        rows = conn.execute("SELECT * FROM series_concepts WHERE series_id=? ORDER BY position", (series_id,))
        return [{**dict(r), "prereqs": json.loads(r["prereqs"])} for r in rows]


# ------------------------------------------------------------------ episodes
def _episode_row(row: sqlite3.Row) -> dict[str, Any]:
    return {**dict(row), **{k: json.loads(row[k]) for k in JSON_COLS}}


def _clean_episode(fields: dict[str, Any]) -> dict[str, Any]:
    unknown = set(fields) - set(EPISODE_FIELDS)
    if unknown:
        raise ValueError(f"{sorted(unknown)[0]}: not an episode field")
    out: dict[str, Any] = {}
    for k, v in fields.items():
        if k in TEXT_LIMITS:
            out[k] = _str(v, k, TEXT_LIMITS[k])
        elif k in ("concepts", "topics", "key_terms"):
            out[k] = json.dumps(_str_list(v, k))
        elif k == "stats":
            if not isinstance(v, dict):
                raise ValueError("stats: must be {avg_view_pct, notes}")
            # entered_at: the analytics.fetched_at of the last manual entry, so a later sync reads as "synced"
            out[k] = json.dumps({"avg_view_pct": v.get("avg_view_pct"), "notes": _str(v.get("notes", ""), "notes", 2000),
                                 "entered_at": _str(v.get("entered_at", ""), "entered_at", 40)})  # fmt: skip
        elif k == "assets":
            if not isinstance(v, list) or not all(isinstance(a, dict) and a.get("id") for a in v):
                raise ValueError("assets: a list of asset records")
            out[k] = json.dumps(v)
        elif k == "status":
            if v not in STATUSES:
                raise ValueError(f"status: one of {', '.join(STATUSES)}")
            out[k] = v
        elif k == "log_source":
            if v not in LOG_SOURCES:
                raise ValueError(f"log_source: one of {', '.join(LOG_SOURCES)}")
            out[k] = v
        elif k == "project_id":
            if v is not None and (not isinstance(v, str) or not v.strip()):
                raise ValueError("project_id: a project id or null")
            out[k] = v
    if "title" in out and not out["title"].strip():
        raise ValueError("title: 1 to 120 characters")
    return out


def _write_episode(conn: sqlite3.Connection, sql: str, params: list[Any]) -> None:
    try:
        conn.execute(sql, params)
    except sqlite3.IntegrityError as exc:
        if "project_id" in str(exc):
            raise ValueError("project_id: already linked to another episode") from exc
        raise ValueError(f"episode: {exc}") from exc


def add_episode(series_id: str, title: str, **fields: Any) -> dict[str, Any]:
    number = fields.pop("number", None)
    data = _clean_episode({"title": title, **fields})
    with db.connect() as conn:
        _require_series(conn, series_id)
        if number is None:
            row = conn.execute("SELECT MAX(number) m FROM episodes WHERE series_id=?", (series_id,)).fetchone()
            number = (row["m"] or 0) + 1
        elif not isinstance(number, int) or number < 1:
            raise ValueError("number: a whole number from 1")
        elif conn.execute("SELECT 1 FROM episodes WHERE series_id=? AND number=?", (series_id, number)).fetchone():
            raise ValueError(f"number: episode {number} already exists")
        ts = db.now()
        cols = ["series_id", "number", *data, "created_at", "updated_at"]
        _write_episode(
            conn,
            f"INSERT INTO episodes ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
            [series_id, number, *data.values(), ts, ts],
        )
        conn.execute("UPDATE series SET updated_at=? WHERE id=?", (ts, series_id))
    return _get_episode(series_id, number)


def get_episode(series_id: str, number: int) -> dict[str, Any]:
    """One episode; KeyError when the series or the episode does not exist."""
    return _get_episode(series_id, number)


def _get_episode(series_id: str, number: int) -> dict[str, Any]:
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM episodes WHERE series_id=? AND number=?", (series_id, number)).fetchone()
    if row is None:
        raise KeyError(f"no episode {number} in '{series_id}'")
    return _episode_row(row)


def update_episode(series_id: str, number: int, **fields: Any) -> dict[str, Any]:
    data = _clean_episode(fields)
    _get_episode(series_id, number)  # KeyError for an unknown series or episode
    if data:
        data["updated_at"] = db.now()
        with db.connect() as conn:
            _write_episode(
                conn,
                f"UPDATE episodes SET {', '.join(f'{k}=?' for k in data)} WHERE series_id=? AND number=?",
                [*data.values(), series_id, number],
            )
    return _get_episode(series_id, number)


def list_episodes(series_id: str) -> list[dict[str, Any]]:
    with db.connect() as conn:
        _require_series(conn, series_id)
        rows = conn.execute("SELECT * FROM episodes WHERE series_id=? ORDER BY number", (series_id,))
        return [_episode_row(r) for r in rows]


def discard_planned(series_id: str, numbers: list[int]) -> int:
    """Delete planned episodes only; later episodes move down so the numbers stay 1..N. Returns how many went.

    ValueError when a dropped number sits below a written episode, whose number must not change."""
    with db.connect() as conn:
        _require_series(conn, series_id)
        rows = conn.execute("SELECT number, status FROM episodes WHERE series_id=? ORDER BY number", (series_id,))
        rows = rows.fetchall()
        drop = {r["number"] for r in rows if r["number"] in set(numbers) and r["status"] == "planned"}
        if not drop:
            return 0
        # R8: a written number is fixed, so refuse a discard that would close up the gap below it
        fixed = max((r["number"] for r in rows if r["status"] != "planned"), default=0)
        if min(drop) < fixed:
            raise ValueError(f"episode {fixed} is already written; discarding {min(drop)} would renumber it")
        conn.executemany("DELETE FROM episodes WHERE series_id=? AND number=?", [(series_id, n) for n in drop])
        keep = [r["number"] for r in conn.execute("SELECT number FROM episodes WHERE series_id=? ORDER BY number",
                                                  (series_id,))]  # fmt: skip
        for new, old in enumerate(keep, start=1):
            if new != old:
                conn.execute("UPDATE episodes SET number=? WHERE series_id=? AND number=?", (new, series_id, old))
    return len(drop)


def episode_for_project(project_id: str) -> dict[str, Any] | None:
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM episodes WHERE project_id=?", (project_id,)).fetchone()
        return _episode_row(row) if row else None
