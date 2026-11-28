"""Browser check of the Ghost Critic on the Operating Table, once with the Halloween effects on and once calm (vf-calm=1).
    python scripts/coldspot_check.py --url http://127.0.0.1:8784 [--out ui/logs/coldspot_check]
Each pass saves its own script (projects/coldspot-check-<pass>-<time>/, git-ignored) whose hook opens with
"In this video" and whose second scene shows 6 bullets, opens it on the Render page and checks: the panel, the
permanent "Not real viewer data" notice, the timeline with its frost (hatched + labelled when calm), the cold spot
count beside the Render lever. Then it applies "Cut the filler opening", checks the narration changed and the spot
is gone, presses Undo and checks the narration is back, and checks the Render lever is still enabled. Nothing is
rendered. It fails on any console error, page error or HTTP >= 400. Never point it at port 8765 (the owner's server).
"""

from __future__ import annotations

import argparse
import contextlib
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import Error as PwError
from playwright.sync_api import Page, expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.ui_audit import browser_path  # noqa: E402

HOOK = "In this video we will talk about why prices end in 99 and how that tricks your brain."
SCRIPT = {
    "title": "Why prices end in 99",
    "style": "concept_explainer",
    "aspect_ratio": "9:16",
    "cover_text": "Why 99 works",
    "scenes": [
        {"beat": "hook", "narration": HOOK, "visual": {"type": "counter", "value": "$9.99", "label": "feels cheaper"}},
        {"beat": "body", "narration": "Your brain reads the left digit first, so nine ninety nine feels like nine.",
         "visual": {"type": "bullets", "heading": "Left digit bias",
                    "items": ["read left to right", "first digit wins", "nine looks small", "rounding down",
                              "shops know it", "you buy more"]}},
        {"beat": "body", "narration": "Shops have priced this way for over a century, and the trick still works.",
         "visual": {"type": "timeline", "heading": "A century old", "items": ["1880s", "1950s", "today"]}},
        {"beat": "outro", "narration": "Next time you see ninety nine, read the whole price.",
         "visual": {"type": "sketch", "heading": "Read the whole price", "icon": "eye"}},
    ],
}  # fmt: skip


def run_pass(page: Page, url: str, calm: bool, out: Path) -> list[str]:
    problems: list[str] = []
    tag = "calm" if calm else "effects"
    slug = f"coldspot-check-{tag}-{int(time.time())}"
    page.goto(f"{url}/#/create", wait_until="load", timeout=60_000)
    page.evaluate(
        "calm => { localStorage.clear(); localStorage.setItem('vf-onboarded', '1');"
        " if (calm) localStorage.setItem('vf-calm', '1'); }",
        calm,
    )
    saved = page.evaluate(
        "([slug, body]) => fetch(`/api/projects/${slug}`, {method: 'PUT', body: JSON.stringify(body),"
        " headers: {'X-VF-Token': window.VF_TOKEN, 'Content-Type': 'application/json'}}).then(r => r.status)",
        [slug, SCRIPT],
    )
    if saved != 200:
        return [f"{tag}: saving the fixture script answered {saved}"]
    page.goto(f"{url}/#/render?project={slug}", wait_until="load", timeout=60_000)
    page.reload(wait_until="load", timeout=60_000)
    critic = page.get_by_test_id("ghost-critic")
    expect(critic.get_by_role("heading", name="Ghost Critic")).to_be_visible()
    expect(critic.get_by_text("Not real viewer data")).to_be_visible()
    expect(critic.get_by_role("group", name=re.compile("^Timeline: 4 scenes"))).to_be_visible()
    spots = critic.get_by_role("list", name="Cold spots").get_by_role("listitem")
    expect(spots.first).to_be_visible()
    want, other = (".frost-calm", ".frost-fx") if calm else (".frost-fx", ".frost-calm")
    if critic.locator(want).count() == 0 or critic.locator(other).count() != 0:
        problems.append(f"{tag}: expected {want} frost only, found {want}={critic.locator(want).count()} "
                        f"{other}={critic.locator(other).count()}")  # fmt: skip
    if calm and critic.locator(".frost-shimmer, .ghost-shiver").count():
        problems.append(f"{tag}: frost or ghost animates while calm")
    expect(page.get_by_role("button", name=re.compile(r"cold spots?: show the Ghost Critic"))).to_be_visible()
    expect(critic.get_by_text("Slow hook · scene 1")).to_be_visible()
    expect(critic.get_by_text("Too much text · scene 2")).to_be_visible()
    page.screenshot(path=str(out / f"critic_{tag}.png"), full_page=True)
    narration = page.get_by_label("Scene 1 narration")
    expect(narration).to_have_value(HOOK)
    # one fix: drop the filler opening, which changes the narration
    critic.get_by_role("button", name=re.compile(r"^Cut the filler opening \(scene 1, changes narration\)")).click()
    expect(narration).to_have_value("Why prices end in 99 and how that tricks your brain.")
    expect(critic.get_by_text("Slow hook · scene 1")).to_have_count(0)
    page.screenshot(path=str(out / f"fixed_{tag}.png"), full_page=True)
    # undo restores the script, and the spot comes back
    critic.get_by_role("button", name="Undo last fix").click()
    expect(narration).to_have_value(HOOK)
    expect(critic.get_by_text("Slow hook · scene 1")).to_be_visible()
    expect(critic.get_by_role("button", name="Undo last fix")).to_have_count(0)
    expect(page.get_by_role("button", name="Pull the lever: Render")).to_be_enabled()
    expect(critic.get_by_text("Not real viewer data")).to_be_visible()
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8784")
    ap.add_argument("--out", default="ui/logs/coldspot_check")
    a = ap.parse_args()
    if ":8765" in a.url:
        print("refusing to run against port 8765 (the owner's server)")
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except PwError:
            browser = p.chromium.launch(executable_path=browser_path())
        try:
            for calm in (False, True):
                ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                page = ctx.new_page()
                page.set_default_timeout(15_000)
                errors: list[str] = []
                page.on("console", lambda m, e=errors: e.append(m.text[:200]) if m.type == "error" else None)
                page.on("pageerror", lambda exc, e=errors: e.append(f"pageerror: {str(exc)[:200]}"))
                page.on(
                    "response",
                    lambda r, e=errors: e.append(f"HTTP {r.status} {r.url[:120]}") if r.status >= 400 else None,
                )
                tag = "calm" if calm else "effects"
                try:
                    problems += run_pass(page, a.url, calm, out)
                except (PwError, AssertionError) as exc:
                    problems.append(f"{tag}: {str(exc)[:600]}")
                    with contextlib.suppress(PwError):  # the failure above is what matters
                        page.screenshot(path=str(out / f"failed_{tag}.png"), timeout=60_000)
                problems += [f"{tag}: {e}" for e in dict.fromkeys(errors)]
                print(f"{'pass' if not any(x.startswith(tag) for x in problems) else 'FAIL'} {tag}", flush=True)
                ctx.close()
        finally:
            browser.close()
    for line in problems:
        print(f"  {line}")
    print(f"screenshots in {out}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
