"""projects/<slug>/edit.json: the editor's source of truth until "Stitch it" writes script.json.

`validate_update` holds every field rule, so the router and the cli reject the same input with the same text.
"""

from __future__ import annotations

import os
import re
import secrets
from pathlib import Path
from typing import Any

from common import PROJECTS, ROOT, read_json, safe_replace, settings, write_json

VERSION = 1
ASPECTS = ("9:16", "16:9", "1:1")
MOODS = ("chill", "documentary", "upbeat", "dramatic")
MAX_SEC = 60.0
MAX_SCRIPT_CHARS = 8000
MAX_LINES = 40
EXT = {
    "image": {".jpg", ".jpeg", ".png", ".webp"},
    "video": {".mp4", ".mov", ".webm", ".m4v"},
    "audio": {".mp3", ".wav", ".m4a", ".ogg", ".flac"},
}
SIZE_LIMIT = {"image": 25 << 20, "video": 400 << 20, "audio": 60 << 20}
MAX_FILES = 60
MAX_PROJECT_BYTES = 2 << 30
RATE = re.compile(r"^[+-]\d{1,2}%$")


def rel(p: Path) -> str:
    """Repo-relative posix path (what script.json and /files/ use); absolute if outside the repo (tests)."""
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return p.resolve().as_posix()


def project_dir(slug: str) -> Path:
    return PROJECTS / slug


def edit_path(slug: str) -> Path:
    return project_dir(slug) / "edit.json"


def exists(slug: str) -> bool:
    return edit_path(slug).exists()


def load(slug: str) -> dict[str, Any]:
    return read_json(edit_path(slug))


def save(slug: str, plan: dict[str, Any]) -> dict[str, Any]:
    """Atomic write: a temp file next to edit.json, then replace (a crash never leaves half a plan)."""
    path = edit_path(slug)
    tmp = path.with_name(f"edit.{os.getpid()}.{secrets.token_hex(3)}.tmp")
    write_json(tmp, plan)
    safe_replace(tmp, path)
    return plan


def new_plan(slug: str, title: str) -> dict[str, Any]:
    d = settings.load()["defaults"]
    engine = d.get("voice_engine") if d.get("voice_engine") in ("edge-tts", "kokoro") else "edge-tts"
    rate = str(d.get("rate") or "+0%")
    return {
        "version": VERSION,
        "slug": slug,
        "title": title,
        "status": "draft",
        "script_text": "",
        "lines": [],
        "target_sec": 45,
        "aspect": "9:16",
        "style": "concept_explainer",
        "voice": {
            "mode": "tts",
            "engine": engine,
            "voice": d.get("voice") or "en-US-AndrewNeural",
            "rate": rate if RATE.match(rate) and abs(int(rate[:-1])) <= 15 else "+0%",
        },  # fmt: skip
        "music": {
            "asset": None,
            "mood": d.get("music_mood") if d.get("music_mood") in MOODS else "documentary",
            "beat_sync": True,
            "volume": 0.22,
        },  # fmt: skip
        "order_lock": False,
        "pins": {},
        "assets": [],
        "matches": [],
        "recommendations": [],
        "fit": {},
        "plan_notes": [],
    }


def asset(plan: dict[str, Any], asset_id: str | None) -> dict[str, Any] | None:
    return next((a for a in plan.get("assets", []) if a.get("id") == asset_id), None) if asset_id else None


def clean_title(raw: Any, limit: int = 100) -> str:
    return "".join(c for c in str(raw or "") if c.isprintable()).strip()[:limit]


def remotion_style(style: str) -> bool:
    from pipeline.router import ROUTES

    return style in ROUTES and ROUTES[style].engine == "remotion"


def validate_update(plan: dict[str, Any], body: dict[str, Any]) -> dict[str, Any]:
    """Apply the editable fields of `body` to a copy of `plan`. ValueError("<field>: <rule>") on bad input."""
    from common import voices
    from llm.tasks import split_narration

    out = {**plan}
    if "title" in body:
        title = clean_title(body["title"])
        if not title:
            raise ValueError("title: 1-100 characters")
        out["title"] = title
    if "script_text" in body:
        text = str(body["script_text"] or "")
        if len(text) > MAX_SCRIPT_CHARS:
            raise ValueError(f"script_text: at most {MAX_SCRIPT_CHARS} characters (this one has {len(text)})")
        out["script_text"] = text
        if "lines" not in body:
            out["lines"] = split_narration(text) if text.strip() else []
    if "lines" in body:
        lines = body["lines"]
        if not isinstance(lines, list) or len(lines) > MAX_LINES:
            raise ValueError(f"lines: a list of at most {MAX_LINES} lines")
        clean = [" ".join(str(x).split()) for x in lines]
        if any(not 1 <= len(x) <= 300 for x in clean):
            raise ValueError("lines: each line needs 1-300 characters")
        out["lines"] = clean
    if "target_sec" in body:
        t = body["target_sec"]
        if not isinstance(t, int) or isinstance(t, bool) or not 15 <= t <= 60 or t % 5:
            raise ValueError("target_sec: 15-60 in 5 s steps")
        out["target_sec"] = t
    if "aspect" in body:
        if body["aspect"] not in ASPECTS:
            raise ValueError(f"aspect: one of {', '.join(ASPECTS)}")
        out["aspect"] = body["aspect"]
    if "style" in body:
        if not remotion_style(str(body["style"])):
            raise ValueError("style: the editor renders with Remotion styles only")
        out["style"] = body["style"]
    if "voice" in body:
        v = body["voice"] if isinstance(body["voice"], dict) else {}
        if v.get("mode") == "tts":
            if v.get("engine") not in ("edge-tts", "kokoro") or v.get("voice") not in voices.VOICE_IDS:
                raise ValueError("voice: pick a listed TTS voice (edge-tts or kokoro)")
            rate = str(v.get("rate") or "+0%")
            if not RATE.match(rate) or abs(int(rate[:-1])) > 15:
                raise ValueError("voice: rate like +5%, within -15% to +15%")
            out["voice"] = {"mode": "tts", "engine": v["engine"], "voice": v["voice"], "rate": rate}
        elif v.get("mode") == "upload":
            a = asset(out, v.get("asset"))
            if not a or a.get("role") != "voice":
                raise ValueError("voice: upload a voiceover first, then choose it")
            out["voice"] = {"mode": "upload", "asset": a["id"]}
        else:
            raise ValueError("voice: mode tts or upload")
    if "music" in body:
        m = {**out.get("music", {}), **(body["music"] if isinstance(body["music"], dict) else {})}
        if m.get("asset") is not None and (asset(out, m["asset"]) or {}).get("role") != "music":
            raise ValueError("music: that asset is not an uploaded music track")
        vol = m.get("volume", 0.22)
        if not isinstance(vol, (int, float)) or not 0.05 <= float(vol) <= 0.6:
            raise ValueError("music: volume 0.05-0.6")
        if not isinstance(m.get("beat_sync", True), bool):
            raise ValueError("music: beat_sync is true or false")
        if m.get("mood", "documentary") not in MOODS:
            raise ValueError(f"music: mood one of {', '.join(MOODS)}")
        out["music"] = {"asset": m.get("asset"), "mood": m.get("mood", "documentary"),
                        "beat_sync": m.get("beat_sync", True), "volume": float(vol)}  # fmt: skip
    if "order_lock" in body:
        if not isinstance(body["order_lock"], bool):
            raise ValueError("order_lock: true or false")
        out["order_lock"] = body["order_lock"]
    if "assets" in body:  # only the creator's note, role and author may change here
        edits = {str(e.get("id")): e for e in body["assets"] or [] if isinstance(e, dict)}
        new_assets = []
        for a in out.get("assets", []):
            e = edits.get(a["id"])
            if e:
                a = {**a}
                if "note" in e:
                    a["note"] = clean_title(e["note"], 200)
                if "author" in e:
                    from common import assets as shared

                    a = {**shared.make_record(**{**a, "author": clean_title(e["author"], 200)})}
                if "role" in e:
                    allowed = ("visual",) if a["kind"] in ("image", "video") else ("music", "voice")
                    if e["role"] not in allowed:
                        raise ValueError(f"assets: {a['kind']} files can be {' or '.join(allowed)}")
                    a["role"] = e["role"]
            new_assets.append(a)
        out["assets"] = new_assets
    if "directions" in body:
        raw = body["directions"]
        if not isinstance(raw, dict):
            raise ValueError("directions: an object of line number -> text")
        n = len(out.get("lines", []))
        out["directions"] = {
            str(k): clean_title(v, 300) for k, v in raw.items() if str(k).isdigit() and int(k) < n and str(v).strip()
        }
    if "pins" in body:
        pins = body["pins"] if isinstance(body["pins"], dict) else None
        if pins is None:
            raise ValueError("pins: an object of asset id -> line number")
        for aid, line in pins.items():
            a = asset(out, aid)
            if not a or a.get("excluded") or a.get("role") != "visual":
                raise ValueError(f"pins: {aid} is not a usable photo or clip")
            if not isinstance(line, int) or not 0 <= line < len(out.get("lines", [])):
                raise ValueError(f"pins: line {line} for {aid} is not a script line")
        out["pins"] = dict(pins)
    return out
