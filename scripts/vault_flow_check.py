"""Browser test for the Boneyard's main flow, run with Halloween effects on and off (vf-calm=1).
    python scripts/vault_flow_check.py --url http://127.0.0.1:8783 [--project concept-001]
For each mode it opens #/assets, searches "chess" (Images), checks every result shows a licence badge and a
source label, turns the commercial-safe switch off, searches "board game" and picks a non-commercial result, turns it back on, picks the first result into the
project, and checks the credits preview lists it. Effects on must show the fog layer; calm must not.
It uses the live public APIs (a few requests, then the 24 h cache). Exit code 1 on any failure.
Never point it at port 8765.
"""

from __future__ import annotations

import argparse
import contextlib
import re
import sys
import time

from playwright.sync_api import Error as PwError
from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from ui_audit import browser_path  # noqa: E402


def run_mode(browser, url: str, project: str, calm: bool) -> list[str]:  # noqa: ANN001 - playwright Browser
    problems: list[str] = []
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)
    page.on("pageerror", lambda exc: errors.append(f"pageerror: {str(exc)[:200]}"))
    page.on("response", lambda r: errors.append(f"HTTP {r.status} {r.url[:140]}") if r.status >= 400 else None)
    try:
        page.goto(f"{url}/#/assets", wait_until="networkidle")
        page.evaluate(
            "c => { localStorage.setItem('vf-onboarded', '1'); c ? localStorage.setItem('vf-calm', '1') : localStorage.removeItem('vf-calm'); }",
            calm,
        )
        page.reload(wait_until="networkidle")
        page.wait_for_selector("main#main", timeout=10_000)
        fog = page.locator(".fog").count()
        if calm and fog:
            problems.append("calm mode still shows the fog layer")
        if not calm and not fog:
            problems.append("effects on but no fog layer")

        boneyard = page.locator("#boneyard")
        boneyard.get_by_label("Pick into project").select_option(project)
        boneyard.get_by_label("Search public media").fill("chess")
        boneyard.get_by_role("button", name="Search", exact=True).click()
        results = boneyard.get_by_test_id("vault-result")
        expect(results.first).to_be_visible(timeout=45_000)
        n = results.count()
        for i in range(n):
            card = results.nth(i)
            if card.locator("span.rounded-full").count() < 2:
                problems.append(f"result {i} lacks a licence badge or source label")
        summary = boneyard.get_by_text(re.compile(r"^\d+ results?"))
        expect(summary).to_be_visible()

        switch = boneyard.get_by_role("switch", name="Commercial-safe only")
        if switch.get_attribute("aria-checked") != "true":
            problems.append("commercial-safe is not on by default")
        switch.click()
        expect(switch).to_have_attribute("aria-checked", "false")
        boneyard.get_by_label("Search public media").fill("board game")  # live: its first page has NC images
        boneyard.get_by_role("button", name="Search", exact=True).click()
        nc = results.filter(has_text="Non-commercial")
        with contextlib.suppress(PwError):  # old "chess" cards stay until the cold live search answers
            nc.first.wait_for(timeout=45_000)
        if nc.count() == 0:
            problems.append("switch off but no non-commercial result to pick")
        else:  # with the switch off an NC pick must succeed (review B1)
            nc.first.get_by_role("button", name=re.compile("^Use ")).click()
            buried = page.get_by_text(re.compile(f"Buried .* in {re.escape(project)}"))
            expect(buried.last).to_be_visible(timeout=120_000)
        switch.click()  # back to commercial-safe for the main pick
        boneyard.get_by_label("Search public media").fill("chess")
        boneyard.get_by_role("button", name="Search", exact=True).click()
        expect(results.first).to_be_visible(timeout=45_000)
        page.wait_for_timeout(500)

        title = results.first.locator("p").first.inner_text()
        results.first.get_by_role("button", name=re.compile("^Use ")).click()
        buried = page.get_by_text(re.compile(f"Buried .*{re.escape(title.strip()[:30])}.* in {re.escape(project)}"))
        expect(buried.last).to_be_visible(timeout=120_000)
        credits = page.get_by_test_id("credits-preview")
        expect(credits).to_be_visible(timeout=15_000)
        desc = credits.get_by_label("Video description").input_value()
        if not desc.startswith("Credits:"):
            problems.append(f"credits description does not start with 'Credits:' ({desc[:60]!r})")
        if not re.search(r"^- .+", desc, re.M):
            problems.append(f"picked '{title[:40]}' left no credit line in the description")
        page.screenshot(path=f"ui/logs/vault_flow_{'calm' if calm else 'haunted'}.png", full_page=True)
    except (PwError, AssertionError) as exc:
        problems.append(f"{type(exc).__name__}: {str(exc).splitlines()[0][:200]}")
    finally:
        ctx.close()
    problems += [f"console: {e}" for e in dict.fromkeys(errors)]
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8783")
    ap.add_argument("--project", default="concept-001")
    a = ap.parse_args()
    if ":8765" in a.url:
        print("refusing to test port 8765 (the owner's server)")
        return 2
    __import__("pathlib").Path("ui/logs").mkdir(parents=True, exist_ok=True)
    bad = 0
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except PwError:
            browser = p.chromium.launch(executable_path=browser_path())
        try:
            for calm in (False, True):
                found = run_mode(browser, a.url, a.project, calm)
                mode = "effects off (vf-calm=1)" if calm else "effects on"
                print(("pass " if not found else "FAIL ") + mode)
                for f in found:
                    print(f"  {f}")
                bad += bool(found)
        finally:
            browser.close()
    return 1 if bad else 0


if __name__ == "__main__":
    t0 = time.time()
    code = main()
    print(f"({time.time() - t0:.0f}s)")
    sys.exit(code)
