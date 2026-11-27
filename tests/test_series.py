"""Series workspace (lane B): concept maths, the episode log, continuity, the planner, the Batch hook-up and
the /api/series routes. No network and no subprocess: providers are stubs, the job manager is replaced."""

from __future__ import annotations

import pytest

from series import concepts as cm
from series import store

GT = [
    {"id": "payoff-matrix", "label": "Payoff matrix", "summary": "A table of outcomes.", "prereqs": []},
    {"id": "dominant-strategy", "label": "Dominant strategy", "summary": "Best whatever others do.",
     "prereqs": ["payoff-matrix"]},
    {"id": "nash-equilibrium", "label": "Nash equilibrium", "summary": "Nobody gains by switching alone.",
     "prereqs": ["payoff-matrix"]},
    {"id": "prisoners-dilemma", "label": "Prisoner's dilemma", "summary": "Rational players defect.",
     "prereqs": ["dominant-strategy", "nash-equilibrium"]},
    {"id": "repeated-games", "label": "Repeated games", "summary": "The shadow of the future.",
     "prereqs": ["prisoners-dilemma"]},
]  # fmt: skip


# ------------------------------------------------------------------ concepts (AC 2)
def test_layers_status_and_frontier() -> None:
    assert cm.layers(GT) == [
        ["payoff-matrix"],
        ["dominant-strategy", "nash-equilibrium"],
        ["prisoners-dilemma"],
        ["repeated-games"],
    ]
    st = cm.status(GT, ["payoff-matrix", "dominant-strategy"])
    assert st == {"payoff-matrix": "covered", "dominant-strategy": "covered", "nash-equilibrium": "ready",
                  "prisoners-dilemma": "locked", "repeated-games": "locked"}  # fmt: skip
    assert cm.frontier(GT, []) == ["payoff-matrix"]
    assert cm.frontier(GT, ["payoff-matrix"]) == ["dominant-strategy", "nash-equilibrium"]


def test_cycle_is_named() -> None:
    with pytest.raises(ValueError, match="concept map has a cycle: a -> b -> a"):
        cm.layers([{"id": "a", "prereqs": ["b"]}, {"id": "b", "prereqs": ["a"]}])
    with pytest.raises(ValueError, match="cycle: x -> x"):
        cm.layers([{"id": "x", "prereqs": ["x"]}])
    sid = store.create_series("Game Theory in 60")["id"]
    store.set_concepts(sid, [{"id": "payoff-matrix", "label": "P"}, {"id": "nash-equilibrium", "label": "N",
                                                                      "prereqs": ["payoff-matrix"]}])  # fmt: skip
    with pytest.raises(ValueError, match="concept map has a cycle"):
        store.set_concepts(sid, [{"id": "payoff-matrix", "label": "P", "prereqs": ["nash-equilibrium"]},
                                 {"id": "nash-equilibrium", "label": "N", "prereqs": ["payoff-matrix"]}])  # fmt: skip


# ------------------------------------------------------------------ fixtures
BIBLE = {
    "style": "concept_explainer", "aspect_ratio": "9:16", "length_sec": 50, "audience": "curious teens",
    "tone": "playful", "hook_format": "a question with a number",
    "intro": {"enabled": True, "text": "Game Theory in 60"}, "outro": {"enabled": True, "text": "Follow for part two."},
    "glossary": [{"term": "payoff matrix", "definition": "a table of outcomes"},
                 {"term": "Nash equilibrium", "definition": "no one gains by switching alone"},
                 {"term": "dominant strategy", "definition": "best whatever others do"},
                 {"term": "defect", "definition": "betray the other player"},
                 {"term": "tit for tat", "definition": "copy the other player's last move"}],
}  # fmt: skip

SCRIPT = {
    "title": "Why Nash Equilibrium Traps Everyone",
    "scenes": [
        {"beat": "hook", "narration": "Why would two smart players both pick the worse deal?"},
        {"beat": "concept", "narration": "Draw a payoff matrix. A Nash equilibrium is where nobody gains by moving.",
         "visual": {"type": "headline", "heading": "The stable square"}},
        {"beat": "case_study", "narration": "Think of Coca Cola and Pepsi Co pricing. Each one watches Pepsi Co, "
         "and Coca Cola never blinks.", "visual": {"type": "bullets", "heading": "Cola wars"}},
        {"beat": "takeaway", "narration": "Stable is not the same as best."},
    ],
}  # fmt: skip


@pytest.fixture
def gt(tmp_path, monkeypatch: pytest.MonkeyPatch) -> str:
    """A game-theory series with the concept map, projects/ and output/ in tmp_path."""
    from common import paths
    from series import log

    monkeypatch.setattr(log, "PROJECTS", tmp_path / "projects")
    monkeypatch.setattr(paths, "OUTPUT", tmp_path / "output")
    sid = store.create_series("Game Theory in 60", "game theory for Shorts", BIBLE)["id"]
    store.set_concepts(sid, GT)
    return sid


def _project(tmp_path, slug: str, script: dict) -> None:
    from common import write_json

    write_json(tmp_path / "projects" / slug / "script.json", script)


# ------------------------------------------------------------------ the log (AC 5, 6)
def test_extract_reads_hook_terms_concepts_topics() -> None:
    got = log_extract(SCRIPT)
    assert got["hook"] == "Why would two smart players both pick the worse deal?"
    assert got["key_terms"][:2] == ["payoff matrix", "Nash equilibrium"]
    assert "Pepsi Co" in got["key_terms"] and "Coca Cola" in got["key_terms"]
    assert got["concepts"] == ["dominant-strategy", "payoff-matrix", "nash-equilibrium"]
    assert got["topics"] == ["The stable square", "Cola wars"]
    intro = {"scenes": [{"beat": "intro", "narration": "Game Theory in 60"}, *SCRIPT["scenes"]]}
    assert log_extract(intro)["hook"] == got["hook"]


def log_extract(script: dict) -> dict:
    from series import log

    return log.extract(script, store.validate_bible(BIBLE), GT, ["dominant-strategy"])


def test_after_write_and_sync(gt: str, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    import os
    import time

    from common import db
    from series import log

    store.add_episode(gt, "Payoff matrices", concepts=["payoff-matrix"])
    store.add_episode(gt, "Nash equilibrium")
    store.add_episode(gt, "Unlinked one")
    _project(tmp_path, "ep1", SCRIPT)
    ep = log.after_write(gt, 1, "ep1", SCRIPT)
    assert ep["status"] == "written" and ep["project_id"] == "ep1" and ep["log_source"] == "script"
    assert "payoff matrix" in ep["key_terms"]

    # a stamped script written elsewhere (the editor, by hand) is linked by sync
    _project(tmp_path, "ep2", {**SCRIPT, "series": {"id": gt, "episode": 2}})
    rows = {r["number"]: r for r in log.sync(gt)}
    assert rows[2]["project_id"] == "ep2" and rows[2]["status"] == "written"
    assert rows[3]["project_id"] is None

    # an edited script refreshes the log; a manual log is never overwritten
    edited = {**SCRIPT, "scenes": [{"beat": "hook", "narration": "A brand new hook about tit for tat."}]}
    _project(tmp_path, "ep1", edited)
    future = time.time() + 5
    os.utime(tmp_path / "projects" / "ep1" / "script.json", (future, future))
    store.update_episode(gt, 2, hook="My own hook", log_source="manual")
    _project(tmp_path, "ep2", {**edited, "series": {"id": gt, "episode": 2}})
    os.utime(tmp_path / "projects" / "ep2" / "script.json", (future, future))
    rows = {r["number"]: r for r in log.sync(gt)}
    assert rows[1]["hook"].startswith("A brand new hook") and rows[1]["key_terms"] == ["tit for tat"]
    assert rows[2]["hook"] == "My own hook"

    # status follows the files; stats come from analytics; a lost script is flagged, the log kept
    (tmp_path / "output" / "ep1").mkdir(parents=True)
    (tmp_path / "output" / "ep1" / "ep1.mp4").write_bytes(b"x")
    db.set_published("ep2", "youtube", "https://youtu.be/x")
    db.set_stats("ep1", 1200, 80)
    rows = {r["number"]: r for r in log.sync(gt)}
    assert rows[1]["status"] == "rendered" and rows[2]["status"] == "published"
    assert (rows[1]["views"], rows[1]["likes"], rows[1]["stats_source"]) == (1200, 80, "synced")
    (tmp_path / "projects" / "ep2" / "script.json").unlink()
    rows = {r["number"]: r for r in log.sync(gt)}
    assert rows[2]["missing"] and rows[2]["hook"] == "My own hook"
