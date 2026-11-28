"""VideoFactory MCP server for Kiro: read-only tools over the studio's own modules, so the agent can look up
licensed media, data, a series' memory and the Ghost Critic while it writes a script.json. Nothing here
downloads, renders, writes or uploads. Stdio JSON-RPC 2.0, one message per line (MCP 2024-11-05), no extra
dependency. Configure it in .kiro/settings/mcp.json (see mcp.example.json):

    .venv/Scripts/python.exe scripts/vf_mcp.py
"""

from __future__ import annotations

import contextlib
import json
import sys
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PROTOCOL = "2024-11-05"
RECORD_KEYS = ("id", "kind", "source", "title", "author", "license_code", "commercial_ok", "attribution_required",
               "credit", "page_url", "width", "height", "duration_sec")  # fmt: skip


def _obj(props: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": required or []}


def list_styles() -> dict[str, Any]:
    from pipeline.router import ROUTES

    return {style: {"engine": r.engine, "look": r.look} for style, r in sorted(ROUTES.items())}


def vault_search(query: str, kinds: str = "image", limit: int = 8, commercial: bool | None = None) -> dict[str, Any]:
    import vault

    got = vault.search(query, kinds=tuple(k.strip() for k in kinds.split(",") if k.strip()),
                       commercial_only=commercial, limit=limit)  # fmt: skip
    return {"results": [{k: r.get(k) for k in RECORD_KEYS} for r in got.get("results", [])],
            "skipped": got.get("skipped", [])}  # fmt: skip


def data_search(query: str) -> dict[str, Any]:
    import vault

    return vault.data_search(query)


def series_memory(series_id: str = "", episode: int = 0) -> dict[str, Any]:
    from series import store, writer

    if not series_id:
        return {"series": [{"id": s["id"], "name": s["name"]} for s in store.list_series()]}
    if episode:
        return writer.context(series_id, int(episode))
    return {"series": store.get_series(series_id), "concepts": store.get_concepts(series_id),
            "episodes": store.list_episodes(series_id)}  # fmt: skip


def coldspots(slug: str) -> dict[str, Any]:
    from ui import routes_coldspots

    return routes_coldspots.get_report(slug)


def check_assets(slug: str) -> dict[str, Any]:
    from common import PROJECTS
    from scripts.check_assets import check

    if not slug or not all(c.isalnum() or c in "-_" for c in slug):
        raise ValueError("slug: letters, digits, - and _ only")
    errors, warnings = check(PROJECTS / slug)
    return {"errors": errors, "warnings": warnings}


def probe_video(slug: str) -> dict[str, Any]:
    from common import paths
    from scripts.e2e_check import probe

    mp4 = paths.find(slug, "mp4")
    if mp4 is None:
        raise ValueError(f"no rendered MP4 for {slug}")
    return {"file": str(Path(mp4).relative_to(ROOT)), **probe(Path(mp4))}


TOOLS: dict[str, tuple[Callable[..., Any], str, dict[str, Any]]] = {
    "list_styles": (list_styles, "Every style id and the engine that renders it.", _obj({})),
    "vault_search": (vault_search, "Search the Boneyard (Openverse, Wikimedia, NASA, Smithsonian, LoC, Internet "
                     "Archive, Pixabay, Freesound) through the licence gate. Returns licence and credit per result.",
                     _obj({"query": {"type": "string"}, "kinds": {"type": "string", "description": "image,video,audio"},
                           "limit": {"type": "integer"}, "commercial": {"type": "boolean"}}, ["query"])),
    "data_search": (data_search, "Find Our World in Data and World Bank indicators for a chart scene.",
                    _obj({"query": {"type": "string"}}, ["query"])),
    "series_memory": (series_memory, "A series' bible, concept map and episode log; with episode, the writer "
                      "context for that episode. No series_id lists the series.",
                      _obj({"series_id": {"type": "string"}, "episode": {"type": "integer"}})),
    "coldspots": (coldspots, "The Ghost Critic's report for projects/<slug>: spots where viewers may drop off "
                  "and the fixes offered.", _obj({"slug": {"type": "string"}}, ["slug"])),
    "check_assets": (check_assets, "Licence and credit check of projects/<slug>/script.json.",
                     _obj({"slug": {"type": "string"}}, ["slug"])),
    "probe_video": (probe_video, "ffprobe of a rendered Short: duration, video and audio codec.",
                    _obj({"slug": {"type": "string"}}, ["slug"])),
}  # fmt: skip


def handle(msg: dict[str, Any]) -> dict[str, Any] | None:
    """One JSON-RPC message in, the reply out (None for notifications)."""
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None
    if method == "initialize":
        result: Any = {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}},
                       "serverInfo": {"name": "videofactory", "version": "1.0.0"}}  # fmt: skip
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [{"name": n, "description": d, "inputSchema": s} for n, (_, d, s) in TOOLS.items()]}
    elif method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name")
        if name not in TOOLS:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {name}"}}
        try:
            with contextlib.redirect_stdout(sys.stderr):  # stray prints from the pipeline must not break the stream
                out = TOOLS[name][0](**(params.get("arguments") or {}))
            result = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False, default=str)}]}
        except Exception as exc:  # a tool error goes back to the agent, the server keeps running
            detail = getattr(exc, "detail", None) or str(exc)
            result = {"isError": True, "content": [{"type": "text", "text": f"{type(exc).__name__}: {detail}"}]}
            traceback.print_exc(file=sys.stderr)
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            reply = handle(json.loads(line))
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        if reply is not None:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
