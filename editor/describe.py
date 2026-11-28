"""A short description per photo or clip: the model's vision first, else the file name, the note and the clip's words.

Groq's text model has no vision, so Groq calls go to llm.groq_vision_model; `described_by` tells the UI which ran.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from common import ROOT

BATCH = 6
SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "description": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}},
                },  # fmt: skip
                "required": ["id", "description"],
            },
        }
    },
    "required": ["items"],
}
PROMPT = (
    "Describe each image for a video editor who must match it to script lines. For each image (in order, ids "
    "given below) write one plain sentence of what is visible (<= 200 characters) and up to 6 one-word tags.\nIDS: "
)


def clean_name(title: str) -> str:
    """'IMG_2034_chess-board FINAL' -> 'chess board'."""
    words = re.split(r"[\s_\-.]+", title)
    keep = [w for w in words if w and not re.fullmatch(r"(img|dsc|pxl|vid|mov|final|copy|edit|\d+)", w, re.I)]
    return " ".join(keep).lower()


def fallback(rec: dict[str, Any], transcript: str = "") -> tuple[str, str]:
    """(description, described_by) without a model."""
    parts = [p for p in (clean_name(rec.get("title", "")), rec.get("note", ""), transcript) if p]
    by = "transcript" if transcript else "note" if rec.get("note") else "filename"
    return ("; ".join(parts) or "untitled visual")[:400], by


def clip_words(path: Path, rec: dict[str, Any]) -> str:
    """First 25 spoken words of a clip with sound that lasts at most 120 s, else ""."""
    if not rec.get("has_audio") or float(rec.get("duration_sec") or 0) > 120:
        return ""
    try:
        from audio_pipeline.make_voice_and_subs import transcribe_words

        return " ".join(w["word"] for w in transcribe_words(path, "auto", "auto", None)[:25])
    except Exception:  # noqa: BLE001 - the words only improve a fallback description
        return ""


def describe(
    visuals: list[dict[str, Any]], work: Path, provider: Any | None, *, transcribe: bool = True
) -> tuple[list[str], str]:
    """Fill description/tags/described_by on each record in place. Returns (notes, method)."""
    notes: list[str] = []
    done: set[str] = set()
    if provider is not None:
        images: list[tuple[dict[str, Any], Path]] = []
        for rec in visuals:
            p = ROOT / rec["stored"] if rec["kind"] == "image" else work / (rec.get("quality") or {}).get("frame", "")
            if p.is_file():
                images.append((rec, p))
        try:
            for i in range(0, len(images), BATCH):
                batch = images[i : i + BATCH]
                ids = [r["id"] for r, _ in batch]
                raw = provider.vision_json(PROMPT + ", ".join(ids), SCHEMA, [p for _, p in batch])
                items = [it for it in (raw or {}).get("items", []) if isinstance(it, dict)]
                got = {str(it.get("id")): it for it in items}
                for j, (rec, _) in enumerate(batch):
                    it = got.get(rec["id"]) or (items[j] if j < len(items) else None)  # some models drop the ids
                    if it and str(it.get("description", "")).strip():
                        rec["description"] = str(it["description"]).strip()[:200]
                        rec["tags"] = [str(t)[:30] for t in (it.get("tags") or [])][:6]
                        rec["described_by"] = "vision"
                        done.add(rec["id"])
        except Exception as exc:  # noqa: BLE001 - LLMError, timeouts or bad JSON all mean "use the file names"
            notes.append(f"described from file names: the language model could not see images ({str(exc)[:100]})")
    elif visuals:
        notes.append("described from file names: the language model is off for this plan")
    for rec in visuals:
        if rec["id"] in done:
            continue
        words = clip_words(ROOT / rec["stored"], rec) if transcribe and rec["kind"] == "video" else ""
        rec["description"], rec["described_by"] = fallback(rec, words)
        rec.setdefault("tags", [])
    method = "vision" if done and len(done) == len(visuals) else "mixed" if done else "filename"
    return notes, method
