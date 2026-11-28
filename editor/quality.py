"""Quality checks for one asset: readable, resolution, crop loss + subject focus, near-duplicates, motion, music.

Every check returns plain numbers so the plan can explain itself ("Only 400x300 px ..."). Faces use the same
OpenCV Haar cascade as the clipper; the edge fallback and the perceptual hash use numpy + PIL only.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from common import ffprobe_json, which

VIDEO_CODECS = {"h264", "hevc", "vp8", "vp9", "av1", "mpeg4", "prores", "mjpeg"}
LOW_RES_WARN, LOW_RES_DROP = 720, 480
MIN_CLIP_SEC = 1.0
NEAR_DUP_BITS = 6
RECROP_LOSS = 0.68


def ratio_of(aspect: str) -> float:
    w, h = (int(x) for x in aspect.split(":"))
    return w / h


def crop_loss(width: int, height: int, aspect: str) -> float:
    """Share of the picture lost when cropping to `aspect`: 1 - min(src, dst) / max(src, dst)."""
    src, dst = width / max(1, height), ratio_of(aspect)
    return round(1 - min(src, dst) / max(src, dst), 3)


def issue(code: str, severity: str, text: str) -> dict[str, str]:
    return {"code": code, "severity": severity, "text": text}


def probe(path: Path, kind: str) -> dict[str, Any]:
    """Width/height/duration/codec. Raises ValueError when the file cannot be read as that kind."""
    if kind == "image":
        from PIL import Image

        try:
            with Image.open(path) as im:
                im.verify()
            with Image.open(path) as im:
                return {"width": im.width, "height": im.height}
        except Exception as exc:  # noqa: BLE001 - PIL raises many types for a broken file
            raise ValueError(f"not a readable image ({type(exc).__name__})") from exc
    try:
        info = ffprobe_json(path)
    except (RuntimeError, ValueError, OSError) as exc:
        raise ValueError("ffprobe could not read this file") from exc
    streams = info.get("streams", [])
    v = next(
        (s for s in streams if s.get("codec_type") == "video" and s.get("disposition", {}).get("attached_pic") != 1),
        None,
    )
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    dur = float(info.get("format", {}).get("duration") or 0)
    if kind == "video":
        if not v:
            raise ValueError("no video stream")
        if v.get("codec_name") not in VIDEO_CODECS:
            raise ValueError(f"unsupported video codec {v.get('codec_name')}")
        return {"width": int(v.get("width") or 0), "height": int(v.get("height") or 0), "duration_sec": round(dur, 3),
                "has_audio": a is not None}  # fmt: skip
    if not a:
        raise ValueError("no audio stream")
    return {"duration_sec": round(dur, 3)}


def _gray(path: Path, size: int | None = None) -> np.ndarray:
    from PIL import Image

    with Image.open(path) as im:
        g = im.convert("L")
        if size:
            g.thumbnail((size, size))
        return np.asarray(g, dtype=np.float32)


def face_focus(gray: np.ndarray) -> tuple[float, float] | None:
    """Centre of the biggest face (0..1), same cascade and settings as clipper_engine.face_centers."""
    try:
        import cv2

        cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    except (ImportError, AttributeError):  # OpenCV 5 dropped the Haar cascades: fall back to the detail centroid
        return None
    img = gray.astype(np.uint8)
    scale = 640 / max(img.shape)
    if scale < 1:
        img = cv2.resize(img, (int(img.shape[1] * scale), int(img.shape[0] * scale)))
    faces = cascade.detectMultiScale(img, scaleFactor=1.15, minNeighbors=6, minSize=(30, 30))
    if not len(faces):
        return None
    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
    return (x + w / 2) / img.shape[1], (y + h / 2) / img.shape[0]


def edge_focus(gray: np.ndarray) -> tuple[float, float]:
    """Centroid of the Sobel edge magnitude (the most detailed area), clamped to 0.2..0.8."""
    g = gray
    if max(g.shape) > 64:
        from PIL import Image

        im = Image.fromarray(g.astype(np.uint8))
        im.thumbnail((64, 64))
        g = np.asarray(im, dtype=np.float32)
    p = np.pad(g, 1, mode="edge")
    gx = (p[:-2, 2:] + 2 * p[1:-1, 2:] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[1:-1, :-2] + p[2:, :-2])
    gy = (p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:])
    mag = np.hypot(gx, gy)
    total = float(mag.sum())
    if total <= 0:
        return 0.5, 0.5
    ys, xs = np.indices(mag.shape)
    cx = float((mag * xs).sum() / total) / max(1, mag.shape[1] - 1)
    cy = float((mag * ys).sum() / total) / max(1, mag.shape[0] - 1)
    return min(0.8, max(0.2, cx)), min(0.8, max(0.2, cy))


def focus_of(gray: np.ndarray) -> dict[str, Any]:
    f = face_focus(gray)
    if f:
        return {"x": round(f[0], 3), "y": round(f[1], 3), "by": "face"}
    x, y = edge_focus(gray)
    return {"x": round(x, 3), "y": round(y, 3), "by": "detail"}


def phash(gray: np.ndarray) -> str:
    """8x8 average hash as 16 hex digits."""
    from PIL import Image

    small = np.asarray(Image.fromarray(gray.astype(np.uint8)).resize((8, 8), Image.Resampling.LANCZOS), np.float32)
    bits = (small > small.mean()).flatten()
    return f"{int(''.join('1' if b else '0' for b in bits), 2):016x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def frame_at(video: Path, t: float, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([which("ffmpeg"), "-y", "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(video), "-frames:v", "1",
                    "-vf", "scale='min(1280,iw)':-2", str(dest)], check=True, capture_output=True)  # fmt: skip
    return dest


def motion_profile(video: Path, limit_sec: float = 120.0) -> list[float]:
    """Mean absolute frame difference at 2 fps on 160 px greyscale frames, /40 and clamped to 0..1."""
    w, h = 160, 90
    raw = subprocess.run(
        [which("ffmpeg"), "-v", "error", "-t", f"{limit_sec}", "-i", str(video), "-vf", f"fps=2,scale={w}:{h},format=gray",
         "-f", "rawvideo", "-"], capture_output=True, check=False,
    ).stdout  # fmt: skip
    frames = np.frombuffer(raw, dtype=np.uint8)[: (len(raw) // (w * h)) * w * h].reshape(-1, h, w).astype(np.float32)
    if len(frames) < 2:
        return []
    diffs = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2)) / 40.0
    return [round(float(min(1.0, d)), 3) for d in diffs]


def check(rec: dict[str, Any], path: Path, aspect: str, work: Path) -> dict[str, Any]:
    """Full quality block for a readable asset (the probe already ran at upload)."""
    q: dict[str, Any] = {
        "ok": True,
        "issues": [i for i in (rec.get("quality") or {}).get("issues", []) if i["code"] in ("duplicate",)],
    }
    role, kind = rec.get("role"), rec.get("kind")
    if role == "visual":
        w, h = int(rec.get("width") or 0), int(rec.get("height") or 0)
        if kind == "image":
            gray = _gray(path, 1024)
            short = min(w, h)
            if short < LOW_RES_DROP:
                q["issues"].append(issue("low_res", "drop", f"Only {w}x{h} px; it will look blurry in a Short."))
            elif short < LOW_RES_WARN:
                q["issues"].append(issue("low_res", "warn", f"{w}x{h} px is a little soft for 1080 p."))
        else:
            dur = float(rec.get("duration_sec") or 0)
            if dur < MIN_CLIP_SEC:
                q["issues"].append(issue("too_short", "drop", f"The clip is only {dur:.1f} s long."))
            frame = frame_at(path, dur / 2 if dur > 0 else 0, work / f"{rec['id'].split(':')[-1]}.mid.jpg")
            gray = _gray(frame, 1024)
            q["motion_profile"] = motion_profile(path)
            q["motion"] = round(float(np.mean(q["motion_profile"])), 3) if q["motion_profile"] else 0.0
            q["frame"] = frame.name
        q["phash"] = phash(gray)
        q["focus"] = focus_of(gray)
        q["crop_loss"] = crop_loss(w, h, aspect) if w and h else 0.0
        if q["crop_loss"] >= 0.25:
            q["issues"].append(issue("aspect_crop", "info",
                                     f"Cropping to {aspect} keeps {round((1 - q['crop_loss']) * 100)}% of the frame, "
                                     f"centred on the {'face' if q['focus']['by'] == 'face' else 'most detailed area'}."))  # fmt: skip
    elif role == "music":
        from editor import beats

        dur = float(rec.get("duration_sec") or 0)
        if dur < 5:
            q["issues"].append(issue("short_music", "warn", f"The track is {dur:.1f} s; it will loop."))
        b = beats.analyse(path)
        q.update(bpm=b["bpm"], beat_confidence=b["confidence"], offset_sec=b["offset_sec"], beats=b["beats"][:400])
        if b["confidence"] < beats.MIN_CONFIDENCE:
            q["issues"].append(issue("no_beat", "info", "No steady beat found, so beat sync is off for this track."))
    elif role == "voice":
        dur = float(rec.get("duration_sec") or 0)
        if dur > 60.0:
            q["issues"].append(issue("voice_too_long", "block",
                                     f"The voiceover is {dur:.1f} s; Shorts are 60 s at most. Trim it and upload again."))  # fmt: skip
    q["ok"] = not any(i["severity"] in ("drop", "block") for i in q["issues"])
    return q


def near_duplicates(visuals: list[dict[str, Any]]) -> list[tuple[str, str, int]]:
    """(later id, earlier id, distance) for images whose hashes are within NEAR_DUP_BITS bits."""
    out: list[tuple[str, str, int]] = []
    seen: list[dict[str, Any]] = []
    for a in visuals:
        h = (a.get("quality") or {}).get("phash")
        if not h or a.get("kind") != "image":
            continue
        for b in seen:
            d = hamming(h, b["quality"]["phash"])
            ra = (a.get("width") or 1) / max(1, a.get("height") or 1)
            rb = (b.get("width") or 1) / max(1, b.get("height") or 1)
            if d <= NEAR_DUP_BITS and abs(ra - rb) / max(ra, rb) <= 0.05:  # a copy keeps its shape
                out.append((a["id"], b["id"], d))
                break
        else:
            seen.append(a)
    return out
