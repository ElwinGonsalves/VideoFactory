"""The next-episode planner and the starter concept map.

plan() is a learning-path engine over the concept map: it simulates coverage forward, so proposal k may teach a
concept that proposals before it unlock. The language model (one call) writes titles, hooks and briefs on top;
its answer is filtered (unknown or not-yet-ready concepts, repeats), and any slot it leaves empty is filled from
the path. Without a model the path alone writes template proposals, so planning always works.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from common import db
from llm.providers import LLMError, Provider, get_provider
from llm.tasks import SYSTEM, history_block, is_repeat
from llm.usage import tracked
from series import concepts as cm
from series import store

PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "episodes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"}, "hook": {"type": "string"}, "brief": {"type": "string"},
                    "concepts": {"type": "array", "items": {"type": "string"}},
                    "key_terms": {"type": "array", "items": {"type": "string"}}, "why_now": {"type": "string"},
                },
                "required": ["title", "hook", "brief", "concepts", "key_terms", "why_now"],
            },
        }
    },
    "required": ["episodes"],
}  # fmt: skip
CONCEPTS_SCHEMA = {
    "type": "object",
    "properties": {
        "concepts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "label": {"type": "string"},
                    "summary": {"type": "string"},
                    "prereqs": {"type": "array", "items": {"type": "string"}},
                },  # fmt: skip
                "required": ["id", "label", "summary", "prereqs"],
            },
        }
    },
    "required": ["concepts"],
}


def _clip(value: Any, n: int) -> str:
    s = " ".join(str(value or "").split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def _kebab(value: Any, n: int = 40) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", str(value or "").lower())).strip("-")[:n].strip("-")


def basis(episodes: list[dict[str, Any]]) -> str:
    """What a plan was made from. Accepting it later needs the same episodes (numbers, titles, concepts)."""
    key = [(e["number"], e["title"], sorted(e["concepts"])) for e in episodes]
    return hashlib.sha256(json.dumps(key).encode()).hexdigest()[:16]


def _state(series_id: str) -> dict[str, Any]:
    series = store.get_series(series_id)
    if series is None:
        raise KeyError(f"unknown series {series_id}")
    episodes = store.list_episodes(series_id)
    concepts = store.get_concepts(series_id)
    covered = {c for e in episodes for c in e["concepts"]}  # planned episodes count as covered for ordering
    defined = {t.casefold() for e in episodes for t in e["key_terms"]}
    gaps = [g["term"] for g in series["bible"].get("glossary") or [] if g["term"].casefold() not in defined]
    history = [{"title": e["title"], "case_study": e["brief"][:80]} for e in episodes]
    history += [{"title": e["hook"], "case_study": ""} for e in episodes if e["hook"]]
    history += db.known_topics()
    mine = {e["project_id"] for e in episodes if e["project_id"]}
    top = [t for t in db.top_performers(50) if t["id"] in mine][:3]
    return {"series": series, "episodes": episodes, "concepts": concepts, "covered": covered, "gaps": gaps,
            "history": history, "top": top}  # fmt: skip


def _slots(concepts: list[dict[str, Any]], covered: set[str], count: int) -> list[list[str]]:
    """Up to `count` single-concept slots, each taken from the frontier after the ones before it."""
    sim, out = set(covered), []
    for _ in range(count):
        ahead = cm.frontier(concepts, sim) if concepts else []
        if not ahead:
            break
        out.append([ahead[0]])
        sim.add(ahead[0])
    return out


def _prompt(st: dict[str, Any], slots: list[list[str]], count: int) -> str:
    s, b = st["series"], st["series"]["bible"]
    label = {c["id"]: c for c in st["concepts"]}
    lines = [f"Plan the next {count} episodes of the Shorts series “{s['name']}”" + (f" about {s['topic']}." if s["topic"] else "."),
             f"Audience: {b.get('audience') or 'general'}. Tone: {b.get('tone') or 'clear and lively'}.",
             f"Hook format: {b.get('hook_format') or 'a spoken pattern-interrupt in the first 3 seconds'}.",
             f"Each episode is {b.get('length_sec', 50)} seconds."]  # fmt: skip
    if slots:
        lines.append("Teach these concepts, in this order (one or two per episode, use the ids exactly):")
        for slot in slots:
            lines.append("- " + ", ".join(f"{c} ({label[c]['label']}: {label[c]['summary']})" for c in slot))
        lines.append("Known concept ids: " + ", ".join(c["id"] for c in st["concepts"] if c["id"] not in st["covered"]))
    else:
        lines.append("There is no concept map yet: choose a sensible learning order from the topic.")
    if st["gaps"]:
        lines.append("Glossary terms no episode has defined yet (introduce some): " + ", ".join(st["gaps"][:20]))
    lines.append(history_block(st["history"][:60], st["top"]))
    lines.append("For each episode give: title (<= 80 chars), hook (<= 160 chars, the spoken first line), brief "
                 "(<= 600 chars, what the script must cover), concepts (ids), key_terms, why_now (<= 160 chars).")  # fmt: skip
    return "\n".join(lines)


def _path_proposal(c: dict[str, Any], label: dict[str, str], terms: list[str]) -> dict[str, Any]:
    pre = [label.get(p, p) for p in c["prereqs"]]
    brief = (c["summary"] or f"Explain {c['label']} with one concrete example.") + (
        f" Builds on: {', '.join(pre)}." if pre else ""
    )
    return {"title": _clip(f"{c['label']}: explained", 80), "hook": _clip(f"Why does {c['label']} matter?", 160),
            "brief": _clip(brief, 600), "concepts": [c["id"]], "key_terms": terms, "why_now": "next on the learning path",
            "source": "path"}  # fmt: skip


@tracked("series-plan")
def plan(series_id: str, count: int, provider: Provider | None = None, use_llm: bool = True,
         notes: list[str] | None = None) -> list[dict[str, Any]]:  # fmt: skip
    """`count` (1..10) proposals in learning-path order. `notes` collects what happened, for the job log."""
    notes = notes if notes is not None else []
    st = _state(series_id)
    concepts, by_id = st["concepts"], {c["id"]: c for c in st["concepts"]}
    label = {c["id"]: c["label"] for c in concepts}
    slots = _slots(concepts, st["covered"], count)
    sim = set(st["covered"])
    out: list[dict[str, Any]] = []

    raw: list[Any] = []
    if use_llm:
        try:
            answer = (provider or get_provider()).generate_json(_prompt(st, slots, count), PLAN_SCHEMA, SYSTEM)
            raw = answer.get("episodes") or [] if isinstance(answer, dict) else []
        except LLMError as exc:
            notes.append(f"language model unavailable ({str(exc)[:160]}); proposals follow the learning path")
    for item in raw if isinstance(raw, list) else []:
        if len(out) >= count or not isinstance(item, dict):
            continue
        title, brief = _clip(item.get("title"), 80), _clip(item.get("brief"), 600)
        ids = [str(c) for c in item.get("concepts") or [] if isinstance(c, str)][:2]
        if not title:
            continue
        # a concept may build on the one taught just before it in the same episode ("one or two per episode")
        if any(c not in by_id or c in sim or c in ids[:i] or not all(p in sim or p in ids[:i] for p in by_id[c]["prereqs"])
               for i, c in enumerate(ids)):  # fmt: skip
            notes.append(f"dropped “{title}”: a concept is unknown, already covered or not ready yet")
            continue
        if concepts and not ids and cm.frontier(concepts, sim):
            notes.append(f"dropped “{title}”: it teaches no concept from the map")
            continue
        if is_repeat(title, brief[:80], st["history"]) or is_repeat(title, brief[:80], _as_history(out)):
            notes.append(f"dropped “{title}”: it repeats an earlier episode")
            continue
        sim |= set(ids)
        out.append({"title": title, "hook": _clip(item.get("hook"), 160), "brief": brief, "concepts": ids,
                    "key_terms": [_clip(t, 80) for t in item.get("key_terms") or [] if isinstance(t, str)][:6],
                    "why_now": _clip(item.get("why_now"), 160), "source": "llm"})  # fmt: skip

    gaps = [g for g in st["gaps"] if not any(g.casefold() == t.casefold() for p in out for t in p["key_terms"])]
    while len(out) < count:
        ahead = cm.frontier(concepts, sim) if concepts else []
        if not ahead:
            break
        prop = _path_proposal(by_id[ahead[0]], label, gaps[:2])
        gaps = gaps[2:]
        if is_repeat(prop["title"], prop["brief"][:80], st["history"]):
            prop["title"] = _clip(f"{by_id[ahead[0]]['label']}, step by step", 80)
        sim.add(ahead[0])
        out.append(prop)
    if not out:
        name = st["series"]["topic"] or st["series"]["name"]
        notes.append("add concepts for a learning path" if not concepts else "every concept on the map is covered")
        out.append({"title": _clip(f"{name}: where to start", 80), "hook": _clip(f"What is {name}, really?", 160),
                    "brief": _clip(f"An opening episode on {name}: the one idea everything else builds on.", 600),
                    "concepts": [], "key_terms": gaps[:2], "why_now": "a first step while the map is empty"
                    if not concepts else "everything on the map is covered; extend the map", "source": "path"})  # fmt: skip
    return [{"id": f"p{k}", **p} for k, p in enumerate(out, 1)]


def _as_history(out: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [{"title": p["title"], "case_study": p["brief"][:80]} for p in out]


@tracked("series-concepts")
def suggest_concepts(series_id: str, provider: Provider | None = None) -> list[dict[str, Any]]:
    """A starter concept map from the topic and bible (one model call). Only a proposal: the creator accepts it."""
    series = store.get_series(series_id)
    if series is None:
        raise KeyError(f"unknown series {series_id}")
    b = series["bible"]
    prompt = (
        f"Design a concept map for the Shorts series “{series['name']}” about {series['topic'] or series['name']}.\n"
        f"Audience: {b.get('audience') or 'general'}.\n"
        + (f"Glossary: {', '.join(g['term'] for g in b.get('glossary') or [])}\n" if b.get("glossary") else "")
        + "Give 8 to 30 concepts, each one episode's worth: id (kebab-case, <= 40 chars), label (<= 60 chars), "
        "summary (<= 200 chars) and prereqs (ids of concepts a viewer must know first). Foundations first."
    )
    answer = (provider or get_provider()).generate_json(prompt, CONCEPTS_SCHEMA, SYSTEM)
    raw = answer.get("concepts") if isinstance(answer, dict) else None
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for c in raw if isinstance(raw, list) else []:
        if not isinstance(c, dict):
            continue
        cid = _kebab(c.get("id") or c.get("label"))
        lab = _clip(c.get("label"), 60)
        if not cid or not lab or cid in seen:
            continue
        seen.add(cid)
        pre = [_kebab(p) for p in c.get("prereqs") or [] if isinstance(p, str)]
        out.append({"id": cid, "label": lab, "summary": _clip(c.get("summary"), 200), "prereqs": pre})
        if len(out) == 30:
            break
    # drop prerequisites that point nowhere, then re-add the edges one by one, skipping any that closes a cycle
    wanted = {c["id"]: [p for p in dict.fromkeys(c["prereqs"]) if p in seen and p != c["id"]] for c in out}
    for c in out:
        c["prereqs"] = []
    for c in out:
        for p in wanted[c["id"]]:
            c["prereqs"].append(p)
            try:
                cm.layers(out)
            except ValueError:
                c["prereqs"].pop()
    return out
