"""Small, pre-cut media for Remotion: Chrome only ever decodes a short muted H.264 clip or a resized JPEG.

Proxies keep the source aspect and are scaled to fit the target frame. The subject-aware crop happens in the
studio card (objectFit cover with objectPosition at the focus point), because the card is not the frame's
aspect: cropping twice would throw away more of the picture than needed.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

from common import which
from engines import DIMENSIONS

MIN_SPEED = 0.8  # a short clip is slowed to at most this speed; past that its last frame holds


def best_start(motion: list[float], clip_sec: float, need: float, cuts: list[float]) -> float:
    """Start of the most active `need`-second window (2 fps motion samples), snapped to a shot cut within 1 s."""
    if clip_sec <= need or not motion:
        return 0.0
    win = max(1, int(round(need * 2)))
    sums = np.convolve(np.asarray(motion, dtype=np.float64), np.ones(win), mode="valid")
    start = min(float(np.argmax(sums)) / 2.0, clip_sec - need)
    near = [c for c in cuts if abs(c - start) <= 1.0 and c + need <= clip_sec]
    if near:
        start = min(near, key=lambda c: abs(c - start))
    return round(max(0.0, start), 3)


def clip_filters(aspect: str, clip_sec: float, need: float) -> str:
    w, h = DIMENSIONS[aspect]
    vf = [f"scale={w}:{h}:force_original_aspect_ratio=decrease", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "fps=30"]
    if clip_sec < need:  # slow down a little, then hold the last frame for whatever is left
        speed = max(MIN_SPEED, clip_sec / need)
        vf.append(f"setpts=PTS/{speed:.4f}")
    vf.append(f"tpad=stop_mode=clone:stop_duration={need:.3f}")
    return ",".join(vf)


def make_clip(src: Path, dest: Path, aspect: str, *, start: float, need: float, clip_sec: float) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [which("ffmpeg"), "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{need:.3f}",
           "-vf", clip_filters(aspect, max(0.01, clip_sec - start), need), "-an", "-c:v", "libx264", "-crf", "20",
           "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dest)]  # fmt: skip
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0 or not dest.exists():
        raise RuntimeError(f"ffmpeg proxy failed: {(res.stderr or '')[-400:]}")
    return dest


def make_image(src: Path, dest: Path, aspect: str) -> Path:
    """EXIF-rotated RGB JPEG (quality 90), no larger than 1.15x the frame so Ken Burns stays sharp."""
    from PIL import Image, ImageOps

    w, h = DIMENSIONS[aspect]
    dest.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((int(w * 1.15), int(h * 1.15)), Image.Resampling.LANCZOS)
        im.save(dest, "JPEG", quality=90)
    return dest
