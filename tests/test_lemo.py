"""Lemo-Opuscar engine: routes map to our look files, film.json building, runtime art direction, engine panel."""

from __future__ import annotations

from pathlib import Path

from engines import lemo_opuscar_engine as lemo
from llm import tasks
from pipeline.router import ROUTES
from ui import studio

LEMO_ROUTES = {k: r for k, r in ROUTES.items() if k.startswith("lemo_")}
TIMING = {
    "total_duration_sec": 9.5,
    "scenes": [{"start": 0.0, "end": 3.0}, {"start": 3.0, "end": 6.0}, {"start": 6.0, "end": 9.5}],
}
SCRIPT = {
    "title": "Old film",
    "slug": "lab-a",
    "scenes": [
        {"narration": "One.", "visual": {"type": "headline", "heading": "First"}},
        {"narration": "Two.", "visual": {"type": "image", "src": "assets/lab-a/media/photo.jpg"}},
        {"narration": "Three.", "visual": {"type": "stat", "value": "42%", "label": "share"}},
    ],
}


def test_every_lemo_route_has_a_look_file() -> None:
    assert len(LEMO_ROUTES) == 12
    for style, r in LEMO_ROUTES.items():
        assert r.engine == "lemo_opuscar" and r.theme
        assert (lemo.FILM / "looks" / f"{style.removeprefix('lemo_')}.js").exists(), style
        assert lemo.look_id(r.theme) == style.removeprefix("lemo_")


def test_build_film_is_pure_and_on_the_audio_clock() -> None:
    before = repr(SCRIPT)
    film = lemo.build_film(SCRIPT, TIMING, [], "newsreel", lemo.seed_for("lab-a"), 1080, 1920)
    assert repr(SCRIPT) == before  # input untouched
    assert film == lemo.build_film(SCRIPT, TIMING, [], "newsreel", lemo.seed_for("lab-a"), 1080, 1920)
    assert len(film["scenes"]) == 3 and film["look"] == "newsreel" and (film["w"], film["h"]) == (1080, 1920)
    assert [s["start"] for s in film["scenes"]] == [0.0, 3.0, 6.0]
    assert film["scenes"][-1]["end"] == film["duration"] == 10.0  # audio + the 0.5 s music tail
    assert film["scenes"][1]["visual"]["src"] == "media/photo.jpg"
    assert film["cover_text"] == "First"
    assert lemo.seed_for("lab-a") != lemo.seed_for("lab-b")


def test_lemo_direction_is_runtime_only_and_capped(monkeypatch, tmp_path: Path) -> None:
    assert tasks._lemo_direction("concept_explainer") == ""
    monkeypatch.setattr(tasks, "LEMO_STYLES", tmp_path / "missing")
    assert tasks._lemo_direction("lemo_newsreel") == "" and tasks._art_block("lemo_newsreel") == ""
    (tmp_path / "newsreel").mkdir()
    (tmp_path / "newsreel" / "STYLE.md").write_text("x" * 5000, encoding="utf-8")
    monkeypatch.setattr(tasks, "LEMO_STYLES", tmp_path)
    assert len(tasks._lemo_direction("lemo_newsreel")) == 2500
    assert "Lemo-Opuscar by Lemomo (LemoLab)" in tasks._art_block("lemo_newsreel")


def test_headless_shell_must_match_the_playwright_revision(monkeypatch, tmp_path: Path) -> None:
    pw = tmp_path / "lemo" / "node_modules" / "playwright-core"
    pw.mkdir(parents=True)
    (pw / "browsers.json").write_text(
        '{"browsers": [{"name": "chromium-headless-shell", "revision": "1243"}]}', encoding="utf-8"
    )
    monkeypatch.setattr(lemo, "LEMO", tmp_path / "lemo")
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(tmp_path / "browsers"))
    assert not lemo.headless_shell()  # bootstrap's check=False install failed
    (tmp_path / "browsers" / "chromium_headless_shell-1208").mkdir(parents=True)
    (tmp_path / "browsers" / "chromium_headless_shell-1208" / "INSTALLATION_COMPLETE").touch()
    assert not lemo.headless_shell()  # an older revision does not count
    (tmp_path / "browsers" / "chromium_headless_shell-1243").mkdir()
    (tmp_path / "browsers" / "chromium_headless_shell-1243" / "INSTALLATION_COMPLETE").touch()
    assert lemo.headless_shell()


def test_engine_panel_has_nine_organs() -> None:
    data = studio.engines(True)
    assert len(data) == 9
    assert data[-1]["key"] == "lemo" and data[-1]["required"] is False
