"""Browser check of the Grimoire's main flow, once with the Halloween effects on and once calm (vf-calm=1).

    python scripts/series_check.py --url http://127.0.0.1:8782 [--out ui/logs/series_check]

Each pass creates its own series and walks: start a series, edit the bible (audience, hook format, one glossary
term), add two concepts with a prerequisite, plan 2 episodes from the learning path (language model off, so
no API quota is used), accept 1, and hand it off as "Write scripts". The pass then checks the Batch page shows
the run, and cancels the batch job so no script is written. It fails on any console error, page error or
HTTP >= 400, and checks the fog layer is there with effects on and gone when calm.
Never point it at port 8765 (the owner's server).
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

JOB_WAIT_MS = 90_000  # the plan job is a subprocess; its first start imports the whole pipeline


def run_pass(page: Page, url: str, calm: bool, out: Path) -> list[str]:
    problems: list[str] = []
    tag = "calm" if calm else "effects"
    page.goto(f"{url}/#/create", wait_until="load", timeout=60_000)
    page.evaluate(
        "calm => { localStorage.clear(); localStorage.setItem('vf-onboarded', '1');"
        " if (calm) localStorage.setItem('vf-calm', '1'); }",
        calm,
    )
    page.goto(f"{url}/#/series", wait_until="load", timeout=60_000)
    page.reload(wait_until="load", timeout=60_000)
    expect(page.get_by_role("button", name="Start a Series")).to_be_visible()
    fog = page.locator(".fog").count()
    if (fog == 0) != calm:
        problems.append(f"{tag}: expected {'no' if calm else 'the'} fog layer, found {fog} fog elements")

    # 1. start a series
    name = f"Game Theory {tag} {int(time.time())}"
    page.get_by_label("Series name").fill(name)
    page.get_by_label("Topic").fill("game theory for curious beginners")
    page.get_by_role("button", name="Start a Series").click()
    expect(page.get_by_role("tab", name="Bible")).to_have_attribute("aria-selected", "true")

    # 2. the bible
    page.get_by_label("Audience").fill("Teens who like puzzles")
    page.get_by_label("Hook format").fill("A question with a surprising number")
    page.get_by_role("button", name="Add Term").click()
    page.get_by_label("Term 1", exact=True).fill("payoff matrix")
    page.get_by_label(re.compile("^Definition of")).first.fill("a table of every outcome")
    page.get_by_role("button", name="Bind to the Grimoire").click()
    expect(page.get_by_text("Bound to the Grimoire.").first).to_be_visible()

    # 3. two concepts, Nash needs the payoff matrix
    page.get_by_role("tab", name="Concept Map").click()
    page.get_by_role("radiogroup", name="Concept map view").get_by_text("List", exact=True).click()
    for label in ("Payoff matrix", "Nash equilibrium"):
        page.get_by_label("New concept").fill(label)
        page.get_by_role("button", name="Add Concept").click()
    nash = page.get_by_role("list", name="Concepts").get_by_role("listitem").nth(1)
    nash.locator("summary").click()
    nash.get_by_label("Payoff matrix").check()
    page.get_by_role("button", name="Save Concept Map").click()
    expect(page.get_by_text("Concept map saved: 2 concepts.").first).to_be_visible()
    page.get_by_role("radiogroup", name="Concept map view").get_by_text("Map", exact=True).click()
    expect(page.get_by_role("img", name=re.compile("^Learning path"))).to_be_visible()
    page.screenshot(path=str(out / f"map_{tag}.png"), full_page=True)

    # 4. plan 2 from the learning path, accept 1
    page.get_by_role("tab", name="Plan Next").click()
    page.get_by_role("switch", name=re.compile("language model")).click()
    page.get_by_role("button", name="One fewer").click()
    page.get_by_role("button", name="Plan Next Episodes").click()
    cards = page.get_by_role("list", name="Proposed episodes").get_by_role("listitem")
    expect(cards).to_have_count(2, timeout=JOB_WAIT_MS)
    cards.first.get_by_role("button", name="Accept").click()
    planned = page.get_by_role("list", name="Planned episodes")
    expect(planned.get_by_role("checkbox")).to_have_count(1)
    page.screenshot(path=str(out / f"plan_{tag}.png"), full_page=True)

    # 5. hand off "Write scripts", see it on the Batch page, then cancel it (no script is written)
    planned.get_by_role("checkbox").first.check()
    with page.expect_response(re.compile(r"/api/series/[^/]+/handoff$")) as resp:
        page.get_by_role("button", name="Write 1 script").click()
    job = resp.value.json()
    if resp.value.status != 200 or not str(job.get("rows", [""])[0]).endswith(":1"):
        problems.append(f"{tag}: hand-off answered {resp.value.status} {str(job)[:200]}")
    page.evaluate(
        "id => fetch(`/api/jobs/${id}/cancel`, {method: 'POST', headers: {'X-VF-Token': window.VF_TOKEN}})",
        job.get("id", ""),
    )
    page.get_by_role("link", name="Follow it on the Batch page").click()
    expect(page.get_by_text("The Horde rises")).to_be_visible()
    page.screenshot(path=str(out / f"batch_{tag}.png"), full_page=True)
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8782")
    ap.add_argument("--out", default="ui/logs/series_check")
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
