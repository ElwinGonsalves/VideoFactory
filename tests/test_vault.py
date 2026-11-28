"""Public asset vault (lane C): adapters, licence gate per source, rate limits, cache, key hygiene, data, API.

No network: vault.http's requests.get is replaced by a router of small hand-written payloads shaped like the
live answers seen on 2026-11-28 (no keys in them).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

PIXABAY_KEY = "pk-test-SECRET-4242"
FREESOUND_KEY = "fs-test-SECRET-9191"

OPENVERSE = {"results": [
    {"id": "ov1", "title": "Chess board", "creator": "Ann", "license": "by", "license_version": "4.0",
     "license_url": "https://creativecommons.org/licenses/by/4.0/", "url": "https://img.test/ov1.jpg",
     "thumbnail": "https://api.openverse.org/v1/images/ov1/thumb/", "foreign_landing_url": "https://flickr.test/ov1",
     "width": 1024, "height": 683},
    {"id": "ov2", "title": "Chess club", "creator": "Bob", "license": "by-nc", "license_version": "2.0",
     "license_url": "https://creativecommons.org/licenses/by-nc/2.0/", "url": "https://img.test/ov2.jpg",
     "foreign_landing_url": "https://flickr.test/ov2"},
]}  # fmt: skip
PIXABAY = {"hits": [{"id": 55, "pageURL": "https://pixabay.com/photos/chess-55/", "tags": "chess, board",
                     "webformatURL": "https://pixabay.com/get/abc_640.jpg", "largeImageURL": "https://pixabay.com/get/abc_1280.jpg",
                     "imageWidth": 4000, "imageHeight": 3000, "user": "pat", "user_id": 7}]}  # fmt: skip
FREESOUND = {"results": [
    {"id": 1, "name": "Rain", "username": "ines", "license": "http://creativecommons.org/publicdomain/zero/1.0/",
     "previews": {"preview-hq-mp3": "https://cdn.freesound.org/previews/1-hq.mp3"}, "duration": 12.5,
     "url": "https://freesound.org/people/ines/sounds/1/"},
    {"id": 2, "name": "Thunder", "username": "max", "license": "https://creativecommons.org/licenses/by/4.0/",
     "previews": {"preview-hq-mp3": "https://cdn.freesound.org/previews/2-hq.mp3"}, "duration": 4,
     "url": "https://freesound.org/people/max/sounds/2/"},
]}  # fmt: skip
SMITHSONIAN = {"response": {"rows": [
    {"id": "r1", "title": "Chess-Set", "content": {"freetext": {"name": [{"content": "Abe B."}]}, "descriptiveNonRepeating": {
        "record_link": "https://si.test/r1", "online_media": {"media": [
            {"type": "Images", "idsId": "SI-1", "usage": {"access": "CC0"}, "content": "https://ids.si.edu/ids/deliveryService?id=SI-1"}]}}}},
    {"id": "r2", "title": "Not open", "content": {"descriptiveNonRepeating": {"record_link": "https://si.test/r2",
        "online_media": {"media": [{"type": "Images", "usage": {"access": "usage conditions apply"}, "content": "https://ids.si.edu/x"}]}}}},
]}}  # fmt: skip
LOC = {"results": [
    {"id": "https://www.loc.gov/item/1/", "url": "https://www.loc.gov/item/1/", "title": "Chess players",
     "image_url": ["https://tile.loc.gov/1_150px.jpg", "https://tile.loc.gov/1_1024px.jpg"],
     "rights_advisory": ["No known restrictions on publication."]},
    {"id": "https://www.loc.gov/item/2/", "url": "https://www.loc.gov/item/2/", "title": "Rights unclear",
     "image_url": ["https://tile.loc.gov/2.jpg"], "rights_advisory": ["Rights status not evaluated."]},
]}  # fmt: skip
NASA_SEARCH = {"collection": {"items": [
    {"href": "https://images-assets.nasa.gov/image/A/collection.json", "data": [{"nasa_id": "A", "title": "Moon"}],
     "links": [{"href": "https://images-assets.nasa.gov/image/A/A~medium.jpg"}, {"href": "https://images-assets.nasa.gov/image/A/A~thumb.jpg"}]},
    {"href": "https://images-assets.nasa.gov/image/B/collection.json",
     "data": [{"nasa_id": "B", "title": "Comet", "description": "Image courtesy of Some Observatory"}],
     "links": [{"href": "https://images-assets.nasa.gov/image/B/B~medium.jpg"}]},
]}}  # fmt: skip
WB_LIST = [{"page": 1, "total": 3}, [
    {"id": "SP.DYN.LE00.IN", "name": "Life expectancy at birth, total (years)", "unit": ""},
    {"id": "SP.POP.TOTL", "name": "Population, total", "unit": ""},
    {"id": "NY.GDP.MKTP.CD", "name": "GDP (current US$)", "unit": ""},
]]  # fmt: skip
WB_SERIES = [{"page": 1}, [
    {"indicator": {"id": "SP.DYN.LE00.IN", "value": "Life expectancy at birth, total (years)"},
     "country": {"id": "IN", "value": "India"}, "date": str(y), "value": v}
    for y, v in ((2024, None), (2023, 72.0), (2022, 71.7), (2021, 67.2), (2020, 70.1))
]]  # fmt: skip
OWID_CSV = "entity,code,year,life_expectancy_0\nIndia,IND,2019,70.9\nIndia,IND,2020,70.1\nIndia,IND,2021,67.2\nWorld,OWID_WRL,2021,71.0\n"
OWID_META = {"chart": {"title": "Life expectancy", "citation": "UN WPP (2024)", "originalChartUrl": "https://ourworldindata.org/grapher/life-expectancy"},
             "columns": {"x": {"titleShort": "Life expectancy", "unit": "years", "shortUnit": "years",
                               "citationShort": "UN WPP (2024) – processed by Our World in Data",
                               "fullMetadata": "https://api.ourworldindata.org/v1/indicators/1.metadata.json"}}}  # fmt: skip


class Resp:
    def __init__(self, status: int, body: Any) -> None:
        self.status_code, self.ok = status, 200 <= status < 300
        self.text = body if isinstance(body, str) else json.dumps(body)
        self._body = body

    def json(self) -> Any:
        if isinstance(self._body, str):
            raise ValueError("not json")
        return self._body


@pytest.fixture
def net(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, Any]:
    """Routes every vault HTTP call to `net["routes"]` (url substring -> (status, body)) and records calls."""
    import vault
    from common import settings
    from vault import http
    from vault import sources as registry

    state: dict[str, Any] = {"calls": [], "origins": [{"license": {"name": "CC BY 4.0"}}]}
    state["routes"] = {
        "api.openverse.org/v1/images": (200, OPENVERSE),
        "pixabay.com/api/": (200, PIXABAY),
        "freesound.org/apiv2": (200, FREESOUND),
        "api.si.edu": (200, SMITHSONIAN),
        "www.loc.gov": (200, LOC),
        "images-api.nasa.gov": (200, NASA_SEARCH),
        "image/A/collection.json": (200, ["https://images-assets.nasa.gov/image/A/A~large.jpg"]),
        "image/B/collection.json": (200, ["https://images-assets.nasa.gov/image/B/B~large.jpg"]),
        "source/2/indicator": (200, WB_LIST),
        "country/IND/indicator": (200, WB_SERIES),
        "ourworldindata.org/api/search": (200, {"results": [{"slug": "life-expectancy", "title": "Life expectancy"}]}),
        "life-expectancy.metadata.json": (200, OWID_META),
        "life-expectancy.csv": (200, OWID_CSV),
    }

    def fake_get(url: str, params: Any = None, headers: Any = None, timeout: Any = None) -> Resp:
        state["calls"].append({"url": url, "params": dict(params or {}), "headers": dict(headers or {})})
        if "indicators/1.metadata.json" in url:
            return Resp(200, {"origins": state["origins"]})
        for frag, (status, body) in state["routes"].items():
            if frag in url:
                return Resp(status, body)
        return Resp(404, "missing")

    env = {"PIXABAY_API_KEY": PIXABAY_KEY, "FREESOUND_API_KEY": FREESOUND_KEY}
    monkeypatch.setattr(http.requests, "get", fake_get)
    monkeypatch.setattr(settings, "env", lambda name, default="": env.get(name, default))
    monkeypatch.setattr(vault.cache, "CACHE_DIR", tmp_path / "vault-cache")
    monkeypatch.setattr(vault, "_prefs", lambda: {"commercial_only": True, "sources": {}})
    monkeypatch.setattr(registry, "wait_turn", lambda src: None)
    monkeypatch.setattr(registry, "_blocked_until", {})
    state["env"] = env
    return state


def _hosts(net: dict[str, Any]) -> list[str]:
    return [c["url"] for c in net["calls"]]


# ------------------------------------------------------------------ adapters and the gate (AC 3, 4)
def test_openverse_nc_hidden_when_commercial_and_badged_when_not(net: dict[str, Any]) -> None:
    import vault

    on = vault.search("chess", sources=["openverse"])
    assert [r["source_id"] for r in on["results"]] == ["ov1"] and on["blocked"] == 1
    assert on["results"][0]["license_code"] == "cc-by" and on["results"][0]["page_url"] == "https://flickr.test/ov1"
    off = vault.search("chess", sources=["openverse"], commercial_only=False)
    nc = next(r for r in off["results"] if r["source_id"] == "ov2")
    assert nc["license_code"] == "cc-by-nc" and nc["commercial_ok"] is False and off["blocked"] == 0
    assert "nd" not in net["calls"][0]["params"]["license"].split(",")[-1]  # ND is never requested


def test_freesound_skipped_when_commercial_and_keyed_by_header(net: dict[str, Any]) -> None:
    import vault

    on = vault.search("rain", kinds=("audio",), sources=["freesound"])
    assert on["results"] == [] and vault.NC_API_REASON in on["skipped"][0]["reason"]
    assert not net["calls"]
    off = vault.search("rain", kinds=("audio",), sources=["freesound"], commercial_only=False)
    assert {r["license_code"] for r in off["results"]} == {"cc0", "cc-by"}
    assert all(r["url"].endswith("-hq.mp3") and r["kind"] == "audio" for r in off["results"])
    call = net["calls"][-1]
    assert call["headers"]["Authorization"] == f"Token {FREESOUND_KEY}" and FREESOUND_KEY not in json.dumps(
        call["params"]
    )


def test_smithsonian_cc0_only_with_demo_key(net: dict[str, Any]) -> None:
    import vault

    out = vault.search("chess", sources=["smithsonian"])
    assert [r["source_id"] for r in out["results"]] == ["SI-1"] and out["results"][0]["license_code"] == "cc0"
    assert net["calls"][0]["headers"]["X-Api-Key"] == "DEMO_KEY"
    status = {s["name"]: s for s in vault.sources_status()}["smithsonian"]
    assert status["ready"] and "DEMO_KEY" in status["reason"]


def test_loc_rights_rule_and_nasa_third_party_are_blocked(net: dict[str, Any]) -> None:
    import vault

    loc = vault.search("chess", sources=["loc"])
    assert [r["title"] for r in loc["results"]] == ["Chess players"] and loc["blocked"] == 1
    assert loc["results"][0]["url"].endswith("1024px.jpg") and loc["results"][0]["license_code"] == "pdm"
    nasa = vault.search("moon", sources=["nasa"])
    assert [r["source_id"] for r in nasa["results"]] == ["A"] and nasa["blocked"] == 1


def test_internetarchive_needs_an_open_licence_url(net: dict[str, Any]) -> None:
    import vault

    net["routes"]["archive.org/advancedsearch"] = (200, {"response": {"docs": [
        {"identifier": "ok1", "title": "Open", "licenseurl": "http://creativecommons.org/publicdomain/mark/1.0/"},
        {"identifier": "bad1", "title": "Closed", "licenseurl": "http://example.com/all-rights-reserved"},
    ]}})  # fmt: skip
    net["routes"]["archive.org/metadata/"] = (200, {"files": [{"name": "a.jpg", "size": "10"}]})
    out = vault.search("mill", sources=["internetarchive"])
    assert [r["source_id"] for r in out["results"]] == ["ok1"] and out["blocked"] == 1
    assert "licenseurl:*" in net["calls"][0]["params"]["q"]
    assert sum("/metadata/" in u for u in _hosts(net)) == 1  # no slow metadata call for a blocked item


# ------------------------------------------------------------------ cache, keys, rate limits (AC 2, 7, 8)
def test_cached_search_makes_no_call_and_never_stores_the_key(net: dict[str, Any]) -> None:
    import vault

    first = vault.search("chess", sources=["pixabay", "openverse"])
    n = len(net["calls"])
    again = vault.search("Chess", sources=["pixabay", "openverse"])
    assert again["cached"] is True and first["cached"] is False and len(net["calls"]) == n
    assert {r["source"] for r in again["results"]} == {"pixabay", "openverse"}
    files = list(vault.cache.CACHE_DIR.rglob("*.json"))
    assert files and not any(PIXABAY_KEY in f.read_text(encoding="utf-8") or PIXABAY_KEY in f.name for f in files)
    assert all(PIXABAY_KEY not in json.dumps(r) for r in again["results"])


def test_errors_never_carry_the_key(net: dict[str, Any], capsys: pytest.CaptureFixture[str]) -> None:
    import vault

    net["routes"]["pixabay.com/api/"] = (400, f"[ERROR 400] Invalid key {PIXABAY_KEY}")
    out = vault.search("chess", sources=["pixabay"])
    assert out["skipped"] == [{"source": "pixabay", "reason": "pixabay: HTTP 400"}]
    net["routes"]["pixabay.com/api/"] = (403, "forbidden")
    out = vault.search("chess board", sources=["pixabay"])
    assert out["skipped"][0]["reason"] == "pixabay: key rejected: check PIXABAY_API_KEY in Settings"
    printed = capsys.readouterr()
    assert PIXABAY_KEY not in printed.out + printed.err + json.dumps(out)


def test_429_pauses_only_that_source(net: dict[str, Any]) -> None:
    import vault

    net["routes"]["www.loc.gov"] = (429, "slow down")
    out = vault.search("chess", sources=["loc", "openverse"])
    assert {"source": "loc", "reason": "loc: rate limited, paused 10 min"} in out["skipped"]
    assert [r["source"] for r in out["results"]] == ["openverse"]
    calls = len(net["calls"])
    later = vault.search("chess pieces", sources=["loc"])
    assert later["skipped"][0]["reason"].startswith("rate limited") and len(net["calls"]) == calls


def test_missing_key_is_a_reason_not_an_error(net: dict[str, Any]) -> None:
    import vault

    net["env"].pop("PIXABAY_API_KEY")
    status = {s["name"]: s for s in vault.sources_status()}
    assert len(status) == 10 and status["pixabay"]["ready"] is False
    assert status["pixabay"]["reason"] == "PIXABAY_API_KEY is not set"
    assert PIXABAY_KEY not in json.dumps(status) and FREESOUND_KEY not in json.dumps(status)


# ------------------------------------------------------------------ data (AC 5)
def test_data_search_and_world_bank_fetch(net: dict[str, Any]) -> None:
    import vault

    found = vault.data_search("life expectancy")
    assert {r["source"] for r in found["results"]} == {"owid", "worldbank"}
    assert next(r for r in found["results"] if r["source"] == "worldbank")["id"] == "SP.DYN.LE00.IN"
    rec = vault.data_fetch("worldbank", "SP.DYN.LE00.IN", "IND")
    pts = rec["data"]["points"]
    assert rec["kind"] == "data" and rec["license_code"] == "wb-cc-by" and rec["attribution_required"]
    assert [p["label"] for p in pts] == ["2020", "2021", "2022", "2023"] and all(
        isinstance(p["value"], float) for p in pts
    )
    assert "World Development Indicators (SP.DYN.LE00.IN)" in rec["data"]["citation"]
    assert rec["data"]["url"].endswith("locations=IN") and rec["credit"]
    with pytest.raises(ValueError, match="entity"):
        vault.data_fetch("worldbank", "SP.DYN.LE00.IN", "india")
    with pytest.raises(ValueError, match="id"):
        vault.data_fetch("worldbank", "bad id!", "IND")


def test_world_bank_short_series_is_not_enough(net: dict[str, Any]) -> None:
    import vault

    net["routes"]["country/IND/indicator"] = (200, [{"page": 1}, WB_SERIES[1][:3]])
    with pytest.raises(LookupError, match="not enough"):
        vault.data_fetch("worldbank", "SP.DYN.LE00.IN", "IND")


def test_owid_chart_needs_open_origins(net: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import vault

    rec = vault.data_fetch("owid", "life-expectancy", "IND")
    assert rec["license_code"] == "owid-cc-by" and len(rec["data"]["points"]) == 3
    assert rec["data"]["citation"].startswith("UN WPP") and rec["page_url"].startswith("https://ourworldindata.org/")
    with pytest.raises(LookupError, match="not enough"):
        vault.data_fetch("owid", "life-expectancy", "World")  # one row only
    net["origins"] = [{"license": {"name": "CC BY 4.0"}}, {"license": {"name": "JSTOR terms"}}]
    monkeypatch.setattr(vault.cache, "CACHE_DIR", tmp_path / "fresh-cache")
    with pytest.raises(PermissionError, match="JSTOR"):
        vault.data_fetch("owid", "life-expectancy", "IND")


# ------------------------------------------------------------------ render-time photos (R8)
def test_fetch_scene_media_goes_through_the_gate(
    net: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from PIL import Image

    from media_pipeline import fetch_free_media as ffm

    (tmp_path / "dl").mkdir()

    def download(url: str, max_bytes: int | None = None) -> Path:
        img = tmp_path / "dl" / f"{abs(hash(url))}.jpg"
        Image.new("RGB", (8, 8)).save(img)
        return img

    monkeypatch.setattr(ffm, "download_cached", download)
    script = {"scenes": [{"narration": "n", "visual": {"type": "image", "heading": "chess"}}]}
    credits = ffm.fetch_scene_media(script, tmp_path / "media", "chess-001")
    assert credits and all(c["license_code"] and c["credit"] for c in credits)
    assert script["scenes"][0]["visual"]["src"].startswith("assets/chess-001/media/")
    attr = json.loads((tmp_path / "media" / "attribution.json").read_text(encoding="utf-8"))
    assert len(attr) == 1 and attr[0]["license_code"] in {"cc-by", "pixabay", "cc0", "pdm", "pd-us-gov"}


# ------------------------------------------------------------------ API (AC 1, 6)
@pytest.fixture
def client(net: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Any:
    from fastapi.testclient import TestClient

    from ui import routes_vault, server

    monkeypatch.setattr(routes_vault, "PROJECTS", tmp_path / "projects")
    (tmp_path / "projects" / "demo").mkdir(parents=True)
    c = TestClient(server.app, base_url="http://127.0.0.1:8765")
    c.headers["X-VF-Token"] = server.TOKEN
    return c


def test_sources_route_lists_ten_without_keys(client: Any) -> None:
    body = client.get("/api/vault/sources").json()
    assert len(body["sources"]) == 10 and body["commercial_only"] is True
    assert PIXABAY_KEY not in json.dumps(body)


def test_fetch_route_rebuilds_the_record_and_refuses_fakes(
    client: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from PIL import Image

    from media_pipeline import fetch_free_media as ffm

    img = tmp_path / "abc.bin"  # Pixabay-style URL without a usable suffix after caching
    Image.new("RGB", (16, 9)).save(img, format="PNG")
    monkeypatch.setattr(ffm, "download_cached", lambda url, max_bytes=None: img)
    hit = client.get("/api/vault/search", params={"q": "chess", "sources": "openverse"}).json()["results"][0]
    faked = {**hit, "url": "https://evil.test/x.jpg"}
    assert client.post("/api/vault/fetch", json={"slug": "demo", "record": faked}).status_code == 400
    assert client.post("/api/vault/fetch", json={"slug": "nope", "record": hit}).status_code == 404
    assert client.post("/api/vault/fetch", json={"slug": "../x", "record": hit}).status_code == 400
    forged = {**hit, "license_code": "cc0", "license": "CC0"}
    got = client.post("/api/vault/fetch", json={"slug": "demo", "record": forged}).json()
    assert got["license_code"] == "cc-by" and got["file"].endswith(".png") and got["width"] == 16
    picks = client.get("/api/vault/picks/demo").json()
    assert [r["id"] for r in picks["records"]] == [hit["id"]]
    assert picks["description"].startswith("Credits:") and "https://flickr.test/ov1" in picks["description"]
    assert picks["card"] and picks["card"][0].startswith("Photo: Ann")


def test_fetch_route_follows_the_panel_switch_for_nc(
    client: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from PIL import Image

    from media_pipeline import fetch_free_media as ffm

    img = tmp_path / "nc.png"
    Image.new("RGB", (8, 8)).save(img)
    monkeypatch.setattr(ffm, "download_cached", lambda url, max_bytes=None: img)
    q = {"q": "chess", "sources": "openverse", "commercial": "0"}
    nc = next(r for r in client.get("/api/vault/search", params=q).json()["results"] if r["source_id"] == "ov2")
    body = {"slug": "demo", "record": nc}
    assert client.post("/api/vault/fetch", json={**body, "commercial": True}).status_code == 403
    assert client.post("/api/vault/fetch", json=body).status_code == 403  # saved setting is commercial-safe
    assert client.post("/api/vault/fetch", json={**body, "commercial": "no"}).status_code == 400
    got = client.post("/api/vault/fetch", json={**body, "commercial": False})
    assert got.status_code == 200 and got.json()["license_code"] == "cc-by-nc"


def test_credits_and_data_routes(client: Any) -> None:
    chart = client.post("/api/vault/data/fetch", json={"source": "worldbank", "id": "SP.DYN.LE00.IN", "entity": "IND"})
    assert chart.status_code == 200
    photo = {"id": "wikimedia:x", "kind": "image", "origin": "vault", "source": "wikimedia", "title": "Board",
             "author": "Ada", "license": "CC BY 4.0", "url": "https://w.test/x.jpg", "page_url": "https://w.test/p"}  # fmt: skip
    out = client.post("/api/vault/credits", json={"records": [photo, chart.json()]}).json()
    assert len(out["card"]) == 2 and "World Bank" in out["card"][1]
    assert "https://w.test/p" in out["description"] and "data.worldbank.org" in out["description"]
    assert client.post("/api/vault/data/fetch", json={"source": "nope", "id": "x"}).status_code == 400
    assert client.post("/api/vault/credits", json={"records": "x"}).status_code == 400
    assert client.put("/api/vault/settings", json={"sources": {"zzz": False}}).status_code == 400
