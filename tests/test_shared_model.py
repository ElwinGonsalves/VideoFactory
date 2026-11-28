"""Shared data model (Wave 0): asset records and licences, credits, series store, vault search, hold_sec,
and the router seams. No network: searchers are monkeypatched; the DB is the conftest temp copy."""

from __future__ import annotations

import shutil
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import soundfile as sf

from common import ROOT, assets, db
from series import store


# ------------------------------------------------------------------ licences (AC 1-2)
@pytest.mark.parametrize(
    ("raw", "url", "code"),
    [
        ("CC BY-SA 4.0", "", "cc-by-sa"),
        ("", "https://creativecommons.org/licenses/by/4.0/", "cc-by"),
        ("https://creativecommons.org/licenses/by/4.0/", "", "cc-by"),
        ("Public domain", "", "pdm"),
        ("CC0", "", "cc0"),
        ("cc0", "", "cc0"),
        ("by-nc", "", "cc-by-nc"),
        ("CC BY-ND 2.0", "", "cc-by-nd"),
        ("CC BY-NC-SA 3.0", "", "cc-by-nc-sa"),
        ("CC BY-SA 3.0 IGO", "", "cc-by-sa"),
        ("", "", "unknown"),
        ("see page", "", "unknown"),
        ("NASA media (generally public domain; see guidelines)", "", "pd-us-gov"),
        ("http://creativecommons.org/publicdomain/mark/1.0/", "", "pdm"),
        ("No known restrictions on publication", "", "pdm"),
        ("Pixabay Content License", "", "pixabay"),
        ("sampling+", "", "sampling+"),
    ],
)
def test_normalize_license(raw: str, url: str, code: str) -> None:
    assert assets.normalize_license(raw, url) == code


def test_license_gate() -> None:
    assert assets.license_allowed("cc-by-nc", commercial_only=True) is False
    assert assets.license_allowed("cc-by-nc", commercial_only=False) is True
    for code in ("unknown", "cc-by-nd", "cc-by-nc-nd", "sampling+", "not-a-code"):
        assert assets.license_allowed(code, False) is False
    assert assets.license_allowed("cc-by-sa", True) and assets.license_allowed("user-owned", True)


def test_make_record_fills_licence_and_scrubs_keys() -> None:
    rec = assets.make_record(
        id="pixabay:1", kind="image", origin="vault", source="pixabay", license="Pixabay Content License",
        url="https://cdn.test/a.jpg?key=SECRET&w=640", page_url="https://pixabay.test/1?api_key=S2", title="x" * 300,
    )  # fmt: skip
    assert rec["license_code"] == "pixabay" and rec["commercial_ok"] and not rec["attribution_required"]
    assert "SECRET" not in rec["url"] and "w=640" in rec["url"] and "S2" not in rec["page_url"]
    assert len(rec["title"]) == 200 and rec["type"] == "image" and rec["credit"]
    with pytest.raises(ValueError, match="kind"):
        assets.make_record(id="a", origin="vault", source="nasa")
    # a vault record without a landing page has no provenance: blocked
    assert (
        assets.make_record(id="a", kind="image", origin="vault", source="x", license="CC0")["license_code"] == "unknown"
    )


# ------------------------------------------------------------------ credits (AC 3-4)
def _rec(code: str, **kw: Any) -> assets.AssetRecord:
    base = {"id": f"wikimedia:{code}", "kind": "image", "origin": "vault", "source": "wikimedia",
            "license_code": code, "title": "Chess board", "author": "Ada L.", "page_url": "https://c.test/1"}  # fmt: skip
    return assets.make_record(**{**base, **kw})


def test_credit_line() -> None:
    line = assets.credit_line(_rec("cc-by"))
    for part in ("Chess board", "Ada L.", "Wikimedia Commons", "CC BY", "https://c.test/1"):
        assert part in line
    own = assets.make_record(id="upload:1", kind="image", origin="upload", source="upload", license_code="user-owned")
    assert assets.credit_line(own) == ""


def test_credits_block_dedupes_and_caps() -> None:
    a = _rec("cc-by")
    block = assets.credits_block([a, a, _rec("cc0", id="nasa:2")])
    assert block.startswith("Credits:") and block.count("Chess board") == 2
    many = [_rec("cc-by", id=f"w:{i}", title=f"T{i} " + "x" * 150) for i in range(60)]
    capped = assets.credits_block(many)
    assert len(capped) <= assets.CREDITS_CAP and "more (see attribution.json)" in capped


def test_apply_credits_is_idempotent_and_only_when_needed() -> None:
    script = {"scenes": [{"narration": "Hi."}]}
    recs = [_rec("cc-by"), _rec("cc-by-sa", id="w:2")]
    assert assets.apply_credits(script, recs) is True
    assert assets.apply_credits(script, recs) is False
    credits = [s for s in script["scenes"] if s.get("beat") == "credits"]
    assert len(credits) == 1 and credits[0]["hold_sec"] == 2.5 and credits[0]["narration"] == ""
    assert all(len(i) <= 60 for i in credits[0]["visual"]["items"])
    own = assets.make_record(id="upload:1", kind="image", origin="upload", source="upload", license_code="user-owned")
    assert assets.apply_credits(script, [_rec("cc0"), own]) is True
    assert not [s for s in script["scenes"] if s.get("beat") == "credits"]


def test_used_records_reads_legacy_attribution_and_script_assets() -> None:
    legacy = {"source": "archive", "title": "Factory", "author": "", "license": "public domain (per item rights)",
              "url": "https://archive.org/download/x/a.jpg", "page_url": "https://archive.org/details/x", "file": "a.jpg"}  # fmt: skip
    chart = assets.make_record(id="worldbank:SP.POP", kind="data", origin="vault", source="worldbank",
                               license_code="wb-cc-by", page_url="https://data.worldbank.org/x", title="Population")  # fmt: skip
    unused = {**chart, "id": "worldbank:unused"}
    script = {"scenes": [{"asset": "worldbank:SP.POP"}], "assets": [chart, unused]}
    got = assets.used_records(script, [legacy])
    assert [r["source"] for r in got] == ["internetarchive", "worldbank"]
    assert got[0]["license_code"] == "pdm" and got[1]["attribution_required"]


def test_chart_visual() -> None:
    pts = [{"label": str(y), "value": float(y)} for y in range(2000, 2012)]
    rec = assets.make_record(id="owid:x", kind="data", origin="vault", source="owid", license_code="owid-cc-by",
                             page_url="https://owid.test", data={"title": "T", "unit": "u", "points": pts,
                                                                  "citation": "OWID"})  # fmt: skip
    v = assets.chart_visual(rec)
    assert v["type"] == "chart" and len(v["data"]) == 8 and v["credit"] == "OWID" and v["label"] == "u"


# ------------------------------------------------------------------ series store (AC 5-6)
def test_schema_upgrade_keeps_existing_rows(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:  # a database from before the series tables
        conn.execute("CREATE TABLE projects (id TEXT PRIMARY KEY, title TEXT NOT NULL, topic TEXT, case_study TEXT, "
                     "hook TEXT, style TEXT, aspect_ratio TEXT, duration_sec REAL, source TEXT, status TEXT NOT NULL "
                     "DEFAULT 'draft', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)")  # fmt: skip
        conn.execute("INSERT INTO projects (id, title, created_at, updated_at) VALUES ('old', 'Old', 'x', 'x')")
    with db.connect(path) as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"series", "series_concepts", "episodes"} <= tables
        assert conn.execute("SELECT title FROM projects WHERE id='old'").fetchone()[0] == "Old"


def test_series_roundtrip_and_slug_clash() -> None:
    s = store.create_series("Game Theory in 60", "game theory", {"tone": "dry wit", "length_sec": 45})
    assert s["id"] == "game-theory-60" and s["bible"]["tone"] == "dry wit" and s["bible"]["length_sec"] == 45
    assert store.get_series(s["id"])["bible"] == s["bible"]
    assert store.create_series("Game Theory in 60")["id"] == "game-theory-60-2"
    assert [x["id"] for x in store.list_series()][0] in ("game-theory-60", "game-theory-60-2")
    with pytest.raises(ValueError, match="length_sec"):
        store.update_series(s["id"], bible={"length_sec": 90})
    with pytest.raises(ValueError, match="glossary"):
        store.validate_bible({"glossary": [{"term": "Nash"}, {"term": "nash"}]})
    with pytest.raises(KeyError):
        store.update_series("nope", name="x")
    assert "bogus" not in store.validate_bible({"bogus": 1})


def test_episodes_numbering_links_and_discard() -> None:
    sid = store.create_series("Chess Tricks")["id"]
    for t in ("One", "Two", "Three"):
        store.add_episode(sid, t, topics=["openings"])
    assert [e["number"] for e in store.list_episodes(sid)] == [1, 2, 3]
    store.update_episode(sid, 1, project_id="proj-a", status="written")
    with pytest.raises(ValueError, match="project_id"):
        store.update_episode(sid, 2, project_id="proj-a")
    with pytest.raises(ValueError, match="status"):
        store.update_episode(sid, 2, status="lost")
    assert store.episode_for_project("proj-a")["title"] == "One"
    assert store.discard_planned(sid, [1, 2]) == 1  # episode 1 is written, so it stays
    assert [(e["number"], e["title"]) for e in store.list_episodes(sid)] == [(1, "One"), (2, "Three")]
    assert store.list_series()[0]["episodes"] == 2


def test_concept_map_checks_prereqs_and_cycles() -> None:
    sid = store.create_series("Concepts Test Series")["id"]
    got = store.set_concepts(
        sid, [{"id": "nash", "label": "Nash"}, {"id": "dominance", "label": "D", "prereqs": ["nash"]}]
    )
    assert [c["id"] for c in got] == ["nash", "dominance"] and got[1]["prereqs"] == ["nash"]
    with pytest.raises(ValueError, match="cycle: a -> b -> a"):
        store.set_concepts(
            sid, [{"id": "a", "label": "A", "prereqs": ["b"]}, {"id": "b", "label": "B", "prereqs": ["a"]}]
        )
    with pytest.raises(ValueError, match="unknown prerequisite"):
        store.set_concepts(sid, [{"id": "a", "label": "A", "prereqs": ["zzz"]}])


# ------------------------------------------------------------------ vault (AC 7-8)
@pytest.fixture
def fake_sources(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, int]:
    import vault
    from media_pipeline import fetch_free_media as ffm

    calls = {"wikimedia": 0, "nasa": 0}

    def wiki(q: str, n: int, kind: str) -> list[dict[str, Any]]:
        calls["wikimedia"] += 1
        return [
            {"title": "Chess", "author": "A", "license": "CC BY 4.0", "url": "https://w.test/1.jpg",
             "page_url": "https://w.test/p1", "apikey": "never-cached"},
            {"title": "Mystery", "author": "B", "license": "see page", "url": "https://w.test/2.jpg",
             "page_url": "https://w.test/p2"},
        ]  # fmt: skip

    def nasa(q: str, n: int, kind: str) -> list[dict[str, Any]]:
        calls["nasa"] += 1
        return [{"title": "Moon", "author": "NASA", "license": "NASA media", "url": "https://n.test/m.jpg",
                 "page_url": "https://n.test/m"}]  # fmt: skip

    def broken(q: str, n: int, kind: str) -> list[dict[str, Any]]:
        import requests

        raise requests.ConnectionError("down")

    monkeypatch.setattr(ffm, "SOURCES", {"wikimedia": wiki, "nasa": nasa, "archive": broken})
    # only the three foundation sources, so no test reaches the network (lane C added the rest)
    monkeypatch.setattr(vault, "SOURCES", {k: vault.SOURCES[k] for k in ("wikimedia", "internetarchive", "nasa")})
    monkeypatch.setattr(vault.cache, "CACHE_DIR", tmp_path / "vault-cache")
    monkeypatch.setattr(vault, "_prefs", lambda: {"commercial_only": True, "sources": {}})
    monkeypatch.setattr(vault, "wait_turn", lambda src: None)
    return calls


def test_vault_search_gates_licences_and_skips_failures(fake_sources: dict[str, int]) -> None:
    import vault

    out = vault.search("chess", kinds=("image",))
    assert {r["source"] for r in out["results"]} == {"wikimedia", "nasa"}
    assert [r["source"] for r in out["results"]][:2] == ["wikimedia", "nasa"]  # round-robin
    for r in out["results"]:
        assert r["license_code"] and r["credit"] and "commercial_ok" in r and r["id"].startswith(r["source"])
    assert out["blocked"] == 1
    assert out["skipped"] == [{"source": "internetarchive", "reason": "internetarchive: ConnectionError"}]
    assert out["cached"] is False


def test_vault_slow_source_is_skipped_not_waited_for(
    fake_sources: dict[str, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    import time

    import vault
    from media_pipeline import fetch_free_media as ffm

    monkeypatch.setattr(vault, "SOURCE_TIMEOUT", 0.3)
    monkeypatch.setitem(ffm.SOURCES, "archive", lambda q, n, kind: time.sleep(2) or [])
    start = time.monotonic()
    out = vault.search("slow chess", kinds=("image",))
    assert time.monotonic() - start < 1.5
    assert {"source": "internetarchive", "reason": "internetarchive: timed out after 0.3 s"} in out["skipped"]
    assert {r["source"] for r in out["results"]} == {"wikimedia", "nasa"}


def test_vault_cache_hit_and_no_secrets_stored(fake_sources: dict[str, int]) -> None:
    import vault

    vault.search("chess", kinds=("image",), sources=["wikimedia"])
    again = vault.search("Chess ", kinds=("image",), sources=["wikimedia"])
    assert fake_sources["wikimedia"] == 1 and again["cached"] is True
    files = list(vault.cache.CACHE_DIR.rglob("*.json"))
    assert files and all("never-cached" not in f.read_text(encoding="utf-8") for f in files)


def test_vault_input_validation(fake_sources: dict[str, int]) -> None:
    import vault

    for kw, match in (({"query": "x"}, "query"), ({"query": "ok", "kinds": ("gif",)}, "kinds"),
                      ({"query": "ok", "sources": ["nope"]}, "sources"),
                      ({"query": "ok", "orientation": "diagonal"}, "orientation")):  # fmt: skip
        with pytest.raises(ValueError, match=match):
            vault.search(**kw)


def test_vault_cache_dir_is_gitignored() -> None:
    if not shutil.which("git"):
        pytest.skip("git not installed")
    res = subprocess.run(["git", "check-ignore", "-q", "vault/cache/search/wikimedia/x.json"], cwd=ROOT)
    assert res.returncode == 0


def test_vault_fetch_refuses_a_blocked_licence(tmp_path: Path) -> None:
    import vault

    rec = {"id": "w:1", "kind": "image", "origin": "vault", "source": "wikimedia", "license": "CC BY-ND 4.0",
           "url": "https://w.test/1.jpg", "page_url": "https://w.test/p"}  # fmt: skip
    with pytest.raises(PermissionError, match="cc-by-nd"):
        vault.fetch(rec, tmp_path, commercial_only=False)


# ------------------------------------------------------------------ hold_sec + credits scenes (AC 9)
def test_build_narration_pads_holds(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from audio_pipeline import make_voice_and_subs as mv

    short = tmp_path / "hi.wav"
    sf.write(str(short), np.zeros(int(0.4 * mv.SAMPLE_RATE), dtype=np.float32), mv.SAMPLE_RATE)
    monkeypatch.setattr(mv, "synth_scene", lambda *a: short)
    scenes = mv.build_narration(["hi", ""], "edge-tts", "v", "+0%", tmp_path / "out.wav", [0, 2.0])
    assert scenes[1]["end"] - scenes[1]["start"] >= 2.0
    padded = mv.build_narration(["hi"], "edge-tts", "v", "+0%", tmp_path / "out2.wav", [1.5])
    assert padded[0]["end"] >= 1.5
    plain = mv.build_narration(["hi", ""], "edge-tts", "v", "+0%", tmp_path / "out3.wav")
    assert round(plain[1]["end"] - plain[1]["start"], 2) == 1.0  # old scripts: unchanged 1 s empty scene


def test_validate_script_leaves_the_credits_card_alone() -> None:
    from pipeline.visuals import validate_script

    card = {
        "beat": "credits",
        "narration": "",
        "visual": {"type": "bullets", "heading": "Credits", "items": ["a", "b"]},
    }
    script = {"scenes": [{"narration": "Chess is old."}, dict(card)]}
    validate_script(script)
    assert script["scenes"][1] == card


# ------------------------------------------------------------------ router seams (AC 10)
@pytest.mark.parametrize("area", ["edit", "series", "vault"])
def test_router_pings_need_the_token(area: str) -> None:
    from fastapi.testclient import TestClient

    from ui import server

    client = TestClient(server.app, base_url="http://127.0.0.1:8765")
    assert client.get(f"/api/{area}/ping", headers={"X-VF-Token": server.TOKEN}).json() == {"ok": True}
    assert client.get(f"/api/{area}/ping").status_code == 401


def test_vault_search_route(fake_sources: dict[str, int]) -> None:
    from fastapi.testclient import TestClient

    from ui import server

    client = TestClient(server.app, base_url="http://127.0.0.1:8765")
    h = {"X-VF-Token": server.TOKEN}
    body = client.get("/api/vault/search", params={"q": "chess", "sources": "nasa"}, headers=h).json()
    assert [r["source"] for r in body["results"]] == ["nasa"]
    assert client.get("/api/vault/search", params={"q": "x"}, headers=h).status_code == 400
