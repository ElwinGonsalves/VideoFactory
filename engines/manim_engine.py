"""Manim engine: render a scene class, then mux the ducked narration master.

script.json:
    "style": "math_science",
    "manim": {"file": "engines/manim_scenes/example_scene.py", "scene": "ScriptScenes"}   # optional

The default ScriptScenes draws the script's scenes. Scenes may read `VF_SCRIPT` (path to the scenes +
timing JSON), `VF_DURATION` (seconds) and `VF_TITLE` from the environment.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from common import ROOT, media_duration, read_json
from engines import DIMENSIONS, mux_audio


def render(script: dict[str, Any], run_dir: Path, out_mp4: Path, aspect: str) -> Path:
    cfg = script.get("manim") or {}
    scene_file = ROOT / cfg.get("file", "engines/manim_scenes/example_scene.py")
    scene = cfg.get("scene", "ScriptScenes")
    w, h = DIMENSIONS[aspect]
    timing = read_json(run_dir / "timing.json")
    media = run_dir / "manim"
    scenes_json = run_dir / "manim_script.json"
    scenes_json.write_text(json.dumps({"scenes": script.get("scenes", []), "timing": timing}), encoding="utf-8")
    env = {**os.environ, "VF_DURATION": str(timing["total_duration_sec"]), "VF_TITLE": script.get("title", ""),
           "VF_SCRIPT": str(scenes_json)}  # fmt: skip
    subprocess.run(
        [sys.executable, "-m", "manim", "render", "-r", f"{w},{h}", "--fps", "30", "--format", "mp4",
         "--media_dir", str(media), "-o", "scene.mp4", str(scene_file), scene],
        check=True, env=env, cwd=ROOT,
    )  # fmt: skip
    video = next(media.rglob("scene.mp4"))
    audio = run_dir / "mixed_master.wav"
    return mux_audio(video, audio, out_mp4, media_duration(audio), captions=None if script.get("caption_style") == "none" else run_dir / "captions.json", aspect=aspect)
