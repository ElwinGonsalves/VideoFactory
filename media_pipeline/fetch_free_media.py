"""Archive photo fetcher for render time, a thin layer over the public asset vault (vault/).

Tier 1, code-drawn primitives, lives in the Remotion components (charts, stat cards, SVG
draw-ons, paper cards). This module covers tiers 2 and 3:

  2. Public collections through `vault.search` (licence gate, commercial-safe per Settings): Openverse,
     Wikimedia Commons, NASA, Smithsonian, Library of Congress, Internet Archive and Pixabay.
     Every download is cached by URL hash in media_pipeline/cache/ and recorded in
     <out>/attribution.json as an AssetRecord (license, license_code, credit, url, page_url, ...).
  3. Local textures: `--make-textures` writes paper grain, grid and chalkboard PNGs
     into media_pipeline/textures_cache/.

Usage:
    python media_pipeline/fetch_free_media.py "apollo 11 launch" --out projects/demo/assets/media
    python media_pipeline/fetch_free_media.py "1930s factory" --source archive --type video
    python media_pipeline/fetch_free_media.py --make-textures
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests  # noqa: E402

from common import ROOT, read_json, safe_replace, sha256_text, write_json  # noqa: E402

CACHE = ROOT / "media_pipeline" / "cache"
TEXTURES = ROOT / "media_pipeline" / "textures_cache"
STUDIO_TEXTURES = ROOT / "studio" / "public" / "textures"
HEADERS = {
    "User-Agent": "video-factory/1.0 (https://github.com/ElwinGonsalves/video-factory; local zero-API video tool)"
}
TIMEOUT = 30
Record = dict[str, Any]


def _strip_html(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s or "").strip()


# The searchers moved to vault/adapters/ (network through vault.http); these names stay for old callers.
def search_wikimedia(query: str, count: int, media_type: str) -> list[Record]:
    from vault.adapters import wikimedia

    return wikimedia.search(query, count, media_type)


def search_archive(query: str, count: int, media_type: str) -> list[Record]:
    from vault.adapters import internetarchive

    return internetarchive.search(query, count, media_type)


def search_nasa(query: str, count: int, media_type: str) -> list[Record]:
    from vault.adapters import nasa

    return nasa.search(query, count, media_type)


SOURCES: dict[str, Callable[[str, int, str], list[Record]]] = {
    "wikimedia": search_wikimedia,
    "archive": search_archive,
    "nasa": search_nasa,
}
VAULT_NAMES = {"archive": "internetarchive"}  # old CLI name -> vault source name


def download_cached(url: str, max_bytes: int | None = None) -> Path:
    """Download once; later calls reuse the file keyed by the URL's SHA-256.

    With `max_bytes`, a larger file (by Content-Length, then while streaming) raises ValueError.
    """
    CACHE.mkdir(parents=True, exist_ok=True)
    ext = Path(url.split("?")[0]).suffix.lower() or ".bin"
    dest = CACHE / f"{sha256_text(url)[:32]}{ext}"
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    tmp = dest.with_suffix(dest.suffix + ".part")
    too_big = ValueError(f"file is larger than {(max_bytes or 0) // (1 << 20)} MB")
    with requests.get(url, headers=HEADERS, timeout=120, stream=True) as r:
        r.raise_for_status()
        if max_bytes and int(r.headers.get("Content-Length") or 0) > max_bytes:
            raise too_big
        size = 0
        with tmp.open("wb") as fh:
            for chunk in r.iter_content(1 << 16):
                size += len(chunk)
                if max_bytes and size > max_bytes:
                    break
                fh.write(chunk)
        if max_bytes and size > max_bytes:
            tmp.unlink(missing_ok=True)  # our own partial download, never a user file
            raise too_big
    return safe_replace(tmp, dest)


def fetch(
    query: str,
    out_dir: Path,
    count: int = 3,
    media_type: str = "image",
    sources: list[str] | None = None,
) -> list[Record]:
    """Search the vault (licence gate and the commercial-safe setting apply), download up to `count` into out_dir.

    vault.fetch appends each download to out_dir/attribution.json. A failed search or download is skipped.
    """
    import vault

    names = [VAULT_NAMES.get(s, s) for s in sources] if sources else None
    try:
        found = vault.search(query.strip()[:100], kinds=(media_type,), sources=names, limit=max(4, count * 2))
    except ValueError as exc:
        print(f"  search skipped ({exc})", file=sys.stderr)
        return []
    for skip in found["skipped"]:
        if not skip["reason"].startswith("has no "):
            print(f"  {skip['source']}: skipped ({skip['reason']})", file=sys.stderr)
    got: list[Record] = []
    for rec in found["results"]:
        if len(got) >= count:
            break
        try:
            got.append(dict(vault.fetch(rec, out_dir)))
        except (requests.RequestException, ValueError, PermissionError, OSError) as exc:
            print(f"  download failed from {rec.get('source')}: {type(exc).__name__}", file=sys.stderr)
    return got


def fetch_scene_media(script: dict[str, Any], media_dir: Path, slug: str) -> list[Record]:
    """Give each scene with a `media_query` (and no visual) or an `image` visual without `src` an archive photo.

    Fetches 4 candidates per query and picks one by a hash of (slug, scene index), so the same query gives
    different photos in different videos. Scenes are updated in place; media/attribution.json ends up
    listing only the files a scene uses. A failed search leaves the scene as it was.
    """
    credits: list[Record] = []
    for i, scene in enumerate(script.get("scenes", [])):
        v = scene.get("visual") or {}
        if v and not (v.get("type") == "image" and not v.get("src")):
            continue
        query = scene.get("media_query") or v.get("query") or v.get("heading") or ""
        if not query:
            continue
        got = fetch(query, media_dir, count=4, media_type="image")
        if not got:
            continue
        item = got[int(sha256_text(f"{slug}:{i}"), 16) % len(got)]
        credits.append(item)
        scene["visual"] = {
            **v,
            "type": "image",
            "src": f"assets/{slug}/media/{Path(item['file']).name}",
            "heading": v.get("heading") or scene.get("heading", ""),
            "credit": f"{item.get('author', '')} / {item.get('license', '')}",
        }
    attr_path = media_dir / "attribution.json"
    if attr_path.exists():
        used = {Path(str((s.get("visual") or {}).get("src", ""))).name for s in script.get("scenes", [])}
        write_json(attr_path, [e for e in read_json(attr_path) if Path(e.get("file", "")).name in used])
    return credits


def make_textures(size: int = 1080) -> list[Path]:
    """Offline reusable backgrounds: paper grain, grid, chalkboard."""
    import numpy as np
    from PIL import Image

    TEXTURES.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    noise = rng.normal(0, 1, (size, size))
    paper = np.clip(np.stack([241 + noise * 6, 233 + noise * 6, 214 + noise * 6], -1), 0, 255)
    chalk = np.clip(np.stack([38 + noise * 5, 52 + noise * 5, 45 + noise * 5], -1), 0, 255)
    grid = np.full((size, size, 3), 251, dtype=np.float64)
    grid[::60, :, :] = 225
    grid[:, ::60, :] = 225
    STUDIO_TEXTURES.mkdir(parents=True, exist_ok=True)
    out = []
    for name, arr in (("paper_grain.png", paper), ("chalkboard.png", chalk), ("grid.png", grid)):
        path = TEXTURES / name
        Image.fromarray(arr.astype("uint8")).save(path)
        shutil.copy2(path, STUDIO_TEXTURES / name)  # Remotion reads them via staticFile('textures/...')
        out.append(path)
    return out


def ensure_textures() -> None:
    if not (STUDIO_TEXTURES / "paper_grain.png").exists():
        make_textures()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("query", nargs="?")
    p.add_argument("--out", type=Path, default=ROOT / "media_pipeline" / "downloads")
    p.add_argument("--count", type=int, default=3)
    p.add_argument("--type", dest="media_type", choices=["image", "video"], default="image")
    p.add_argument(
        "--source", default="all", help="all (every enabled vault source) or a comma list: wikimedia,archive,nasa"
    )
    p.add_argument("--make-textures", action="store_true")
    a = p.parse_args(argv)
    if a.make_textures:
        for path in make_textures():
            print(f"texture: {path}")
        if not a.query:
            return 0
    if not a.query:
        p.error("query is required unless --make-textures is given")
    sources = None if a.source in ("nokey", "all") else [s.strip() for s in a.source.split(",")]
    got = fetch(a.query, a.out, a.count, a.media_type, sources)
    for g in got:
        print(f"{g['source']:16} {g['file']}  ({g['license']})")
    print(f"{len(got)} file(s) -> {a.out} (attribution.json updated)")
    return 0 if got else 1


if __name__ == "__main__":
    raise SystemExit(main())
