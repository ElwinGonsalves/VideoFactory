"""Cold Spot detector (the Ghost Critic): a pre-render forecast of where viewers are likely to drop off.

A heuristic read of `script.json` and its timing, NOT viewer data. Every rule is a fixed threshold below, and every
message quotes the measured value and the threshold, so a creator can see why a scene was flagged.

`check(script, timing)` and `apply_fix(script, spot, fix)` are pure: no I/O, no network, no language model.
ui/routes_coldspots.py reads the files, keeps the undo copies and writes script.json.
"""

from __future__ import annotations

import copy
import re
import statistics
from typing import Any

from pipeline.visuals import TEXT_FIRST, ensure_concrete

DISCLAIMER = "Heuristic forecast from your script and timing. Not real viewer data."

WPS = 2.6  # spoken words per second at rate +0% (the same estimate as /api/projects)
GAP_SEC = 0.25  # estimated pause between scenes
MIN_SPOKEN_SEC = 1.0
EMPTY_SCENE_SEC = 1.0  # a silent card without hold_sec (audio_pipeline pads it to 1 s)

HOOK_WORDS = 14  # first sentence longer than this is a slow hook
HOOK_TEXT_SEC = 3.5  # a text-first first scene longer than this
LIMIT_SEC = {"text": 6.0, "image": 5.0, "video": 7.0, "other": 8.0}
FROZEN_FACTOR = 1.5  # long_scene is frozen at 1.5x its limit
MEDIAN_FACTOR = 2.0  # or longer than 2x the median scene (when the median is >= 2 s)
MEDIAN_MIN_SEC = 2.0
TEXT_WORDS = 12  # heading + text + label
BULLETS = 4
BULLET_WORDS = 18
READ_WPS = 3.0  # on-screen words a viewer can read per second
STATIC_SEC = 4.0
STATIC_FROZEN_SEC = 7.0
LOW_MOTION = 0.08  # editor's measured clip motion (visual.motion, 0..1)
DIP_FACTOR = 0.65
DIP_FROZEN = 0.45
DIP_MIN_WORDS = 3
DIP_MIN_SCENES = 4
SILENCE_SEC = 1.5
SPLIT_MIN_WORDS = 8

FILLERS = (  # longest first; matched at the start of the hook, case-insensitive
    "let's talk about", "in today's video", "we will talk about", "we're going to talk about", "in this video",
    "welcome back", "welcome to", "hey everyone", "hi everyone", "hey guys", "hi guys", "today we", "welcome",
    "hello", "hey", "hi", "so,",
)  # fmt: skip
STOPWORDS = {"a", "an", "the", "and", "or", "but", "of", "to", "in", "on", "at", "for", "is", "are", "was", "were",
             "be", "it", "this", "that", "you", "your", "we", "i", "do", "does", "did", "with", "as", "by", "from",
             "what", "why", "how", "if", "so", "just", "can", "will", "about"}  # fmt: skip
SEVERITY_ORDER = {"chilly": 1, "frozen": 2}
FIX_KINDS = ("drop_filler", "set_cover", "split_scene", "trim_hold", "cut_text", "make_concrete", "add_motion")
FIX_LABELS = {
    "drop_filler": "Cut the filler opening",
    "set_cover": "Add a cover line",
    "split_scene": "Split into two scenes",
    "trim_hold": "Shorten the hold",
    "cut_text": "Cut the on-screen text",
    "make_concrete": "Draw it instead",
    "add_motion": "Add motion",
}
MOTION_ENGINES = ("remotion", "openmontage")  # punch_in and ken_burns are Remotion studio features
NO_MOTION_BEATS = ("intro", "outro", "credits")  # holds there are on purpose: only text_heavy applies
_SENT = re.compile(r"(?<=[.!?\u2026])\s+")
_CLAUSE_END = re.compile(r"[,;:\u2014\u2013-]$")


def words(text: Any) -> int:
    return len(str(text or "").split())


def rate_fraction(rate: Any) -> float:
    """'+10%' -> 0.10; the same parse as audio_pipeline.make_voice_and_subs._rate_to_fraction."""
    m = re.fullmatch(r"([+-]?\d+)%", str(rate or "").strip())
    return int(m.group(1)) / 100 if m else 0.0


def _route(script: dict[str, Any]) -> tuple[str, str]:
    from pipeline.router import route

    try:
        r = route(str(script.get("style") or "concept_explainer"))
    except ValueError:
        r = route("concept_explainer")
    return r.engine, r.look


def _vtype(scene: dict[str, Any]) -> str:
    from pipeline.visuals import CONCRETE

    v = scene.get("visual") or {}
    kind = str(v.get("type") or "headline")
    if kind == "image" and not v.get("src"):
        return "headline"  # the renderer draws a headline-style scene when no photo was found
    return kind if kind in CONCRETE or kind in TEXT_FIRST else "headline"


def _limit(kind: str) -> float:
    if kind in TEXT_FIRST:
        return LIMIT_SEC["text"]
    return LIMIT_SEC.get(kind, LIMIT_SEC["other"])


def _base_wps(script: dict[str, Any]) -> float:
    voice = script.get("voice") or {}
    return WPS * (1 + (0.0 if voice.get("engine") == "user" else rate_fraction(voice.get("rate"))))


def estimate_spans(script: dict[str, Any]) -> list[tuple[float, float]]:
    wps = _base_wps(script)
    out, t = [], 0.0
    for s in script.get("scenes") or []:
        n = words(s.get("narration"))
        spoken = max(MIN_SPOKEN_SEC, n / wps) if n else 0.0
        dur = max(spoken, float(s.get("hold_sec") or 0)) or EMPTY_SCENE_SEC
        out.append((round(t, 3), round(t + dur, 3)))
        t += dur + GAP_SEC
    return out


def spans_for(script: dict[str, Any], timing: dict[str, Any] | None) -> tuple[list[tuple[float, float]], str, str]:
    """(spans, "measured" | "estimated", note). `timing` is timing.json content the caller judged fresh, or None.
    make_video may append a silent credits card, so timing can hold one scene more than script.json."""
    n = len(script.get("scenes") or [])
    rows = (timing or {}).get("scenes") if isinstance(timing, dict) else None
    if timing is not None and isinstance(rows, list) and n <= len(rows) <= n + 1:
        try:
            spans = [(float(r["start"]), float(r["end"])) for r in rows[:n]]
            return spans, "measured", ""
        except (KeyError, TypeError, ValueError):
            pass
    note = "" if timing is None else "timing.json does not match this script's scenes; using the estimate"
    return estimate_spans(script), "estimated", note


# ------------------------------------------------------------------ text helpers
def _clip(text: str, n: int) -> str:
    parts = str(text or "").split()
    return " ".join(parts[:n]) + ("\u2026" if len(parts) > n else "")


def strip_filler(narration: str) -> tuple[str, str]:
    """(the leading filler phrases found, the rest with its first letter capitalised). Repeats so
    "Hey guys, welcome back, today we..." loses all three."""
    rest, cut = str(narration or "").strip(), []
    while True:
        low = rest.lower()
        hit = next((f for f in FILLERS if low.startswith(f) and (f.endswith(",") or not low[len(f) : len(f) + 1].isalnum())), None)  # fmt: skip
        if not hit:
            break
        cut.append(rest[: len(hit)])
        rest = rest[len(hit) :].lstrip(" ,.!:;-\u2014")
    if not cut:
        return "", narration
    return " ".join(cut), rest[:1].upper() + rest[1:]


def _split_point(text: str) -> tuple[str, str] | None:
    """Two halves at the sentence (else clause, else word) boundary nearest the middle, each >= 3 words.
    Joining them with one space gives back the whitespace-normalised narration."""
    from llm.tasks import split_narration

    flat = " ".join(str(text or "").split())
    toks = flat.split()
    total = len(toks)
    if total < SPLIT_MIN_WORDS:
        return None
    sentences = split_narration(flat, min_words=1, max_words=1)  # one piece per sentence, words untouched
    cuts, seen = [], 0
    for s in sentences[:-1]:
        seen += words(s)
        cuts.append(seen)
    clause = [i + 1 for i, w in enumerate(toks[:-1]) if _CLAUSE_END.search(w)]
    for pool in (cuts, clause, [total // 2]):
        ok = [c for c in pool if DIP_MIN_WORDS <= c <= total - DIP_MIN_WORDS]
        if ok:
            c = min(ok, key=lambda c: abs(c - total / 2))
            return " ".join(toks[:c]), " ".join(toks[c:])
    return None


def _cover_from(script: dict[str, Any], hook: str) -> str:
    from pipeline.render import cover_text_for

    first = ((script.get("scenes") or [{}])[0].get("visual") or {}).get("heading")
    if first:
        return cover_text_for({k: v for k, v in script.items() if k != "cover_text"})[:40].strip()
    picked = [w.strip(".,!?;:\"'\u2026") for w in hook.split()]
    picked = [w for w in picked if w and w.lower() not in STOPWORDS][:5]
    return " ".join(picked)[:40].strip() if len(picked) >= 2 else ""


def _on_screen(v: dict[str, Any]) -> tuple[int, int, int]:
    """(heading + text + label words, bullet count, bullet words)."""
    items = (
        [str(i) for i in v.get("items") or []] if v.get("type") in ("bullets", "diagram", "flow", "timeline") else []
    )
    return words(v.get("heading")) + words(v.get("text")) + words(v.get("label")), len(items), sum(map(words, items))


def _static(kind: str, v: dict[str, Any]) -> str | None:
    """What makes this visual a still, or None when it moves."""
    if v.get("punch_in"):
        return None
    if kind in TEXT_FIRST:
        return {"headline": "a text-only headline", "bullets": "a text-only bullet list", "quote": "a still quote"}[
            kind
        ]
    if kind == "image" and v.get("ken_burns") == "none":
        return "a still photo (Ken Burns off)"
    if kind == "video" and isinstance(v.get("motion"), (int, float)) and v["motion"] < LOW_MOTION:
        return f"a near-still clip (motion {v['motion']:.2f}, under {LOW_MOTION})"
    return None


# ------------------------------------------------------------------ check
def _fix(kind: str, changes_narration: bool = False, **params: Any) -> dict[str, Any]:
    return {"kind": kind, "label": FIX_LABELS[kind], "changes_narration": changes_narration, **params}


def check(script: dict[str, Any], timing: dict[str, Any] | None = None, *, slug: str = "") -> dict[str, Any]:
    from common import voices

    scenes = script.get("scenes") or []
    spans, source, note = spans_for(script, timing)
    engine, _look = _route(script)
    motion_ok = engine in MOTION_ENGINES
    english = voices.language_key(script.get("language")) == "english"
    base = _base_wps(script)
    durs = [max(0.0, e - s) for s, e in spans]
    counted = [i for i, s in enumerate(scenes) if s.get("beat") != "credits"]
    med = statistics.median([durs[i] for i in counted]) if len(counted) >= 2 else 0.0
    rated = [i for i in counted if words(scenes[i].get("narration")) >= DIP_MIN_WORDS and durs[i] > 0
             and scenes[i].get("beat") not in NO_MOTION_BEATS]  # fmt: skip
    rates = {i: words(scenes[i].get("narration")) / durs[i] for i in rated}
    med_rate = statistics.median(rates.values()) if len(rates) >= DIP_MIN_SCENES else 0.0
    speech_wps = med_rate if source == "measured" and med_rate else base
    found: dict[tuple[int, str], dict[str, Any]] = {}

    def spot(i: int, kind: str, severity: str, message: str, fixes: list[dict[str, Any]]) -> None:
        cur = found.get((i, kind))
        if cur is None:
            found[(i, kind)] = {"id": f"s{i}-{kind}", "kind": kind, "severity": severity, "scene": i,
                                "start": round(spans[i][0], 2), "end": round(spans[i][1], 2), "message": message,
                                "fixes": fixes}  # fmt: skip
            return
        if SEVERITY_ORDER[severity] > SEVERITY_ORDER[cur["severity"]]:
            cur["severity"] = severity
        cur["message"] += " " + message
        have = {f["kind"] for f in cur["fixes"]}
        cur["fixes"] += [f for f in fixes if f["kind"] not in have]

    def split_fix(i: int) -> list[dict[str, Any]]:
        return [_fix("split_scene", True)] if _split_point(scenes[i].get("narration", "")) else []

    def hold_fix(i: int, target: float) -> list[dict[str, Any]]:
        hold = float(scenes[i].get("hold_sec") or 0)
        speech = words(scenes[i].get("narration")) / speech_wps
        new = round(max(speech, target), 1)
        if hold <= speech or new >= hold:
            return []  # the hold is not what makes this scene long
        return [_fix("trim_hold", hold_sec=0.0 if new <= speech + 0.05 else new)]

    # slow hook: the first scene marked hook, else scene 0
    if scenes:
        h = next((i for i, s in enumerate(scenes) if s.get("beat") == "hook"), 0)
        narr = str(scenes[h].get("narration") or "")
        filler, rest = strip_filler(narr) if english else ("", narr)
        if filler:
            fx = [_fix("drop_filler", True)] if words(rest) >= 3 else []
            spot(h, "slow_hook", "frozen", f"Your first words are \u2018{filler}\u2019. Viewers decide in about a "
                 "second; lead with the surprise.", fx)  # fmt: skip
        first = _SENT.split(narr.strip())[0] if narr.strip() else ""
        if words(first) > HOOK_WORDS:  # no fix: rewording needs the creator (no LLM rewrite here)
            spot(h, "slow_hook", "chilly", f"The first sentence is {words(first)} words; hooks under {HOOK_WORDS} "
                 "words land faster.", [])  # fmt: skip
        from pipeline.render import cover_text_for

        if not cover_text_for(script) and (cover := _cover_from(script, rest or narr)):
            spot(h, "slow_hook", "chilly", "The video opens without a cover line, so frame 0 says nothing.",
                 [_fix("set_cover", cover_text=cover)])  # fmt: skip
        kind0 = _vtype(scenes[0])
        if kind0 in TEXT_FIRST and durs[0] > HOOK_TEXT_SEC:
            spot(0, "slow_hook", "chilly", f"The first scene is text for {durs[0]:.1f} s; in the first "
                 f"{HOOK_TEXT_SEC:g} s show something moving.", [_fix("make_concrete")])  # fmt: skip

    for i in counted:
        s, v, d = scenes[i], scenes[i].get("visual") or {}, durs[i]
        kind = _vtype(s)
        beat = s.get("beat")
        n = i + 1
        # text heavy (every beat but credits)
        head, bullets, bullet_words = _on_screen(v)
        total = head + bullet_words
        broken = []
        if head > TEXT_WORDS:
            broken.append(f"{head} words of heading and text (over {TEXT_WORDS})")
        if bullets > BULLETS:
            broken.append(f"{bullets} bullets (over {BULLETS})")
        if bullet_words > BULLET_WORDS:
            broken.append(f"{bullet_words} bullet words (over {BULLET_WORDS})")
        if d > 0 and total / d > READ_WPS:
            broken.append(f"{total} words in {d:.1f} s ({total / d:.1f} per second; viewers read about {READ_WPS:g})")
        if broken:
            cut = (bullets > 3 or words(v.get("heading")) > 6 or words(v.get("label")) > 4
                   or head > TEXT_WORDS or any(words(x) > 6 for x in v.get("items") or []))  # fmt: skip
            spot(i, "text_heavy", "frozen" if len(broken) >= 2 else "chilly",
                 f"Scene {n} shows {'; '.join(broken)}.", [_fix("cut_text")] if cut else [])  # fmt: skip
        if beat in NO_MOTION_BEATS:
            continue
        # long scene
        limit = _limit(kind)
        label = {"headline": "a headline", "bullets": "bullets", "quote": "a quote", "image": "a photo",
                 "video": "a clip"}.get(kind, f"a {kind}")  # fmt: skip
        if d > limit:
            spot(i, "long_scene", "frozen" if d >= limit * FROZEN_FACTOR else "chilly",
                 f"Scene {n} holds {label} for {d:.1f} s; {('text-only' if kind in TEXT_FIRST else kind)} scenes "
                 f"over {limit:g} s lose viewers.", split_fix(i) + hold_fix(i, limit))  # fmt: skip
        elif med >= MEDIAN_MIN_SEC and d > MEDIAN_FACTOR * med:
            spot(i, "long_scene", "chilly", f"Scene {n} runs {d:.1f} s, over {MEDIAN_FACTOR:g}\u00d7 your median "
                 f"scene ({med:.1f} s).", split_fix(i) + hold_fix(i, MEDIAN_FACTOR * med))  # fmt: skip
        # low motion
        still = _static(kind, v)
        if still and d > STATIC_SEC:
            fx = []
            if kind in TEXT_FIRST:
                fx.append(_fix("make_concrete"))
            if motion_ok and (kind in ("image", "video") or kind in TEXT_FIRST):
                fx.append(_fix("add_motion"))
            spot(i, "low_motion", "frozen" if d > STATIC_FROZEN_SEC else "chilly",
                 f"Scene {n} is {still} for {d:.1f} s; stills over {STATIC_SEC:g} s feel frozen.", fx)  # fmt: skip
        # pacing dip
        if i in rates and med_rate and rates[i] < DIP_FACTOR * med_rate:
            r = rates[i]
            spot(i, "pacing_dip", "frozen" if r < DIP_FROZEN * med_rate else "chilly",
                 f"Scene {n} speaks {r:.1f} words/s against your {med_rate:.1f} median; the energy drops here.",
                 split_fix(i) + hold_fix(i, words(s.get("narration")) / speech_wps + 1.0))  # fmt: skip
        silent = d - (words(s.get("narration")) / speech_wps if words(s.get("narration")) else 0.0)
        if silent > SILENCE_SEC:
            spot(i, "pacing_dip", "chilly", f"Scene {n} has about {silent:.1f} s with no voice (over "
                 f"{SILENCE_SEC:g} s).", hold_fix(i, d - silent + 1.0))  # fmt: skip

    spots = sorted(found.values(), key=lambda x: (x["start"], x["scene"], x["kind"]))
    frozen = sum(1 for x in spots if x["severity"] == "frozen")
    report = {
        "slug": slug,
        "timing": source,
        "duration_sec": round(spans[-1][1], 2) if spans else 0.0,
        "warmth": max(0, 100 - 12 * frozen - 5 * (len(spots) - frozen)),
        "disclaimer": DISCLAIMER,
        "scenes": [
            {"index": i, "start": round(a, 2), "end": round(b, 2), "type": _vtype(s), "beat": s.get("beat", "")}
            for i, (s, (a, b)) in enumerate(zip(scenes, spans, strict=True))
        ],  # fmt: skip
        "spots": spots,
    }
    if note:
        report["timing_note"] = note
    return report


# ------------------------------------------------------------------ fixes
def _opposite(kb: Any) -> str:
    return {"in": "out", "out": "in", "left": "right", "right": "left"}.get(str(kb), "out")


def apply_fix(script: dict[str, Any], spot: dict[str, Any], fix: dict[str, Any]) -> dict[str, Any]:
    """A new script with one fix applied. `spot` and `fix` come from a fresh `check` of this script."""
    out = copy.deepcopy(script)
    scenes = out.get("scenes") or []
    i = int(spot["scene"])
    if not 0 <= i < len(scenes):
        raise ValueError("that scene no longer exists")
    s = scenes[i]
    v = dict(s.get("visual") or {})
    kind = fix["kind"]
    _engine, look = _route(out)
    if kind == "drop_filler":
        _cut, s["narration"] = strip_filler(s.get("narration", ""))
    elif kind == "set_cover":
        out["cover_text"] = str(fix["cover_text"])[:40]
    elif kind == "trim_hold":
        if fix.get("hold_sec"):
            s["hold_sec"] = float(fix["hold_sec"])
        else:
            s.pop("hold_sec", None)
    elif kind == "cut_text":
        if v.get("items"):
            v["items"] = [_clip(str(x), 6) for x in v["items"][:3]]
        for key, n in (("heading", 6), ("label", 4)):
            if v.get(key):
                v[key] = _clip(v[key], n)
        if v.get("text"):
            room = max(3, TEXT_WORDS - words(v.get("heading")) - words(v.get("label")))
            v["text"] = _clip(v["text"], room)
        s["visual"] = v
    elif kind == "make_concrete":
        prev = (scenes[i - 1].get("visual") or {}).get("type") if i else None
        used = {str((x.get("visual") or {}).get("icon")) for j, x in enumerate(scenes) if j != i}
        s["visual"] = ensure_concrete(v, s.get("narration", ""), look, used=used, index=i, prev=prev)
    elif kind == "add_motion":
        if v.get("type") == "image" and v.get("src"):
            v["ken_burns"] = "in"
        else:
            v["punch_in"] = True
        s["visual"] = v
    elif kind == "split_scene":
        halves = _split_point(s.get("narration", ""))
        if not halves:
            raise ValueError("this scene is too short to split")
        a, b = halves
        total = words(a) + words(b)
        second = copy.deepcopy(s)
        s["narration"], second["narration"] = a, b
        if s.get("hold_sec"):
            hold = float(s["hold_sec"])
            s["hold_sec"] = round(hold * words(a) / total, 2)
            second["hold_sec"] = round(hold * words(b) / total, 2)
        if second.get("beat") == "hook":
            second["beat"] = "body"
        vt = v.get("type")
        if vt == "video":
            dur = max(0.0, float(spot["end"]) - float(spot["start"]))
            second["visual"] = {**v, "trim_start": round(float(v.get("trim_start") or 0) + dur * words(a) / total, 2)}
        elif vt == "image" and v.get("src"):
            second["visual"] = {**v, "ken_burns": _opposite(v.get("ken_burns"))}
        else:
            used = {str((x.get("visual") or {}).get("icon")) for x in scenes}
            second["visual"] = ensure_concrete({"type": "headline", "heading": " ".join(b.split()[:6])}, b, look,
                                               used=used, index=i + 1, prev=_vtype(s))  # fmt: skip
        scenes.insert(i + 1, second)
    else:
        raise ValueError(f"unknown fix {kind}")
    return out


def estimate_sec(script: dict[str, Any]) -> float:
    spans = estimate_spans(script)
    return spans[-1][1] if spans else 0.0
