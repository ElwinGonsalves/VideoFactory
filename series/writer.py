"""Series continuity for the Batch writer: the episode context, the brief handed to write_script, the seconds
the continuity lines take, and the scenes (intro, recap, teaser, outro) added to the written script."""

from __future__ import annotations

import copy
import math
from typing import Any

from common import assets
from series import concepts as cm
from series import store

WPS = 2.6  # spoken words per second, the same estimate write_script uses
BRIEF_CAP = 3500
LINE_WORDS = 14


def context(series_id: str, n: int) -> dict[str, Any]:
    """Bible, concept map, this episode and its neighbours. KeyError for an unknown series or episode."""
    series = store.get_series(series_id)
    if series is None:
        raise KeyError(f"unknown series {series_id}")
    episodes = store.list_episodes(series_id)
    by_n = {e["number"]: e for e in episodes}
    if n not in by_n:
        raise KeyError(f"series {series_id} has no episode {n}")
    return {"series": series, "bible": series["bible"], "concepts": store.get_concepts(series_id),
            "episode": by_n[n], "prev": by_n.get(n - 1), "next": by_n.get(n + 1), "episodes": episodes}  # fmt: skip


def _trim(line: str, words: int = LINE_WORDS) -> str:
    parts = line.split()
    return " ".join(parts) if len(parts) <= words else " ".join(parts[:words]).rstrip(",;:") + "…"


def _label(ctx: dict[str, Any], cid: str) -> str:
    return next((c["label"] for c in ctx["concepts"] if c["id"] == cid), cid)


def recap_line(ctx: dict[str, Any]) -> str:
    prev = ctx["prev"]
    if ctx["episode"]["number"] <= 1 or not prev:
        return ""
    return _trim(f"Previously: {prev['hook'] or prev['title']}")


def teaser_line(ctx: dict[str, Any]) -> str:
    if ctx["next"]:
        return _trim(f"Next time: {ctx['next']['title']}")
    n = ctx["episode"]["number"]
    covered = {c for e in ctx["episodes"] if e["number"] <= n for c in e["concepts"]}
    ahead = cm.frontier(ctx["concepts"], covered) if ctx["concepts"] else []
    return _trim(f"Next time: {_label(ctx, ahead[0])}") if ahead else ""


def _toggle(bible: dict[str, Any], key: str) -> str:
    t = bible.get(key) or {}
    return str(t.get("text") or "").strip() if t.get("enabled") else ""


def continuity_seconds(ctx: dict[str, Any]) -> int:
    """Seconds the intro, recap, teaser and outro take when spoken, rounded up."""
    lines = [_toggle(ctx["bible"], "intro"), recap_line(ctx), teaser_line(ctx), _toggle(ctx["bible"], "outro")]
    return math.ceil(sum(len(x.split()) for x in lines) / WPS)


def episode_brief(ctx: dict[str, Any], content: str) -> str:
    """The prompt block for write_script, at most BRIEF_CAP characters."""
    b, ep, series = ctx["bible"], ctx["episode"], ctx["series"]
    n = ep["number"]
    by_id = {c["id"]: c for c in ctx["concepts"]}
    taught = [by_id[c] for c in ep["concepts"] if c in by_id]
    known = {p for c in taught for p in c["prereqs"]}
    earlier = [e for e in ctx["episodes"] if e["number"] < n]
    defined = {t.casefold() for e in earlier for t in e["key_terms"]}
    lines = [f"Series: {series['name']}" + (f" ({series['topic']})" if series["topic"] else ""),
             f"Episode {n}."]  # fmt: skip
    if b.get("audience"):
        lines.append(f"Audience: {b['audience']}")
    if b.get("tone"):
        lines.append(f"Tone: {b['tone']}")
    if b.get("hook_format"):
        lines.append(f"Hook format: {b['hook_format']}; open with it in the first 3 s.")
    if taught:
        lines.append("Teach: " + "; ".join(f"{c['label']}: {c['summary']}" if c["summary"] else c["label"]
                                           for c in taught))  # fmt: skip
    if known:
        lines.append("Viewers already know: " + ", ".join(_label(ctx, p) for p in sorted(known)))
    if b.get("glossary"):
        terms = [
            g["term"] + ("" if g["term"].casefold() in defined else " (define on first use)") for g in b["glossary"]
        ]
        lines.append("Use these exact terms: " + ", ".join(terms))
    lines.append(f"Brief: {content or ep['brief'] or ep['title']}")
    for rec in ep.get("assets") or []:
        if rec.get("kind") == "data" and rec.get("data"):
            d = rec["data"]
            pts = ", ".join(f"{p['label']}: {p['value']:,.0f}" if abs(p["value"]) >= 1000 else f"{p['label']}: {p['value']:g}"
                            for p in (d.get("points") or [])[-5:])  # fmt: skip
            lines.append(f"Use these real numbers and cite them: {d.get('title', '')}, {d.get('entity', '')}, "
                         f"{pts}, {d.get('citation', '')}")  # fmt: skip
    if earlier:
        lines.append("Do not repeat these earlier episodes: " + "; ".join(
            f"{e['title']}" + (f" (hook: {e['hook']})" if e["hook"] else "") for e in earlier[-10:]))  # fmt: skip
    text = "\n".join(lines)
    return text if len(text) <= BRIEF_CAP else text[: BRIEF_CAP - 1] + "…"


def _scene(beat: str, narration: str, visual: dict[str, Any]) -> dict[str, Any]:
    return {"beat": beat, "narration": narration, "visual": visual}


def apply_continuity(script: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    """A copy of the script with the continuity scenes, the series stamp, the #N title and the data charts."""
    out = copy.deepcopy(script)
    b, ep, series = ctx["bible"], ctx["episode"], ctx["series"]
    n = ep["number"]
    body = [s for s in out.get("scenes") or [] if s.get("beat") not in ("intro", "recap", "teaser", "outro")]
    old_index = {id(s): i for i, s in enumerate(out.get("scenes") or [])}

    records = [r for r in ep.get("assets") or [] if r.get("kind") == "data" and r.get("data")]
    slots = iter([s for s in body if s.get("beat") in ("case_study", "concept")])
    for rec in records:
        scene = next(slots, None)
        if scene is None:
            break
        scene["visual"], scene["asset"] = assets.chart_visual(rec), rec["id"]
    if records:
        have = {a.get("id") for a in out.get("assets") or []}
        out["assets"] = [*(out.get("assets") or []), *(r for r in records if r["id"] not in have)]

    hook_at = next((i for i, s in enumerate(body) if s.get("beat") == "hook"), 0)
    scenes = list(body)
    if (teaser := teaser_line(ctx)) and scenes:
        scenes.insert(len(scenes) - 1, _scene("teaser", teaser, {"type": "headline", "heading": "Next time"}))
    if recap := recap_line(ctx):
        scenes.insert(hook_at + 1, _scene("recap", recap, {"type": "headline", "heading": "Previously"}))
    if intro := _toggle(b, "intro"):
        scenes.insert(0, _scene("intro", intro, {"type": "headline", "heading": series["name"][:48],
                                                 "text": f"Episode {n}"}))  # fmt: skip
    if outro := _toggle(b, "outro"):
        scenes.append(_scene("outro", outro, {"type": "headline", "heading": series["name"][:48]}))
    out["scenes"] = scenes

    moved = {old_index[id(s)]: i for i, s in enumerate(scenes) if id(s) in old_index}
    for claim in out.get("claims") or []:  # claims point at scenes by index
        if isinstance(claim.get("scene"), int):
            claim["scene"] = moved.get(claim["scene"])

    title = str(out.get("title") or ep["title"])
    if b.get("number_in_title", True) and not title.rstrip().endswith(f"#{n}"):
        title = f"{title} #{n}"
    out["title"] = title
    out["series"] = {"id": series["id"], "episode": n}
    return out
