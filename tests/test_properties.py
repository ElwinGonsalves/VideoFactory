"""Property-based tests (hypothesis) for invariants that example tests only sample."""

from __future__ import annotations

import json
from typing import Any

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from common import assets
from editor import fit

FAST = settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])


# ------------------------------------------------------------------ (a) editor.fit.plan_fit
_line = st.lists(st.text("abcdef0123' ", min_size=1, max_size=8), min_size=1, max_size=40).map(" ".join)


@st.composite
def _fit_case(draw: Any) -> dict[str, Any]:
    n = draw(st.integers(1, 12))
    return {
        "lines": draw(st.lists(_line, min_size=n, max_size=n)),
        "has_asset": draw(st.lists(st.booleans(), min_size=n, max_size=n)),
        "headroom": draw(st.lists(st.floats(0, 5), min_size=n, max_size=n)),
        "target": draw(st.integers(15, 60)),
        "rate": draw(st.sampled_from(["+0%", "+5%", "+10%"])),
        "credits": draw(st.booleans()),
    }


@FAST
@given(_fit_case())
def test_plan_fit_invariants(c: dict[str, Any]) -> None:
    """Fits uncut -> never over the limit (holds/filler included); holds bounded; cuts valid and order kept."""
    out = fit.plan_fit(c["lines"], c["has_asset"], c["headroom"], c["target"], rate=c["rate"], credits=c["credits"])
    limit = min(c["target"], 60)
    extra = fit.TAIL + (fit.CREDITS_SEC + fit.GAP if c["credits"] else 0)
    if fit.speech_sec(c["lines"], fit.rate_pct(c["rate"])) + extra <= limit:
        assert out["estimated_sec"] <= limit + 1e-6 and not out["cut_lines"]
    for h, a in zip(out["holds"], c["has_asset"], strict=True):
        assert 0 <= h <= fit.MAX_HOLD + 1e-9 and (a or h == 0)
    cut = out["cut_lines"]
    assert len(set(cut)) == len(cut) and all(0 <= i < len(c["lines"]) for i in cut)
    if cut:
        kept = [x for i, x in enumerate(c["lines"]) if i not in cut]
        assert len(kept) + len(cut) == len(c["lines"])
        assert fit.speech_sec(kept, fit.rate_pct(out["rate"])) + extra <= limit or len(kept) == 1


# ------------------------------------------------------------------ (b) Cold Spot fix then Undo
_vis = st.sampled_from(["diagram", "headline", "bullets", "image"])


@st.composite
def _scenes(draw: Any) -> list[dict[str, Any]]:
    out = []
    for _ in range(draw(st.integers(2, 6))):
        words = draw(st.lists(st.sampled_from(["prices", "end", "in", "99", "and", "trick", "you", "so", "the"]),
                              min_size=3, max_size=40))  # fmt: skip
        v: dict[str, Any] = {"type": draw(_vis), "heading": "Price"}
        if v["type"] == "bullets":
            v["items"] = ["one two three four five six seven eight"] * draw(st.integers(1, 6))
        s: dict[str, Any] = {"beat": draw(st.sampled_from(["hook", "body"])), "narration": " ".join(words), "visual": v}
        if draw(st.booleans()):
            s["hold_sec"] = draw(st.integers(1, 12))
        out.append(s)
    return out


@settings(max_examples=10, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(_scenes(), st.sampled_from([0, 2, 4]))
def test_coldspot_fix_then_undo_is_byte_exact(tmp_path: Any, monkeypatch: Any, scenes: list, indent: int) -> None:
    from fastapi.testclient import TestClient

    from ui import routes_coldspots, server

    monkeypatch.setattr(routes_coldspots, "PROJECTS", tmp_path)
    monkeypatch.setattr(server.jobs, "jobs", {})
    c = TestClient(server.app, base_url="http://127.0.0.1:8765", headers={"X-VF-Token": server.TOKEN})
    proj = tmp_path / "p"
    (proj / ".coldspots").mkdir(parents=True, exist_ok=True)
    script = {"title": "Why 99", "style": "concept_explainer", "cover_text": "Why 99 works", "scenes": scenes}
    raw = json.dumps(script, indent=indent or None).encode()
    (proj / "script.json").write_bytes(raw)
    for spot in c.get("/api/coldspots/p").json()["spots"]:
        for f in spot["fixes"]:
            r = c.post("/api/coldspots/p/fix", json={"spot_id": spot["id"], "fix": f["kind"]})
            assert r.status_code in (200, 409), r.text  # 409: the fix no longer applies
            if r.status_code == 200:
                assert c.post("/api/coldspots/p/undo").status_code == 200
            assert (proj / "script.json").read_bytes() == raw


# ------------------------------------------------------------------ (c) licence gate
_BAD = ("unknown", "cc-by-nd", "cc-by-nc-nd", "sampling+", "nc-sampling+")


@FAST
@given(st.sampled_from(sorted(assets.LICENSES)) | st.text(max_size=20), st.booleans())
def test_license_allowed_rule(code: str, commercial: bool) -> None:
    """Allowed iff the code is in LICENSES, is not unknown/ND/Sampling+, and (commercial_ok or commercial off)."""
    ok = assets.license_allowed(code, commercial)
    if code in _BAD or code not in assets.LICENSES or assets.LICENSES[code].commercial_ok is False and commercial:
        assert not ok
    else:
        assert ok


@FAST
@given(st.text(max_size=30), st.text(max_size=10))
def test_normalize_license_returns_known_code(raw: str, junk: str) -> None:
    assert assets.normalize_license(raw, junk) in assets.LICENSES


@pytest.mark.parametrize("raw", ["CC BY-NC-ND", "cc by nd", "CC-BY-ND 4.0", "by-nd", "by-nc-nd", "CC BY-ND-SA", "cc by sa nd"])
@pytest.mark.parametrize("url", ["", "https://creativecommons.org/licenses/by-nd/4.0/", "creativecommons.org/licenses/by-nc-nd/2.0"])
def test_nd_generators_are_never_allowed(raw: str, url: str) -> None:
    for commercial in (True, False):
        assert not assets.license_allowed(assets.normalize_license(raw, url), commercial)

# ------------------------------------------------------------------ (d) series numbering
_op = st.one_of(st.just(("add", 0)), st.tuples(st.just("write"), st.integers(1, 8)),
                st.tuples(st.just("discard"), st.integers(1, 8)))  # fmt: skip


@settings(max_examples=12, deadline=None)  # sqlite commits are slow
@given(st.lists(_op, max_size=15))
def test_series_numbers_stay_stable(ops: list) -> None:
    from series import store

    sid = store.create_series("pbt " + str(abs(hash(tuple(ops))) % 10**8))["id"]
    for op, n in ops:
        before = {e["number"]: (e["title"], e["status"]) for e in store.list_episodes(sid)}
        if op == "add":
            store.add_episode(sid, f"Ep {len(before) + 1}")
        elif op == "write" and n in before:
            store.update_episode(sid, n, status="written")
        elif op == "discard":
            try:
                store.discard_planned(sid, [n])
            except ValueError:
                pass  # refused: it would renumber a written episode
            else:
                for k, (title, status) in before.items():
                    if status != "planned":
                        assert store.get_episode(sid, k)["title"] == title
        nums = [e["number"] for e in store.list_episodes(sid)]
        assert nums == list(range(1, len(nums) + 1))
        assert sum(e["status"] != "planned" for e in store.list_episodes(sid)) >= sum(
            s != "planned" for _t, s in before.values())


# ------------------------------------------------------------------ (e) split_narration keeps every word
@FAST
@given(st.text("abc .!?\n", max_size=300))
def test_split_narration_keeps_words(text: str) -> None:
    from llm.tasks import split_narration

    assert " ".join(split_narration(text)) == " ".join(text.split())


pytestmark = pytest.mark.filterwarnings("ignore")
