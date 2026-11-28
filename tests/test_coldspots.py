"""Cold Spot detector (lane D): rule thresholds, timing choice, fix invariants, the API with undo."""

from __future__ import annotations

import copy
from typing import Any

from pipeline import coldspots as cs

BODY = "Prices that end in ninety nine feel much cheaper than they really are."  # 13 words


def scene(narration: str = BODY, vtype: str = "diagram", beat: str = "body", hold: float = 0, **visual: Any) -> dict:
    s: dict[str, Any] = {"beat": beat, "narration": narration, "visual": {"type": vtype, "heading": "Price", **visual}}
    if hold:
        s["hold_sec"] = hold
    return s


def script(*scenes: dict, **kw: Any) -> dict:
    return {"title": "Why 99", "style": "concept_explainer", "cover_text": "Why 99 works", "scenes": list(scenes), **kw}


def spots(s: dict, timing: dict | None = None, kind: str | None = None) -> list[dict]:
    return [x for x in cs.check(s, timing)["spots"] if kind is None or x["kind"] == kind]


def measured(durs: list[float]) -> dict:
    t, rows = 0.0, []
    for i, d in enumerate(durs):
        rows.append({"index": i, "start": t, "end": t + d})
        t += d
    return {"total_duration_sec": t, "scenes": rows}


def fix_of(spot: dict, kind: str) -> dict:
    return next(f for f in spot["fixes"] if f["kind"] == kind)


# ------------------------------------------------------------------ timing
def test_estimated_and_measured_timing() -> None:
    s = script(scene(), scene(hold=6), scene("", hold=0))
    r = cs.check(s)
    assert r["timing"] == "estimated" and r["disclaimer"] == cs.DISCLAIMER
    assert [round(x["end"] - x["start"], 2) for x in r["scenes"]] == [round(13 / 2.6, 2), 6.0, 1.0]
    assert r["scenes"][1]["start"] == round(13 / 2.6 + cs.GAP_SEC, 2)
    fast = cs.check({**s, "voice": {"rate": "+30%"}})
    assert fast["scenes"][0]["end"] == round(13 / (2.6 * 1.3), 2)
    m = cs.check(s, measured([4, 5, 2.5]))
    assert m["timing"] == "measured" and [x["end"] for x in m["scenes"]] == [4, 9, 11.5]
    assert cs.check(s, measured([4, 5, 2.5, 2.5]))["timing"] == "measured"  # make_video's credits card
    bad = cs.check(s, measured([4]))
    assert bad["timing"] == "estimated" and "does not match" in bad["timing_note"]


# ------------------------------------------------------------------ rules
def test_slow_hook_filler_is_frozen_and_drop_filler_clears_it() -> None:  # AC 1
    s = script(scene("In this video we will talk about why prices end in 99 and trick you.", beat="hook"),
               scene(), scene(), scene())  # fmt: skip
    hook = spots(s, kind="slow_hook")
    assert len(hook) == 1 and hook[0]["severity"] == "frozen" and "In this video" in hook[0]["message"]
    fixed = cs.apply_fix(s, hook[0], fix_of(hook[0], "drop_filler"))
    assert fixed["scenes"][0]["narration"] == "Why prices end in 99 and trick you."
    assert not spots(fixed, kind="slow_hook")
    assert s["scenes"][0]["narration"].startswith("In this video")  # pure: the input is untouched


def test_drop_filler_needs_three_words_left_and_english() -> None:
    s = script(scene("Hey guys, welcome back.", beat="hook"), scene())
    assert spots(s, kind="slow_hook")[0]["fixes"] == []
    assert not spots({**s, "language": "hinglish"}, kind="slow_hook")
    assert not spots(script(scene("So many prices end in 99 for a reason.", beat="hook")), kind="slow_hook")


def test_slow_hook_long_sentence_and_missing_cover() -> None:
    long = "Every single price you see in a shop that ends in ninety nine is a small trick on you."
    s = script(scene(long, beat="hook"), scene())
    assert "19 words" in spots(s, kind="slow_hook")[0]["message"]
    assert not spots(script(scene(" ".join(long.split()[:14]) + ".", beat="hook"), scene()), kind="slow_hook")
    bare = script(scene("Ninety nine feels cheaper.", beat="hook", heading=""), scene())
    bare["cover_text"] = ""
    hook = spots(bare, kind="slow_hook")[0]
    fixed = cs.apply_fix(bare, hook, fix_of(hook, "set_cover"))
    assert fixed["cover_text"] == "Ninety nine feels cheaper"
    assert not spots(fixed, kind="slow_hook")


def test_long_scene_edges_and_split_keeps_every_word() -> None:  # AC 2
    assert not spots(script(scene("Short line here.", "diagram"), scene("Short line here.", "headline", hold=5.9)),
                     kind="long_scene")  # fmt: skip
    over = spots(script(scene("Short line here.", "diagram"), scene("Short line here.", "headline", hold=6.1)),
                 kind="long_scene")  # fmt: skip
    assert len(over) == 1 and over[0]["severity"] == "chilly" and "over 6 s" in over[0]["message"]
    narr = "The shop knows you read left to right, so the first digit wins. Nine looks small, and you buy."
    s = script(scene(), scene(narr, "headline", hold=7.8), scene())
    got = {x["kind"]: x for x in spots(s) if x["scene"] == 1}
    assert {"long_scene", "low_motion"} <= set(got)
    assert "7.8 s" in got["long_scene"]["message"] and got["low_motion"]["severity"] == "frozen"
    fixed = cs.apply_fix(s, got["long_scene"], fix_of(got["long_scene"], "split_scene"))
    a, b = fixed["scenes"][1], fixed["scenes"][2]
    assert len(fixed["scenes"]) == 4 and f"{a['narration']} {b['narration']}" == narr
    assert a["narration"].endswith("wins.") and a["visual"]["type"] == "headline"
    assert b["visual"]["type"] in cs.ensure_concrete.__globals__["CONCRETE"]
    assert round(a["hold_sec"] + b["hold_sec"], 1) == 7.8


def test_split_reuses_video_and_flips_image() -> None:
    narr = "The clip shows the first shelf in the shop, then the second shelf with the cheaper looking prices."
    vid = script(scene(), scene(narr, "video", src="p/a.mp4", trim_start=1.0, hold=9), scene())
    sp = spots(vid, kind="long_scene")[0]
    out = cs.apply_fix(vid, sp, fix_of(sp, "split_scene"))
    assert out["scenes"][2]["visual"]["src"] == "p/a.mp4" and out["scenes"][2]["visual"]["trim_start"] > 1.0
    img = script(scene(), scene(narr, "image", src="p/a.jpg", ken_burns="in", hold=9), scene())
    sp = spots(img, kind="long_scene")[0]
    assert cs.apply_fix(img, sp, fix_of(sp, "split_scene"))["scenes"][2]["visual"]["ken_burns"] == "out"
    assert not any(f["kind"] == "split_scene" for f in spots(script(scene("Too short to split.", "headline", hold=8)),
                                                               kind="long_scene")[0]["fixes"])  # fmt: skip


def test_trim_hold_fits_the_limit() -> None:
    s = script(scene(), scene("Short line here.", "image", src="a.jpg", hold=8), scene())
    sp = spots(s, kind="long_scene")[0]
    fixed = cs.apply_fix(s, sp, fix_of(sp, "trim_hold"))
    assert fixed["scenes"][1]["hold_sec"] == 5.0
    assert not spots(fixed, kind="long_scene")


def test_text_heavy_edges_and_cut_text_keeps_narration() -> None:  # AC 3
    twelve = " ".join(["word"] * 12)
    assert not spots(script(scene(hold=6, heading=twelve)), kind="text_heavy")
    assert spots(script(scene(hold=6, heading=twelve + " more")), kind="text_heavy")
    items = ["cheap looking price", "left digit wins", "nine is small", "brain rounds down", "shops know", "you buy"]
    s = script(scene(), scene(vtype="bullets", items=items, hold=6), scene())
    sp = spots(s, kind="text_heavy")[0]
    assert "6 bullets" in sp["message"]
    fixed = cs.apply_fix(s, sp, fix_of(sp, "cut_text"))
    assert fixed["scenes"][1]["visual"]["items"] == items[:3]
    assert fixed["scenes"][1]["narration"] == s["scenes"][1]["narration"]
    assert not spots(fixed, kind="text_heavy")
    fast = spots(script(scene("Two words.", heading="one two three four five six seven eight nine ten")),
                 kind="text_heavy")  # fmt: skip
    assert fast and "per second" in fast[0]["message"]


def test_low_motion_rules_and_fixes() -> None:
    assert not spots(script(scene("Short line.", "image", src="a.jpg", hold=6)), kind="low_motion")  # Ken Burns moves
    assert not spots(script(scene("Short line.", "image", hold=6)), kind="low_motion")  # make_video fetches the photo
    still = script(scene(), scene("Short line.", "image", src="a.jpg", ken_burns="none", hold=4.5))
    sp = spots(still, kind="low_motion")[0]
    assert sp["severity"] == "chilly"
    assert cs.apply_fix(still, sp, fix_of(sp, "add_motion"))["scenes"][1]["visual"]["ken_burns"] == "in"
    clip = script(scene(), scene("Short line.", "video", src="a.mp4", motion=0.05, hold=5))
    sp = spots(clip, kind="low_motion")[0]
    moved = cs.apply_fix(clip, sp, fix_of(sp, "add_motion"))
    assert moved["scenes"][1]["visual"]["punch_in"] is True and not spots(moved, kind="low_motion")
    assert not spots(
        script(scene(), scene("Short line.", "video", src="a.mp4", motion=0.08, hold=5)), kind="low_motion"
    )
    quote = script(scene(), scene("Short line.", "quote", text="Nine is small", hold=5))
    sp = spots(quote, kind="low_motion")[0]
    drawn = cs.apply_fix(quote, sp, fix_of(sp, "make_concrete"))
    assert drawn["scenes"][1]["visual"]["type"] not in cs.TEXT_FIRST and not spots(drawn, kind="low_motion")
    lemo = script(scene(), scene("Short line.", "image", src="a.jpg", ken_burns="none", hold=5), style="lemo_newsreel")
    assert spots(lemo, kind="low_motion")[0]["fixes"] == []  # add_motion is a Remotion feature


def test_pacing_dip_on_measured_timing() -> None:  # AC 4
    n = 13  # words per BODY scene
    s = script(*[scene() for _ in range(5)])
    durs = [n / 2.6] * 4 + [n / 1.2]
    sp = spots(s, measured(durs), kind="pacing_dip")
    assert len(sp) == 1 and sp[0]["scene"] == 4 and "1.2 words/s" in sp[0]["message"] and "2.6" in sp[0]["message"]
    assert not spots(s, measured([n / 2.6] * 4 + [n / 2.0]), kind="pacing_dip")  # 0.77x, 1.5 s quiet: both at the edge
    few = spots(script(*[scene() for _ in range(3)]), measured([5, 5, 11]), kind="pacing_dip")
    assert "words/s" not in few[0]["message"] and "no voice" in few[0]["message"]  # < 4 scenes: silence rule only


def test_silence_and_exclusions() -> None:
    s = script(scene(), scene("Short line here.", hold=3.5), scene())
    assert spots(s, kind="pacing_dip")  # ~2.3 s of silence
    calm = script(scene(), scene("Short line here.", beat="outro", hold=9), scene("", beat="credits", hold=9))
    assert [x["kind"] for x in spots(calm)] == []


def test_ids_are_stable_and_warmth_is_bounded() -> None:
    narr = "The shop knows you read left to right, so the first digit wins. Nine looks small, and you buy."
    s = script(*[scene(narr, "headline", hold=12, heading=" ".join(["w"] * 14)) for _ in range(6)], cover_text="")
    a, b = cs.check(s), cs.check(copy.deepcopy(s))
    assert [x["id"] for x in a["spots"]] == [x["id"] for x in b["spots"]]
    assert all(x["id"] == f"s{x['scene']}-{x['kind']}" for x in a["spots"])
    assert a["warmth"] == 0 and cs.check(script(scene(), scene()))["warmth"] == 100
    assert all(set(x) >= {"id", "kind", "severity", "scene", "start", "end", "message", "fixes"} for x in a["spots"])


def test_forty_scenes_check_fast() -> None:
    import time

    s = script(*[scene(BODY, "headline", hold=7) for _ in range(40)])
    t = time.perf_counter()
    cs.check(s)
    assert time.perf_counter() - t < 0.3


# ------------------------------------------------------------------ API
def test_api_check_fix_stale_busy_and_undo(tmp_path: Any, monkeypatch: Any) -> None:  # AC 5, 6
    import json
    import os
    from types import SimpleNamespace

    from fastapi.testclient import TestClient

    from ui import routes_coldspots, server

    monkeypatch.setattr(routes_coldspots, "PROJECTS", tmp_path)
    monkeypatch.setattr(server.jobs, "jobs", {})
    proj = tmp_path / "why-99"
    proj.mkdir()
    items = ["cheap looking price", "left digit wins", "nine is small", "brain rounds down", "shops know", "you buy"]
    body = script(scene("In this video we will talk about why prices end in 99 and trick you.", beat="hook"),
                  scene(vtype="bullets", items=items, hold=6), scene(), scene())  # fmt: skip
    raw = json.dumps(body, indent=4).encode()  # not the router's own format: undo must give these exact bytes back
    (proj / "script.json").write_bytes(raw)
    c = TestClient(server.app, base_url="http://127.0.0.1:8765")
    h = {"X-VF-Token": server.TOKEN}
    assert c.get("/api/coldspots/why-99").status_code == 401
    assert c.get("/api/coldspots/nope", headers=h).status_code == 404
    assert c.get("/api/coldspots/bad slug", headers=h).status_code == 400
    r = c.get("/api/coldspots/why-99", headers=h).json()
    assert r["timing"] == "estimated" and r["disclaimer"] == cs.DISCLAIMER and r["can_undo"] is False
    assert {"s0-slow_hook", "s1-text_heavy"} <= {x["id"] for x in r["spots"]}
    for bad in ({"spot_id": "s0-slow_hook", "fix": "rm_rf"}, {"spot_id": "../x", "fix": "cut_text"}):
        assert c.post("/api/coldspots/why-99/fix", json=bad, headers=h).status_code == 400
    assert c.post("/api/coldspots/why-99/fix", json={"spot_id": "s1-text_heavy", "fix": "drop_filler"},
                  headers=h).status_code == 409  # fmt: skip
    monkeypatch.setattr(server.jobs, "jobs", {"j": SimpleNamespace(meta={"slug": "why-99"}, status="running")})
    busy = c.post("/api/coldspots/why-99/fix", json={"spot_id": "s1-text_heavy", "fix": "cut_text"}, headers=h)
    assert busy.status_code == 409 and "render" in busy.json()["detail"]
    monkeypatch.setattr(server.jobs, "jobs", {})
    done = c.post("/api/coldspots/why-99/fix", json={"spot_id": "s1-text_heavy", "fix": "cut_text"}, headers=h).json()
    assert done["script"]["scenes"][1]["visual"]["items"] == items[:3] and done["report"]["can_undo"]
    assert "s1-text_heavy" not in {x["id"] for x in done["report"]["spots"]}
    assert c.post("/api/coldspots/why-99/fix", json={"spot_id": "s1-text_heavy", "fix": "cut_text"},
                  headers=h).status_code == 409  # stale click  # fmt: skip
    back = c.post("/api/coldspots/why-99/undo", headers=h)
    assert back.status_code == 200 and (proj / "script.json").read_bytes() == raw
    assert c.post("/api/coldspots/why-99/undo", headers=h).status_code == 404
    # measured once a voice run is newer than script.json, estimated again after the next edit
    timing = proj / "assets" / "timing.json"
    timing.parent.mkdir()
    timing.write_text(json.dumps(measured([3, 6, 5, 5])), encoding="utf-8")
    st = (proj / "script.json").stat().st_mtime
    os.utime(timing, (st + 5, st + 5))
    m = c.get("/api/coldspots/why-99", headers=h).json()
    assert m["timing"] == "measured" and m["scenes"][1]["end"] == 9
    os.utime(timing, (st - 5, st - 5))
    assert c.get("/api/coldspots/why-99", headers=h).json()["timing"] == "estimated"


def test_undo_rotates_ten_slots(tmp_path: Any, monkeypatch: Any) -> None:
    from ui import routes_coldspots

    proj = tmp_path / "p"
    proj.mkdir()
    for i in range(12):
        routes_coldspots._push_undo(proj, f"v{i}".encode())
    files = sorted((proj / ".coldspots").glob("undo-*.json"))
    assert len(files) == 10 and routes_coldspots._stack(proj)[-1] == 1  # slots 0 and 1 were overwritten
    assert (proj / ".coldspots" / "undo-1.json").read_bytes() == b"v11"
