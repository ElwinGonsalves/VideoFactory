"""Length fit: the target is a ceiling the plan aims just under, never a length to pad up to exactly.

Over the target: TTS speeds up in +5% steps to +15%, then lines are offered for cutting (longest first).
Under it: up to 1.5 s of hold on photo/clip scenes, then one 3 s filler card if still far under.
"""

from __future__ import annotations

import re
from typing import Any

WPS = 2.6  # words per second at +0%
SPOKEN = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
GAP = 0.25  # make_voice_and_subs.SCENE_GAP_SEC
TAIL = 0.5  # mix_music_and_sfx.TAIL_SEC
MAX_RATE = 15
MAX_HOLD = 1.5
FILLER_SEC = 3.0
CREDITS_SEC = 2.5


def rate_pct(rate: str) -> int:
    try:
        return int(str(rate).rstrip("%"))
    except ValueError:
        return 0


def spoken_words(line: str) -> int:
    """Words as TTS says them: "Study-Study gives (3,3)" is 5, not 3 (numbers and joined words are read out)."""
    return len(SPOKEN.findall(line))


def speech_sec(lines: list[str], rate: int) -> float:
    words = sum(spoken_words(x) for x in lines)
    return words / (WPS * (1 + rate / 100)) + GAP * max(0, len(lines) - 1)


def plan_fit(
    lines: list[str],
    has_asset: list[bool],
    headroom: list[float],
    target: int,
    *,
    rate: str = "+0%",
    voice_sec: float | None = None,
    credits: bool = False,
) -> dict[str, Any]:
    """{estimated_sec, narration_sec, rate, holds, filler, warnings, cut_lines} for the plan step (no LLM)."""
    limit = min(float(target), 60.0)
    extra = (CREDITS_SEC + GAP if credits else 0.0) + TAIL
    warnings: list[str] = []
    cut: list[int] = []
    r = rate_pct(rate)
    if voice_sec is not None:
        narration = voice_sec
        if narration + extra > limit:
            warnings.append(f"Your voiceover is {voice_sec:.1f} s, over the {target} s target. Raise the target "
                            f"to {min(60, int((narration + extra) // 5 + 1) * 5)} s or trim the recording.")  # fmt: skip
    else:
        narration = speech_sec(lines, r)
        while narration + extra > limit and r < MAX_RATE:
            r = min(MAX_RATE, r + 5)
            narration = speech_sec(lines, r)
        if narration + extra > limit:
            keep = list(range(len(lines)))
            for i in sorted(keep, key=lambda i: -spoken_words(lines[i])):
                if speech_sec([lines[j] for j in keep], r) + extra <= limit or len(keep) <= 1:
                    break
                keep.remove(i)
                cut.append(i)
            warnings.append(
                f"At +{MAX_RATE}% the narration is still {narration + extra:.1f} s; cut the suggested lines."
            )
    holds = [0.0] * len(lines)
    est = narration + extra
    aim = limit - 2.0
    order = sorted((i for i in range(len(lines)) if has_asset[i]), key=lambda i: -headroom[i])
    while est < aim and order:
        grew = False
        for i in order:
            step = min(0.5, MAX_HOLD - holds[i], aim - est)
            if step <= 0.01:
                continue
            holds[i] = round(holds[i] + step, 2)
            est += step
            grew = True
            if est >= aim:
                break
        if not grew:
            break
    filler = est < limit - 6.0 and est + FILLER_SEC + GAP <= limit
    if filler:
        est += FILLER_SEC + GAP
    return {"estimated_sec": round(est, 2), "narration_sec": round(narration, 2), "rate": f"{'+' if r >= 0 else ''}{r}%",
            "holds": holds, "filler": filler, "warnings": warnings, "cut_lines": cut, "target_sec": target,
            "measured": False}  # fmt: skip
