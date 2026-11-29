"""The plan job (quality -> describe -> base script -> match -> fit -> recommendations) and the creator's decisions.

Nothing here deletes a file: an approved drop only sets `excluded` and clears the asset's matches.
"""

from __future__ import annotations

from typing import Any

from common import ROOT, sha256_text
from editor import fit, match, project, quality

SEVERITY = {"drop": "drop", "block": "drop", "warn": "warn", "info": "info"}


class NoModel:
    """A provider that always fails, so every LLM step takes its deterministic fallback (--no-llm)."""

    name, model, temperature = "none", "none", 0.0

    def generate_json(self, *_a: Any, **_k: Any) -> Any:
        from llm.providers import LLMError

        raise LLMError("the language model is off for this plan (--no-llm)")

    vision_json = generate_json
    generate_text = generate_json


def visuals(plan: dict[str, Any]) -> list[dict[str, Any]]:
    return [a for a in plan.get("assets", []) if a.get("role") == "visual" and not a.get("excluded")]


def _rec(code: str, action: str, severity: str, reason: str, asset: str | None = None, line: int | None = None,
         line_text: str = "") -> dict[str, Any]:  # fmt: skip
    key = f"{code}|{asset or ''}|{line_text}"
    return {"id": "r" + sha256_text(key)[:8], "asset": asset, "line": line, "action": action, "code": code,
            "reason": reason, "severity": severity, "status": "pending", "key": key}  # fmt: skip


def recommendations(plan: dict[str, Any], unmatched: list[str], fit_out: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for a in plan.get("assets", []):
        issues = (a.get("quality") or {}).get("issues") or []
        if a.get("excluded"):
            bad = next((i for i in issues if i["code"] == "unreadable"), None)
            if bad:  # already out of the plan; listed so the creator sees why
                out.append(_rec("unreadable", "drop", "drop", bad["text"], a["id"]))
            continue
        for i in (a.get("quality") or {}).get("issues", []):
            if i["code"] in ("low_res", "too_short", "duplicate") and i["severity"] in ("drop", "block"):
                out.append(_rec(i["code"], "drop", "drop", i["text"], a["id"]))
            elif i["code"] == "aspect_crop" and (a["quality"].get("crop_loss") or 0) >= quality.RECROP_LOSS:
                out.append(
                    _rec("aspect_crop", "recrop", "info", i["text"] + " Approve to keep it with this crop.", a["id"])
                )
    for later, earlier, dist in quality.near_duplicates(visuals(plan)):
        if not any(r["asset"] == later and r["code"] == "duplicate" for r in out):
            title = (project.asset(plan, earlier) or {}).get("title", earlier)
            out.append(
                _rec(
                    "near_duplicate",
                    "drop",
                    "drop",
                    f"Looks almost the same as “{title}” ({dist}/64 bits differ).",
                    later,
                )
            )
    flagged = {r["asset"] for r in out if r["action"] == "drop"}
    for aid in unmatched:
        if aid not in flagged:
            out.append(
                _rec("unmatched", "drop", "info", "Not needed for any line; nothing in the script points at it.", aid)
            )
    lines = plan.get("lines", [])
    for i in fit_out.get("cut_lines", []):
        out.append(_rec("over_length", "cut_line", "warn",
                        f"Line {i + 1} ({len(lines[i].split())} words) pushes the video past {plan['target_sec']} s.",
                        line=i, line_text=lines[i]))  # fmt: skip
    old = {r.get("key"): r for r in plan.get("recommendations", [])}
    for r in out:
        prev = old.get(r["key"])
        if prev and prev.get("status") in ("approved", "rejected"):
            r["status"] = prev["status"]  # the creator is not asked twice
    return out


def refit(plan: dict[str, Any]) -> dict[str, Any]:
    lines = plan.get("lines", [])
    by_line = {m["line"]: m for m in plan.get("matches", [])}
    has, head = [], []
    for i in range(len(lines)):
        a = project.asset(plan, (by_line.get(i) or {}).get("asset"))
        has.append(bool(a))
        if a and a["kind"] == "video":
            spare = float(a.get("duration_sec") or 0) - len(lines[i].split()) / fit.WPS
            head.append(1.0 + max(0.0, min(5.0, spare)) / 5.0)  # clips with spare footage hold first
        else:
            head.append(0.5 if a else 0.0)
    voice = plan.get("voice") or {}
    vrec = project.asset(plan, voice.get("asset")) if voice.get("mode") == "upload" else None
    used = [a for a in (project.asset(plan, m.get("asset")) for m in plan.get("matches", [])) if a]
    return fit.plan_fit(lines, has, head, int(plan["target_sec"]), rate=str(voice.get("rate", "+0%")),
                        voice_sec=float(vrec["duration_sec"]) if vrec else None,
                        credits=any(a.get("attribution_required") for a in used))  # fmt: skip


def directions(plan: dict[str, Any]) -> dict[int, str]:
    """The user's per-line notes ('show a payoff table here'), keyed by line number."""
    return {int(k): str(v) for k, v in (plan.get("directions") or {}).items() if str(k).isdigit() and str(v).strip()}


def _base_script(plan: dict[str, Any], provider: Any) -> dict[str, Any]:
    from llm.tasks import script_from_text

    text = "\n\n".join(plan["lines"]) if plan.get("lines") else plan.get("script_text", "")
    voice = plan.get("voice") or {}
    tts = {k: voice[k] for k in ("engine", "voice", "rate") if k in voice} if voice.get("mode") == "tts" else {}
    return script_from_text(text, title=plan["title"], style=plan["style"], aspect=plan["aspect"],
                            mood=(plan.get("music") or {}).get("mood", "documentary"), voice=tts,
                            provider=provider, grounding=False, directions=directions(plan),
                            on_status=lambda s: print(f"      script: {s}", flush=True))  # fmt: skip


def run_plan(slug: str, *, use_llm: bool = True, transcribe: bool = True) -> dict[str, Any]:
    """The plan job. edit.json is written once, at the end, so a failure leaves it unchanged."""
    from editor import describe

    plan = project.load(slug)
    provider: Any = NoModel()
    if use_llm:
        from llm.providers import get_provider

        provider = get_provider()
    work = project.project_dir(slug) / "uploads" / ".work"
    work.mkdir(parents=True, exist_ok=True)
    notes: list[str] = []
    print(f"[1/5] quality checks on {len(plan.get('assets', []))} file(s)", flush=True)
    for a in plan.get("assets", []):
        if not a.get("excluded"):
            a["quality"] = quality.check(a, ROOT / a["stored"], plan["aspect"], work)
    voice = plan.get("voice") or {}
    vrec = project.asset(plan, voice.get("asset")) if voice.get("mode") == "upload" else None
    if vrec and not plan.get("script_text", "").strip() and not plan.get("lines"):
        print("      no script: the voiceover transcript becomes the script", flush=True)
        from audio_pipeline.make_voice_and_subs import transcribe_words
        from llm.tasks import split_narration

        words = transcribe_words(ROOT / vrec["stored"], "auto", "auto", None)
        plan["script_text"] = " ".join(w["word"] for w in words)
        plan["lines"] = split_narration(plan["script_text"])
    if not plan.get("lines") and not plan.get("script_text", "").strip():
        raise ValueError("add a script (or upload a voiceover) before planning")
    print("[2/5] describing photos and clips", flush=True)
    vis = visuals(plan)
    d_notes, method = describe.describe(vis, work, provider if use_llm else None, transcribe=transcribe)
    notes += d_notes
    print(f"      described by {method}", flush=True)
    print("[3/5] generated visuals for every line", flush=True)
    base = _base_script(plan, provider)
    plan["lines"] = [s["narration"] for s in base["scenes"]]
    plan["cover_text"] = base.get("cover_text", "")
    plan["base_title"] = base.get("title", plan["title"])
    plan["pins"] = {k: v for k, v in (plan.get("pins") or {}).items() if 0 <= v < len(plan["lines"])}
    print("[4/5] matching assets to lines", flush=True)
    notes_for = directions(plan)  # a direction counts as part of its line when matching assets
    match_lines = [f"{t} {notes_for[i]}" if i in notes_for else t for i, t in enumerate(plan["lines"])]
    matches, unmatched, m_notes = match.match(match_lines, vis, plan["pins"], order_lock=bool(plan.get("order_lock")),
                                              provider=provider if use_llm else None)  # fmt: skip
    notes += m_notes
    for m, sc in zip(matches, base["scenes"], strict=True):
        m["visual"] = sc["visual"]
        m["beat"] = sc.get("beat", "")
    plan["matches"] = matches
    print("[5/5] fitting the length and listing recommendations", flush=True)
    plan["fit"] = refit(plan)
    plan["recommendations"] = recommendations(plan, unmatched, plan["fit"])
    plan["plan_notes"] = notes
    plan["status"] = "planned"
    plan["unmatched"] = unmatched
    project.save(slug, plan)
    n = sum(1 for m in matches if m["asset"])
    print(f"PLANNED {slug}: {n}/{len(matches)} lines use your assets, ~{plan['fit']['estimated_sec']} s of "
          f"{plan['target_sec']} s, {len(plan['recommendations'])} recommendation(s)", flush=True)  # fmt: skip
    return plan


def _undo(plan: dict[str, Any], r: dict[str, Any]) -> None:
    """Reverse an approved drop or recrop (cut_line has no Undo: its line is gone). The caller refits."""
    a = project.asset(plan, r.get("asset"))
    if not a or r["action"] not in ("drop", "recrop"):
        return
    if r["action"] == "recrop":
        a["crop_ok"] = False
        return
    a["excluded"] = False
    u = r.pop("undo", None) or {}
    pins = plan.get("pins") or {}
    plan["pins"] = {**pins, **{k: v for k, v in (u.get("pins") or {}).items()
                               if 0 <= v < len(plan.get("lines", [])) and v not in pins.values()}}  # fmt: skip
    if u.get("music") and plan.get("music") is not None:
        plan["music"]["asset"] = a["id"]
    pinned = plan["pins"].get(a["id"])
    for m in plan.get("matches", []):
        if m["line"] in (u.get("lines") or []) and m.get("source") == "generated":
            src = "pinned" if pinned == m["line"] else "keyword"
            m.update(asset=a["id"], source=src, score=1.0 if src == "pinned" else 0.5,
                     why="pinned by you" if src == "pinned" else "restored after undo")  # fmt: skip


def apply_decisions(plan: dict[str, Any], decisions: list[dict[str, Any]]) -> dict[str, Any]:
    """approve/reject recommendations. Approved drop -> excluded; cut_line -> line removed; recrop -> kept as is.
    An approved drop or recrop set back to pending/rejected is undone (asset, match, pin and music come back)."""
    recs = {r["id"]: r for r in plan.get("recommendations", [])}
    for d in decisions:
        if d.get("id") not in recs:
            raise ValueError(f"decisions: unknown recommendation {d.get('id')}")
        if d.get("status") not in ("approved", "rejected", "pending"):
            raise ValueError("decisions: status approved, rejected or pending")
    cut: list[int] = []
    for d in decisions:
        r = recs[d["id"]]
        prev, r["status"] = r.get("status"), d["status"]
        if prev == "approved" and d["status"] != "approved":
            _undo(plan, r)
            continue
        if d["status"] != "approved" or prev == "approved":
            continue
        if r["action"] == "drop" and r.get("asset"):
            a = project.asset(plan, r["asset"])
            if a:
                a["excluded"] = True
            pin = (plan.get("pins") or {}).get(r["asset"])
            r["undo"] = {"lines": [m["line"] for m in plan.get("matches", []) if m.get("asset") == r["asset"]],
                         "pins": {r["asset"]: pin} if pin is not None else {},
                         "music": (plan.get("music") or {}).get("asset") == r["asset"]}  # fmt: skip
            plan["matches"] = [{**m, "asset": None, "source": "generated", "score": 0.0, "why": "your asset was dropped"}
                               if m.get("asset") == r["asset"] else m for m in plan.get("matches", [])]  # fmt: skip
            plan["pins"] = {k: v for k, v in (plan.get("pins") or {}).items() if k != r["asset"]}
            if (plan.get("music") or {}).get("asset") == r["asset"]:
                plan["music"]["asset"] = None
        elif r["action"] == "cut_line" and r.get("line") is not None:
            text = r["key"].split("|", 2)[2]
            idx = next((i for i, x in enumerate(plan.get("lines", [])) if x == text), None)
            if idx is not None:
                cut.append(idx)
        elif r["action"] == "recrop" and r.get("asset"):
            a = project.asset(plan, r["asset"])
            if a:
                a["crop_ok"] = True
    for idx in sorted(set(cut), reverse=True):
        plan["lines"].pop(idx)
        plan["matches"] = [m for m in plan.get("matches", []) if m["line"] != idx]
        for m in plan["matches"]:
            if m["line"] > idx:
                m["line"] -= 1
        plan["pins"] = {k: (v - 1 if v > idx else v) for k, v in (plan.get("pins") or {}).items() if v != idx}
    if plan.get("matches"):  # the fit is recomputed synchronously; cut suggestions follow the new lines
        plan["fit"] = refit(plan)
        fresh = [r for r in recommendations(plan, [], plan["fit"]) if r["code"] == "over_length"]
        rest = [r for r in plan["recommendations"] if r["code"] != "over_length"]
        plan["recommendations"] = rest + fresh
    return plan


def pin_vault(plan: dict[str, Any], line: int, rec: dict[str, Any]) -> dict[str, Any]:
    """Append a fetched vault record as a visual and pin it to `line` (the caller already checked the licence)."""
    if not 0 <= line < len(plan.get("lines", [])):
        raise ValueError(f"line: {line} is not a script line")
    others = [a for a in plan.get("assets", []) if a["id"] != rec["id"]]
    entry = {**rec, "role": "visual", "note": "", "excluded": False, "order": len(others),
             "described_by": "vault", "quality": {"ok": True, "issues": []}}  # fmt: skip
    plan["assets"] = [*others, entry]
    plan["pins"] = {**{k: v for k, v in (plan.get("pins") or {}).items() if v != line}, rec["id"]: line}
    plan["matches"] = [{**m, "asset": rec["id"], "source": "vault", "score": 1.0, "why": "picked from the Boneyard"}
                       if m["line"] == line else m for m in plan.get("matches", [])]  # fmt: skip
    plan["fit"] = refit(plan) if plan.get("matches") else plan.get("fit", {})
    return plan
