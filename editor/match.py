"""Assets -> script lines. Pins always win; then "keep my order", the language model, or keyword overlap.

At most one visual per line and each visual used once. Visuals left over are not forced in: the plan
recommends dropping them ("not needed for any line").
"""

from __future__ import annotations

from typing import Any

from common.slugs import STOPWORDS
from llm.tasks import _tokens

LLM_MIN_SCORE = 0.35
KEYWORD_MIN = 0.12
SCHEMA = {
    "type": "object",
    "properties": {
        "matches": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "line": {"type": "integer"},
                    "asset": {"type": "string"},
                    "score": {"type": "number"},
                    "why": {"type": "string"},
                },  # fmt: skip
                "required": ["line", "asset", "score"],
            },
        }
    },
    "required": ["matches"],
}


def _text(a: dict[str, Any]) -> str:
    return " ".join([a.get("description", ""), " ".join(a.get("tags") or []), a.get("note", ""), a.get("title", "")])


def _stems(text: str) -> set[str]:
    """Content words with a plural 's' removed ("suspects" and "suspect" match)."""
    return {w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in _tokens(text) - STOPWORDS}


def jaccard(a: str, b: str) -> float:
    x, y = _stems(a), _stems(b)
    return len(x & y) / len(x | y) if x and y else 0.0


def _entry(line: int, aid: str | None, source: str, score: float, why: str) -> dict[str, Any]:
    return {"line": line, "asset": aid, "source": source, "score": round(score, 3), "why": why[:120]}


def keyword(lines: list[str], free: list[int], pool: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Greedy by Jaccard score over (line, asset) pairs above KEYWORD_MIN."""
    pairs = sorted(((jaccard(lines[i], _text(a)), i, a["id"]) for i in free for a in pool), key=lambda p: -p[0])
    used_l: set[int] = set()
    used_a: set[str] = set()
    out = []
    for score, i, aid in pairs:
        if score < KEYWORD_MIN:
            break
        if i in used_l or aid in used_a:
            continue
        used_l.add(i)
        used_a.add(aid)
        out.append(_entry(i, aid, "keyword", score, "shares words with the line"))
    return out


def in_order(lines: list[str], free: list[int], pool: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Upload order along the timeline. Each visual takes the best keyword line in its window; never reversed."""
    out = []
    prev = -1
    n = len(pool)
    for k, a in enumerate(pool):
        left = n - k - 1
        cands = [i for i in free if i > prev]
        cands = cands[: max(1, len(cands) - left)] if cands else []
        if not cands:
            break
        target = free[min(len(free) - 1, round(k * len(free) / max(1, n)))]  # even spread
        best = max(cands, key=lambda i: (jaccard(lines[i], _text(a)), -abs(i - target)))
        prev = best
        out.append(_entry(best, a["id"], "order", jaccard(lines[best], _text(a)), "keeps your upload order"))
    return out


def by_model(lines: list[str], free: list[int], pool: list[dict[str, Any]], provider: Any) -> list[dict[str, Any]]:
    numbered = "\n".join(f"{i}: {lines[i]}" for i in free)
    assets = "\n".join(f"{a['id']}: {_text(a)[:300]}" for a in pool)
    prompt = (
        "Match the creator's own photos and clips to the lines of a video script. Use each asset at most once and "
        "give each line at most one asset. Leave a line out if nothing fits; never force an asset in. Score 0..1 and "
        f"say why in a few words.\nLINES:\n{numbered}\nASSETS:\n{assets}"
    )
    raw = provider.generate_json(prompt, SCHEMA)
    known = {a["id"] for a in pool}
    used_l: set[int] = set()
    used_a: set[str] = set()
    out = []
    for m in sorted((raw or {}).get("matches") or [], key=lambda m: -float(m.get("score") or 0)):
        try:
            i, aid, score = int(m["line"]), str(m["asset"]), float(m.get("score") or 0)
        except (KeyError, TypeError, ValueError):
            continue
        if aid not in known or i not in free or i in used_l or aid in used_a or score < LLM_MIN_SCORE:
            continue
        used_l.add(i)
        used_a.add(aid)
        out.append(_entry(i, aid, "llm", score, str(m.get("why") or "picked by the model")))
    return out


def match(
    lines: list[str],
    visuals: list[dict[str, Any]],
    pins: dict[str, int],
    *,
    order_lock: bool = False,
    provider: Any | None = None,
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Returns (one entry per line, unmatched visual ids, notes)."""
    notes: list[str] = []
    by_line: dict[int, dict[str, Any]] = {}
    ids = {a["id"] for a in visuals}
    for aid, line in pins.items():
        if aid in ids and 0 <= int(line) < len(lines) and int(line) not in by_line:
            by_line[int(line)] = _entry(int(line), aid, "pinned", 1.0, "pinned by you")
    pinned = {m["asset"] for m in by_line.values()}
    pool = sorted([a for a in visuals if a["id"] not in pinned], key=lambda a: a.get("order", 0))
    free = [i for i in range(len(lines)) if i not in by_line]
    found: list[dict[str, Any]] = []
    if pool and free:
        if order_lock:
            found = in_order(lines, free, pool)
        elif provider is not None:
            try:
                found = by_model(lines, free, pool, provider)
            except Exception as exc:  # noqa: BLE001 - LLMError or a bad schema: keyword overlap instead
                notes.append(f"matched by keywords: the language model failed ({str(exc)[:100]})")
                found = keyword(lines, free, pool)
        else:
            found = keyword(lines, free, pool)
    for m in found:
        by_line[m["line"]] = m
    out = [
        by_line.get(i) or _entry(i, None, "generated", 0.0, "no asset fits; a generated visual")
        for i in range(len(lines))
    ]
    used = {m["asset"] for m in out if m["asset"]}
    return out, [a["id"] for a in visuals if a["id"] not in used], notes
