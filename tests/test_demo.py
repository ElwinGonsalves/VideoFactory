"""Judge Demo Mode: the gate, the limits, and that nothing changes when it is off."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from common import ROOT, demo, settings
from ui import server
from ui.jobs import Job, JobManager

BASE = "http://127.0.0.1:8765"


@pytest.fixture()
def gated(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(demo, "ENABLED", True)
    monkeypatch.setattr(demo, "CODE", "test-code")
    demo.reset()
    submitted: list[str] = []
    monkeypatch.setattr(
        server.jobs, "submit", lambda *a, **k: submitted.append(a[0]) or SimpleNamespace(public=lambda: {"id": "j"})
    )
    return TestClient(server.app, base_url=BASE, follow_redirects=False)


def login(c: TestClient) -> TestClient:
    r = c.post("/demo/login", content="code=test-code", headers={"content-type": "application/x-www-form-urlencoded"})
    assert r.status_code == 303 and "httponly" in r.headers["set-cookie"].lower()
    c.headers["X-VF-Token"] = server.TOKEN
    return c


def test_gate(gated: TestClient) -> None:
    assert "Access code" in gated.get("/").text
    assert gated.get("/api/studio").status_code == 401
    bad = gated.post("/demo/login", content="code=nope")
    assert bad.status_code == 401 and "Wrong code" in bad.text
    c = login(gated)
    assert "Access code" not in c.get("/").text and c.get("/api/onboarding").json()["demo_mode"]["on"] is True


def test_empty_code_keeps_gate_closed(gated: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(demo, "CODE", "")
    assert gated.post("/demo/login", content="code=").status_code == 401


def test_publish_and_keys_locked(gated: TestClient) -> None:
    c = login(gated)
    assert c.post("/api/library/x/publish", json={}).status_code == 403
    assert c.post("/api/settings/login", json={}).status_code == 403
    assert c.put("/api/settings/secrets", json={"GROQ_API_KEY": "x"}).status_code == 403
    env = c.get("/api/settings").json()["env"]
    assert all(v["value"] == "" for k, v in env.items() if k in settings.SECRET_KEYS)


def test_rate_limit(gated: TestClient) -> None:
    c = login(gated)
    assert [c.post("/api/smoke").status_code for _ in range(7)] == [200] * 6 + [429]


def test_queue_of_one(gated: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    mgr = JobManager()
    mgr.jobs["a"] = Job("a", "render", "r", [], status="running")
    with pytest.raises(demo.QueueFull):
        mgr.submit("render", "second", [])
    monkeypatch.setattr(server.jobs, "submit", lambda *a, **k: (_ for _ in ()).throw(demo.QueueFull()))
    assert login(gated).post("/api/smoke").status_code == 429


def test_length_upload_and_origin(gated: TestClient) -> None:
    c = login(gated)
    assert c.post("/api/projects/write", json={"mode": "idea", "prompt": "x", "duration": 300}).status_code == 400
    assert c.post("/api/batch/run", headers={"content-length": str(60 * 1024 * 1024)}).status_code == 413
    assert c.get("/api/onboarding", headers={"Origin": f"https://{BASE[7:]}"}).status_code == 200


def test_off_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(demo, "ENABLED", False)
    c = TestClient(server.app, base_url=BASE, headers={"X-VF-Token": server.TOKEN})
    assert "Access code" not in c.get("/").text
    assert c.get("/api/onboarding").json()["demo_mode"]["on"] is False
    assert c.get("/api/settings", headers={"Origin": "https://127.0.0.1:8765"}).status_code == 403


def test_env_example_lists_every_key() -> None:
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert [k for k in settings.ENV_KEYS if f"{k}=" not in text] == []
