"""CLI for LLM tasks (the UI runs these as logged jobs).

python -m llm.cli write-script --prompt "Why prices rise" [--title ... --style ... --aspect 9:16 --mood ... --duration 50]
python -m llm.cli write-script --mode script --text-file my_script.txt --title "My title"   # keeps your words verbatim
python -m llm.cli metadata --slug my-video          # (re)write titles/hashtags/tags into output/<slug>.meta.json
python -m llm.cli ping                              # test the configured provider
python -m llm.cli models                            # list Gemini models available to your key
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common import PROJECTS, paths, read_json, settings, voices, write_json  # noqa: E402
from common.slugs import title_slug  # noqa: E402
from llm.providers import get_provider  # noqa: E402
from llm.tasks import script_from_text, write_metadata, write_script  # noqa: E402
from prompts.script_templates import default_aspect_for  # noqa: E402


def cmd_write_script(a: argparse.Namespace) -> int:
    cfg = settings.load()
    prefs = cfg["defaults"]
    explicit = re.sub(r"[^a-z0-9_-]+", "-", a.slug.lower()).strip("-") if a.slug else ""
    if explicit and (PROJECTS / explicit / "script.json").exists() and not a.overwrite:
        print(f"{PROJECTS / explicit / 'script.json'} exists; pass --overwrite to replace it", file=sys.stderr)
        return 2
    if a.mode == "idea" and not (a.prompt or "").strip():
        print("idea mode needs --prompt", file=sys.stderr)
        return 2
    if a.mode == "script" and not (a.text_file or (a.prompt or "").strip()):
        print("script mode needs --text-file", file=sys.stderr)
        return 2
    style = a.style or prefs["style"]
    aspect = a.aspect or default_aspect_for(style) or prefs["aspect_ratio"]
    mood = a.mood or prefs["music_mood"]
    language = voices.language_key(a.language or prefs.get("language"))
    # the user's narrator, else the style's own (English) or the language's default voice
    picked = a.voice or (prefs["voice"] if prefs.get("voice_engine") == "kokoro" and language == "english" else None)
    voice = {**voices.voice_for(style, language, picked), "rate": prefs["rate"]}
    ground = cfg["llm"].get("grounding", True) if a.ground is None else a.ground
    say = lambda msg: print(f"  {msg}", flush=True)  # noqa: E731
    print(
        f"{'keeping your script' if a.mode == 'script' else 'writing script'} with {cfg['llm']['provider']} ...",
        flush=True,
    )
    if a.mode == "script":
        text = Path(a.text_file).read_text(encoding="utf-8") if a.text_file else (a.prompt or "")
        script = script_from_text(
            text,
            title=a.title or "",
            style=style,
            aspect=aspect,
            mood=mood,
            voice=voice,
            grounding=ground,
            on_status=say,
        )
    else:
        script = write_script(
            brief=a.prompt or "",
            style=style,
            aspect=aspect,
            mood=mood,
            duration_sec=a.duration or int(prefs["target_duration_sec"]),
            voice=voice,
            language=voices.LANGUAGES[language]["prompt"],
            grounding=ground,
            on_status=say,
        )
        if a.title:
            script["title"] = a.title[:100]
    script["platforms"] = a.platforms.split(",") if a.platforms else ["youtube"]
    script["language"] = language
    for key in ("caption_style", "transition", "sfx"):  # unset keeps the route default
        if getattr(a, key):
            script[key] = getattr(a, key)
    if a.clip_source:
        script.setdefault("clip", {})["source"] = a.clip_source
    slug = explicit or title_slug(script["title"])  # the slug comes from the Title only, never prompt or script text
    proj = PROJECTS / slug
    proj.mkdir(parents=True, exist_ok=True)
    write_json(proj / "script.json", script)
    print(f"SCRIPT {proj / 'script.json'} ({len(script['scenes'])} scenes)", flush=True)
    for f in script.get("facts_to_verify", []):
        print(f"  verify: {f}", flush=True)
    return 0


def cmd_metadata(a: argparse.Namespace) -> int:
    meta_path = paths.find(a.slug, "meta") or paths.meta_path(a.slug)
    script = read_json(PROJECTS / a.slug / "script.json")
    meta = read_json(meta_path) if meta_path.exists() else {}
    gen = write_metadata(
        {**script, "aspect_ratio": meta.get("aspect_ratio", script.get("aspect_ratio"))},
        meta.get("platform_targets", ["youtube"]),
    )
    meta.update(
        {
            "title": gen["titles"][0],
            "title_variants": gen["titles"],
            "hook_variants": gen["hook_variants"],
            "description": gen["description"],
            "hashtags": gen["hashtags"],
            "tags": gen["tags"],
            "pinned_comment": gen["pinned_comment"],
            "thumbnail_text": gen["thumbnail_text"],
            "metadata_source": "llm",
        }
    )
    write_json(meta_path, meta)
    print(f"METADATA {meta_path}: {gen['titles'][0]} | {' '.join(gen['hashtags'])}", flush=True)
    return 0


def cmd_ping(_: argparse.Namespace) -> int:
    print(get_provider().ping(), flush=True)
    return 0


def cmd_models(a: argparse.Namespace) -> int:
    """Models your key can use: Gemini, Groq, or OpenRouter (free ones only)."""
    p = get_provider(a.provider or "gemini")
    lister = getattr(p, "list_models", None)
    if not lister:
        print(f"{p.name} has no model list here; type the model name in Settings")
        return 1
    models = lister()
    print(f"{len(models)} {p.name} model(s):")
    for m in models:
        print(m)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write-script")
    w.add_argument(
        "--mode", choices=["idea", "script"], default="idea", help="idea: AI writes it; script: keep your text"
    )
    w.add_argument("--prompt", help="the idea (idea mode)")
    w.add_argument("--text-file", help="file holding your script (script mode)")
    w.add_argument("--title", help="video title; the project slug is built from it")
    w.add_argument("--ground", dest="ground", action="store_true", default=None, help="use Google Search grounding")
    w.add_argument("--no-ground", dest="ground", action="store_false")
    w.add_argument("--slug")
    w.add_argument("--style")
    w.add_argument("--aspect", choices=["9:16", "16:9", "1:1"])
    w.add_argument("--mood", choices=["chill", "documentary", "upbeat", "dramatic"])
    w.add_argument("--duration", type=int)
    w.add_argument("--platforms", help="comma list, e.g. youtube,instagram")
    w.add_argument("--overwrite", action="store_true")
    w.add_argument("--language", choices=list(voices.LANGUAGES), help="english | hinglish | hindi")
    w.add_argument("--voice", help="narrator id, e.g. hi-IN-SwaraNeural (default: the style's narrator)")
    w.add_argument("--caption-style", help="word_highlight | phrase_box | minimal_editorial | none")
    w.add_argument("--transition", help="hard_cut | fade | whip_pan | paper_slide | pen_draw (Remotion styles)")
    w.add_argument("--sfx", choices=["auto", "none"])
    w.add_argument("--clip-source", help="clip_repurpose: video URL or path")
    w.set_defaults(func=cmd_write_script)
    m = sub.add_parser("metadata")
    m.add_argument("--slug", required=True)
    m.set_defaults(func=cmd_metadata)
    sub.add_parser("ping").set_defaults(func=cmd_ping)
    m = sub.add_parser("models")
    m.add_argument("--provider", choices=["gemini", "groq", "openrouter"], default="gemini")
    m.set_defaults(func=cmd_models)
    a = p.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    raise SystemExit(main())
