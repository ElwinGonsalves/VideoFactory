"""Narration + word-level captions.

script.json -> (Edge-TTS | Kokoro) per scene -> narration.wav (48 kHz mono)
            -> faster-whisper word timestamps -> captions.json + timing.json

The audio is the master clock: ``timing.json`` holds the total duration and the
start/end of every scene, and every later step reads those numbers.

Usage:
    python audio_pipeline/make_voice_and_subs.py --script projects/demo/script.json \
        --out studio/public/assets
"""

from __future__ import annotations

import argparse
import asyncio
import re
import subprocess
import sys
import time
import warnings
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

from common import ROOT, read_json, run, sha256_text, which, write_json  # noqa: E402

SAMPLE_RATE = 48_000
SCENE_GAP_SEC = 0.25
CACHE_DIR = ROOT / "audio_pipeline" / "cache"
DEFAULT_VOICES = {"edge-tts": "en-US-AndrewNeural", "kokoro": "af_heart"}


def scene_texts(script: dict[str, Any]) -> list[str]:
    """Narration text for each scene (a bare `narration` string becomes one scene)."""
    if script.get("scenes"):
        return [str(s.get("narration", "")).strip() for s in script["scenes"]]
    if script.get("narration"):
        return [str(script["narration"]).strip()]
    raise ValueError("script.json needs `scenes[].narration` or a top-level `narration`.")


def _to_wav48(src: Path, dest: Path) -> None:
    run([which("ffmpeg"), "-y", "-i", str(src), "-ar", str(SAMPLE_RATE), "-ac", "1", str(dest)])


async def _edge_tts(text: str, voice: str, rate: str, dest: Path) -> None:
    import edge_tts

    await edge_tts.Communicate(text, voice, rate=rate).save(str(dest))


def synth_edge(text: str, voice: str, rate: str, dest: Path, attempts: int = 8) -> None:
    """Edge-TTS occasionally returns no audio; retry with backoff before giving up."""
    tmp = dest.with_suffix(".mp3")
    for attempt in range(1, attempts + 1):
        try:
            asyncio.run(_edge_tts(text, voice, rate, tmp))
            if tmp.exists() and tmp.stat().st_size > 0:
                break
        except Exception as exc:  # edge_tts raises several transport/protocol errors
            if attempt == attempts:
                raise RuntimeError(f"Edge-TTS failed after {attempts} attempts: {exc}") from exc
        time.sleep(min(20.0, 2.0**attempt))  # failures come in bursts; back off up to 20 s
    _to_wav48(tmp, dest)
    tmp.unlink(missing_ok=True)


def synth_kokoro(text: str, voice: str, rate: str, dest: Path) -> None:
    """Local Kokoro TTS. Needs `pip install kokoro soundfile` and espeak-ng for some voices."""
    try:
        from kokoro import KPipeline
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError("Kokoro is not installed. Use engine 'edge-tts' or `pip install kokoro`.") from exc
    import torch

    speed = 1.0 + _rate_to_fraction(rate)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    with warnings.catch_warnings():  # upstream torch deprecation noise, not actionable here
        warnings.simplefilter("ignore", (UserWarning, FutureWarning))
        pipeline = KPipeline(lang_code=voice[0] if voice else "a", repo_id="hexgrad/Kokoro-82M", device=device)
        chunks = [np.asarray(audio, dtype=np.float32) for _, _, audio in pipeline(text, voice=voice, speed=speed)]
    if not chunks:
        raise RuntimeError("Kokoro returned no audio.")
    tmp = dest.with_suffix(".k.wav")
    sf.write(str(tmp), np.concatenate(chunks), 24_000)
    _to_wav48(tmp, dest)
    tmp.unlink(missing_ok=True)


def _rate_to_fraction(rate: str) -> float:
    m = re.fullmatch(r"([+-]?\d+)%", rate.strip())
    return int(m.group(1)) / 100 if m else 0.0


def synth_scene(text: str, engine: str, voice: str, rate: str) -> Path:
    """Synthesize one scene, cached by content hash so re-runs are free."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    dest = CACHE_DIR / f"{sha256_text(engine, voice, rate, text)}.wav"
    if dest.exists():
        return dest
    if engine == "edge-tts":
        synth_edge(text, voice, rate, dest)
    elif engine == "kokoro":
        synth_kokoro(text, voice, rate, dest)
    else:
        raise ValueError(f"Unknown TTS engine: {engine}")
    return dest


def build_narration(
    texts: list[str], engine: str, voice: str, rate: str, out_wav: Path, holds: list[float] | None = None
) -> list[dict]:
    """Concatenate scene audio with short gaps. Returns scene timings in seconds.

    `holds` (aligned with texts) pads a scene with silence so it lasts at least that long; an empty text
    with a hold is a silent card of that length instead of the default 1 s.
    """
    pieces: list[np.ndarray] = []
    scenes: list[dict] = []
    cursor = 0.0
    gap = np.zeros(int(SCENE_GAP_SEC * SAMPLE_RATE), dtype=np.float32)
    for i, text in enumerate(texts):
        hold = holds[i] if holds and i < len(holds) else 0.0
        hold = max(0.0, min(10.0, float(hold or 0)))
        if text:
            data, sr = sf.read(str(synth_scene(text, engine, voice, rate)), dtype="float32")
            if sr != SAMPLE_RATE:
                raise RuntimeError(f"Unexpected sample rate {sr}")
            if data.ndim > 1:
                data = data.mean(axis=1)
        else:
            data = np.zeros(int((hold or 1.0) * SAMPLE_RATE), dtype=np.float32)
        if len(data) < int(hold * SAMPLE_RATE):  # padding after synthesis, so the TTS cache is unchanged
            data = np.concatenate([data, np.zeros(int(hold * SAMPLE_RATE) - len(data), dtype=np.float32)])
        length = len(data) / SAMPLE_RATE
        end = cursor + length + (SCENE_GAP_SEC if i < len(texts) - 1 else 0.0)
        scenes.append({"index": i, "start": round(cursor, 3), "end": round(end, 3), "text": text})
        pieces.append(data)
        if i < len(texts) - 1:
            pieces.append(gap)
        cursor = end
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav), np.concatenate(pieces), SAMPLE_RATE, subtype="PCM_16")
    return scenes


def resolve_model(model_name: str, device: str, language: str | None) -> str:
    """`auto` = small (accurate) on GPU, base (fast) on CPU. English-only `.en` models for English."""
    if model_name == "auto":
        model_name = "small.en" if device == "cuda" else "base.en"
    if language not in (None, "en"):
        model_name = model_name.replace(".en", "")
    return model_name


def transcribe_words(wav: Path, model_name: str, device: str, language: str | None) -> list[dict]:
    """Word-level timestamps with faster-whisper. `model_name` may be "auto" (see resolve_model)."""
    from faster_whisper import WhisperModel

    # Decode with FFmpeg to a 16 kHz float array, avoiding PyAV version mismatches.
    raw = subprocess.run(
        [which("ffmpeg"), "-v", "error", "-i", str(wav), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
        capture_output=True,
        check=True,
    ).stdout
    audio = np.frombuffer(raw, dtype=np.float32)

    def _run(dev: str, compute: str) -> list[dict]:
        name = resolve_model(model_name, dev, language)
        model = WhisperModel(name, device=dev, compute_type=compute)
        segments, _info = model.transcribe(audio, word_timestamps=True, language=language, beam_size=1)
        out: list[dict] = []
        for seg in segments:
            for w in seg.words or []:
                token = w.word.strip()
                if token:
                    out.append({"word": token, "start": round(w.start, 3), "end": round(w.end, 3)})
        return out

    if device == "cpu":
        return _run("cpu", "int8")
    try:
        return _run("cuda", "float16")
    except (RuntimeError, ValueError) as exc:
        if device == "cuda":
            raise
        print(f"faster-whisper: CUDA unavailable ({exc}); using CPU int8.", file=sys.stderr)
        return _run("cpu", "int8")


# Kokoro voice ids start with a language letter: af_heart = American English, ef_dora = Spanish, ...
KOKORO_LANGS = {"a": "en", "b": "en", "e": "es", "f": "fr", "h": "hi", "i": "it", "j": "ja", "p": "pt", "z": "zh"}


def language_from_voice(voice: str) -> str | None:
    """ISO language for Whisper from an Edge (en-US-AndrewNeural) or Kokoro (ef_dora) voice id."""
    m = re.match(r"^([a-z]{2})-[A-Z]{2}-", voice)
    if m:
        return m.group(1)
    m = re.match(r"^([a-z])[fm]_", voice)
    return KOKORO_LANGS.get(m.group(1)) if m else None


def script_captions(texts: list[str], scenes: list[dict]) -> list[dict]:
    """Word captions from the script text: each scene's words spread over its spoken span, by length.

    Leaves a small lead-in and tail per scene (the TTS breathes there) and weights words by characters
    plus a pause after punctuation, which tracks natural speech closely enough for word highlighting.
    """
    out: list[dict] = []
    for text, sc in zip(texts, scenes, strict=False):
        words = text.split()
        if not words:
            continue
        start, end = float(sc["start"]), float(sc["end"])
        span = max(0.2, end - start)
        lead, tail = min(0.12, span * 0.05), min(0.25, span * 0.08)
        weights = [len(w) + 2 + (3 if w[-1] in ",.!?;:।" else 0) for w in words]
        total = sum(weights)
        t = start + lead
        usable = span - lead - tail
        for w, wt in zip(words, weights, strict=True):
            d = usable * wt / total
            out.append({"word": w, "start": round(t, 3), "end": round(t + d * 0.92, 3)})
            t += d
    return out


MAX_VOICE_SEC = 60.0


def _norm(word: str) -> str:
    return re.sub(r"[^\w]+", "", word.lower())


def align_lines(texts: list[str], words: list[dict]) -> list[dict]:
    """Start/end of each script line inside a transcript, for a voiceover the creator recorded.

    Walks the transcript once: each line's tokens are matched (difflib) against windows that start within
    40% of the line's length of the cursor. A line ends 0.05 s before the next one starts. Empty lines get a
    zero-length span at the current point. Without any words, time is shared out by word count.
    """
    import difflib

    toks = [_norm(w["word"]) for w in words]
    total = float(words[-1]["end"]) if words else 0.0
    starts: list[float | None] = []
    cursor = 0
    for text in texts:
        line = [t for t in (_norm(x) for x in text.split()) if t]
        if not line or cursor >= len(toks):
            starts.append(None)
            continue
        m = len(line)
        reach = max(3, int(m * 0.4) + 1)
        best, best_s = -1.0, cursor
        for s in range(cursor, min(len(toks), cursor + reach + 1)):
            r = difflib.SequenceMatcher(None, line, toks[s : s + m], autojunk=False).ratio()
            if r > best + 1e-9:
                best, best_s = r, s
        starts.append(float(words[best_s]["start"]))
        cursor = best_s + m
    if not words:
        counts = [max(0, len(t.split())) for t in texts]
        span = sum(counts) or 1
        out, t = [], 0.0
        for c in counts:
            out.append({"start": round(t, 3), "end": round(t + c / span, 3)})
            t += c / span
        return out
    out = []
    for i, s in enumerate(starts):
        nxt = next((x for x in starts[i + 1 :] if x is not None), None)
        if s is None:
            prev = out[-1]["end"] if out else 0.0
            out.append({"start": prev, "end": prev})
            continue
        end = (nxt - 0.05) if nxt is not None else total
        out.append({"start": round(s if i else 0.0, 3), "end": round(max(s, end), 3)})
    return out


def user_voice(
    voice_file: Path, texts: list[str], holds: list[float] | None, out_wav: Path, whisper_model: str, device: str
) -> tuple[list[dict], list[dict]]:
    """The creator's own voiceover instead of TTS: (scene timings, word captions).

    The recording is cut at line boundaries; a scene with `hold_sec` longer than its audio gets silence after it,
    and every later word moves by the same amount, so captions stay on the spoken words.
    """
    from common import media_duration

    dur = media_duration(voice_file)
    if dur > MAX_VOICE_SEC:
        raise ValueError(f"voiceover is {dur:.1f} s; Shorts are 60 s at most. Trim it and upload again.")
    raw = out_wav.with_name("voice_raw.wav")
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    _to_wav48(voice_file, raw)
    audio, _sr = sf.read(str(raw), dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    words = transcribe_words(raw, whisper_model, device, None)
    spans = align_lines(texts, words)
    bounds = [0] + [int(round(sp["start"] * SAMPLE_RATE)) for sp in spans[1:]] + [len(audio)]
    for i in range(1, len(bounds)):
        bounds[i] = max(bounds[i - 1], min(len(audio), bounds[i]))
    pieces, scenes, shifts = [], [], []
    cursor = 0.0
    added = 0.0
    for i, text in enumerate(texts):
        hold = max(0.0, min(10.0, float((holds or [0.0] * len(texts))[i] if holds and i < len(holds) else 0.0)))
        piece = audio[bounds[i] : bounds[i + 1]]
        empty = not text and not len(piece)  # a silent card (filler, credits)
        pad = (hold or 1.0) if empty else max(0.0, hold - len(piece) / SAMPLE_RATE)
        data = np.concatenate([piece, np.zeros(int(pad * SAMPLE_RATE), dtype=np.float32)])
        length = len(data) / SAMPLE_RATE
        scenes.append({"index": i, "start": round(cursor, 3), "end": round(cursor + length, 3), "text": text})
        shifts.append((bounds[i + 1] / SAMPLE_RATE, added))  # words before this boundary move by `added`
        added += pad
        pieces.append(data)
        cursor += length
    sf.write(str(out_wav), np.concatenate(pieces) if pieces else np.zeros(1, np.float32), SAMPLE_RATE, subtype="PCM_16")
    raw.unlink(missing_ok=True)
    moved = []
    for w in words:
        off = next((a for edge, a in shifts if float(w["start"]) < edge), added)
        moved.append({"word": w["word"], "start": round(w["start"] + off, 3), "end": round(w["end"] + off, 3)})
    return scenes, moved


def run_pipeline(
    script_path: Path,
    out_dir: Path,
    engine: str | None = None,
    voice: str | None = None,
    rate: str | None = None,
    whisper_model: str = "auto",
    device: str = "auto",
    script: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """`script` (optional) is the in-memory script make_video already prepared (e.g. with the credits card)."""
    script = script if script is not None else read_json(script_path)
    cfg = script.get("voice", {})
    engine = engine or cfg.get("engine", "edge-tts")
    texts = scene_texts(script)
    holds = [float(s.get("hold_sec") or 0) for s in script.get("scenes") or []] or None
    narration = out_dir / "narration.wav"

    if engine == "user":  # the creator's own recording: no TTS, captions from its transcript
        scenes, words = user_voice(ROOT / cfg["file"], texts, holds, narration, whisper_model, device)
        timing = {"total_duration_sec": scenes[-1]["end"], "engine": "user", "voice": Path(cfg["file"]).name,
                  "rate": "+0%", "scenes": scenes, "narration": narration.name}  # fmt: skip
        write_json(out_dir / "captions.json", words)
        write_json(out_dir / "timing.json", timing)
        return timing

    voice = voice or cfg.get("voice") or DEFAULT_VOICES[engine]
    rate = rate or cfg.get("rate", "+0%")
    scenes = build_narration(texts, engine, voice, rate, narration, holds)
    total = scenes[-1]["end"]

    if script.get("language") in ("hindi", "hinglish"):
        # Whisper writes Hindi in Devanagari and mangles romanized Hinglish, so the captions use the script's
        # own words, timed inside each scene's measured audio span.
        words = script_captions(texts, scenes)
    else:
        lang = language_from_voice(voice)
        words = transcribe_words(narration, whisper_model, device, lang)

    write_json(out_dir / "captions.json", words)
    timing = {
        "total_duration_sec": total,
        "engine": engine,
        "voice": voice,
        "rate": rate,
        "scenes": scenes,
        "narration": narration.name,
    }
    write_json(out_dir / "timing.json", timing)
    return timing


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--script", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True, help="Directory for narration.wav/captions.json/timing.json")
    p.add_argument("--engine", choices=["edge-tts", "kokoro"])
    p.add_argument("--voice")
    p.add_argument("--rate", help='Edge-style rate, e.g. "+10%%"')
    p.add_argument("--whisper-model", default="auto", help="auto = small.en on GPU, base.en on CPU")
    p.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    args = p.parse_args(argv)
    timing = run_pipeline(args.script, args.out, args.engine, args.voice, args.rate, args.whisper_model, args.device)
    print(f"narration: {timing['total_duration_sec']:.2f}s, {len(timing['scenes'])} scene(s) -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
