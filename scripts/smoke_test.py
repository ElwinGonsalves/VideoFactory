"""End-to-end smoke test: a real ~5 second 9:16 render.

Edge-TTS -> faster-whisper word captions -> ducked music (-14 LUFS) -> Remotion ConceptExplainer
-> ffprobe validation (H.264 yuv420p + AAC, 1080x1920, duration matches audio).
It also measures the ducking: music under speech must be quieter than the same music undocked.

Usage: python scripts/smoke_test.py [--keep]
Output: output/smoke_test/smoke_test.mp4 (+ projects/_smoke/qa/*.png stills)
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from audio_pipeline.mix_music_and_sfx import (  # noqa: E402
    MUSIC_LIBRARY,
    TAIL_SEC,
    build_filter,
    measure_lufs,
    music_gain,
)
from common import ASSETS, media_duration, paths, read_json, run, which, write_json  # noqa: E402
from make_video import produce  # noqa: E402

PROJECT = ROOT / "projects" / "_smoke"
SCRIPT = {
    "title": "Smoke test",
    "slug": "smoke_test",
    "description": "video-factory end-to-end smoke test",
    "style": "concept_explainer",
    "aspect_ratio": "9:16",
    "music_mood": "upbeat",
    "voice": {"engine": "edge-tts", "voice": "en-US-AndrewNeural", "rate": "+0%"},
    "scenes": [
        {
            "narration": "This is a quick test.",
            "visual": {"type": "headline", "heading": "Smoke test", "text": "video-factory"},
        },
        {"narration": "Voice, music, and captions.", "visual": {"type": "stat", "value": "5s", "label": "end to end"}},
    ],
}


def mean_volume(narration: Path, music: Path, label: str) -> float:
    """Mean dB of one internal label of the mix graph over the narration span."""
    speech = media_duration(narration)
    volume = round(0.22 * music_gain(music), 5)
    split, music_base, sidechain, _amix = build_filter(speech + TAIL_SEC, [], volume).split(";")
    if label == "[music_ducked]":
        graph = [split, music_base, sidechain, "[vo]anullsink"]
    else:
        graph = [split, music_base, "[vo]anullsink", "[vo_sc]anullsink"]
    graph.append(f"{label}atrim=0:{speech:.3f},volumedetect[o]")
    res = run([which("ffmpeg"), "-hide_banner", "-i", str(narration), "-stream_loop", "-1", "-i", str(music),
               "-filter_complex", ";".join(graph), "-map", "[o]", "-f", "null", "-"])  # fmt: skip
    m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", res.stderr)
    if not m:
        raise RuntimeError("volumedetect produced no reading")
    return float(m.group(1))


EDITOR_SLUG = "_lab-editor"
EDITOR_LINES = [
    "Two suspects sit in separate rooms at the police station.",
    "Each one can stay silent or betray the other suspect.",
    "If both stay silent, both get one short year in prison.",
    "If one betrays, the traitor walks free and the other gets ten years.",
    "If both betray, both of them serve five long years.",
    "So the rational choice leaves both players worse off together.",
]


def _editor_fixture(work: Path) -> list[tuple[str, Path, str | None]]:
    """3 photos (one tiny), a 4 s clip, a 20 s music bed with a clear 120 BPM pulse: all generated here."""
    import numpy as np
    import soundfile as sf
    from PIL import Image, ImageDraw

    work.mkdir(parents=True, exist_ok=True)
    out: list[tuple[str, Path, str | None]] = []
    for n, (name, size, colour) in enumerate((("police station rooms", (1080, 1920), "#2b4a6f"),
                                              ("prison year silent", (1920, 1080), "#5a3d2b"),
                                              ("tiny thumbnail", (400, 300), "#3d5a2b"))):  # fmt: skip
        im = Image.new("RGB", size, colour)
        d = ImageDraw.Draw(im)
        for k in range(0, size[0], 60 + 40 * n):
            d.line([(k, 0), (k, size[1])], fill="#d8d0c0", width=6)
        x0, y0 = (0.55, 0.25) if n != 1 else (0.1, 0.6)
        d.ellipse([size[0] * x0, size[1] * y0, size[0] * (x0 + 0.25), size[1] * (y0 + 0.2)], fill="#f0c040")
        p = work / f"{name}.png"
        im.save(p)
        out.append((p.name, p, None))
    clip = work / "traitor walks free.mp4"
    run([which("ffmpeg"), "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30:duration=4",
         "-pix_fmt", "yuv420p", "-c:v", "libx264", str(clip)])  # fmt: skip
    out.append((clip.name, clip, None))
    sr = 44_100
    t = np.arange(sr * 20) / sr
    bed = 0.08 * np.sin(2 * np.pi * 110 * t)
    for k in range(40):
        i = int((0.2 + k * 0.5) * sr)
        bed[i : i + 2000] += 0.5 * np.hanning(2000) * np.sin(np.arange(2000) * 0.3)
    song = work / "my beat.wav"
    sf.write(str(song), bed.astype(np.float32), sr)
    out.append((song.name, song, "music"))
    return out


def editor_smoke(with_vault: bool) -> int:
    """Upload -> plan (--no-llm) -> approve a drop -> Stitch -> render; checks length, clip scene, mix and credits."""
    from editor import build, plan, project, uploads

    t0 = time.time()
    failures: list[str] = []
    slug, target = EDITOR_SLUG, 30
    project.project_dir(slug).mkdir(parents=True, exist_ok=True)
    p = project.new_plan(slug, "Prisoner's dilemma from my own footage")
    p.update(script_text="\n\n".join(EDITOR_LINES), lines=EDITOR_LINES, target_sec=target)
    for name, path, role in _editor_fixture(project.project_dir(slug) / "fixture"):
        with path.open("rb") as fh:
            uploads.save_stream(p, fh, name, role_hint=role)
    clip = next(a for a in p["assets"] if a["kind"] == "video")
    p["pins"] = {clip["id"]: 3}  # the pinned clip must land on line 4
    project.save(slug, p)
    p = plan.run_plan(slug, use_llm=False, transcribe=False)
    tiny = next((r for r in p["recommendations"] if r["code"] == "low_res"), None)
    if not tiny:
        failures.append("the 400x300 photo got no low_res recommendation")
    else:
        p = project.save(slug, plan.apply_decisions(p, [{"id": tiny["id"], "status": "approved"}]))
    if with_vault:
        try:
            import vault

            found = vault.search("prison", kinds=("image",), limit=4)["results"]
            if found:
                got = dict(vault.fetch(found[0], project.project_dir(slug) / "uploads" / "vault"))
                got["stored"] = project.rel(project.project_dir(slug) / "uploads" / "vault" / got["file"])
                empty = next(m["line"] for m in p["matches"] if not m["asset"])
                p = project.save(slug, plan.pin_vault(p, empty, got))
                print(f"vault     : line {empty + 1} <- {got['source']} {got['title'][:50]} ({got['license_code']})")
            else:
                print("vault     : no results (sources offline?); skipped")
        except Exception as exc:  # noqa: BLE001 - the vault is optional in this smoke test
            print(f"vault     : skipped ({str(exc)[:120]})")
    script = build.build(slug, force=True)
    result = produce(project.project_dir(slug), use_llm=False)
    report = result["report"]
    if report["duration_sec"] > target:
        failures.append(f"video {report['duration_sec']} s is over the {target} s target")
    types = [s["visual"]["type"] for s in script["scenes"]]
    if script["scenes"][3]["visual"]["type"] != "video" or script["scenes"][3].get("asset") != clip["id"]:
        failures.append("the clip pinned to line 4 is not a clip scene on line 4")
    if not any(not s.get("asset") and s.get("narration") for s in script["scenes"]):
        failures.append("no generated visual for a line without an asset")
    if "h264" not in report["video"] or "yuv420p" not in report["video"] or "aac" not in report["audio"]:
        failures.append(f"unexpected streams: {report['video']} | {report['audio']}")
    run_dir = project.project_dir(slug) / "assets"
    song = ROOT / script["music"]["file"]
    base = mean_volume(run_dir / "narration.wav", song, "[music_base]")
    ducked = mean_volume(run_dir / "narration.wav", song, "[music_ducked]")
    res = run([which("ffmpeg"), "-hide_banner", "-i", str(run_dir / "narration.wav"), "-af", "volumedetect",
               "-f", "null", "-"])  # fmt: skip
    m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", res.stderr)
    voice = float(m.group(1)) if m else -99.0
    if voice - ducked < 10:
        failures.append(f"music only {voice - ducked:.1f} dB under the voice (needs 10)")
    meta = read_json(paths.meta_path(slug))
    vault_recs = [a for a in script.get("assets", []) if a.get("origin") == "vault" and a.get("credit")]
    if vault_recs and vault_recs[0]["credit"] not in meta["description"]:
        failures.append("the vault asset's credit is missing from the description")
    plan_after = project.load(slug)
    print("\n=== editor smoke test ===")
    print(f"file      : {report['file']}")
    print(f"video     : {report['video']} | {report['audio']}")
    print(f"duration  : {report['duration_sec']} s (target {target} s)")
    print(f"scenes    : {', '.join(types)}")
    print(f"mix       : voice {voice:.1f} dB, music {base:.1f} -> {ducked:.1f} dB under speech")
    print(f"beats     : {plan_after['fit'].get('beat_snapped', 0)} cut(s) on the beat")
    print(f"time      : {time.time() - t0:.0f}s")
    if failures:
        print("\nFAILED:\n  - " + "\n  - ".join(failures))
        return 1
    print(f"\nPASSED -> {paths.video_path(slug)}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--keep", action="store_true", help="Keep projects/_smoke after the run")
    p.add_argument("--editor", action="store_true", help="Run the own-assets editor end to end instead")
    p.add_argument("--no-vault", action="store_true", help="With --editor: skip the Boneyard search (offline)")
    a = p.parse_args()
    if a.editor:
        return editor_smoke(with_vault=not a.no_vault)
    t0 = time.time()
    if PROJECT.exists():
        shutil.rmtree(PROJECT)
    write_json(PROJECT / "script.json", SCRIPT)

    result = produce(PROJECT, use_llm=False)  # deterministic: no API key needed
    report = result["report"]
    run_dir = PROJECT / "assets"
    failures: list[str] = []

    timing = read_json(run_dir / "timing.json")
    captions = read_json(run_dir / "captions.json")
    expected = timing["total_duration_sec"] + TAIL_SEC
    if not (3.0 <= timing["total_duration_sec"] <= 8.0):
        failures.append(f"narration {timing['total_duration_sec']}s is not ~5s")
    if len(captions) < 5 or not all({"word", "start", "end"} <= c.keys() for c in captions):
        failures.append(f"captions.json looks wrong ({len(captions)} words)")
    if abs(report["duration_sec"] - expected) > 0.4:
        failures.append(f"video {report['duration_sec']}s vs audio clock {expected:.2f}s")
    if "1080x1920" not in report["video"]:
        failures.append(f"expected 1080x1920, got {report['video']}")

    lufs = measure_lufs(run_dir / "mixed_master.wav")
    if abs(lufs - (-14.0)) > 1.0:
        failures.append(f"mixed master {lufs} LUFS, expected -14 +/- 1")

    track = read_json(run_dir / "attribution.json")["music"]
    music = MUSIC_LIBRARY / track["file"]
    base = mean_volume(run_dir / "narration.wav", music, "[music_base]")
    ducked = mean_volume(run_dir / "narration.wav", music, "[music_ducked]")
    if ducked > base - 2.0:
        failures.append(f"ducking too weak: music {base:.1f} dB -> {ducked:.1f} dB under speech")

    qa_dir = PROJECT / "qa"
    stills = [qa_dir / f"{n}.png" for n in ("cover", "hook", "early", "mid", "outro")]
    if not all(p.exists() for p in stills):
        failures.append("missing QA stills (cover + hook/early/mid/outro)")
    qa_report = result.get("qa") or {}
    if not qa_report.get("ok"):
        issues = [f"{f['frame']}: {i}" for f in qa_report.get("frames", []) for i in f["issues"]]
        failures.append("visual QA failed: " + "; ".join(issues))
    thumb = paths.thumb_path("smoke_test")
    if not thumb.exists() or thumb.stat().st_size > 2_000_000:
        failures.append("thumbnail missing or over YouTube's 2 MB limit")
    sfx_used = read_json(run_dir / "attribution.json").get("sfx", [])
    if not sfx_used:
        failures.append("no sound effects were mixed")

    print("\n=== smoke test ===")
    print(f"file      : {report['file']}")
    print(f"video     : {report['video']}")
    print(f"audio     : {report['audio']}")
    print(f"duration  : {report['duration_sec']}s (audio clock {expected:.2f}s)")
    print(f"captions  : {len(captions)} words, first: {captions[0]['word'] if captions else '-'}")
    print(f"loudness  : {lufs:.1f} LUFS")
    print(f"ducking   : music {base:.1f} dB -> {ducked:.1f} dB under speech ({base - ducked:.1f} dB)")
    print(f"music     : {track['file']}")
    print(f"visual QA : {'pass' if qa_report.get('ok') else 'FAIL'} ({len(stills)} frames incl. cover) in {qa_dir}")
    print(f"sfx       : {', '.join(sfx_used) or 'none'}")
    print(f"thumbnail : {thumb} ({thumb.stat().st_size // 1024 if thumb.exists() else 0} KB)")
    print(f"time      : {time.time() - t0:.0f}s")

    if not a.keep:
        shutil.rmtree(ASSETS / "smoke_test", ignore_errors=True)
    if failures:
        print("\nFAILED:\n  - " + "\n  - ".join(failures))
        return 1
    print(f"\nPASSED -> {paths.video_path('smoke_test')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
