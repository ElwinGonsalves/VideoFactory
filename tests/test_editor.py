"""Own-assets editor (lane A): uploads, quality, beats, matching, fit, decisions, voice alignment, router.

No network and no LLM: providers are fakes, and every media file is generated in tmp_path.
"""

from __future__ import annotations

import io
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import soundfile as sf
from PIL import Image

from common import which
from editor import beats, fit, match, plan, project, quality, uploads

SCRIPT = (
    "The prisoner's dilemma starts with two suspects in separate rooms. Each can stay silent or betray the other one. "
    "If both stay silent, both get a short sentence and walk out soon. If one betrays, the traitor walks free today. "
    "If both betray, both serve a long time behind bars. That is why rational players end up worse off together."
)


@pytest.fixture()
def projects(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "projects"
    root.mkdir()
    monkeypatch.setattr(project, "PROJECTS", root)
    return root


def _png(w: int, h: int, seed: int = 0) -> bytes:
    rng = np.random.default_rng(seed)
    arr = (rng.random((h, w, 3)) * 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, "PNG")
    return buf.getvalue()


def _clip(path: Path, sec: float = 4.0) -> Path:
    subprocess.run([which("ffmpeg"), "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=size=320x240:rate=30:duration={sec}",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", str(path)], check=True)  # fmt: skip
    return path


def _new(slug: str = "demo") -> dict[str, Any]:
    project.project_dir(slug).mkdir(parents=True, exist_ok=True)
    return project.save(slug, project.new_plan(slug, "Demo"))


def _up(p: dict[str, Any], name: str, data: bytes, role: str | None = None) -> dict[str, Any]:
    return uploads.save_stream(p, io.BytesIO(data), name, role_hint=role)


# ------------------------------------------------------------------ uploads (AC 1, 3)
def test_upload_records_are_user_owned_with_sha_ids(projects: Path, tmp_path: Path) -> None:
    p = _new()
    for i in range(3):
        _up(p, f"photo_{i}.png", _png(1080, 1920, i))
    for i in range(2):
        _up(p, f"clip{i}.mp4", _clip(tmp_path / f"c{i}.mp4", 2 + i).read_bytes())
    wav = io.BytesIO()
    sf.write(wav, np.zeros(48000 * 6, np.float32), 48000, format="WAV")
    _up(p, "song.wav", wav.getvalue())
    assert len(p["assets"]) == 6
    assert all(a["license_code"] == "user-owned" and a["id"].startswith("upload:") for a in p["assets"])
    assert all(len(a["id"].split(":")[1]) == 16 for a in p["assets"])
    assert all("quality" in a for a in p["assets"])
    assert p["music"]["asset"] == p["assets"][-1]["id"]
    assert all(
        not Path(a["stored"]).name.startswith(("photo", "clip", "song")) for a in p["assets"]
    )  # names never paths


def test_upload_limits_and_types(projects: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = _new()
    with pytest.raises(uploads.UploadError) as e:
        _up(p, "notes.exe", b"MZ")
    assert e.value.status == 415
    monkeypatch.setitem(project.SIZE_LIMIT, "image", 1000)
    with pytest.raises(uploads.UploadError) as e:
        _up(p, "big.png", _png(200, 200))
    assert e.value.status == 413
    assert not list((project.project_dir("demo") / "uploads").glob("*.part"))  # our temp file is gone
    junk = _up(p, "broken.png", b"not an image at all")
    assert junk["excluded"] and junk["quality"]["issues"][0]["code"] == "unreadable"


def test_duplicate_upload_is_recommended_and_drop_keeps_both_files(projects: Path) -> None:
    p = _new()
    data = _png(1080, 1920, 7)
    a = _up(p, "a.png", data)
    b = _up(p, "a copy.png", data)
    assert a["id"] != b["id"] and b["id"].startswith(a["id"])
    p["lines"] = ["one line about a png", "another line"]
    p["matches"] = [
        {"line": 0, "asset": b["id"], "source": "keyword"},
        {"line": 1, "asset": None, "source": "generated"},
    ]
    recs = plan.recommendations(p, [], {"cut_lines": []})
    dup = [r for r in recs if r["code"] == "duplicate"]
    assert len(dup) == 1 and dup[0]["asset"] == b["id"]
    p["recommendations"] = recs
    p["target_sec"] = 45
    plan.apply_decisions(p, [{"id": dup[0]["id"], "status": "approved"}])
    assert all(m["asset"] != b["id"] for m in p["matches"])
    assert project.asset(p, b["id"])["excluded"] is True
    assert Path(a["stored"]).exists() and Path(b["stored"]).exists()  # nothing is deleted


# ------------------------------------------------------------------ quality (AC 2)
def test_quality_low_res_crop_loss_and_focus(projects: Path, tmp_path: Path) -> None:
    p = _new()
    small = _up(p, "tiny.png", _png(400, 300, 1))
    tall = _up(p, "tall.png", _png(1080, 1920, 2))
    wide = _up(p, "wide.png", _png(1920, 1080, 3))
    work = tmp_path / "work"
    q_small = quality.check(small, Path(small["stored"]), "9:16", work)
    q_tall = quality.check(tall, Path(tall["stored"]), "9:16", work)
    q_wide = quality.check(wide, Path(wide["stored"]), "9:16", work)
    assert any(i["code"] == "low_res" and i["severity"] == "drop" for i in q_small["issues"])
    assert q_tall["crop_loss"] == 0 and not any(i["code"] == "aspect_crop" for i in q_tall["issues"])
    assert q_wide["crop_loss"] >= 0.68 and 0.2 <= q_wide["focus"]["x"] <= 0.8
    small["quality"], tall["quality"], wide["quality"] = q_small, q_tall, q_wide
    recs = plan.recommendations(p, [], {"cut_lines": []})
    assert any(r["code"] == "low_res" and r["asset"] == small["id"] for r in recs)
    assert any(r["action"] == "recrop" and r["asset"] == wide["id"] for r in recs)


def test_edge_focus_finds_the_detail_and_clamps() -> None:
    g = np.zeros((64, 64), np.float32)
    g[40:60, 44:60] = np.indices((20, 16)).sum(axis=0) % 2 * 255  # a busy patch bottom-right
    x, y = quality.edge_focus(g)
    assert x > 0.6 and y > 0.6 and x <= 0.8 and y <= 0.8
    assert quality.crop_loss(1080, 1920, "9:16") == 0


def test_near_duplicate_by_perceptual_hash(tmp_path: Path) -> None:
    img = Image.fromarray((np.indices((256, 256)).sum(axis=0) % 256).astype(np.uint8))
    resized = img.resize((180, 180))
    h1 = quality.phash(np.asarray(img, np.float32))
    h2 = quality.phash(np.asarray(resized, np.float32))
    assert quality.hamming(h1, h2) <= quality.NEAR_DUP_BITS
    vis = [
        {"id": "a", "kind": "image", "quality": {"phash": h1}},
        {"id": "b", "kind": "image", "quality": {"phash": h2}},
    ]
    assert quality.near_duplicates(vis) == [("b", "a", quality.hamming(h1, h2))]


def test_clip_too_short_and_motion(projects: Path, tmp_path: Path) -> None:
    p = _new()
    c = _up(p, "blink.mp4", _clip(tmp_path / "b.mp4", 0.6).read_bytes())
    q = quality.check(c, Path(c["stored"]), "9:16", tmp_path / "w")
    assert any(i["code"] == "too_short" for i in q["issues"])
    long = _up(p, "pan.mp4", _clip(tmp_path / "p.mp4", 3).read_bytes())
    q2 = quality.check(long, Path(long["stored"]), "9:16", tmp_path / "w")
    assert q2["motion_profile"] and 0 <= q2["motion"] <= 1


# ------------------------------------------------------------------ beats (AC 8)
def _click_track(bpm: float, sec: float, sr: int = beats.SR) -> np.ndarray:
    y = np.zeros(int(sec * sr), np.float32)
    period = 60 / bpm
    click = (np.hanning(200) * np.sin(np.arange(200) * 0.9)).astype(np.float32)
    for k in range(int(sec / period)):
        i = int((0.1 + k * period) * sr)
        y[i : i + 200] += click
    return y


def test_beat_detection_on_a_120_bpm_click_track(tmp_path: Path) -> None:
    path = tmp_path / "click.wav"
    sf.write(str(path), _click_track(120, 20), beats.SR)
    b = beats.analyse(path)
    assert abs(b["bpm"] - 120) < 3
    assert b["confidence"] >= beats.MIN_CONFIDENCE
    truth = 0.1 + np.arange(40) * 0.5
    assert np.mean([np.min(np.abs(truth - t)) < 0.06 for t in b["beats"][:30]]) >= 0.9
    cuts = [1.32, 3.05, 5.61, 7.2, 9.88]
    snapped = beats.snap_cuts(cuts, b["beats"])
    near = [np.min(np.abs(np.asarray(b["beats"]) - s)) < 0.06 for s in snapped]
    assert np.mean(near) >= 0.6
    assert all(s >= c - 1e-6 for s, c in zip(snapped, cuts, strict=True))  # never earlier


def test_snap_cuts_rules() -> None:
    grid = [0.5 * k for k in range(40)]
    assert beats.snap_cuts([1.2, 2.9], grid) == [1.5, 3.5]  # +0.3, then 2.9 + 0.3 carried = 3.2 -> 3.5
    assert beats.snap_cuts([1.1], grid) == [1.1]  # next beat 0.4 s away: stays
    assert beats.snap_cuts([], grid) == []
    silent = beats.detect(np.zeros(beats.SR * 6, np.float32))
    assert silent["confidence"] == 0 and silent["beats"] == []


# ------------------------------------------------------------------ matching (AC 4)
LINES = ["a chess board with pieces", "two prisoners in a cell", "a handshake deal", "money on a table", "the end"]


def _vis(i: int, desc: str) -> dict[str, Any]:
    return {"id": f"upload:{i:016d}", "kind": "image", "description": desc, "tags": [], "order": i, "title": desc}


class FakeLLM:
    def __init__(self, out: Any) -> None:
        self.out = out

    def generate_json(self, *_a: Any, **_k: Any) -> Any:
        if isinstance(self.out, Exception):
            raise self.out
        return self.out


def test_pins_win_with_and_without_the_model() -> None:
    vis = [_vis(0, "chess board pieces"), _vis(1, "prison cell bars"), _vis(2, "handshake")]
    pins = {vis[0]["id"]: 3}
    llm = FakeLLM(
        {
            "matches": [
                {"line": 3, "asset": vis[1]["id"], "score": 0.9},
                {"line": 0, "asset": vis[0]["id"], "score": 0.9},
            ]
        }
    )
    for provider in (llm, None):
        out, _unmatched, _ = match.match(LINES, vis, pins, provider=provider)
        assert out[3]["asset"] == vis[0]["id"] and out[3]["source"] == "pinned"
        assert sum(1 for m in out if m["asset"] == vis[0]["id"]) == 1


def test_model_matches_are_filtered_and_fall_back_to_keywords() -> None:
    vis = [_vis(0, "chess board pieces"), _vis(1, "prison cell bars")]
    llm = FakeLLM({"matches": [{"line": 0, "asset": "upload:nope", "score": 1}, {"line": 1, "asset": vis[1]["id"], "score": 0.2},
                               {"line": 2, "asset": vis[0]["id"], "score": 0.8}, {"line": 2, "asset": vis[1]["id"], "score": 0.7}]})  # fmt: skip
    out, unmatched, _ = match.match(LINES, vis, {}, provider=llm)
    assert out[2]["asset"] == vis[0]["id"] and out[0]["asset"] is None and out[1]["asset"] is None
    assert unmatched == [vis[1]["id"]]
    from llm.providers import LLMError

    out, unmatched, notes = match.match(LINES, vis, {}, provider=FakeLLM(LLMError("quota")))
    assert out[0]["asset"] == vis[0]["id"] and out[0]["source"] == "keyword" and notes


def test_order_lock_keeps_upload_order() -> None:
    vis = [_vis(0, "money"), _vis(1, "chess"), _vis(2, "handshake")]
    out, unmatched, _ = match.match(LINES, vis, {}, order_lock=True)
    lines = [next(m["line"] for m in out if m["asset"] == v["id"]) for v in vis]
    assert lines == sorted(lines) and not unmatched


def test_unmatched_visuals_become_drop_recommendations() -> None:
    vis = [_vis(0, "chess board pieces"), _vis(1, "a sunset over the beach")]
    out, unmatched, _ = match.match(LINES, vis, {})
    assert unmatched == [vis[1]["id"]]
    p = {"assets": [{**v, "role": "visual", "quality": {"issues": []}} for v in vis], "lines": LINES, "target_sec": 45,
         "recommendations": []}  # fmt: skip
    recs = plan.recommendations(p, unmatched, {"cut_lines": []})
    assert [r["code"] for r in recs] == ["unmatched"] and recs[0]["action"] == "drop"


# ------------------------------------------------------------------ fit (AC 5)
def test_fit_speeds_up_then_suggests_cuts_longest_first() -> None:
    lines = [" ".join(["word"] * n) for n in (20, 30, 25, 18, 22, 28)]  # 143 words ~ 55 s at +0%
    f = fit.plan_fit(lines, [False] * 6, [0] * 6, 45, rate="+0%")
    assert f["rate"] == "+15%"
    assert f["cut_lines"][0] == 1  # the 30-word line first
    kept = [x for i, x in enumerate(lines) if i not in f["cut_lines"]]
    assert fit.speech_sec(kept, 15) + fit.TAIL <= 45


def test_spoken_words_count_numbers_and_joined_words() -> None:
    assert fit.spoken_words("Study‑Study gives (3,3), Player 1’s score") == 8
    assert fit.spoken_words("It's a 2×2 table") == 5


def test_fit_holds_never_pass_the_target() -> None:
    lines = ["short line here now"] * 6
    for target in (15, 45, 60):
        f = fit.plan_fit(lines, [True] * 6, [1.0] * 6, target)
        assert f["estimated_sec"] <= target
        assert all(0 <= h <= fit.MAX_HOLD for h in f["holds"])
    f = fit.plan_fit(lines, [True] * 6, [1.0] * 6, 60)
    assert f["filler"] is True  # far under: one 3 s card
    voice = fit.plan_fit(lines, [False] * 6, [0] * 6, 30, voice_sec=40.0)
    assert voice["warnings"] and "40.0 s" in voice["warnings"][0]


# ------------------------------------------------------------------ decisions
def test_cut_line_decision_removes_only_that_line(projects: Path) -> None:
    p = _new()
    p.update(lines=["a b c", "d e f g h", "i j"], target_sec=15,
             matches=[{"line": i, "asset": None, "source": "generated"} for i in range(3)], pins={})  # fmt: skip
    rec = plan._rec("over_length", "cut_line", "warn", "too long", line=1, line_text="d e f g h")
    p["recommendations"] = [rec]
    plan.apply_decisions(p, [{"id": rec["id"], "status": "approved"}])
    assert p["lines"] == ["a b c", "i j"] and [m["line"] for m in p["matches"]] == [0, 1]
    with pytest.raises(ValueError):
        plan.apply_decisions(p, [{"id": "nope", "status": "approved"}])


def test_approved_drop_and_recrop_can_be_undone(projects: Path) -> None:
    p = _new()
    a = _up(p, "a.png", _png(1080, 1920, 7))
    b = _up(p, "b.png", _png(1920, 1080, 8))
    p.update(lines=["one line about a png", "another line", "a third line"], target_sec=45, pins={a["id"]: 0},
             matches=[{"line": 0, "asset": a["id"], "source": "pinned", "score": 1.0, "why": "pinned by you"},
                      {"line": 1, "asset": None, "source": "generated"},
                      {"line": 2, "asset": a["id"], "source": "keyword", "score": 0.4, "why": "png"}])  # fmt: skip
    drop = plan._rec("unmatched", "drop", "drop", "not needed", asset=a["id"])
    crop = plan._rec("aspect_crop", "recrop", "warn", "crops a lot", asset=b["id"])
    p["recommendations"] = [drop, crop]
    plan.apply_decisions(p, [{"id": drop["id"], "status": "approved"}, {"id": crop["id"], "status": "approved"}])
    assert project.asset(p, a["id"])["excluded"] and p["pins"] == {} and p["fit"]["holds"][0] == 0
    assert project.asset(p, b["id"])["crop_ok"] is True
    plan.apply_decisions(p, [{"id": drop["id"], "status": "pending"}, {"id": crop["id"], "status": "rejected"}])
    assert project.asset(p, a["id"])["excluded"] is False and p["pins"] == {a["id"]: 0}
    assert [(m["asset"], m["source"]) for m in p["matches"]] == [(a["id"], "pinned"), (None, "generated"),
                                                                 (a["id"], "keyword")]  # fmt: skip
    assert p["matches"][2]["why"] == "restored after undo" and p["fit"]["holds"][0] > 0
    assert project.asset(p, b["id"])["crop_ok"] is False
    assert "undo" not in p["recommendations"][0]


# ------------------------------------------------------------------ voice alignment (AC 6)
def _words(text: str, start: float = 0.3, step: float = 0.4) -> list[dict[str, Any]]:
    return [{"word": w, "start": round(start + i * step, 3), "end": round(start + i * step + 0.3, 3)}
            for i, w in enumerate(text.split())]  # fmt: skip


def test_align_lines_exact_and_noisy() -> None:
    from audio_pipeline.make_voice_and_subs import align_lines

    lines = ["Two suspects sit in two rooms.", "Each one can betray the other.", "Both lose in the end."]
    words = _words(" ".join(lines))
    spans = align_lines(lines, words)
    assert spans[0]["start"] == 0.0
    assert spans[1]["start"] == words[6]["start"] and spans[2]["start"] == words[12]["start"]
    assert spans[0]["end"] == pytest.approx(words[6]["start"] - 0.05)
    noisy = _words("Two suspect sit in two room. Each one can uh betray the other. Both lose in the end.")
    s2 = align_lines(lines, noisy)
    assert noisy[6]["start"] <= s2[1]["start"] <= noisy[7]["start"]
    assert s2[2]["start"] == noisy[13]["start"]


def test_user_voice_rejects_long_recordings_and_pads_holds(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from audio_pipeline import make_voice_and_subs as mv

    long = tmp_path / "long.wav"
    sf.write(str(long), np.zeros(48000 * 61, np.float32), 48000)
    with pytest.raises(ValueError, match=r"61\.0 s"):
        mv.user_voice(long, ["x"], None, tmp_path / "n.wav", "auto", "cpu")
    short = tmp_path / "short.wav"
    sf.write(str(short), np.full(48000 * 4, 0.1, np.float32), 48000)
    words = _words("one two three four five six", start=0.2, step=0.6)
    monkeypatch.setattr(mv, "transcribe_words", lambda *_a, **_k: words)
    scenes, moved = mv.user_voice(
        short, ["one two three", "four five six"], [3.0, 0.0], tmp_path / "n.wav", "auto", "cpu"
    )
    assert scenes[0]["end"] == pytest.approx(3.0, abs=0.01)  # line 1 held to 3 s
    assert moved[3]["start"] > words[3]["start"]  # later words moved by the inserted silence
    assert moved[0]["start"] == words[0]["start"]


# ------------------------------------------------------------------ mix + router
def test_mix_music_offset_seeks_the_track(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from audio_pipeline import mix_music_and_sfx as mx

    seen: list[list[str]] = []
    monkeypatch.setattr(mx, "media_duration", lambda _p: 5.0)
    monkeypatch.setattr(mx, "music_gain", lambda _p: 1.0)
    monkeypatch.setattr(mx, "run", lambda cmd, **_k: seen.append(cmd))
    monkeypatch.setattr(mx, "normalize", lambda *_a, **_k: 0.0)
    mx.mix(tmp_path / "n.wav", tmp_path / "m.wav", tmp_path / "o.wav", music_offset=0.42)
    cmd = seen[0]
    assert cmd[cmd.index("-ss") + 1] == "0.420" and cmd.index("-ss") < cmd.index("-stream_loop")


def test_video_is_a_concrete_visual() -> None:
    from pipeline.visuals import validate_script

    s = {"scenes": [{"narration": "x", "visual": {"type": "video", "src": "assets/x/media/a.mp4"}}]}
    validate_script(s)
    assert s["scenes"][0]["visual"]["type"] == "video"


def test_router_validation_and_flow(projects: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from fastapi.testclient import TestClient

    from common import slugs
    from ui import server

    monkeypatch.setattr(slugs, "existing_slugs", lambda: set())
    c = TestClient(server.app, base_url="http://127.0.0.1:8765")
    h = {"X-VF-Token": server.TOKEN}
    assert c.post("/api/edit", json={"title": "x"}).status_code == 401
    assert c.post("/api/edit", json={"title": "  "}, headers=h).status_code == 400
    r = c.post("/api/edit", json={"title": "Nash in 45 seconds"}, headers=h)
    assert r.status_code == 201
    slug = r.json()["slug"]
    assert c.get("/api/edit/../etc", headers=h).status_code in (400, 404)
    for bad in ({"target_sec": 42}, {"target_sec": 65}, {"aspect": "4:3"}, {"style": "explainroo"},
                {"voice": {"mode": "tts", "engine": "edge-tts", "voice": "en-US-AndrewNeural", "rate": "+30%"}},
                {"music": {"volume": 2}}, {"pins": {"upload:nope": 0}}):  # fmt: skip
        res = c.put(f"/api/edit/{slug}", json=bad, headers=h)
        assert res.status_code == 400, bad
    ok = c.put(f"/api/edit/{slug}", json={"script_text": SCRIPT, "target_sec": 30}, headers=h).json()
    assert ok["lines"] and ok["target_sec"] == 30
    files = [("files", ("a.png", _png(800, 800), "image/png"))]
    assert c.post(f"/api/edit/{slug}/assets", files=files, data={"owner_ok": ""}, headers=h).status_code == 400
    assert c.post(f"/api/edit/{slug}/assets", files=[("files", ("x.exe", b"MZ", "application/octet-stream"))],
                  data={"owner_ok": "true"}, headers=h).status_code == 415  # fmt: skip
    up = c.post(f"/api/edit/{slug}/assets", files=files, data={"owner_ok": "true"}, headers=h).json()
    aid = up["assets"][0]["id"]
    assert up["thumbs"][aid]
    assert c.put(f"/api/edit/{slug}", json={"pins": {aid: 99}}, headers=h).status_code == 400
    assert c.put(f"/api/edit/{slug}", json={"pins": {aid: 1}}, headers=h).json()["pins"] == {aid: 1}
    assert c.post(f"/api/edit/{slug}/build", json={}, headers=h).status_code == 400  # not planned yet


def test_script_or_style_change_needs_a_new_plan(projects: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from fastapi.testclient import TestClient

    from common import slugs
    from ui import server

    monkeypatch.setattr(slugs, "existing_slugs", lambda: set())
    c = TestClient(server.app, base_url="http://127.0.0.1:8765")
    h = {"X-VF-Token": server.TOKEN}
    slug = c.post("/api/edit", json={"title": "Stale plan"}, headers=h).json()["slug"]
    c.put(f"/api/edit/{slug}", json={"script_text": SCRIPT, "target_sec": 30}, headers=h)
    plan.run_plan(slug, use_llm=False, transcribe=False)
    planned = c.get(f"/api/edit/{slug}", headers=h).json()
    assert planned["status"] == "planned" and planned["matches"]
    same = c.put(f"/api/edit/{slug}", json={"script_text": SCRIPT, "target_sec": 35}, headers=h).json()
    assert same["status"] == "planned" and same["lines"] == planned["lines"]  # unchanged text keeps the plan
    edited = c.put(f"/api/edit/{slug}", json={"script_text": "A new first line. " + SCRIPT}, headers=h).json()
    assert edited["status"] == "draft" and edited["matches"] == [] and edited["fit"] == {}
    assert c.post(f"/api/edit/{slug}/build", json={}, headers=h).status_code == 400
    plan.run_plan(slug, use_llm=False, transcribe=False)
    restyled = c.put(f"/api/edit/{slug}", json={"style": "kinetic_type"}, headers=h).json()
    assert restyled["status"] == "draft" and restyled["matches"] == []
    assert c.post(f"/api/edit/{slug}/build", json={}, headers=h).status_code == 400
    assert c.post(f"/api/edit/{slug}/decisions", json={"decisions": [{"id": "r0", "status": "approved"}]},
                  headers=h).status_code == 400  # fmt: skip
    rec = {"id": "wikimedia:x", "kind": "image", "origin": "vault", "source": "wikimedia", "license": "CC BY-ND 4.0",
           "page_url": "https://commons.wikimedia.org/x", "url": "https://upload.wikimedia.org/x.jpg"}  # fmt: skip
    assert c.post(f"/api/edit/{slug}/vault", json={"line": 0, "record": rec}, headers=h).status_code == 403
    assert (
        c.post(f"/api/edit/{slug}/vault", json={"line": 0, "record": {**rec, "page_url": ""}}, headers=h).status_code
        == 403
    )


def test_vault_fill_follows_the_panel_commercial_switch(projects: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from fastapi.testclient import TestClient

    import vault
    from common import settings, slugs
    from ui import server

    monkeypatch.setattr(slugs, "existing_slugs", lambda: set())
    saved = settings.load()
    monkeypatch.setattr(settings, "load", lambda: {**saved, "vault": {**saved.get("vault", {}), "commercial_only": True}})
    seen: list[Any] = []

    def fake_fetch(rec: dict[str, Any], dest: Path, *, commercial_only: bool | None = None) -> dict[str, Any]:
        seen.append(commercial_only)
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "nc.png").write_bytes(_png(64, 64))
        return {**rec, "file": "nc.png"}

    monkeypatch.setattr(vault, "fetch", fake_fetch)
    monkeypatch.setattr(quality, "probe", lambda *_a: {})
    monkeypatch.setattr(quality, "check", lambda *_a: {"ok": True, "issues": []})
    c = TestClient(server.app, base_url="http://127.0.0.1:8765")
    h = {"X-VF-Token": server.TOKEN}
    slug = c.post("/api/edit", json={"title": "Boneyard switch"}, headers=h).json()["slug"]
    c.put(f"/api/edit/{slug}", json={"script_text": SCRIPT, "target_sec": 30}, headers=h)
    nc = {"id": "wikimedia:nc", "kind": "image", "origin": "vault", "source": "wikimedia", "license": "CC BY-NC 4.0",
          "page_url": "https://commons.wikimedia.org/nc", "url": "https://upload.wikimedia.org/nc.png"}  # fmt: skip
    post = lambda body: c.post(f"/api/edit/{slug}/vault", json={"line": 0, "record": nc, **body}, headers=h)  # noqa: E731
    assert post({}).status_code == 403  # absent: the saved default (commercial only) applies
    assert post({"commercial": True}).status_code == 403
    assert post({"commercial": "no"}).status_code == 400
    ok = post({"commercial": False})
    assert ok.status_code == 200 and seen == [False]
    assert ok.json()["pins"] == {"wikimedia:nc": 0}
    unknown = {**nc, "id": "wikimedia:u", "license": "all rights reserved"}
    for commercial in (False, True):
        r = c.post(f"/api/edit/{slug}/vault", json={"line": 0, "record": unknown, "commercial": commercial}, headers=h)
        assert r.status_code == 403
