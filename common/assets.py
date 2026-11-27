"""One record shape for every asset that can reach a video: uploads, vault results, generated visuals.

`AssetRecord` is a superset of the old `attribution.json` media entry (source, title, author, license, url,
page_url, file, type, query keep their names). `license_allowed` is the only licence gate: the vault, the
editor and the credits all call it, so no layer can bring its own rule.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, NamedTuple, TypedDict
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from common import sha256_text


class AssetRecord(TypedDict, total=False):
    id: str  # "upload:<sha16>" | "<source>:<source_id>" | "gen:<slug>:<n>"; stable, unique
    kind: str  # image | video | audio | data
    origin: str  # upload | vault | generated
    source: str
    source_id: str
    title: str
    author: str
    author_url: str
    license: str  # licence text as the source gave it (old field name, kept for audit)
    license_code: str  # a key of LICENSES
    license_url: str
    commercial_ok: bool
    attribution_required: bool
    credit: str
    url: str  # download URL, never contains an API key
    thumb_url: str
    page_url: str
    file: str  # file name inside the project's assets/media/ once fetched (old field name)
    mime: str
    width: int
    height: int
    duration_sec: float
    bytes: int
    description: str
    tags: list[str]
    query: str
    type: str  # legacy alias of kind, written for old readers
    fetched_at: str
    data: dict[str, Any]  # kind == "data": {indicator, title, unit, entity, points, citation, url}


class License(NamedTuple):
    label: str
    commercial_ok: bool
    attribution_required: bool
    allowed: bool


LICENSES: dict[str, License] = {
    "cc0": License("CC0", True, False, True),
    "pdm": License("Public domain", True, False, True),
    "pd-us-gov": License("US public domain (NASA)", True, False, True),
    "cc-by": License("CC BY", True, True, True),
    "cc-by-sa": License("CC BY-SA", True, True, True),
    "cc-by-nc": License("CC BY-NC", False, True, True),
    "cc-by-nc-sa": License("CC BY-NC-SA", False, True, True),
    "cc-by-nd": License("CC BY-ND", False, True, False),  # we crop and re-time: that is an adaptation
    "cc-by-nc-nd": License("CC BY-NC-ND", False, True, False),
    "sampling+": License("Sampling+", False, True, False),  # retired licence with unclear terms
    "nc-sampling+": License("NC Sampling+", False, True, False),
    "pixabay": License("Pixabay Content License", True, False, True),
    "owid-cc-by": License("CC BY 4.0 (Our World in Data)", True, True, True),
    "wb-cc-by": License("CC BY 4.0 (World Bank)", True, True, True),
    "user-owned": License("Your own asset", True, False, True),
    "unknown": License("Unclear licence", False, True, False),
}

SOURCE_LABELS = {
    "upload": "your upload",
    "openverse": "Openverse",
    "wikimedia": "Wikimedia Commons",
    "nasa": "NASA",
    "smithsonian": "Smithsonian Open Access",
    "loc": "Library of Congress",
    "internetarchive": "Internet Archive",
    "archive": "Internet Archive",
    "pixabay": "Pixabay",
    "freesound": "Freesound",
    "owid": "Our World in Data",
    "worldbank": "World Bank",
    "generated": "generated",
}
KIND_LABELS = {"image": "Photo", "video": "Clip", "audio": "Audio", "data": "Data"}
KINDS = ("image", "video", "audio", "data")
ORIGINS = ("upload", "vault", "generated")
SECRET_PARAMS = {"key", "api_key", "apikey", "token", "access_token", "client_id"}
CLIP = {"title": 200, "author": 200, "description": 400, "query": 200, "license": 300}
CREDITS_CAP = 4000  # YouTube's description limit is 5,000

_OPENVERSE = {
    "cc0": "cc0",
    "pdm": "pdm",
    "by": "cc-by",
    "by-sa": "cc-by-sa",
    "by-nc": "cc-by-nc",
    "by-nd": "cc-by-nd",
    "by-nc-sa": "cc-by-nc-sa",
    "by-nc-nd": "cc-by-nc-nd",
    "sampling+": "sampling+",
    "nc-sampling+": "nc-sampling+",
}
_CC_URL = re.compile(r"creativecommons\.org/(licenses|publicdomain)/([a-z+-]+)", re.I)
_CC_TEXT = re.compile(r"\bcc[\s_-]*by((?:[\s_-]*(?:nc|nd|sa))*)", re.I)


def normalize_license(raw: str, url: str = "") -> str:
    """Map a licence string or URL from any supported source to a LICENSES code ("unknown" if unclear)."""
    text = (raw or "").strip().lower()
    for candidate in (url or "", text):
        m = _CC_URL.search(candidate)
        if m:
            kind, path = m.group(1).lower(), m.group(2).lower()
            if kind == "publicdomain":
                return "cc0" if path == "zero" else "pdm"
            return _OPENVERSE.get(path, "unknown")
    if text in LICENSES:
        return text
    if text in _OPENVERSE:
        return _OPENVERSE[text]
    if "sampling+" in text or "sampling plus" in text:
        return "nc-sampling+" if "nc" in text.replace("sampling", "") else "sampling+"
    if "nasa" in text or "us government work" in text or "u.s. government work" in text:
        return "pd-us-gov"
    if "cc0" in text or "cc-zero" in text:
        return "cc0"
    if "pixabay" in text:
        return "pixabay"
    m = _CC_TEXT.search(text)
    if m:
        parts = set(re.findall(r"nc|nd|sa", m.group(1)))
        if "nd" in parts and "sa" in parts:
            return "unknown"
        return "cc-by" + ("-nc" if "nc" in parts else "") + ("-nd" if "nd" in parts else "-sa" if "sa" in parts else "")
    if "public domain" in text or "no known restrictions" in text:
        return "pdm"
    if "attribution" in text and "creative commons" in text:
        return "cc-by"
    return "unknown"


def license_allowed(code: str, commercial_only: bool) -> bool:
    """The single licence gate. Unknown, ND and Sampling+ never pass; NC passes only with commercial_only off."""
    lic = LICENSES.get(code)
    return bool(lic and lic.allowed and (lic.commercial_ok or not commercial_only))


def scrub_url(url: str) -> str:
    """Drop query parameters that carry credentials (key, api_key, token, client_id)."""
    if not url or "?" not in url:
        return url or ""
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k.lower() not in SECRET_PARAMS]
    return urlunsplit(parts._replace(query=urlencode(query)))


def make_record(**fields: Any) -> AssetRecord:
    """Validate and complete a record: licence code and flags, credit, legacy `type`, scrubbed URLs."""
    missing = [k for k in ("id", "kind", "origin", "source") if not fields.get(k)]
    if missing:
        raise ValueError(f"asset record needs {', '.join(missing)}")
    if fields["kind"] not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    rec: dict[str, Any] = dict(fields)
    for key, limit in CLIP.items():
        if key in rec:
            rec[key] = str(rec[key] or "")[:limit]
    for key in ("url", "thumb_url", "page_url", "author_url", "license_url"):
        if key in rec:
            rec[key] = scrub_url(str(rec[key] or ""))
    code = rec.get("license_code")
    if code not in LICENSES:
        code = normalize_license(str(rec.get("license", "")), str(rec.get("license_url", "")))
    if rec["origin"] == "vault" and not rec.get("page_url"):
        code = "unknown"  # no landing page means no provenance
    lic = LICENSES[code]
    rec.update(license_code=code, commercial_ok=lic.commercial_ok, attribution_required=lic.attribution_required)
    rec.setdefault("license", lic.label)
    rec.setdefault("author", "")
    rec.setdefault("title", "")
    if rec["kind"] in ("image", "video"):
        rec["type"] = rec["kind"]
    rec.setdefault("fetched_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    rec["credit"] = credit_line(rec)  # type: ignore[arg-type]
    return rec  # type: ignore[return-value]


def _labels(rec: AssetRecord) -> tuple[str, str]:
    code = rec.get("license_code") or "unknown"
    return SOURCE_LABELS.get(rec.get("source", ""), rec.get("source", "")), LICENSES.get(
        code, LICENSES["unknown"]
    ).label


def credit_line(rec: AssetRecord) -> str:
    """One human-readable credit. A user-owned asset without an author needs none (returns "")."""
    title, author = rec.get("title") or "Untitled", rec.get("author") or ""
    if rec.get("license_code") == "user-owned":
        return f"{title} by {author}" if author else ""
    source, lic = _labels(rec)
    if rec.get("attribution_required", True):
        return (
            f"\u201c{title}\u201d by {author or 'unknown author'}, {source} ({lic}) {rec.get('page_url', '')}".strip()
        )
    return f"{title}, {source} ({lic})"


def credits_block(records: list[AssetRecord]) -> str:
    """Description text: "Credits:" plus one line per record, de-duplicated by id, capped at 4,000 chars."""
    seen: set[str] = set()
    lines: list[str] = []
    for rec in records:
        line = rec.get("credit") or credit_line(rec)
        rid = rec.get("id") or line
        if not line or rid in seen:
            continue
        seen.add(rid)
        lines.append(f"- {line}")
    if not lines:
        return ""
    out = "Credits:"
    for i, line in enumerate(lines):
        tail = f"\n- and {len(lines) - i} more (see attribution.json)"
        if len(out) + 1 + len(line) + len(tail) > CREDITS_CAP:
            return out + tail
        out += "\n" + line
    return out


def _card_line(rec: AssetRecord) -> str:
    source, lic = _labels(rec)
    kind = KIND_LABELS.get(rec.get("kind", ""), "Media")
    return f"{kind}: {rec.get('author') or 'unknown'} / {lic} / {source}"[:60]


def apply_credits(script: dict[str, Any], records: list[AssetRecord]) -> bool:
    """Replace any credits scene with one silent 2.5 s card if a used record needs attribution. True if changed."""
    scenes = script.get("scenes") or []
    if not scenes:
        return False  # a bare-narration script has no scene list to append to
    kept = [s for s in scenes if s.get("beat") != "credits"]
    seen: set[str] = set()
    needs: list[AssetRecord] = []
    for rec in records:
        if rec.get("attribution_required") and (rec.get("id") or "") not in seen:
            seen.add(rec.get("id") or "")
            needs.append(rec)
    card: list[dict[str, Any]] = []
    if needs:
        items = [_card_line(r) for r in needs]
        if len(items) > 5:
            items = [*items[:4], f"+{len(items) - 4} more in description"]
        card = [
            {
                "beat": "credits",
                "narration": "",
                "hold_sec": 2.5,
                "visual": {"type": "bullets", "heading": "Credits", "items": items},
            }
        ]
    if kept + card == scenes:
        return False
    script["scenes"] = kept + card
    return True


def chart_visual(rec: AssetRecord) -> dict[str, Any]:
    """A data record as the existing chart visual (last 8 points) with its citation as the credit."""
    data = rec.get("data") or {}
    return {
        "type": "chart",
        "heading": data.get("title") or rec.get("title", ""),
        "label": data.get("unit", ""),
        "data": list(data.get("points") or [])[-8:],
        "credit": data.get("citation") or rec.get("credit", ""),
    }


def _legacy(entry: dict[str, Any]) -> AssetRecord:
    """An old attribution.json media entry (no id/kind/origin) as a full record."""
    if entry.get("license_code") in LICENSES and entry.get("id"):
        return entry  # type: ignore[return-value]
    source = str(entry.get("source") or "unknown")
    source = "internetarchive" if source == "archive" else source
    kind = entry.get("kind") or entry.get("type") or "image"
    return make_record(
        **{
            **entry,
            "id": entry.get("id") or f"{source}:{sha256_text(str(entry.get('url') or entry.get('file') or ''))[:16]}",
            "kind": kind if kind in KINDS else "image",
            "origin": entry.get("origin") or "vault",
            "source": source,
        }
    )


def used_records(script: dict[str, Any], media_attribution: list[dict[str, Any]]) -> list[AssetRecord]:
    """What to credit: the (already pruned) media attribution entries plus the script.assets records that a
    scene.asset or music.asset points at. De-duplicated by id, in that order."""
    wanted = {str(s.get("asset")) for s in script.get("scenes") or [] if s.get("asset")}
    if (script.get("music") or {}).get("asset"):
        wanted.add(str(script["music"]["asset"]))
    out: list[AssetRecord] = []
    seen: set[str] = set()
    pool = [_legacy(e) for e in media_attribution if isinstance(e, dict)]
    pool += [_legacy(a) for a in script.get("assets") or [] if isinstance(a, dict) and a.get("id") in wanted]
    for rec in pool:
        if rec["id"] not in seen:
            seen.add(rec["id"])
            out.append(rec)
    return out
