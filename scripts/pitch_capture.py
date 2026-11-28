"""Build the 16:9 pitch video's media and project, so the render is reproducible. Test server only (not 8765).
    python scripts/pitch_capture.py media   [--url http://127.0.0.1:8791]   screenshots + clips + synthesized music bed
    python scripts/pitch_capture.py project [--url ...]                      write the project through the app, then PUT visuals
Narration lives in docs/PITCH_SCRIPT.md (generated from SCENES below). Everything written is the project's own work:
screenshots of this app, clips of its own renders, and an ffmpeg-synthesized bed (no third-party audio).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
SLUG = "videofactory-pitch-yt"
PROJ = ROOT / "projects" / SLUG
MEDIA = PROJ / "assets" / "media"
BED = PROJ / "uploads" / "music" / "own-bed.wav"
CLIPS = {  # name -> (source render, start second)
    "clip-puppet-a": ("output/videofactory-pitch/videofactory-pitch.mp4", 6),
    "clip-puppet-b": ("output/videofactory-pitch/videofactory-pitch.mp4", 30),
    "clip-puppet-c": ("output/videofactory-pitch/videofactory-pitch.mp4", 48),
    "clip-payoff-a": ("output/payoff-matrix-101-mapping-choices-2/payoff-matrix-101-mapping-choices-2.mp4", 4),
    "clip-payoff-b": ("output/payoff-matrix-101-mapping-choices-2/payoff-matrix-101-mapping-choices-2.mp4", 16),
}
CREDITS_A = ["Remotion", "FFmpeg", "Edge-TTS", "faster-whisper", "Manim", "handanim", "Explainroo", "OpenMontage"]
CREDITS_B = ["Lemo-Opuscar by Lemomo (LemoLab)", "PySceneDetect", "yt-dlp", "Playwright", "FastAPI", "React", "Kokoro", "Full list: CREDITS.md"]


def d(kind: str, heading: str, items: list[str], icon: str = "sparkles") -> dict:
    return {"type": kind, "heading": heading, "icon": icon, "items": items}


# (narration, shot file stem or drawn visual). A missing shot file falls back to `alt`, a drawn visual.
SCENES: list[tuple[str, str | dict, dict | None]] = [
    ("This trailer was written, voiced, cut and rendered by the app you are about to see.", "clip-puppet-a", None),
    ("Meet VideoFactory: one haunted studio that turns an idea into a finished video.",
     d("flow", "One studio", ["idea", "script", "voice", "render"], "factory"), None),
    ("Create starts with a topic. Type an idea, or paste your own script.", "shot-create",
     d("diagram", "Create", ["topic", "or your script"], "pencil")),
    ("Pick a look from the style picker, from clean explainers to woodcut and newsreel.", "shot-style",
     d("diagram", "Style picker", ["explainer", "woodcut", "newsreel"], "film")),
    ("Found a video you love? Paste its link, and the SÃ©ance learns its style.", "shot-seance",
     d("flow", "The SÃ©ance", ["paste a link", "analyze", "learn"], "eye")),
    ("It reads pacing, captions and structure into a Style Blueprint you can reuse.",
     d("diagram", "Style Blueprint", ["pacing", "captions", "structure", "reuse"], "book-open"), None),
    ("Batch turns a spreadsheet into videos, and checks every row before anything renders.", "shot-batch",
     d("flow", "Batch", ["spreadsheet", "check rows", "render"], "package")),
    ("The Schedule is the Witching Hour: pre-flight checks, then staggered uploads.", "shot-schedule",
     d("timeline", "Witching Hour", ["pre-flight", "stagger", "upload"], "clock")),
    ("Everything lands in Dracula's Vault, with a phone preview, quality frames and metadata.", "shot-library",
     d("diagram", "Dracula's Vault", ["phone preview", "QA frames", "metadata"], "camera")),
    ("The Grimoire plans whole series, with a bible, a concept map and continuity between episodes.", "shot-series",
     d("diagram", "The Grimoire", ["bible", "concept map", "planner", "continuity"], "book-open")),
    ("Episode two remembers episode one, so your whole channel stays coherent.",
     d("timeline", "Series memory", ["Ep 1", "Ep 2", "Ep 3"], "book-open"), None),
    ("Bring your own clips, photos and music to the Stitching Room.", "shot-edit",
     d("cutout", "Stitching Room", [], "package")),
    ("A match board pairs each file with a line, and the surgeon's notes explain every cut.",
     d("diagram", "Match board", ["match", "flag", "cut"], "film"), None),
    ("Nothing changes until you approve it, and every approval comes with an Undo.",
     d("flow", "You decide", ["suggest", "approve", "undo"], "clock"), None),
    ("Missing a shot? The Boneyard searches public archives and shows each licence badge.", "shot-assets",
     d("timeline", "Boneyard", ["NASA", "Smithsonian", "Wikimedia", "Openverse"], "globe")),
    ("Flip the commercial-safe switch, and the credits are written for you.",
     d("diagram", "Licence gate", ["badge", "commercial-safe", "auto credits"], "globe"), None),
    ("Before rendering, the Ghost Critic forecasts where viewers will drop off.", "shot-ghost",
     d("diagram", "Ghost Critic", ["forecast", "cold spots"], "eye")),
    ("One click fixes a cold spot, and an exact undo puts the file back.",
     d("flow", "Cold Spot", ["find", "fix", "undo"], "eye"), None),
    ("Nine engines sit behind one button, from Remotion and Manim to hand-drawn whiteboards.", "shot-engines",
     d("diagram", "Nine engines", ["Remotion", "Manim", "handanim", "Explainroo"], "factory")),
    ("Twelve lemo styles add woodcut, newsreel, pixel RPG and shadow puppet looks.", "clip-puppet-b", None),
    ("Lemo-Opuscar by Lemomo, LemoLab, is credited on every one of them.",
     d("diagram", "Credit", ["Lemo-Opuscar by Lemomo (LemoLab)"], "sparkles"), None),
    ("These clips are real app renders, each made in a different style.", "clip-payoff-a", None),
    ("The Laboratory's How it's made panel shows which engine and steps made each video.", "shot-lab",
     d("flow", "How it's made", ["engine", "steps", "files"], "factory")),
    ("Publishing reaches YouTube, Instagram and TikTok, and defaults to unlisted so nothing goes live by accident.",
     "shot-publish", d("diagram", "Publish", ["unlisted by default", "you press go"], "camera")),
    ("The Halloween interface has bats, lightning and ghosts, but safety comes first.", "shot-haunt",
     d("diagram", "Haunted UI", ["bats", "lightning", "ghosts"], "sparkles")),
    ("Flashes are rate-limited, a calm switch turns everything off, and jump scares stay off by default.",
     d("flow", "Safety switches", ["flash limit", "calm switch", "reduced motion", "scares off"], "clock"), None),
    ("VideoFactory was built with Kiro: specs wrote the plan, and steering set the rules.",
     d("diagram", "Built with Kiro", ["specs", "steering", "hooks", "MCP"], "sparkles"), None),
    ("Hooks guard secrets and run tests, and property-based tests hunt the edge cases.",
     d("flow", "Kiro workflow", ["hooks", "property tests", "review loops"], "sparkles"), None),
    ("We stand on open source: Remotion, FFmpeg, Edge-TTS, Manim, handanim and many more.",
     d("diagram", "Credits", CREDITS_A, "heart"), None),
    ("Every project is listed in CREDITS.md. VideoFactory: stitch your next video tonight.",
     d("diagram", "Credits", CREDITS_B, "heart"), None),
]


def token(url: str) -> str:
    html = urllib.request.urlopen(url + "/").read().decode()
    m = re.search(r'VF_TOKEN\s*=\s*"([^"]+)"', html)
    if not m:
        raise SystemExit("no session token on /")
    return m.group(1)


def api(url: str, tok: str, method: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(
        url + path, method=method, data=None if body is None else json.dumps(body).encode(),
        headers={"X-VF-Token": tok, "Content-Type": "application/json", "Origin": url},
    )
    return json.loads(urllib.request.urlopen(req, timeout=60).read() or b"{}")


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-v", "error", *args], check=True)


def capture(url: str) -> None:
    from playwright.sync_api import Error as PwError
    from playwright.sync_api import sync_playwright
    from ui_audit import browser_path

    shots = {  # name -> (route, action run before the screenshot)
        "shot-create": ("create", lambda p: p.locator("textarea").first.fill("Why do cats purr?")),
        "shot-style": ("create", lambda p: p.get_by_text(re.compile("lemo", re.I)).first.scroll_into_view_if_needed()),
        "shot-seance": ("create", lambda p: p.get_by_text(re.compile("seance|sÃ©ance", re.I)).first.scroll_into_view_if_needed()),
        "shot-batch": ("batch", lambda p: None),
        "shot-schedule": ("schedule", lambda p: None),
        "shot-library": ("library", lambda p: None),
        "shot-series": ("series", lambda p: None),
        "shot-edit": ("edit", lambda p: None),
        "shot-assets": ("assets", lambda p: None),
        "shot-ghost": ("library", lambda p: p.get_by_text(re.compile("ghost critic|cold spot", re.I)).first.scroll_into_view_if_needed()),
        "shot-engines": ("create", lambda p: p.get_by_role("button", name=re.compile("engines", re.I)).first.click()),
        "shot-lab": ("render", lambda p: p.get_by_text(re.compile("how it.s made", re.I)).first.scroll_into_view_if_needed()),
        "shot-publish": ("library", lambda p: p.get_by_text(re.compile("publish", re.I)).first.scroll_into_view_if_needed()),
        "shot-haunt": ("settings", lambda p: p.get_by_text(re.compile("haunted effects", re.I)).first.scroll_into_view_if_needed()),
    }
    MEDIA.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except PwError:
            browser = p.chromium.launch(executable_path=browser_path())
        page = browser.new_context(viewport={"width": 1920, "height": 1080}).new_page()
        page.goto(f"{url}/#/create", wait_until="networkidle")
        page.evaluate("localStorage.setItem('vf-onboarded','1')")
        for name, (route, act) in shots.items():
            try:
                page.goto(f"{url}/#/{route}", wait_until="networkidle")
                page.reload(wait_until="networkidle")
                page.wait_for_selector("main#main", timeout=8000)
                page.wait_for_timeout(1200)
                act(page)
                page.wait_for_timeout(900)
                page.screenshot(path=str(MEDIA / f"{name}.png"))
                page.keyboard.press("Escape")
            except PwError as e:  # a missing shot falls back to a drawn visual in SCENES
                print(f"skipped {name}: {str(e).splitlines()[0][:90]}")
        browser.close()


def clips_and_bed() -> None:
    MEDIA.mkdir(parents=True, exist_ok=True)
    for name, (src, start) in CLIPS.items():
        if not (ROOT / src).exists():
            print(f"skipped {name}: {src} missing")
            continue
        ffmpeg("-ss", str(start), "-t", "4.5", "-i", str(ROOT / src), "-an", "-r", "30", "-pix_fmt", "yuv420p",
               "-vf", "scale=-2:1080,pad=1920:1080:(ow-iw)/2:0:black,setsar=1", "-c:v", "libx264", "-preset", "veryfast",
               str(MEDIA / f"{name}.mp4"))
    BED.parent.mkdir(parents=True, exist_ok=True)
    # three low sine chord tones with a slow pulse; pure synthesis, so the licence is ours
    ffmpeg("-f", "lavfi", "-i", "sine=f=110:d=180", "-f", "lavfi", "-i", "sine=f=164.81:d=180",
           "-f", "lavfi", "-i", "sine=f=261.63:d=180", "-filter_complex",
           "[0][1][2]amix=inputs=3:normalize=0,tremolo=f=1.5:d=0.4,volume=0.6,afade=t=in:d=2,afade=t=out:st=176:d=4",
           "-ar", "44100", str(BED))


def build_project(url: str) -> None:
    from common.assets import make_record

    tok = token(url)
    narration = "\n\n".join(n for n, _, _ in SCENES)
    job = api(url, tok, "POST", "/api/projects/write", {
        "mode": "script", "script": narration, "title": "VideoFactory: the whole studio in under three minutes",
        "slug": SLUG, "style": "news_breakdown", "aspect": "16:9", "mood": "dramatic",
        "voice": "en-US-AndrewNeural", "grounding": False, "overwrite": True})
    print("write job", job["id"])
    while (j := next(x for x in api(url, tok, "GET", "/api/jobs") if x["id"] == job["id"]))["status"] in ("queued", "running"):
        time.sleep(3)
    if j["status"] != "done":
        raise SystemExit(f"write job {j['status']}")
    script = api(url, tok, "GET", f"/api/projects/{SLUG}")
    assert len(script["scenes"]) == len(SCENES), (len(script["scenes"]), len(SCENES))
    kb = ["in", "out", "left", "right"]
    records = []
    for i, (scene, (_, shot, alt)) in enumerate(zip(script["scenes"], SCENES, strict=True)):
        if isinstance(shot, str):
            f = next((MEDIA / f"{shot}{e}" for e in (".mp4", ".png") if (MEDIA / f"{shot}{e}").exists()), None)
        else:
            f = None
        if f is not None:
            vid = f.suffix == ".mp4"
            scene["visual"] = {"type": "video", "trim_start": 0} if vid else {"type": "image", "ken_burns": kb[i % 4]}
            scene["visual"]["src"] = f"assets/{SLUG}/media/{f.name}"
            records.append(make_record(id=f"{SLUG}-{f.stem}", kind="video" if vid else "image", origin="upload",
                                       source="upload", title=f.stem, author="VideoFactory", license_code="user-owned"))
        else:
            scene["visual"] = shot if isinstance(shot, dict) else alt
    script["music"] = {"file": f"projects/{SLUG}/uploads/music/own-bed.wav", "volume": 0.18}
    records.append(make_record(id=f"{SLUG}-own-bed", kind="audio", origin="upload", source="upload",
                               title="own-bed", author="VideoFactory", license_code="user-owned"))
    script["assets"] = records
    api(url, tok, "PUT", f"/api/projects/{SLUG}", script)
    print(f"project saved; next: GET /api/coldspots/{SLUG}, then POST /api/projects/{SLUG}/render")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["media", "project"])
    ap.add_argument("--url", default="http://127.0.0.1:8791")
    a = ap.parse_args()
    if ":8765" in a.url:
        print("refusing port 8765")
        return 2
    if a.what == "media":
        capture(a.url)
        clips_and_bed()
    else:
        build_project(a.url)
    return 0


if __name__ == "__main__":
    sys.exit(main())

