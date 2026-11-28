"""Series workspace (lane B): concept maths, the episode log, continuity, the planner, the Batch hook-up and
the /api/series routes. No network and no subprocess: providers are stubs, the job manager is replaced."""

from __future__ import annotations

from pathlib import Path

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


# ------------------------------------------------------------------ continuity (AC 4, 8)
CHART = {"id": "worldbank:SP.POP.TOTL:IND", "kind": "data", "origin": "vault", "source": "worldbank",
         "title": "Population, total", "credit": "World Bank (CC BY 4.0)",
         "data": {"indicator": "SP.POP.TOTL", "title": "Population, total", "unit": "people", "entity": "India",
                  "points": [{"label": str(y), "value": 1.3e9 + y} for y in range(2015, 2023)],
                  "citation": "World Bank, World Development Indicators (SP.POP.TOTL)", "url": "https://data.worldbank.org/"}}  # fmt: skip


def _three(gt: str) -> None:
    store.add_episode(gt, "Payoff matrices", hook="Every game hides a table.", concepts=["payoff-matrix"])
    store.add_episode(gt, "Dominant strategies", hook="Some moves win no matter what the cola rivals do.",
                      concepts=["dominant-strategy"])  # fmt: skip
    store.add_episode(gt, "Nash equilibrium", concepts=["nash-equilibrium"], assets=[CHART])


def test_apply_continuity_order_and_limits(gt: str) -> None:
    from series import writer

    _three(gt)
    store.add_episode(gt, "The prisoner's dilemma, and why two rational players both end up worse off")
    ctx = writer.context(gt, 3)
    out = writer.apply_continuity({**SCRIPT, "claims": [{"text": "x", "scene": 2, "verified": False}]}, ctx)
    beats = [s.get("beat") for s in out["scenes"]]
    assert beats == ["intro", "hook", "recap", "concept", "case_study", "teaser", "takeaway", "outro"]
    assert out["series"] == {"id": gt, "episode": 3} and out["title"].endswith(" #3")
    recap, teaser = out["scenes"][2]["narration"], out["scenes"][5]["narration"]
    assert recap.startswith("Previously:") and "cola rivals" in recap
    assert teaser.startswith("Next time: The prisoner") and len(teaser.split()) <= 14
    assert out["claims"][0]["scene"] == 4  # the case-study scene moved from 2 to 4
    assert out["scenes"][3]["visual"]["type"] == "chart" and out["scenes"][3]["asset"] == CHART["id"]
    assert [a["id"] for a in out["assets"]] == [CHART["id"]]
    assert writer.apply_continuity(out, ctx)["title"].count("#3") == 1  # idempotent

    # spoken length: write_script gets the bible length minus the continuity seconds, so the whole fits
    spare = 50 - writer.continuity_seconds(ctx)
    body = {**SCRIPT, "scenes": [{"beat": "hook", "narration": " ".join(["word"] * int(spare * 2.6))}]}
    words = sum(len(s["narration"].split()) for s in writer.apply_continuity(body, ctx)["scenes"])
    assert words / 2.6 <= 50


def test_first_and_last_episode(gt: str) -> None:
    from series import writer

    store.add_episode(gt, "Payoff matrices", concepts=["payoff-matrix"])
    out = writer.apply_continuity(SCRIPT, writer.context(gt, 1))
    beats = [s.get("beat") for s in out["scenes"]]
    assert "recap" not in beats
    assert out["scenes"][beats.index("teaser")]["narration"] == "Next time: Dominant strategy"  # the frontier
    store.set_concepts(gt, [GT[0]])  # nothing left on the path: no teaser
    assert "teaser" not in [s.get("beat") for s in writer.apply_continuity(SCRIPT, writer.context(gt, 1))["scenes"]]


def test_episode_brief(gt: str) -> None:
    from series import writer

    _three(gt)
    store.update_episode(gt, 1, key_terms=["payoff matrix"])
    brief = writer.episode_brief(writer.context(gt, 3), "Explain the stable square")
    assert "Hook format: a question with a number" in brief and "Episode 3." in brief
    assert "Viewers already know: Payoff matrix" in brief
    assert "payoff matrix," in brief and "Nash equilibrium (define on first use)" in brief
    assert "World Bank, World Development Indicators" in brief and "2022: 1,300,002,022" in brief
    assert "Do not repeat these earlier episodes: Payoff matrices" in brief
    store.update_episode(gt, 3, brief="x" * 2000)
    assert len(writer.episode_brief(writer.context(gt, 3), "y" * 3000)) <= writer.BRIEF_CAP


# ------------------------------------------------------------------ planner (AC 3)
class Stub:
    def __init__(self, answer: object = None, error: Exception | None = None) -> None:
        self.answer, self.error, self.calls = answer, error, 0

    def generate_json(self, prompt: str, schema: dict, system: str = "") -> object:
        self.calls += 1
        self.prompt = prompt
        if self.error:
            raise self.error
        return self.answer


def _two_done(gt: str) -> None:
    store.add_episode(gt, "Payoff matrices explained", status="written", concepts=["payoff-matrix"],
                      key_terms=["payoff matrix"])  # fmt: skip
    store.add_episode(gt, "Dominant strategies", status="written", concepts=["dominant-strategy"])


def test_plan_without_llm_follows_the_path(gt: str) -> None:
    from series import planner

    _two_done(gt)
    got = planner.plan(gt, 3, use_llm=False)
    assert [p["concepts"] for p in got] == [["nash-equilibrium"], ["prisoners-dilemma"], ["repeated-games"]]
    assert [p["id"] for p in got] == ["p1", "p2", "p3"] and {p["source"] for p in got} == {"path"}
    assert got[0]["why_now"] == "next on the learning path" and got[0]["key_terms"] == [
        "Nash equilibrium",
        "dominant strategy",
    ]
    assert len(planner.plan(gt, 10, use_llm=False)) == 3  # the map runs out after three


def test_plan_filters_the_model(gt: str) -> None:
    from series import planner

    _two_done(gt)
    stub = Stub({"episodes": [
        {"title": "Payoff matrices explained again", "brief": "", "concepts": ["nash-equilibrium"]},  # repeat
        {"title": "Repeated games and trust", "brief": "b", "concepts": ["repeated-games"]},  # not ready yet
        {"title": "Mystery", "brief": "b", "concepts": ["no-such-thing"]},  # unknown
        {"title": "The stable square", "hook": "Why does nobody move?", "brief": "Nash", "concepts": ["nash-equilibrium"],
         "key_terms": ["Nash equilibrium"], "why_now": "both prerequisites are done"},
    ]})  # fmt: skip
    notes: list[str] = []
    got = planner.plan(gt, 2, provider=stub, notes=notes)
    assert stub.calls == 1 and "Hook format: a question with a number" in stub.prompt
    assert [(p["title"], p["source"]) for p in got] == [
        ("The stable square", "llm"),
        ("Prisoner's dilemma: explained", "path"),
    ]
    assert len(notes) == 3 and "repeats" in notes[0]

    from llm.providers import LLMError

    notes.clear()
    got = planner.plan(gt, 1, provider=Stub(error=LLMError("429 quota")), notes=notes)
    assert got[0]["source"] == "path" and "learning path" in notes[0]


def test_plan_keeps_a_concept_with_its_prerequisite_in_one_episode(gt: str) -> None:
    from series import planner

    stub = Stub({"episodes": [
        {"title": "Dominant first", "brief": "b", "concepts": ["dominant-strategy", "payoff-matrix"]},  # wrong order
        {"title": "Tables to strategy", "brief": "b", "concepts": ["payoff-matrix", "dominant-strategy"]},
        {"title": "The stable square", "brief": "Nash", "concepts": ["nash-equilibrium"]},
    ]})  # fmt: skip
    got = planner.plan(gt, 2, provider=stub, notes=[])
    assert [(p["title"], p["concepts"]) for p in got] == [
        ("Tables to strategy", ["payoff-matrix", "dominant-strategy"]),
        ("The stable square", ["nash-equilibrium"]),
    ]


def test_plan_with_no_concepts_and_suggest(gt: str) -> None:
    from series import planner

    store.set_concepts(gt, [])
    notes: list[str] = []
    got = planner.plan(gt, 3, use_llm=False, notes=notes)
    assert len(got) == 1 and got[0]["concepts"] == [] and notes == ["add concepts for a learning path"]
    stub = Stub({"concepts": [
        {"id": "Payoff Matrix", "label": "Payoff matrix", "summary": "s", "prereqs": ["ghost"]},
        {"id": "nash", "label": "Nash", "summary": "s", "prereqs": ["payoff-matrix", "dilemma"]},
        {"id": "dilemma", "label": "Dilemma", "summary": "s", "prereqs": ["nash"]},
    ]})  # fmt: skip
    got = planner.suggest_concepts(gt, provider=stub)
    assert [(c["id"], c["prereqs"]) for c in got] == [("payoff-matrix", []), ("nash", ["payoff-matrix", "dilemma"]),
                                                       ("dilemma", [])]  # fmt: skip
    store.set_concepts(gt, got)  # the proposal is a valid map


def test_cli_writes_proposals(gt: str, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    from common import read_json
    from series import cli, planner

    monkeypatch.setattr(cli, "DATA", tmp_path / "series-data")
    _two_done(gt)
    assert cli.main(["plan", gt, "--count", "2", "--no-llm"]) == 0
    saved = read_json(tmp_path / "series-data" / gt / "proposals.json")
    assert len(saved["proposals"]) == 2 and saved["basis"] == planner.basis(store.list_episodes(gt))
    assert cli.main(["plan", "nope", "--no-llm"]) == 2


# ------------------------------------------------------------------ Batch (AC 7)
def test_sheet_series_column(gt: str) -> None:
    from batch import sheet

    assert sheet.COLUMNS[-1] == "series"
    rows = [{"content": "x idea", "series": f"{gt}:3"}, {"content": "x", "series": "ghost-series:1"},
            {"content": "x", "series": f"{gt}:zero"}, {"content": "x", "series": f"{gt}:0"}, {"content": "x"}]  # fmt: skip
    got = sheet.validate_rows(rows)
    assert got[0]["ok"] and got[0]["data"]["series"] == f"{gt}:3"
    assert got[1]["errors"] == ["series: unknown series ghost-series"]
    assert got[2]["errors"] == got[3]["errors"] == ["series: use <id>:<number>"]
    assert got[4]["ok"] and got[4]["data"]["series"] == ""


def test_batch_writes_a_series_episode(gt: str, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    from batch import run as batch_run

    monkeypatch.setattr(batch_run, "PROJECTS", tmp_path / "projects")
    monkeypatch.setattr("common.slugs.PROJECTS", tmp_path / "projects")
    monkeypatch.setattr("common.slugs.OUTPUT", tmp_path / "output")
    _three(gt)
    seen: dict = {}

    def fake_write(**k: object) -> dict:
        seen.update(k)
        return {"title": "Why nobody moves", "style": k["style"], "aspect_ratio": k["aspect"],
                "scenes": [dict(s) for s in SCRIPT["scenes"]]}  # fmt: skip

    monkeypatch.setattr(batch_run, "write_script", fake_write)
    row = {"input_mode": "idea", "title": "", "content": "the stable square", "style": "whiteboard",
           "aspect_ratio": "16:9", "music_mood": "chill", "voice": "", "platforms": ["youtube"], "series": f"{gt}:3"}  # fmt: skip
    slug = batch_run.write_row(row)
    assert seen["style"] == "concept_explainer" and seen["aspect"] == "9:16"
    assert (
        seen["duration_sec"] < 50 and "Hook format" in str(seen["brief"]) and "the stable square" in str(seen["brief"])
    )
    ep = store.get_episode(gt, 3)
    assert ep["project_id"] == slug and ep["status"] == "written" and ep["log_source"] == "script"
    assert "Nash equilibrium" in ep["key_terms"] and ep["recap"].startswith("Previously:")

    # a sheet row for an episode that does not exist yet adds it; a log failure only prints a line
    monkeypatch.setattr("series.log.after_write", lambda *a: (_ for _ in ()).throw(RuntimeError("db locked")))
    slug = batch_run.write_row({**row, "title": "Prisoners", "series": f"{gt}:4"})
    assert store.get_episode(gt, 4)["title"] == "Prisoners" and (tmp_path / "projects" / slug / "script.json").exists()


# ------------------------------------------------------------------ API (AC 1, 6, 7)
@pytest.fixture
def api(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """TestClient with the job manager stubbed (no subprocess) and every file under tmp_path."""
    from types import SimpleNamespace

    from fastapi.testclient import TestClient

    from common import paths
    from series import cli
    from series import log as series_log
    from ui import routes_series, server

    for mod in (series_log, routes_series):
        monkeypatch.setattr(mod, "PROJECTS", tmp_path / "projects")
    monkeypatch.setattr(paths, "OUTPUT", tmp_path / "output")
    monkeypatch.setattr(cli, "DATA", tmp_path / "series-data")
    monkeypatch.setattr(server, "ROOT", tmp_path)
    submitted: list[tuple[str, str, list[str]]] = []

    def submit(kind: str, title: str, args: list[str], meta: dict | None = None) -> SimpleNamespace:
        submitted.append((kind, title, args))
        return SimpleNamespace(public=lambda: {"id": f"job{len(submitted)}", "kind": kind, "title": title})

    monkeypatch.setattr(server.jobs, "submit", submit)
    client = TestClient(server.app, base_url="http://127.0.0.1:8765", headers={"X-VF-Token": server.TOKEN})
    client.submitted = submitted  # type: ignore[attr-defined]
    return client


def test_api_flow(api, tmp_path, monkeypatch) -> None:
    from common import read_json, write_json
    from series import cli

    r = api.post("/api/series", json={"name": "Game Theory in 60", "topic": "game theory", "bible": BIBLE})
    assert r.status_code == 201 and r.json()["id"] == "game-theory-60"
    sid = r.json()["id"]
    got = api.get(f"/api/series/{sid}").json()
    assert got["bible"]["style"] == "concept_explainer" and got["bible"]["length_sec"] == 50
    assert got["bible"]["intro"]["text"] == "Game Theory in 60" and len(got["bible"]["glossary"]) == 5
    assert api.put(f"/api/series/{sid}", json={"bible": {**BIBLE, "length_sec": 90}}).status_code == 400
    assert api.get("/api/series/NOPE").status_code == 400 and api.get("/api/series/nope").status_code == 404

    assert api.put(f"/api/series/{sid}/concepts", json={"concepts": GT}).status_code == 200
    cyc = api.put(f"/api/series/{sid}/concepts", json={"concepts": [
        {"id": "payoff-matrix", "label": "P", "prereqs": ["nash-equilibrium"]},
        {"id": "nash-equilibrium", "label": "N", "prereqs": ["payoff-matrix"]}]})  # fmt: skip
    assert cyc.status_code == 400 and "concept map has a cycle" in cyc.json()["detail"]
    got = api.get(f"/api/series/{sid}").json()
    assert got["status"]["payoff-matrix"] == "ready" and got["next"]["frontier"] == ["payoff-matrix"]

    # plan: a job; the job's file is read back; accept numbers the episodes in proposal order
    job = api.post(f"/api/series/{sid}/plan", json={"count": 2, "use_llm": False}).json()
    assert job["kind"] == "llm" and api.submitted[-1][2] == [
        "-m",
        "series.cli",
        "plan",
        sid,
        "--count",
        "2",
        "--no-llm",
    ]
    assert api.post(f"/api/series/{sid}/plan", json={"count": 11}).status_code == 400
    assert api.get(f"/api/series/{sid}/proposals").json()["proposals"] == []
    assert api.post(f"/api/series/{sid}/proposals/accept", json={"ids": ["p1"]}).status_code == 409
    cli.main(["plan", sid, "--count", "2", "--no-llm"])
    props = api.get(f"/api/series/{sid}/proposals").json()
    assert [p["concepts"] for p in props["proposals"]] == [["payoff-matrix"], ["dominant-strategy"]] and not props[
        "stale"
    ]
    made = api.post(f"/api/series/{sid}/proposals/accept", json={"ids": ["p1"]}).json()
    assert [e["number"] for e in made] == [1] and made[0]["status"] == "planned"
    assert [e["number"] for e in api.post(f"/api/series/{sid}/proposals/accept", json={"ids": ["p2"]}).json()] == [2]
    api.post("/api/series", json={"name": "Other"})
    store.add_episode(sid, "Made by hand")
    cli.main(["plan", sid, "--count", "1", "--no-llm"])
    store.add_episode(sid, "Changed meanwhile")
    assert api.post(f"/api/series/{sid}/proposals/accept", json={"ids": ["p1"]}).status_code == 409

    # hand-off: one batch job, rows stamped <id>:<n>; schedule mode spaces the uploads by the interval
    job = api.post(f"/api/series/{sid}/handoff", json={"numbers": [1, 2], "mode": "scripts"}).json()
    kind, _, args = api.submitted[-1]
    spec = read_json(Path(args[-1]))
    assert kind == "batch" and job["rows"] == [f"{sid}:1", f"{sid}:2"] and spec["mode"] == "scripts"
    assert [r["data"]["series"] for r in spec["rows"]] == [f"{sid}:1", f"{sid}:2"]
    assert spec["rows"][0]["data"]["style"] == "concept_explainer"
    api.post(f"/api/series/{sid}/handoff", json={"numbers": [1, 2], "mode": "schedule", "interval": "2h",
                                                 "start": "2026-12-01T20:00:00+05:30"})  # fmt: skip
    spec = read_json(Path(api.submitted[-1][2][-1]))
    assert spec["mode"] == "render" and [r["upload_at"] for r in spec["rows"]] == [
        "2026-12-01T20:00:00+05:30", "2026-12-01T22:00:00+05:30"]  # fmt: skip
    assert api.post(f"/api/series/{sid}/handoff", json={"numbers": [1], "mode": "later"}).status_code == 400

    # link a project, then manual stats land in analytics (AC 6); written episodes are refused by "scripts"
    write_json(tmp_path / "projects" / "ep-one" / "script.json", SCRIPT)
    assert api.post(f"/api/series/{sid}/episodes/1/link", json={"slug": "missing"}).status_code == 404
    linked = api.post(f"/api/series/{sid}/episodes/1/link", json={"slug": "ep-one"}).json()
    assert linked["status"] == "written" and "payoff matrix" in linked["key_terms"]
    assert api.post(f"/api/series/{sid}/episodes/2/link", json={"slug": "ep-one"}).status_code == 400
    assert api.post(f"/api/series/{sid}/handoff", json={"numbers": [1], "mode": "scripts"}).status_code == 400
    put = api.put(f"/api/series/{sid}/episodes/1", json={"stats": {"views": 1200, "likes": 80, "avg_view_pct": 61.5}})
    assert put.status_code == 200 and put.json()["stats"]["avg_view_pct"] == 61.5
    ep = next(e for e in api.get(f"/api/series/{sid}/episodes").json() if e["number"] == 1)
    assert (ep["views"], ep["likes"], ep["stats_source"]) == (1200, 80, "manual")
    from common import db

    with db.connect() as conn:
        assert tuple(conn.execute("SELECT views, likes FROM analytics WHERE project_id='ep-one'").fetchone()) == (
            1200,
            80,
        )
    assert api.put(f"/api/series/{sid}/episodes/2", json={"stats": {"views": 5}}).status_code == 400  # not linked
    assert api.put(f"/api/series/{sid}/episodes/1", json={"stats": {"views": -1}}).status_code == 400
    assert api.put(f"/api/series/{sid}/episodes/1", json={"hook": "Mine"}).json()["log_source"] == "manual"

    # a written episode keeps its number: discarding a planned one below it is refused (R8)
    store.update_episode(sid, 3, status="written")
    refused = api.post(f"/api/series/{sid}/episodes/discard", json={"numbers": [2]})
    assert refused.status_code == 400 and "episode 3 is already written" in refused.json()["detail"]
    assert [e["number"] for e in store.list_episodes(sid)] == [1, 2, 3, 4]
    store.update_episode(sid, 3, status="planned")

    # discard planned only; data charts come from the vault (stubbed: no network in tests)
    assert api.post(f"/api/series/{sid}/episodes/discard", json={"numbers": [1, 2]}).json() == {"discarded": 1}
    import vault

    def fake_data_fetch(source: str, indicator: str, entity: str) -> dict:
        if source != "worldbank":
            raise LookupError(source)
        return {"id": f"{source}:{indicator}:{entity}", "kind": "data", "origin": source}

    monkeypatch.setattr(vault, "data_fetch", fake_data_fetch)
    body = {"source": "worldbank", "indicator_id": "SP.POP.TOTL"}
    attached = api.post(f"/api/series/{sid}/episodes/1/data", json=body)
    assert attached.status_code == 200
    assert [a["id"] for a in attached.json()["assets"]] == ["worldbank:SP.POP.TOTL:World"]
    body["source"] = "nope"
    assert api.post(f"/api/series/{sid}/episodes/1/data", json=body).status_code == 404
    assert api.post(f"/api/series/{sid}/concepts/suggest").json()["kind"] == "llm"
    assert api.get(f"/api/series/{sid}/concepts/suggested").status_code == 404
    assert any(s["id"] == sid for s in api.get("/api/series").json())


def test_handoff_refuses_an_episode_whose_batch_is_still_running(api, monkeypatch) -> None:
    from types import SimpleNamespace

    from ui import server

    live: dict[str, SimpleNamespace] = {}

    def submit(kind: str, title: str, args: list[str], meta: dict | None = None) -> SimpleNamespace:
        job = SimpleNamespace(kind=kind, status="queued", meta=meta or {})
        job.public = lambda: {"id": f"job{len(live)}", "kind": kind, "title": title}
        live[f"job{len(live)}"] = job
        return job

    monkeypatch.setattr(server.jobs, "jobs", live)
    monkeypatch.setattr(server.jobs, "submit", submit)
    sid = api.post("/api/series", json={"name": "Game Theory in 60", "bible": BIBLE}).json()["id"]
    store.add_episode(sid, "Payoff matrices")
    store.add_episode(sid, "Dominant strategies")
    body = {"numbers": [1], "mode": "scripts"}
    assert api.post(f"/api/series/{sid}/handoff", json=body).status_code == 200
    assert live["job0"].meta == {"series": [f"{sid}:1"]}
    again = api.post(f"/api/series/{sid}/handoff", json={"numbers": [1, 2], "mode": "render"})
    assert again.status_code == 409 and "episode 1 is already handed off" in again.json()["detail"]
    live["job0"].status = "running"
    assert api.post(f"/api/series/{sid}/handoff", json=body).status_code == 409
    assert api.post(f"/api/series/{sid}/handoff", json={"numbers": [2], "mode": "scripts"}).status_code == 200
    live["job0"].status = "failed"  # the batch ended without writing it: hand it off again
    assert api.post(f"/api/series/{sid}/handoff", json=body).status_code == 200


def test_edit_from_a_written_episode(api, tmp_path, monkeypatch) -> None:
    """A written episode opens in the Stitching Room with its script lines, the bible's settings and the stamp."""
    import common
    from common import slugs, write_json
    from editor import project

    monkeypatch.setattr(common, "PROJECTS", tmp_path / "projects")
    monkeypatch.setattr(project, "PROJECTS", tmp_path / "projects")
    monkeypatch.setattr(slugs, "existing_slugs", lambda: set())
    sid = api.post("/api/series", json={"name": "Game Theory in 60", "bible": BIBLE}).json()["id"]
    store.add_episode(sid, "The stable square")
    assert api.post("/api/edit", json={"series": f"{sid}:1"}).status_code == 400  # no script yet
    assert api.post("/api/edit", json={"series": f"{sid}:9"}).status_code == 404
    assert api.post("/api/edit", json={"series": "Bad Id:1"}).status_code == 400
    write_json(tmp_path / "projects" / "ep-one" / "script.json", SCRIPT)
    api.post(f"/api/series/{sid}/episodes/1/link", json={"slug": "ep-one"})
    plan = api.post("/api/edit", json={"series": f"{sid}:1"}).json()
    assert plan["title"] == "The stable square" and plan["series"] == {"id": sid, "episode": 1}
    assert plan["lines"] == [s["narration"] for s in SCRIPT["scenes"]] and plan["target_sec"] == 50
    assert plan["style"] == "concept_explainer" and plan["aspect"] == "9:16" and plan["status"] == "draft"


def test_edit_from_an_episode_keeps_its_chart(api, tmp_path, monkeypatch) -> None:
    """The episode's data chart survives the hand-over to the Stitching Room: chart scene, record and credit."""
    import common
    from common import assets, slugs, write_json
    from editor import build, project

    monkeypatch.setattr(common, "PROJECTS", tmp_path / "projects")
    monkeypatch.setattr(project, "PROJECTS", tmp_path / "projects")
    monkeypatch.setattr(slugs, "existing_slugs", lambda: set())
    rec = {**CHART, "license_code": "wb-cc-by", "attribution_required": True, "page_url": "https://data.worldbank.org/"}
    sid = api.post("/api/series", json={"name": "Game Theory in 60", "bible": BIBLE}).json()["id"]
    store.add_episode(sid, "The stable square", assets=[rec])
    scenes = [dict(s) for s in SCRIPT["scenes"]]
    scenes[2].update(visual=assets.chart_visual(rec), asset=rec["id"])
    write_json(tmp_path / "projects" / "ep-chart" / "script.json", {**SCRIPT, "scenes": scenes, "assets": [rec]})
    api.post(f"/api/series/{sid}/episodes/1/link", json={"slug": "ep-chart"})
    plan = api.post("/api/edit", json={"series": f"{sid}:1"}).json()
    assert [c["record"]["id"] for c in plan["charts"]] == [rec["id"]]
    assert plan["charts"][0]["text"] == plan["lines"][2]
    script, _ = build.draft(plan)
    chart = script["scenes"][2]
    assert chart["visual"]["type"] == "chart" and chart["asset"] == rec["id"]
    used = build.used_records(plan, script)
    assert [r["id"] for r in used] == [rec["id"]]
    assert assets.apply_credits(script, used) and script["scenes"][-1]["beat"] == "credits"
    plan["lines"][2] = "An edited line has no chart any more."
    assert "asset" not in build.draft(plan)[0]["scenes"][2]
