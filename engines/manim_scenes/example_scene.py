"""Manim scenes used by engines/manim_engine.py.

ScriptScenes (the default) draws every scene of script.json for its narration time; ConceptGraph is the
original single-graph example. Copy either to start a new one.
"""

import json
import os
import textwrap
from pathlib import Path

from manim import (
    BLUE,
    BOLD,
    DOWN,
    LEFT,
    RIGHT,
    TEAL,
    UP,
    WHITE,
    YELLOW,
    Arrow,
    Axes,
    Create,
    FadeIn,
    FadeOut,
    Rectangle,
    RoundedRectangle,
    Scene,
    Text,
    VGroup,
    Write,
    config,
)

config.background_color = "#0f172a"
# `-r 1080,1920` keeps the landscape frame width, which shrinks everything in a tall video; fix the height.
config.frame_height = 8.0
config.frame_width = 8.0 * config.pixel_width / config.pixel_height


class ConceptGraph(Scene):
    def construct(self) -> None:
        total = float(os.environ.get("VF_DURATION", "6"))
        title = Text(os.environ.get("VF_TITLE", "Growth"), color=WHITE).scale(0.9).to_edge(UP)
        axes = Axes(x_range=[0, 10, 2], y_range=[0, 100, 20], x_length=6, y_length=5)
        curve = axes.plot(lambda x: x**2, x_range=[0, 10], color=BLUE)
        self.play(Write(title), run_time=min(1.5, total * 0.2))
        self.play(FadeIn(axes), run_time=min(1.0, total * 0.15))
        self.play(Create(curve), run_time=max(1.0, total * 0.5))
        self.wait(max(0.1, total * 0.15))


def _portrait() -> bool:
    return config.frame_width < config.frame_height


def _fit(m, frac: float = 0.86, max_h: float | None = None):
    if m.width > config.frame_width * frac:
        m.scale_to_fit_width(config.frame_width * frac)
    if max_h and m.height > max_h:
        m.scale_to_fit_height(max_h)
    return m


def _text(s: str, size: float, color=WHITE, width: int | None = None, bold: bool = False) -> Text:
    width = width or (22 if _portrait() else 38)
    lines = "\n".join(textwrap.wrap(str(s), width)[:3]) or " "
    return Text(lines, color=color, font_size=size, weight=BOLD if bold else "NORMAL", line_spacing=0.9)


def _chain(labels: list[str]) -> VGroup:
    """Boxes joined by arrows: stacked in portrait, side by side in landscape."""
    boxes = []
    for label in labels[:4]:
        t = _text(label, 26, width=14)
        box = RoundedRectangle(corner_radius=0.15, width=t.width + 0.5, height=t.height + 0.4, color=TEAL)
        boxes.append(VGroup(box, t))
    row = VGroup(*boxes).arrange(DOWN if _portrait() else RIGHT, buff=0.7)
    arrows = [Arrow(a.get_bottom() if _portrait() else a.get_right(), b.get_top() if _portrait() else b.get_left(),
                    buff=0.08, color=YELLOW) for a, b in zip(boxes, boxes[1:], strict=False)]  # fmt: skip
    return VGroup(row, *arrows)


def _body(v: dict) -> VGroup | None:
    kind = v.get("type", "headline")
    if kind == "chart" and v.get("data"):
        data = [d for d in v["data"][:6] if isinstance(d.get("value"), (int, float))]
        if data:
            # Drawn by hand: manim's BarChart/Axes number labels need a LaTeX install.
            top = max(d["value"] for d in data) or 1
            bars = []
            for k, d in enumerate(data):
                bar = Rectangle(width=0.7, height=max(0.05, 3.2 * d["value"] / top), color=(TEAL, BLUE, YELLOW)[k % 3],
                                fill_opacity=0.85)  # fmt: skip
                value = Text(f"{d['value']:g}", font_size=22).next_to(bar, UP, buff=0.1)
                label = Text(str(d.get("label", ""))[:10], font_size=22).next_to(bar, DOWN, buff=0.15)
                bars.append(VGroup(bar, value, label))
            return VGroup(*bars).arrange(RIGHT, buff=0.35, aligned_edge=DOWN)
    if kind in ("stat", "counter") and v.get("value") not in (None, ""):
        big = Text(str(v["value"])[:12], color=YELLOW, font_size=120, weight=BOLD)
        return VGroup(big, _text(v.get("label", ""), 32).next_to(big, DOWN, buff=0.4))
    if kind == "timeline" and v.get("events"):
        return _chain([f"{e.get('when', '')}: {e.get('label', '')}" for e in v["events"]])
    if kind in ("flow", "timeline") and v.get("items"):
        return _chain([str(i) for i in v["items"]])
    items = v.get("items") or v.get("draw_cues") or []
    if items:
        return VGroup(*[_text(f"\u2022 {i}", 32) for i in items[:3]]).arrange(DOWN, aligned_edge=LEFT, buff=0.35)
    return None


class ScriptScenes(Scene):
    """One section per script scene, held for that scene's narration time (VF_SCRIPT = scenes + timing)."""

    def construct(self) -> None:
        data = json.loads(Path(os.environ["VF_SCRIPT"]).read_text(encoding="utf-8"))
        scenes, times = data["scenes"], data["timing"].get("scenes", [])
        total = float(data["timing"]["total_duration_sec"])
        for i, scene in enumerate(scenes):
            start = times[i]["start"] if i < len(times) else total
            end = times[i + 1]["start"] if i + 1 < len(times) and i + 1 < len(scenes) else total
            dur = max(0.6, end - start)
            v = scene.get("visual") or {}
            heading = v.get("heading") or v.get("text") or str(scene.get("narration", ""))[:60]
            title = _fit(_text(heading, 44, bold=True)).to_edge(UP, buff=0.9)
            body = _body(v)
            parts = [Write(title)]
            if body:
                # Burned captions sit at ~74% height, so the body ends above them.
                _fit(body, 0.8, max_h=config.frame_height * 0.38).next_to(title, DOWN, buff=0.6)
                parts.append(FadeIn(body, shift=UP * 0.2))
            intro, outro = min(1.2, dur * 0.35), min(0.3, dur * 0.1)
            self.play(*parts, run_time=intro)
            self.wait(max(0.05, dur - intro - outro))
            self.play(FadeOut(VGroup(title, *([body] if body else []))), run_time=outro)
