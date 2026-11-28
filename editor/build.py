""" "Stitch it": edit.json -> measured voice timing -> holds + beat snap -> proxies -> script.json.

The video is never longer than the target: TTS speeds up to +15% (at most 2 extra passes), holds and beat delays
only spend the time that is left, and a build that still runs over fails with the lines it suggests cutting.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from common import ROOT, assets, read_json, sha256_file, write_json
from editor import beats, fit, project, proxies
from editor.plan import _rec

KEN_BURNS = ("in", "left", "out", "right")
MARGIN = 0.05  # seconds kept free under the target for rounding in the mixer and renderer


class StaleScript(ValueError):
    """script.json changed after the last Stitch (for example by Cold Spot fixes)."""


def _scene_for(plan: dict[str, Any], i: int, line: str, m: dict[str, Any]) -> dict[str, Any]:
    sc: dict[str, Any] = {
        "beat": m.get("beat") or "concept",
        "narration": line,
        "visual": m.get("visual") or {"type": "headline", "heading": line[:60]},
    }
    a = project.asset(plan, m.get("asset"))
    if a and not a.get("excluded"):
        sc["asset"] = a["id"]
    elif chart := next((c for c in plan.get("charts") or [] if c.get("text") == line), None):
        sc["visual"], sc["asset"] = chart["visual"], chart["record"]["id"]  # a series episode's data chart
    return sc


def draft(plan: dict[str, Any]) -> tuple[dict[str, Any], list[int]]:
    """Script without timing. Returns (script, line index per scene or -1 for cards)."""
    by_line = {m["line"]: m for m in plan.get("matches", [])}
    scenes, owner = [], []
    for i, line in enumerate(plan["lines"]):
        scenes.append(_scene_for(plan, i, line, by_line.get(i, {})))
        owner.append(i)
    if (plan.get("fit") or {}).get("filler") and scenes:
        card = {"beat": "other", "narration": "", "hold_sec": fit.FILLER_SEC,
                "visual": {"type": "headline", "heading": plan.get("cover_text") or plan["title"]}}  # fmt: skip
        at = max(0, len(scenes) - 1)  # before the takeaway
        scenes.insert(at, card)
        owner.insert(at, -1)
    voice = plan.get("voice") or {}
    if voice.get("mode") == "upload":
        rec = project.asset(plan, voice.get("asset"))
        if not rec:
            raise ValueError("voice: the chosen voiceover is no longer in this project")
        v = {"engine": "user", "file": rec["stored"]}
    else:
        v = {"engine": voice.get("engine", "edge-tts"), "voice": voice.get("voice", "en-US-AndrewNeural"),
             "rate": (plan.get("fit") or {}).get("rate") or voice.get("rate", "+0%")}  # fmt: skip
    script = {
        "title": plan["title"], "slug": plan["slug"], "description": "", "style": plan["style"],
        "aspect_ratio": plan["aspect"], "music_mood": (plan.get("music") or {}).get("mood", "documentary"),
        "voice": v, "cover_text": plan.get("cover_text") or plan["title"][:40], "input_mode": "edit",
        "target_sec": plan["target_sec"], "edit": f"projects/{plan['slug']}/edit.json", "scenes": scenes,
        "platforms": ["youtube"],
    }  # fmt: skip
    return script, owner


def used_records(plan: dict[str, Any], script: dict[str, Any]) -> list[dict[str, Any]]:
    ids = {s.get("asset") for s in script["scenes"] if s.get("asset")} | {(script.get("music") or {}).get("asset")}
    charts = {c["record"]["id"]: c["record"] for c in plan.get("charts") or []}
    return [
        {k: v for k, v in a.items() if k in assets.AssetRecord.__annotations__}
        for a in [*plan["assets"], *charts.values()]
        if a["id"] in ids
    ]


def _measure(script: dict[str, Any], run_dir: Path) -> dict[str, Any]:
    from audio_pipeline import make_voice_and_subs as mv

    probe = {
        **script,
        "scenes": [{**s, "hold_sec": s.get("hold_sec", 0) if not s.get("narration") else 0} for s in script["scenes"]],
    }
    return mv.run_pipeline(run_dir / "script.measure.json", run_dir, script=probe)


def _beat_grid(plan: dict[str, Any], limit: float) -> tuple[list[float], float]:
    """Beat times in video time (the track starts at its first strong beat and loops) and that offset."""
    m = plan.get("music") or {}
    rec = project.asset(plan, m.get("asset"))
    if not rec or not m.get("beat_sync"):
        return [], 0.0
    q = rec.get("quality") or {}
    if float(q.get("beat_confidence") or 0) < beats.MIN_CONFIDENCE or not q.get("beats"):
        return [], 0.0
    offset = float(q.get("offset_sec") or 0)
    period = float(rec.get("duration_sec") or 0)
    grid: list[float] = []
    loop = 0.0
    while loop < limit + 1 and period > 1:
        grid += [round(b - offset + loop, 3) for b in q["beats"] if 0 < b - offset + loop <= limit + 1]
        loop += period
    return sorted(set(grid)), offset


def build(slug: str, *, force: bool = False) -> dict[str, Any]:
    plan = project.load(slug)
    if plan.get("status") not in ("planned", "built") or not plan.get("lines"):
        raise ValueError("plan the edit first (Plan it), then Stitch it")
    pdir = project.project_dir(slug)
    script_path = pdir / "script.json"
    if script_path.exists() and plan.get("built_hash") and not force and sha256_file(script_path) != plan["built_hash"]:
        raise StaleScript("script.json was edited after Stitch; rebuild with force to overwrite those edits")
    limit = min(float(plan["target_sec"]), 60.0)
    run_dir = pdir / "assets"
    media = run_dir / "media"
    notes = [n for n in plan.get("plan_notes", []) if not n.startswith("proxy failed")]

    script, owner = draft(plan)
    m = plan.get("music") or {}
    mrec = project.asset(plan, m.get("asset"))
    if mrec and not mrec.get("excluded"):
        script["music"] = {"file": mrec["stored"], "asset": mrec["id"], "offset_sec": 0.0,
                           "beat_sync": bool(m.get("beat_sync")), "volume": float(m.get("volume", 0.22))}  # fmt: skip
    records = used_records(plan, script)
    assets.apply_credits(script, records)
    owner += [-1] * (len(script["scenes"]) - len(owner))  # the credits card, if one was added
    user_voice = script["voice"]["engine"] == "user"

    print("[1/4] measuring the voice", flush=True)
    timing = _measure(script, run_dir)
    for _ in range(2):
        total = float(timing["total_duration_sec"]) + fit.TAIL
        rate = fit.rate_pct(script["voice"].get("rate", "+0%"))
        if total <= limit or user_voice or rate >= fit.MAX_RATE:
            break
        script["voice"]["rate"] = f"+{min(fit.MAX_RATE, rate + 5)}%"
        print(f"      {total:.1f} s is over {limit:.0f} s: rate {script['voice']['rate']}", flush=True)
        timing = _measure(script, run_dir)
    total = float(timing["total_duration_sec"]) + fit.TAIL
    if total > limit:
        over = total - limit
        spans = sorted(
            ((t["end"] - t["start"], i) for i, t in enumerate(timing["scenes"]) if owner[i] >= 0), reverse=True
        )
        cut, freed = [], 0.0
        for dur, i in spans:
            if freed >= over:
                break
            cut.append(owner[i])
            freed += dur
        if not user_voice:
            recs = [_rec("over_length", "cut_line", "warn", f"Line {j + 1} pushes the video past {plan['target_sec']} s.",
                         line=j, line_text=plan["lines"][j]) for j in cut]  # fmt: skip
            known = {r["key"] for r in plan["recommendations"]}
            plan["recommendations"] += [r for r in recs if r["key"] not in known]
            project.save(slug, plan)
        lines = ", ".join(str(j + 1) for j in sorted(cut))
        raise ValueError(f"the narration is {total:.1f} s, over the {plan['target_sec']} s target"
                         + (f" even at {script['voice'].get('rate')}; cut line(s) {lines} or raise the target" if not user_voice
                            else "; raise the target length or trim the voiceover"))  # fmt: skip

    print("[2/4] holds and beat sync", flush=True)
    gap = 0.0 if user_voice else fit.GAP
    n = len(script["scenes"])
    lens = [t["end"] - t["start"] - (gap if i < n - 1 else 0.0) for i, t in enumerate(timing["scenes"])]
    holds = (plan.get("fit") or {}).get("holds") or []
    extra = [float(holds[owner[i]]) if owner[i] >= 0 and owner[i] < len(holds) and script["scenes"][i].get("asset") else 0.0
             for i in range(n)]  # fmt: skip
    budget = max(0.0, limit - total - MARGIN)
    if sum(extra) > budget:
        k = budget / sum(extra)
        extra = [round(e * k, 3) for e in extra]
    # the plan's holds came from a words-per-second estimate; top them up from the measured time left
    room = [i for i in range(n) if script["scenes"][i].get("asset")]
    while room and total + sum(extra) < limit - 2.0:
        grew = False
        for i in room:
            step = min(0.5, fit.MAX_HOLD - extra[i], limit - 2.0 - total - sum(extra))
            if step > 0.01:
                extra[i] = round(extra[i] + step, 3)
                grew = True
        if not grew:
            break
    grid, offset = _beat_grid(plan, limit)
    snapped = 0
    if grid:
        script["music"]["offset_sec"] = round(offset, 3)
        cursor, cuts = 0.0, []
        for i in range(n - 1):
            cursor += lens[i] + extra[i] + gap
            cuts.append(cursor)
        left = budget - sum(extra)
        prev_shift = 0.0
        for i, new in enumerate(beats.snap_cuts(cuts, grid)):
            d = round(new - cuts[i] - prev_shift, 3)
            if d > 0 and d <= left:
                extra[i] += d
                left -= d
                prev_shift += d
                snapped += 1
            elif d > 0:
                break  # out of time: later cuts stay where they are
        print(f"      {snapped}/{len(cuts)} cut(s) moved onto the beat", flush=True)
    for i, sc in enumerate(script["scenes"]):
        if sc.get("narration") and extra[i] > 0.01:
            sc["hold_sec"] = round(min(10.0, lens[i] + extra[i]), 3)

    print("[3/4] proxies for your photos and clips", flush=True)
    kb = 0
    attribution = []
    for i, sc in enumerate(script["scenes"]):
        a = project.asset(plan, sc.get("asset"))
        if not a:
            continue
        need = lens[i] + extra[i] + (gap if i < n - 1 else fit.TAIL) + 0.5
        src = ROOT / a["stored"]
        q = a.get("quality") or {}
        focus = {k: (q.get("focus") or {}).get(k, 0.5) for k in ("x", "y")}
        name = f"s{i:02d}-{a['id'].split(':', 1)[1][:8].replace('/', '_')}"
        try:
            if a["kind"] == "image":
                p = proxies.make_image(src, media / f"{name}.jpg", plan["aspect"])
                sc["visual"] = {"type": "image", "src": f"assets/{slug}/media/{p.name}", "focus": focus,
                                "ken_burns": KEN_BURNS[kb % len(KEN_BURNS)]}  # fmt: skip
                kb += 1
            else:
                from engines.clipper_engine import scene_cuts

                clip_sec = float(a.get("duration_sec") or 0)
                cuts = scene_cuts(src) if clip_sec > need else []
                start = proxies.best_start(q.get("motion_profile") or [], clip_sec, need, cuts)
                p = proxies.make_clip(
                    src, media / f"{name}.mp4", plan["aspect"], start=start, need=need, clip_sec=clip_sec
                )
                sc["visual"] = {"type": "video", "src": f"assets/{slug}/media/{p.name}", "trim_start": 0,
                                "focus": focus, "motion": float(q.get("motion") or 0)}  # fmt: skip
        except (RuntimeError, OSError, ValueError) as exc:
            print(f"      proxy failed for {a['title']}: {str(exc)[:200]}; using the generated visual", flush=True)
            notes.append(f"proxy failed for {a['title']}: the scene uses its generated visual")
            sc.pop("asset", None)
            continue
        if a.get("origin") == "vault" and a.get("credit"):
            sc["visual"]["credit"] = f"{a.get('author') or 'unknown'} / {assets.LICENSES[a['license_code']].label}"[:60]
        attribution.append({**{k: v for k, v in a.items() if k in assets.AssetRecord.__annotations__}, "file": p.name})

    print("[4/4] writing script.json", flush=True)
    script["assets"] = used_records(plan, script)
    if attribution:
        old = read_json(media / "attribution.json") if (media / "attribution.json").exists() else []
        mine = {e["file"] for e in attribution}
        write_json(media / "attribution.json", [e for e in old if e.get("file") not in mine] + attribution)
    if plan.get("series"):
        script["series"] = plan["series"]
    write_json(script_path, script)
    if plan.get("series"):  # this edit is now the episode's project (the Grimoire log reads its script)
        from series import log as series_log

        try:
            series_log.after_write(plan["series"]["id"], int(plan["series"]["episode"]), slug, script)
        except (KeyError, ValueError) as exc:  # script.json is safe on disk; a log failure must not fail Stitch
            print(f"      series log: {exc}", flush=True)
    est = sum(lens[i] + extra[i] for i in range(n)) + gap * (n - 1) + fit.TAIL
    plan.update(status="built", built_hash=sha256_file(script_path),
                built_at=datetime.now(timezone.utc).isoformat(timespec="seconds"), plan_notes=notes)  # fmt: skip
    plan["fit"] = {**plan.get("fit", {}), "estimated_sec": round(est, 2), "measured": True, "rate": script["voice"].get("rate", "+0%"),
                   "beat_snapped": snapped}  # fmt: skip
    project.save(slug, plan)
    print(f"SCRIPT {script_path} ({len(script['scenes'])} scenes, ~{est:.1f} s of {plan['target_sec']} s)", flush=True)
    return script
