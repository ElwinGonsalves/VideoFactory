"""The episode log, filled from each episode's script.json.

extract()    pure: hook, key terms, concepts and topics from a script
after_write  Batch calls it once a series row's script is on disk: link, status written, log from the script
sync         every GET /api/series/<id>/episodes: auto-link stamped scripts, refresh edited scripts, derive the
             status from the project's files, and merge views/likes from the analytics table
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from common import PROJECTS, db, paths, read_json
from series import store

CONTINUITY = ("intro", "recap", "teaser", "outro", "credits")
STOPWORDS = {"a", "an", "the", "of", "and", "or", "to", "in", "on", "for", "vs", "is", "s"}
_CAPS = re.compile(r"\b[A-Z][\w'’-]+(?:\s+[A-Z][\w'’-]+){1,3}\b")


def _body(script: dict[str, Any]) -> list[dict[str, Any]]:
    return [s for s in script.get("scenes") or [] if s.get("beat") not in CONTINUITY]


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.casefold()) if w not in STOPWORDS}


def _clip(text: str, n: int) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def extract(script: dict[str, Any], bible: dict[str, Any], concepts: list[dict[str, Any]],
            planned: list[str] | tuple[str, ...] = ()) -> dict[str, Any]:  # fmt: skip
    """The log fields a script implies. Deterministic, so a re-sync of an unchanged script changes nothing."""
    scenes = _body(script)
    text = " ".join(str(s.get("narration") or "") for s in scenes)
    folded = text.casefold()
    hook = next((s.get("narration") for s in script.get("scenes") or [] if s.get("beat") not in ("intro", "recap")), "")

    found: list[tuple[int, str]] = []
    for g in bible.get("glossary") or []:
        m = re.search(rf"(?<!\w){re.escape(g['term'].casefold())}(?!\w)", folded)
        if m:
            found.append((m.start(), g["term"]))
    terms = [t for _, t in sorted(found)]
    known = {t.casefold() for t in terms}
    caps: Counter[str] = Counter()
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        for m in _CAPS.finditer(sentence):
            if m.start() > 0:  # a sentence's first word is capitalised anyway
                caps[m.group(0)] += 1
    extra = [p for p, k in caps.items() if k >= 2 and p.casefold() not in known][:4]
    key_terms = [_clip(t, 80) for t in [*terms, *extra][:12]]

    words = _words(text)
    taught = list(dict.fromkeys([*planned, *(c["id"] for c in concepts if _words(c["label"]) and
                                             _words(c["label"]) <= words)]))[:20]  # fmt: skip

    teaching = [s for s in scenes if s.get("beat") in ("concept", "case_study")]
    topics = [str((s.get("visual") or {}).get("heading") or "").strip() for s in teaching]
    topics = [t for t in topics if t]
    if not topics:
        topics = [re.split(r"[,.;:!?]", str(s.get("narration") or ""), maxsplit=1)[0].strip() for s in teaching]
    topics = [_clip(t, 80) for t in dict.fromkeys(t for t in topics if t)][:5]
    return {"hook": _clip(hook, 300), "key_terms": key_terms, "concepts": taught, "topics": topics}


def _continuity(script: dict[str, Any], beat: str) -> str:
    return _clip(next((s.get("narration", "") for s in script.get("scenes") or [] if s.get("beat") == beat), ""), 160)


def _fill(series_id: str, ep: dict[str, Any], script: dict[str, Any]) -> dict[str, Any]:
    series = store.get_series(series_id) or {}
    fields = extract(script, series.get("bible") or {}, store.get_concepts(series_id), ep.get("concepts") or [])
    return {**fields, "recap": _continuity(script, "recap"), "teaser": _continuity(script, "teaser"),
            "log_source": "script"}  # fmt: skip


def after_write(series_id: str, n: int, slug: str, script: dict[str, Any]) -> dict[str, Any]:
    """Link the fresh project to episode n, mark it written and fill the log from the script."""
    ep = store.get_episode(series_id, n)
    return store.update_episode(series_id, n, project_id=slug, status="written", **_fill(series_id, ep, script))


def _status(slug: str, published: set[str]) -> str:
    return "published" if slug in published else "rendered" if paths.find(slug, "mp4") else "written"


def _newer(path_mtime: float, iso: str) -> bool:
    try:
        return datetime.fromtimestamp(path_mtime, timezone.utc) > datetime.fromisoformat(iso)
    except ValueError:
        return True


def sync(series_id: str) -> list[dict[str, Any]]:
    """Episodes with the log brought up to date and stats merged in. A missing or broken script.json leaves the
    log as it is and flags the row `missing`."""
    episodes = store.list_episodes(series_id)
    linked = {e["project_id"] for e in episodes if e["project_id"]}
    free = {e["number"] for e in episodes if not e["project_id"]}
    # shortcut: reads every project's script.json per call; index stamps in the DB if projects/ grows past ~1k
    if free:
        for p in sorted(PROJECTS.glob("*/script.json")):
            slug = p.parent.name
            if slug in linked or slug.startswith("_"):
                continue
            try:
                script = read_json(p)
                stamp = script.get("series") or {}
            except (ValueError, OSError, AttributeError):
                continue
            n = stamp.get("episode") if isinstance(stamp, dict) and stamp.get("id") == series_id else None
            if n in free and store.episode_for_project(slug) is None:
                after_write(series_id, n, slug, script)
                free.discard(n)
        episodes = store.list_episodes(series_id)

    with db.connect() as conn:
        published = {r[0] for r in conn.execute("SELECT DISTINCT project_id FROM published")}
        stats = {r["project_id"]: dict(r) for r in conn.execute("SELECT * FROM analytics")}
    out = []
    for ep in episodes:
        slug = ep["project_id"]
        row = {**ep, "missing": False, "views": None, "likes": None, "stats_source": None}
        if slug:
            path = PROJECTS / slug / "script.json"
            script: Any = None
            try:
                script, mtime = read_json(path), path.stat().st_mtime
            except (OSError, ValueError):
                row["missing"] = True
            if isinstance(script, dict):
                fresh = ep["log_source"] != "manual" and _newer(mtime, ep["updated_at"])
                status = _status(slug, published)
                changes = {**(_fill(series_id, ep, script) if fresh else {}),
                           **({"status": status} if status != ep["status"] else {})}  # fmt: skip
                if changes:
                    row.update(store.update_episode(series_id, ep["number"], **changes))
            else:
                row["missing"] = True
            a = stats.get(slug)
            if a:
                row["views"], row["likes"] = a["views"], a["likes"]
                entered = (ep.get("stats") or {}).get("entered_at")
                row["stats_source"] = "manual" if entered and entered == a["fetched_at"] else "synced"
        out.append(row)
    return out
