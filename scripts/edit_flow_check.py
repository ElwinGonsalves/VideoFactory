"""Browser test of the Stitching Room's main flow, once with the Halloween effects on and once with them off
(vf-calm=1): start an edit -> upload photos and a clip -> script -> Plan it (no LLM) -> approve one drop ->
Stitch it -> Render the Short -> the project shows up rendered.

    .venv\\Scripts\\python.exe scripts\\edit_flow_check.py --url http://127.0.0.1:8781 [--no-render] [--only calm]

Run it against a test server (never 8765). Fixtures are generated in ui/logs/edit_flow/. Exit code 1 on any
failed step, page error or console error.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from playwright.sync_api import Error as PwError  # noqa: E402
from playwright.sync_api import Page, sync_playwright  # noqa: E402
from ui_audit import browser_path  # noqa: E402

from common import which  # noqa: E402

OUT = ROOT / "ui" / "logs" / "edit_flow"
SCRIPT = (
    "Two suspects sit in separate rooms at the police station.\n\n"
    "Each one can stay silent or betray the other suspect.\n\n"
    "If both betray, both of them serve five long years."
)


def fixtures() -> list[Path]:
    from PIL import Image, ImageDraw

    OUT.mkdir(parents=True, exist_ok=True)
    files = []
    for name, size in (("police station.png", (1080, 1920)), ("tiny photo.png", (400, 300))):
        im = Image.new("RGB", size, "#2b4a6f")
        d = ImageDraw.Draw(im)
        for k in range(0, size[0], 50):
            d.line([(k, 0), (k, size[1])], fill="#e0d8c8", width=5)
        im.save(OUT / name)
        files.append(OUT / name)
    clip = OUT / "suspects betray.mp4"
    if not clip.exists():
        subprocess.run([which("ffmpeg"), "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30:duration=4",
                        "-pix_fmt", "yuv420p", "-c:v", "libx264", str(clip)], check=True)  # fmt: skip
    files.append(clip)
    return files


def api(page: Page, path: str) -> object:
    return page.evaluate("p => fetch(p, {headers: {'X-VF-Token': window.VF_TOKEN}}).then(r => r.json())", path)


def wait_job(page: Page, title: str, timeout_s: int) -> str:
    end = time.time() + timeout_s
    while time.time() < end:
        jobs = api(page, "/api/jobs")
        job = next((j for j in jobs if j["title"] == title), None)  # type: ignore[union-attr]
        if job and job["status"] in ("done", "failed", "cancelled"):
            return job["status"]
        page.wait_for_timeout(2000)
    return "timeout"


def flow(page: Page, url: str, calm: bool, render: bool, log: list[str]) -> list[str]:
    bad: list[str] = []
    mode = "effects off" if calm else "effects on"
    page.goto(f"{url}/#/edit", wait_until="load", timeout=60000)
    page.evaluate(
        "calm => { localStorage.setItem('vf-onboarded', '1');"
        " calm ? localStorage.setItem('vf-calm', '1') : localStorage.removeItem('vf-calm'); }",
        calm,
    )
    page.reload(wait_until="load", timeout=60000)
    main = page.locator("main#main")
    main.get_by_text("Stitch your own footage", exact=True).wait_for(timeout=8000)
    fog = page.locator(".fog").count()  # the lab-floor fog is drawn only while the effects are on
    if bool(fog) == calm:
        bad.append(f"[{mode}] fog layers: {fog} (the effects switch is not respected)")
    title = f"Edit flow {'calm' if calm else 'haunted'} {int(time.time())}"
    main.get_by_label("New edit").fill(title)
    main.get_by_role("button", name="Start an edit").click()
    main.get_by_text("1 · Bring the parts").wait_for(timeout=60000)  # /api/options checks the engines first
    slug = page.evaluate("new URLSearchParams(location.hash.split('?')[1] || '').get('project')")
    log.append(f"[{mode}] project {slug}")
    main.get_by_text("I own these files or have the right to use them").click()
    main.locator("input[type=file]").set_input_files([str(p) for p in fixtures()])
    main.get_by_role("list", name="Your files").locator("> li").nth(2).wait_for(timeout=60000)
    main.get_by_label("Script", exact=True).fill(SCRIPT)
    main.get_by_label("Script", exact=True).blur()
    main.get_by_text("Plan without the language model").click()
    page.wait_for_timeout(800)
    main.get_by_role("button", name="Plan it").click()
    if wait_job(page, f"plan edit: {title[:50]}", 240) != "done":
        return [*bad, f"[{mode}] the plan job did not finish"]
    approve = main.get_by_role("button", name="Approve: Drop it tiny photo")
    approve.wait_for(timeout=15000)
    approve.click()
    main.get_by_text("Approved").first.wait_for(timeout=10000)
    plan = api(page, f"/api/edit/{slug}")
    tiny = next(a for a in plan["assets"] if a["title"] == "tiny photo")  # type: ignore[index]
    if not tiny["excluded"]:
        bad.append(f"[{mode}] the approved drop did not exclude the photo")
    log.append(
        f"[{mode}] planned: {sum(1 for m in plan['matches'] if m['asset'])}/{len(plan['matches'])} lines use uploads"
    )  # type: ignore[index]
    main.get_by_role("button", name="Stitch it").click()
    if wait_job(page, f"stitch {slug}", 420) != "done":
        return [*bad, f"[{mode}] the stitch job did not finish"]
    page.wait_for_timeout(1500)
    if not render:
        main.get_by_role("button", name="Render the Short").wait_for(timeout=15000)
        return bad
    main.get_by_role("button", name="Render the Short").click()
    if wait_job(page, f"render {slug}", 1500) != "done":  # a 17 s Short took ~17 min here at concurrency 2
        return [*bad, f"[{mode}] the render job did not finish"]
    rows = api(page, "/api/projects")
    row = next((r for r in rows if r["slug"] == slug), None)  # type: ignore[union-attr]
    if not row or not row["rendered"]:
        bad.append(f"[{mode}] {slug} is not rendered")
    else:
        log.append(f"[{mode}] rendered {slug}")
    page.screenshot(path=str(OUT / f"edit_{'calm' if calm else 'haunted'}.png"), full_page=True)
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8781")
    ap.add_argument("--no-render", action="store_true", help="Stop after Stitch it")
    ap.add_argument("--only", choices=["calm", "haunted"])
    a = ap.parse_args()
    if ":8765" in a.url:
        print("refusing port 8765 (the owner's server)")
        return 2
    bad: list[str] = []
    log: list[str] = []
    errors: list[str] = []
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except PwError:
            browser = p.chromium.launch(executable_path=browser_path())
        try:
            for calm in (False, True):
                if a.only and a.only != ("calm" if calm else "haunted"):
                    continue
                ctx = browser.new_context(viewport={"width": 1280, "height": 900})
                page = ctx.new_page()
                page.on("pageerror", lambda e: errors.append(f"pageerror: {str(e)[:200]}"))
                page.on("console", lambda m: errors.append(f"console: {m.text[:200]}") if m.type == "error" else None)
                try:
                    bad += flow(page, a.url, calm, not a.no_render, log)
                except PwError as exc:
                    bad.append(f"[{'effects off' if calm else 'effects on'}] {str(exc).splitlines()[0][:160]}")
                    print(bad[-1], flush=True)
                    with contextlib.suppress(PwError):  # best effort: a busy page can time the screenshot out too
                        page.screenshot(path=str(OUT / f"edit_fail_{'calm' if calm else 'haunted'}.png"), timeout=10000)
                finally:
                    ctx.close()
        finally:
            browser.close()
    for line in log:
        print(line)
    for e in dict.fromkeys(errors):
        print(e)
    for b in bad:
        print("FAIL", b)
    (OUT / "report.json").write_text(json.dumps({"log": log, "errors": errors, "bad": bad}, indent=1), encoding="utf-8")
    print("PASS" if not bad and not errors else "FAILED")
    return 1 if bad or errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
