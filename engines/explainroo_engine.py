"""explainroo engine: Rough.js hand-drawn explainers with 1,800 Lucide icons.

explainroo owns its own narration timing (it voices `script.md` with Kokoro and draws
`scenes.js` on cue words). We render with its music turned off, then lay our mood
music under its narration with the same sidechain ducking + -14 LUFS normalization.

script.json:
    "style": "explainroo",
    "explainroo": {"project": "projects/<slug>/explainroo"}   # holds video.json, script.md, scenes.js

If the folder has no video.json, it is created with `explainroo init`. script.md and scenes.js
are then rebuilt from script.json on every render (one `## s<i>` block and one function per scene).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from audio_pipeline.mix_music_and_sfx import MUSIC_LIBRARY, mix
from common import ROOT, media_duration, read_json, run, which
from engines import mux_audio

SIZES = {"9:16": "shorts", "16:9": "youtube", "1:1": "square"}
CLI = ROOT / "engines" / "explainroo" / "bin" / "explainroo.js"


def _cli(*args: str, cwd: Path) -> None:
    if not CLI.exists():
        raise FileNotFoundError("engines/explainroo missing. Run `python scripts/bootstrap.py`.")
    run([which("node"), str(CLI), *args], cwd=cwd)


def _items(v: dict[str, Any]) -> list[str]:
    items = v.get("items") or v.get("draw_cues") or []
    if not items and v.get("value") not in (None, ""):
        items = [f"{v.get('value')} {v.get('label', '')}".strip()]
    return [str(i)[:48] for i in items[:4]]


def build_files(script: dict[str, Any]) -> tuple[str, str]:
    """(script.md, scenes.js) for the script's scenes, replacing explainroo's starter placeholders."""
    title = str(script.get("title", "")).strip() or "Untitled"
    md = [f"# {title}"]
    js = ["export default {"]
    for i, scene in enumerate(script.get("scenes", [])):
        narration = str(scene.get("narration", "")).replace("{", "").replace("}", "").strip()
        md += [f"## s{i}", narration or "."]
        v = scene.get("visual") or {}
        heading = str(v.get("heading") or v.get("text") or (title if i == 0 else narration[:60]))[:70]
        js += [f"  s{i}(s) {{", "    const { top, h, w } = s.safe;", "    const u = Math.min(w, h) / 100;"]
        if i == 0:
            js.append(f"    s.title({json.dumps(heading)}, {{ y: top + h * (s.portrait ? 0.25 : 0.3), size: u * 10, at: -1 }});")
            y0 = 0.5
        else:
            js.append(f"    s.box({json.dumps(heading)}, {{ y: top + h * 0.18, size: u * 7, at: 0 }});")
            y0 = 0.4
        for k, item in enumerate(_items(v)):
            js.append(f"    s.text({json.dumps(item)}, {{ y: top + h * {y0 + k * 0.13:.2f}, size: u * 5, at: {0.6 + k * 0.8:.1f} }});")
        js.append("  },")
    js.append("};")
    return "\n".join(md) + "\n", "\n".join(js) + "\n"


def render(script: dict[str, Any], run_dir: Path, out_mp4: Path, aspect: str) -> Path:
    cfg = script.get("explainroo") or {}
    project = ROOT / cfg.get("project", str(run_dir.parent / "explainroo"))
    project.mkdir(parents=True, exist_ok=True)
    video_json = project / "video.json"
    if not video_json.exists():
        _cli("init", str(project), cwd=ROOT)
    conf = read_json(video_json)
    conf.update({"size": SIZES[aspect], "music": None, "title": script.get("title", conf.get("title", ""))})
    video_json.write_text(json.dumps({k: v for k, v in conf.items() if v is not None}, indent=2), encoding="utf-8")
    md, js = build_files(script)
    (project / "script.md").write_text(md, encoding="utf-8")
    (project / "scenes.js").write_text(js, encoding="utf-8")

    # 8 parallel workers (explainroo's default) each pipe frames into FFmpeg; on a 16 GB laptop
    # under load those FFmpeg processes die ("write EOF"). Two workers is reliable and still fast.
    args = ["render", str(project), "--workers", str(cfg.get("workers", 2)), "--quality", cfg.get("quality", "fast")]
    if not cfg.get("watermark", False):
        args.append("--no-watermark")
    _cli(*args, cwd=ROOT)
    rendered = max((project / "out").glob("*.mp4"), key=lambda p: p.stat().st_mtime)  # never build/ segments

    narration = run_dir / "explainroo_narration.wav"
    run([which("ffmpeg"), "-y", "-i", str(rendered), "-vn", "-ac", "1", "-ar", "48000", str(narration)])
    track = read_json(run_dir / "attribution.json")["music"]
    master = run_dir / "mixed_master.wav"
    mix(narration, MUSIC_LIBRARY / track["file"], master)
    return mux_audio(rendered, master, out_mp4, media_duration(master))
