"""No text-only scenes, icon list parity with the Remotion templates, SFX manifest and -12 dB level."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from audio_pipeline import sfx
from common import ROOT, read_json
from llm import tasks as T
from pipeline.visuals import CONCRETE, ICON_NAMES, ensure_concrete, pick_icon, validate_script


def test_icon_names_match_remotion_icons() -> None:
    src = (ROOT / "studio/src/components/visuals/icons.tsx").read_text(encoding="utf-8")
    block = src[src.index("export const ICONS") : src.index("export const resolveIcon")]
    keys = set(re.findall(r"^\s*'?([a-z-]+)'?:", block, re.M))
    assert keys == set(ICON_NAMES)


def test_text_first_scenes_become_concrete_by_look() -> None:
    head = {"type": "headline", "heading": "Why prices rise"}
    assert ensure_concrete(head, "Prices rise every year.", "whiteboard")["type"] == "sketch"
    assert ensure_concrete(head, "Prices rise every year.", "vox")["type"] == "cutout"
    assert ensure_concrete(head, "x", "concept")["icon"] == "coins"
    bullets = ensure_concrete({"type": "bullets", "items": ["a", "b", "c"]}, "n", "concept")
    assert bullets["type"] == "diagram" and bullets["items"] == ["a", "b", "c"]
    quote = ensure_concrete({"type": "quote", "text": "Be kind"}, "n", "concept")
    assert quote["type"] == "cutout" and quote["heading"] == "Be kind"
    stat = {"type": "stat", "value": "3x", "label": "l"}
    assert ensure_concrete(stat, "n") == stat


def test_validate_script_reports_changes() -> None:
    script = {"scenes": [{"narration": "Money matters.", "visual": {"type": "headline", "heading": "Money"}},
                         {"narration": "n", "visual": {"type": "chart", "data": []}}]}  # fmt: skip
    notes = validate_script(script, "concept")
    assert len(notes) == 1 and "scene 1" in notes[0]
    assert all(s["visual"]["type"] in CONCRETE for s in script["scenes"])


def test_image_without_src_becomes_concrete() -> None:
    assert ensure_concrete({"type": "image", "heading": "Old mills"}, "n", "vox")["type"] == "cutout"
    photo = {"type": "image", "src": "assets/x/media/a.jpg", "heading": "Old mills"}
    assert ensure_concrete(photo, "n", "vox") == photo


def test_scene_media_pick_varies_by_slug(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from media_pipeline import fetch_free_media as fm

    recs = [{"source": "wikimedia", "file": f"{c}.jpg", "url": c, "author": "A", "license": "CC0"} for c in "abcd"]
    monkeypatch.setattr(fm, "fetch", lambda *a, **k: recs)
    picks = set()
    for slug in ("mills-001", "mills-002", "mills-003", "mills-004"):
        script = {"scenes": [{"narration": "n", "visual": {"type": "image", "heading": "1920s textile mill"}}]}
        credits = fm.fetch_scene_media(script, tmp_path, slug)
        src = script["scenes"][0]["visual"]["src"]
        assert len(credits) == 1 and src == f"assets/{slug}/media/{credits[0]['file']}"
        picks.add(credits[0]["file"])
    assert len(picks) > 1


def test_pick_icon_falls_back() -> None:
    assert pick_icon("The loan was repaid") == "wallet"
    assert [pick_icon("zzz", index=i) for i in range(3)] == ["sparkles", "lightbulb", "target"]
    assert pick_icon("zzz", exclude={"sparkles"}) == "lightbulb"
    assert pick_icon("Money", exclude={"coins"}) == "coins"  # no other hit: the repeat beats an unrelated icon
    assert len(ICON_NAMES) >= 60


def test_no_icon_repeats_within_a_script() -> None:
    heads = ["Money and the world", "Money over time", "Money and people", "Money and power"]
    script = {"scenes": [{"narration": "n", "visual": {"type": "headline", "heading": h}} for h in heads]}
    validate_script(script, "concept")
    icons = [s["visual"]["icon"] for s in script["scenes"]]
    assert icons[0] == "coins" and len(set(icons)) == 4


@pytest.mark.parametrize("look", ["concept", "vox", "whiteboard"])
def test_no_two_consecutive_upgraded_types(look: str) -> None:
    lines = ["Prices rise, and wages lag behind.", "Banks lend more, so debt grows fast.",
             "In 2008 the bubble burst, and 9 million homes were lost.", "Rates fell, but rents kept climbing."]  # fmt: skip
    script = {"scenes": [{"narration": n, "visual": {"type": "headline", "heading": f"Part {i}"}}
                         for i, n in enumerate(lines)]}  # fmt: skip
    validate_script(script, look)
    types = [s["visual"]["type"] for s in script["scenes"]]
    assert all(a != b for a, b in zip(types, types[1:], strict=False)), types
    assert all(t in CONCRETE for t in types)


def test_normalizer_keeps_new_visual_types() -> None:
    v = T.normalize_visual({"type": "stickman", "pose": "dance", "bubble": "Hi"}, "n")
    assert v["pose"] == "idle" and v["bubble"] == "Hi"
    assert T.normalize_visual({"type": "sketch", "icon": "nope", "draw_cues": ["a", "b"]}, "n")["draw_cues"] == [
        "a",
        "b",
    ]
    assert "icon" not in T.normalize_visual({"type": "sketch", "icon": "nope"}, "narration")
    assert T.normalize_visual({"type": "timeline", "items": ["2007: x"]}, "n")["items"] == ["2007: x"]


def test_cue_volume_is_12_db_under_voice() -> None:
    gain = sfx.cue_volume(voice_peak_db=-3.0, sfx_peak_db=-3.0)
    assert abs(20 * __import__("math").log10(gain) - (-12.0)) < 0.01
    quieter = sfx.cue_volume(-3.0, -9.0)  # a quiet clip is boosted to the same level
    assert quieter > gain


def test_sfx_manifest_maps_required_clips() -> None:
    lib = sfx.ensure_library()
    manifest = read_json(Path(sfx.MANIFEST))
    names = {c["name"]: c for c in manifest["sfx"]}
    for required in sfx.REQUIRED:
        assert required in lib and names[required]["required"] is True
        assert (sfx.SFX_DIR / names[required]["file"]).exists() and "CC0" in names[required]["license"]
    assert manifest["relative_level_db"] == -12.0


def test_auto_cues_use_riser_and_relative_level() -> None:
    timing = {"scenes": [{"start": 0.0, "end": 3.0}, {"start": 3.0, "end": 6.0}, {"start": 6.0, "end": 9.0}]}
    scenes = [
        {"visual": {"type": "sketch"}, "beat": "hook"},
        {"visual": {"type": "counter"}, "beat": "case_study"},
        {"visual": {"type": "diagram"}, "beat": "takeaway"},
    ]
    cues = sfx.auto_cues(timing, scenes, "whiteboard", voice_peak_db=-3.0)
    files = [Path(c["file"]).stem for c in cues]
    assert "riser" in files and "chalk_draw" in files and "pop" in files
    assert all(0 < c["volume"] < 1.5 for c in cues)


def test_thumbnail_background_skips_clips(tmp_path, monkeypatch) -> None:
    from pipeline import thumbnail

    pub = tmp_path / "public"
    (pub / "assets" / "x" / "media").mkdir(parents=True)
    for name in ("s00.mp4", "s01.jpg"):
        (pub / "assets" / "x" / "media" / name).write_bytes(b"x")
    monkeypatch.setattr(thumbnail, "STUDIO", tmp_path)
    script = {"scenes": [{"visual": {"type": "video", "src": "assets/x/media/s00.mp4"}},
                         {"visual": {"type": "image", "src": "assets/x/media/s01.jpg"}}]}  # fmt: skip
    assert thumbnail.pick_background(tmp_path / "none.mp4", script, tmp_path, "x") == "assets/x/media/s01.jpg"
