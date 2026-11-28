"""End-to-end check against a running studio server: a game-theory series, planned episodes, a Groq-written
episode script, then the episode stitched from uploaded files plus Boneyard (vault) photos, a Cold Spot check and
fix, a render and an ffprobe of the MP4. Uses the real LLM, the real vault and the real renderer.

    python scripts/e2e_check.py --url http://127.0.0.1:8785 --clip <video> --music <mp3> [--image <img> ...]

Prints one line per step and a JSON summary at the end. Exit 1 on the first failed step.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from common import paths, which  # noqa: E402

GT = [
    {"id": "payoff-matrix", "label": "Payoff matrix", "summary": "A table of what each choice pays.", "prereqs": []},
    {"id": "dominant-strategy", "label": "Dominant strategy", "summary": "Best whatever the others do.",
     "prereqs": ["payoff-matrix"]},
    {"id": "nash-equilibrium", "label": "Nash equilibrium", "summary": "Nobody gains by switching alone.",
     "prereqs": ["payoff-matrix"]},
    {"id": "prisoners-dilemma", "label": "Prisoner's dilemma", "summary": "Two rational players both lose.",
     "prereqs": ["dominant-strategy", "nash-equilibrium"]},
]  # fmt: skip
FREE = ("cc0", "pdm", "pd-us-gov", "pixabay")  # no credit needed, so an upload may carry it
BIBLE = {
    "style": "concept_explainer", "aspect_ratio": "9:16", "length_sec": 45, "music_mood": "documentary",
    "audience": "curious students", "tone": "playful, clear", "hook_format": "a question with a number",
    "intro": {"enabled": False, "text": ""}, "outro": {"enabled": True, "text": "Follow for the next move."},
    "glossary": [{"term": "payoff matrix", "definition": "a table of outcomes for each pair of choices"}],
}  # fmt: skip


class Studio:
    def __init__(self, url: str) -> None:
        self.url = url.rstrip("/")
        page = requests.get(self.url + "/", timeout=30).text
        m = re.search(r'VF_TOKEN = "([^"]+)"', page)
        if not m:
            raise SystemExit("no session token in the page: is this the studio server?")
        self.s = requests.Session()
        self.s.headers["X-VF-Token"] = m[1]

    def call(self, method: str, path: str, ok: tuple[int, ...] = (200, 201), **kw: Any) -> Any:
        r = self.s.request(method, self.url + path, timeout=kw.pop("timeout", 180), **kw)
        if r.status_code not in ok:
            raise RuntimeError(f"{method} {path} -> {r.status_code}: {r.text[:400]}")
        return r.json()

    def wait(self, job: dict[str, Any], limit: float = 1800) -> str:
        end, offset, text = time.monotonic() + limit, 0, ""
        while time.monotonic() < end:
            got = self.call("GET", f"/api/jobs/{job['id']}/log", params={"offset": offset})
            text, offset = text + got["text"], got["offset"]
            if got["status"] in ("done", "failed", "cancelled"):
                if got["status"] != "done":
                    raise RuntimeError(f"job {job.get('title')} {got['status']}:\n{text[-1500:]}")
                return text
            time.sleep(3)
        raise RuntimeError(f"job {job.get('title')} still running after {limit:.0f} s")


def probe(mp4: Path) -> dict[str, Any]:
    out = subprocess.run([which("ffprobe"), "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name",
                          "-of", "json", str(mp4)], capture_output=True, text=True, check=True)  # fmt: skip
    data = json.loads(out.stdout)
    codecs = {s["codec_type"]: s["codec_name"] for s in data.get("streams", [])}
    return {"duration_sec": round(float(data["format"]["duration"]), 2), "video": codecs.get("video"),
            "audio": codecs.get("audio")}  # fmt: skip


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", required=True)
    p.add_argument("--clip", type=Path, required=True, help="a video file to upload")
    p.add_argument("--music", type=Path, required=True, help="a music file to upload")
    p.add_argument("--image", type=Path, action="append", default=[], help="extra photos to upload")
    p.add_argument("--query", default="chess board", help="Boneyard search for the lines filled from the vault")
    p.add_argument("--vault-uploads", type=int, default=0, help="also download N public-domain photos and upload them")
    p.add_argument("--upload-query", default="handshake", help="vault search for --vault-uploads")
    a = p.parse_args()
    st = Studio(a.url)
    summary: dict[str, Any] = {"steps": []}

    def step(text: str) -> None:
        print(f"[e2e] {text}", flush=True)
        summary["steps"].append(text)

    name = f"Game Theory Shorts {time.strftime('%m%d-%H%M')}"
    series = st.call("POST", "/api/series", json={"name": name, "topic": "game theory", "bible": BIBLE})
    sid = series["id"]
    step(f"created series {sid} ({name})")
    st.call("PUT", f"/api/series/{sid}/concepts", json={"concepts": GT})
    step(f"concept map: {len(GT)} concepts")
    log = st.wait(st.call("POST", f"/api/series/{sid}/plan", json={"count": 3, "use_llm": True}), 600)
    props = st.call("GET", f"/api/series/{sid}/proposals")
    if not props["proposals"]:
        raise RuntimeError(f"the planner proposed nothing:\n{log[-800:]}")
    step(
        f"planned {len(props['proposals'])} episodes: "
        + " | ".join(f"{x['title']} [{x['source']}]" for x in props["proposals"])
    )
    made = st.call("POST", f"/api/series/{sid}/proposals/accept", json={"ids": [x["id"] for x in props["proposals"]]})
    step(f"accepted episodes {[e['number'] for e in made]}")
    job = st.call("POST", f"/api/series/{sid}/handoff", json={"numbers": [1], "mode": "scripts"})
    log = st.wait(job, 900)
    ep = next(e for e in st.call("GET", f"/api/series/{sid}/episodes") if e["number"] == 1)
    if not ep["project_id"]:
        raise RuntimeError(f"episode 1 has no script after the batch job:\n{log[-1500:]}")
    summary["llm_log"] = [ln.strip() for ln in log.splitlines() if re.search(r"groq|provider|model", ln, re.I)][:8]
    step(f"episode 1 script written by the batch job into {ep['project_id']} (hook: {ep['hook'][:80]})")

    plan = st.call("POST", "/api/edit", json={"series": f"{sid}:1"})
    slug = plan["slug"]
    step(f"opened episode 1 in the Stitching Room as {slug} ({len(plan['lines'])} lines, {plan['target_sec']} s)")
    files, authors = [a.clip, *a.image], {}
    if a.vault_uploads:  # photos downloaded from the vault, then uploaded like the creator's own files
        import vault

        dest = ROOT / "ui" / "logs" / "e2e" / "vault-downloads"
        got = vault.search(a.upload_query, kinds=("image",), limit=12)["results"]
        for rec in [r for r in got if r["license_code"] in FREE][: a.vault_uploads]:
            f = dest / vault.fetch(rec, dest)["file"]
            files.append(f)
            authors[f.name] = f"{rec.get('author') or 'unknown'} via {rec['source']} ({rec['license']})"[:120]
    for f in files:
        up = st.call("POST", f"/api/edit/{slug}/assets", timeout=900, files=[("files", (f.name, f.read_bytes()))],
                     data={"owner_ok": "true", "role": "", "author": authors.get(f.name, "")})  # fmt: skip
    up = st.call("POST", f"/api/edit/{slug}/assets", data={"owner_ok": "true", "role": "music"}, timeout=900,
                 files=[("files", (a.music.name, a.music.read_bytes()))])  # fmt: skip
    music = next(x for x in up["assets"] if x["role"] == "music")
    st.call("PUT", f"/api/edit/{slug}", json={"music": {**up["music"], "asset": music["id"]}})
    step(f"uploaded {len(files)} visual(s) and 1 music track through the editor upload flow")
    st.wait(st.call("POST", f"/api/edit/{slug}/plan", json={}), 900)
    plan = st.call("GET", f"/api/edit/{slug}")
    used = sum(1 for m in plan["matches"] if m["asset"])
    step(f"planned the edit: {used}/{len(plan['matches'])} lines use uploads, ~{plan['fit'].get('estimated_sec')} s, "
         f"{len(plan['recommendations'])} recommendation(s)")  # fmt: skip
    used_ids = {m["asset"] for m in plan["matches"] if m["asset"]}
    spare = [
        x["id"] for x in plan["assets"] if x["role"] == "visual" and not x.get("excluded") and x["id"] not in used_ids
    ]
    free = [m["line"] for m in plan["matches"] if not m["asset"]]
    pins = {
        **plan["pins"],
        **dict(zip(spare, free[1::2], strict=False)),
    }  # every other free line, so the Boneyard has some left
    if spare:
        plan = st.call("PUT", f"/api/edit/{slug}", json={"pins": pins})
        step(f"pinned {len(pins)} upload(s) to lines {sorted(v + 1 for v in pins.values())}")
    found = st.call("GET", "/api/vault/search", params={"q": a.query, "kinds": "image", "limit": 12}, timeout=90)
    free = [m["line"] for m in plan["matches"] if not m["asset"]]
    picks = 0
    for rec in found["results"]:
        if picks == 2 or not free:
            break
        try:
            plan = st.call("POST", f"/api/edit/{slug}/vault", json={"line": free[0], "record": rec}, timeout=180)
        except RuntimeError as exc:
            print(f"[e2e]   skipped one Boneyard result: {str(exc)[:160]}", flush=True)
            continue
        picks += 1
        step(
            f"line {free.pop(0) + 1} filled from the Boneyard: {rec['source']} '{rec['title'][:50]}' ({rec['license']})"
        )
    if not picks:
        raise RuntimeError(f"no Boneyard photo could fill a line (skipped: {found['skipped']})")
    for _ in range(3):  # approve the suggested cuts (the creator's call in the UI); refused drops keep the uploads
        cuts = [{"id": r["id"], "status": "approved" if r["action"] == "cut_line" else "rejected"}
                for r in plan["recommendations"] if r["status"] == "pending" and r["action"] in ("cut_line", "drop")]  # fmt: skip
        if not cuts:
            break
        plan = st.call("POST", f"/api/edit/{slug}/decisions", json={"decisions": cuts})
        step(f"decisions: {sum(c['status'] == 'approved' for c in cuts)} cut(s) approved, "
             f"{sum(c['status'] == 'rejected' for c in cuts)} drop(s) refused")  # fmt: skip
    try:
        st.wait(st.call("POST", f"/api/edit/{slug}/build", json={}), 900)
    except RuntimeError as exc:  # the estimate was low: do what the error offers, raise the target by 5 s
        if "over the" not in str(exc) or plan["target_sec"] >= 60:
            raise
        target = plan["target_sec"] + 5
        st.call("PUT", f"/api/edit/{slug}", json={"target_sec": target})
        step(f"Stitch said the measured voice is over {plan['target_sec']} s: raised the target to {target} s")
        st.wait(st.call("POST", f"/api/edit/{slug}/build", json={}), 900)
    step("stitched: script.json written")
    report = st.call("GET", f"/api/coldspots/{slug}")
    spots = report["spots"]
    step(f"Cold Spot check: {len(spots)} spot(s), timing {report.get('timing')}")
    fixable = [(s, f) for s in spots for f in s.get("fixes", [])]
    if fixable:
        s, f = fixable[0]
        fixed = st.call("POST", f"/api/coldspots/{slug}/fix", json={"spot_id": s["id"], "fix": f["kind"]})
        step(f"applied fix {f['kind']} on {s['id']}: {len(fixed['report']['spots'])} spot(s) left")
        summary["coldspot_fix"] = {"spot": s["id"], "fix": f["kind"]}
    st.wait(st.call("POST", f"/api/projects/{slug}/render", json={}), 1800)
    mp4 = paths.find(slug, "mp4")
    if not mp4:
        raise RuntimeError("render finished but no MP4 was found")
    info = probe(mp4)
    step(f"rendered {mp4.relative_to(ROOT).as_posix()}: {info}")
    after = st.call("GET", f"/api/coldspots/{slug}")
    step(f"Cold Spot check after render: timing {after.get('timing')}, {len(after['spots'])} spot(s)")
    ep = next(e for e in st.call("GET", f"/api/series/{sid}/episodes") if e["number"] == 1)
    step(f"series log: episode 1 -> {ep['project_id']} ({ep['status']})")
    summary.update(series=sid, series_name=name, episode=1, episode_title=ep["title"], slug=slug,
                   mp4=str(mp4), probe=info, timing_after=after.get("timing"), episode_status=ep["status"])  # fmt: skip
    ok = (info["video"] == "h264" and info["audio"] == "aac" and 0 < info["duration_sec"] <= 60
          and ep["project_id"] == slug and after.get("timing") == "measured")  # fmt: skip
    summary["ok"] = ok
    print(json.dumps(summary, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
