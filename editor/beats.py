"""Beat detection with numpy only: spectral-flux onsets -> tempo by autocorrelation -> phase -> beat grid.

`snap_cuts` is the pure rule the build uses: a cut moves later (never earlier) to the next beat when that beat
is at most `max_shift` seconds away.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from common import which

SR = 22_050
FRAME, HOP = 1024, 512
MIN_CONFIDENCE = 0.3


def decode(path: Path, seconds: float = 90.0) -> np.ndarray:
    raw = subprocess.run(
        [which("ffmpeg"), "-v", "error", "-t", f"{seconds}", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip
    return np.frombuffer(raw, dtype=np.float32)


def onset_envelope(y: np.ndarray) -> np.ndarray:
    """Half-wave-rectified spectral flux per hop (Hann window)."""
    if len(y) < FRAME * 2:
        return np.zeros(0, dtype=np.float32)
    n = 1 + (len(y) - FRAME) // HOP
    idx = np.arange(FRAME)[None, :] + HOP * np.arange(n)[:, None]
    mag = np.abs(np.fft.rfft(y[idx] * np.hanning(FRAME)[None, :], axis=1))
    flux = np.maximum(0.0, np.diff(np.log1p(mag), axis=0)).sum(axis=1)
    return np.concatenate([[0.0], flux]).astype(np.float32)


def detect(y: np.ndarray, sr: int = SR) -> dict[str, Any]:
    """{bpm, confidence 0..1, beats [s], offset_sec}: offset is the strongest beat in the first 4 s."""
    env = onset_envelope(y)
    fps = sr / HOP
    empty = {"bpm": 0.0, "confidence": 0.0, "beats": [], "offset_sec": 0.0}
    if len(env) < fps * 4 or float(env.max(initial=0)) < 1.0:  # no onsets at all (silence, a steady tone)
        return empty
    e = np.convolve(env, np.hanning(5) / np.hanning(5).sum(), mode="same")  # broad peaks survive fractional lags
    e = e - e.mean()
    ac = np.correlate(e, e, mode="full")[len(e) - 1 :]
    lo, hi = int(fps * 60 / 180), int(fps * 60 / 60)
    band = ac[lo : hi + 1]
    if not len(band) or ac[0] <= 0:
        return empty
    # a log-normal tempo prior around 120 BPM stops octave errors (60 BPM scores as high as 120 on a click track)
    bpm_axis = 60 * fps / np.arange(lo, hi + 1)
    prior = np.exp(-0.5 * np.log2(bpm_axis / 120.0) ** 2)
    lag = lo + int(np.argmax(np.maximum(band, 0) * prior))
    # the tempo peak as a correlation (0..1 of the envelope's energy), so 0.6 or more counts as fully steady
    confidence = float(np.clip(band[lag - lo] / ac[0] / 0.6, 0.0, 1.0))
    # the autocorrelation lag is whole frames (~23 ms); refine period and phase to 1/20 frame with a comb
    best = (-1.0, float(lag), 0)
    for period in np.arange(max(2.0, lag - 1.0), lag + 1.0001, 0.05):
        for phase in range(int(period) + 1):
            idx = np.round(phase + period * np.arange(int((len(env) - phase) / period))).astype(int)
            idx = idx[idx < len(env)]
            score = float(env[idx].mean()) if len(idx) else 0.0
            if score > best[0]:
                best = (score, float(period), phase)
    _, period, phase = best
    grid = np.round(phase + period * np.arange(int((len(env) - phase) / period))).astype(int)
    grid = grid[grid < len(env)]
    centre = 0.75 * FRAME / sr  # flux rises in frame j when the onset lands in the last half of its window
    beats = [round(float(i / fps + centre), 3) for i in grid]
    early = [i for i in grid if i / fps <= 4.0] or [int(grid[0])]
    strongest = max(early, key=lambda i: float(env[i]))
    return {"bpm": round(60 * fps / period, 1), "confidence": round(confidence, 3), "beats": beats,
            "offset_sec": round(float(strongest / fps + centre), 3)}  # fmt: skip


def analyse(path: Path) -> dict[str, Any]:
    try:
        return detect(decode(path))
    except (subprocess.CalledProcessError, ValueError, OSError):
        return {"bpm": 0.0, "confidence": 0.0, "beats": [], "offset_sec": 0.0}


def snap_cuts(cuts: list[float], beats: list[float], max_shift: float = 0.35) -> list[float]:
    """Each cut, delayed by the shifts before it, moves later to the next beat if that beat is <= max_shift away.

    Cuts never move earlier, and every earlier delay carries into the later cuts (the scenes after it start later).
    """
    out: list[float] = []
    carried = 0.0
    arr = np.asarray(sorted(beats), dtype=np.float64)
    for cut in cuts:
        t = cut + carried
        i = int(np.searchsorted(arr, t - 1e-6))
        if i < len(arr) and arr[i] - t <= max_shift:
            carried += float(arr[i]) - t
            t = float(arr[i])
        out.append(round(t, 3))
    return out
