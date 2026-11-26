"""Lemo-Opuscar engine: code-drawn film looks rendered by Lemo-Opuscar's MIT renderer.

Lemo-Opuscar by Lemomo (LemoLab), https://github.com/lemomo-ai/lemo-opuscar, is cloned (gitignored) into
engines/lemo_opuscar by `python scripts/bootstrap.py --engines`. We use only its MIT renderer
(core/render/video.mjs, still.mjs) and helpers (core/lib.js, OFL fonts). The page and the 12 looks in
engines/lemo_film/ are our own MIT code; no lemo demo code, Markdown or style prompt is copied.

script.json:
    "style": "lemo_newsreel",
    "lemo": {"look": "newsreel"}   # set by make_video from the route; folder slugs like "pixel-rpg" also work

Audio (mixed_master.wav), captions and timing come from our pipeline; the silent film is muxed with
`engines.mux_audio`, which burns the captions into the bottom band the page leaves free.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

from common import ROOT, media_duration, read_json, run, which, write_json
from engines import DIMENSIONS, mux_audio

LEMO = ROOT / "engines" / "lemo_opuscar"
FILM = ROOT / "engines" / "lemo_film"
RENDER = LEMO / "core" / "render"
FPS = 30


def _check() -> None:
    if not (RENDER / "video.mjs").exists() or not (LEMO / "node_modules" / "playwright-core").exists():
        raise FileNotFoundError("run python scripts/bootstrap.py --engines")


def look_id(look: str) -> str:
    """'pixel-rpg', 'lemo_pixel_rpg' or 'pixel_rpg' -> 'pixel_rpg' (the file in engines/lemo_film/looks/)."""
    look = look.removeprefix("lemo_").replace("-", "_")
    if not (FILM / "looks" / f"{look}.js").exists():
        raise ValueError(f"unknown lemo look '{look}'; see engines/lemo_film/looks/")
    return look


def seed_for(slug: str) -> int:
    return int(hashlib.sha256(slug.encode()).hexdigest()[:7], 16)


def build_film(
    script: dict[str, Any],
    timing: dict[str, Any],
    captions: list[dict[str, Any]],
    look: str,
    seed: int,
    w: int,
    h: int,
) -> dict[str, Any]:
    """film.json for the page: scenes with visuals on the audio clock. Pure (no I/O)."""
    from pipeline.render import cover_text_for

    duration = round(float(timing["total_duration_sec"]) + 0.5, 3)  # matches the music tail in the mixer
    scenes = []
    for sc, t in zip(script.get("scenes") or [], timing["scenes"], strict=False):
        visual = dict(sc.get("visual") or {"type": "headline", "heading": sc.get("narration", "")})
        if visual.get("src"):
            visual["src"] = f"media/{Path(str(visual['src'])).name}"  # copied next to the page
        scenes.append({"start": t["start"], "end": t["end"], "narration": sc.get("narration", ""), "visual": visual})
    if not scenes:
        scenes = [{"start": 0.0, "end": duration, "narration": "", "visual": {"type": "headline", "heading": script.get("title", "")}}]
    scenes[-1]["end"] = duration
    return {
        "w": w,
        "h": h,
        "fps": FPS,
        "duration": duration,
        "look": look,
        "seed": seed,
        "title": script.get("title", ""),
        "cover_text": cover_text_for(script),
        "scenes": scenes,
        "captions": captions,
    }


def _page(run_dir: Path, film: dict[str, Any]) -> Path:
    page = run_dir / "lemo"
    shutil.rmtree(page, ignore_errors=True)  # a crashed render's segment folder may still be busy on Windows
    shutil.copytree(FILM, page, dirs_exist_ok=True)
    media = run_dir / "media"
    if media.exists():
        (page / "media").mkdir(exist_ok=True)
        for f in media.iterdir():
            if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
                shutil.copy2(f, page / "media" / f.name)
    write_json(page / "film.json", film)
    return page


def render(script: dict[str, Any], run_dir: Path, out_mp4: Path, aspect: str) -> Path:
    _check()
    w, h = DIMENSIONS[aspect]
    look = look_id((script.get("lemo") or {}).get("look") or script.get("style", "lemo_newsreel"))
    slug = script.get("slug") or out_mp4.stem
    film = build_film(
        script, read_json(run_dir / "timing.json"), read_json(run_dir / "captions.json"), look, seed_for(slug), w, h
    )
    page = _page(run_dir, film)
    silent = page / "silent.mp4"

    def video(workers: int) -> None:
        run([which("node"), str(RENDER / "video.mjs"), str(page), "--size", f"{w}x{h}", "--fps", str(FPS),
             "--workers", str(workers), "--out", str(silent)], cwd=LEMO)  # fmt: skip

    try:
        video(3)
    except RuntimeError as exc:  # headless Chromium can fail a screenshot under memory/GPU load: retry once, lighter
        print(f"      lemo render failed ({str(exc).splitlines()[-1][:120]}); retrying with 1 worker", flush=True)
        video(1)
    master = run_dir / "mixed_master.wav"
    return mux_audio(silent, master, out_mp4, media_duration(master), captions=None if script.get("caption_style") == "none" else run_dir / "captions.json", aspect=aspect)


def stills(where: Path, times: list[float], out_dir: Path, size: str = "1080x1920") -> list[Path]:
    """JPEG stills of a page folder (or a run dir holding lemo/) via still.mjs, for QA frames and style cards."""
    _check()
    page = where / "lemo" if (where / "lemo" / "index.html").exists() else where
    out_dir.mkdir(parents=True, exist_ok=True)
    run([which("node"), str(RENDER / "still.mjs"), str(page), *[f"{t:g}" for t in times], "--size", size,
         "--out", str(out_dir)], cwd=LEMO)  # fmt: skip
    return [out_dir / f"t_{t:g}.jpg" for t in times]
