"""Streamed uploads: limits, `<sha16><ext>` storage, an AssetRecord per file, the exact-duplicate check.

The original file name is never used as a path; it survives only as the record title.
"""

from __future__ import annotations

import hashlib
import secrets
from pathlib import Path
from typing import Any, BinaryIO

from common import assets
from editor import project, quality

CHUNK = 1 << 20


class UploadError(ValueError):
    """A rejected upload; `status` is the HTTP code the router returns."""

    def __init__(self, status: int, text: str) -> None:
        super().__init__(text)
        self.status = status


def kind_of(name: str) -> str | None:
    ext = Path(name).suffix.lower()
    return next((k for k, exts in project.EXT.items() if ext in exts), None)


def role_for(kind: str, hint: str | None, plan: dict[str, Any]) -> str:
    if kind in ("image", "video"):
        return "visual"
    if hint in ("music", "voice"):
        return hint
    return "music"


def thumb_rel(slug: str, rec: dict[str, Any]) -> str | None:
    """Repo-relative preview path for the UI (the image itself, or the clip's poster frame)."""
    if rec.get("kind") == "image" and rec.get("stored"):
        return rec["stored"]
    if rec.get("kind") == "video" and rec.get("poster"):
        return rec["poster"]
    return None


def save_stream(
    plan: dict[str, Any], src: BinaryIO, filename: str, *, role_hint: str | None = None, author: str = ""
) -> dict[str, Any]:
    """Stream one file into uploads/, then probe it. Returns the new record (also appended to plan)."""
    kind = kind_of(filename)
    if not kind:
        raise UploadError(415, f"{project.clean_title(filename, 80)}: unsupported type. Use jpg, png, webp, mp4, mov, "
                               "webm, m4v, mp3, wav, m4a, ogg or flac.")  # fmt: skip
    if len(plan.get("assets", [])) >= project.MAX_FILES:
        raise UploadError(413, f"a project holds at most {project.MAX_FILES} files")
    used = sum(int(a.get("bytes") or 0) for a in plan.get("assets", []))
    limit = project.SIZE_LIMIT[kind]
    up = project.project_dir(plan["slug"]) / "uploads"
    up.mkdir(parents=True, exist_ok=True)
    part = up / f"{secrets.token_hex(8)}.part"
    h = hashlib.sha256()
    size = 0
    try:
        with part.open("wb") as out:
            while chunk := src.read(CHUNK):
                size += len(chunk)
                if size > limit:
                    raise UploadError(
                        413, f"{project.clean_title(filename, 80)} is over the {limit >> 20} MB limit for {kind} files"
                    )
                if used + size > project.MAX_PROJECT_BYTES:
                    raise UploadError(413, "this project is over its 2 GB total")
                h.update(chunk)
                out.write(chunk)
    except BaseException:
        part.unlink(missing_ok=True)  # only our own temp file; the creator's files are never deleted
        raise
    sha16 = h.hexdigest()[:16]
    ext = Path(filename).suffix.lower()
    copies = sum(1 for a in plan.get("assets", []) if a["id"].split(":", 1)[1].split("-")[0] == sha16)
    rid = f"upload:{sha16}" if not copies else f"upload:{sha16}-{copies + 1}"
    dest = up / f"{rid.split(':', 1)[1]}{ext}"
    part.replace(dest)
    role = role_for(kind, role_hint, plan)
    rec: dict[str, Any] = dict(
        assets.make_record(
            id=rid, kind=kind, origin="upload", source="upload", source_id=sha16,
            title=project.clean_title(Path(filename).stem, 120) or "Untitled", author=project.clean_title(author, 200),
            license_code="user-owned", file=dest.name, bytes=size,
        )
    )  # fmt: skip
    rec.update(role=role, note="", stored=project.rel(dest), described_by="", excluded=False,
               order=len(plan.get("assets", [])), quality={"ok": True, "issues": []})  # fmt: skip
    try:
        rec.update(quality.probe(dest, kind))
    except ValueError as exc:
        rec["excluded"] = True
        rec["quality"] = {
            "ok": False,
            "issues": [quality.issue("unreadable", "block", f"Cannot read this file: {exc}.")],
        }
    if copies:
        rec["quality"]["issues"].append(quality.issue("duplicate", "drop", "The same file was uploaded before."))
        rec["quality"]["ok"] = False
    if kind == "video" and not rec["excluded"]:
        try:
            poster = quality.frame_at(
                dest, min(1.0, float(rec.get("duration_sec") or 0) / 2), up / ".thumbs" / f"{dest.stem}.jpg"
            )
            rec["poster"] = project.rel(poster)
        except Exception:  # noqa: BLE001 - a missing poster only loses the preview
            pass
    if role == "voice" and float(rec.get("duration_sec") or 0) > project.MAX_SEC:
        rec["quality"]["issues"].append(quality.issue("voice_too_long", "block",
            f"The voiceover is {float(rec['duration_sec']):.1f} s; Shorts are 60 s at most. Trim it and upload again."))  # fmt: skip
        rec["quality"]["ok"] = False
    plan.setdefault("assets", []).append(rec)
    if role == "voice" and rec["quality"]["ok"]:
        plan["voice"] = {"mode": "upload", "asset": rid}
    if role == "music" and not rec["excluded"] and not (plan.get("music") or {}).get("asset"):
        plan["music"] = {**plan.get("music", {}), "asset": rid}
    return rec
