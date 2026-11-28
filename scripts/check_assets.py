"""Asset check for one project, run by the Kiro hook `.kiro/hooks/asset-validation.json` when a
projects/<slug>/script.json or edit.json is saved (the path arrives as `file_path` in the stdin JSON). By hand:

    python scripts/check_assets.py projects/<slug>[/script.json]

Errors (exit 1): a scene points at an asset id that script.assets does not list, a record whose licence the gate
refuses (unknown, ND, Sampling+), a record that needs attribution but has no credit or landing page, or a URL that
still carries an API key. Warnings (exit 0): NC records (not for monetized videos) and media files not fetched yet.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from common import assets  # noqa: E402
from scripts.hook_tests import saved_file  # noqa: E402

URL_KEYS = ("url", "thumb_url", "page_url", "author_url", "license_url")


def check(project: Path) -> tuple[list[str], list[str]]:
    """(errors, warnings) for projects/<slug>/. Reads only; never prints record URLs (they could hold a key)."""
    errors: list[str] = []
    warnings: list[str] = []
    try:
        script: dict[str, Any] = json.loads((project / "script.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"script.json unreadable: {type(e).__name__}"], []
    records = {r.get("id"): r for r in script.get("assets") or [] if isinstance(r, dict)}
    media = project / "assets" / "media"
    for i, scene in enumerate(script.get("scenes") or [], 1):
        rid = scene.get("asset")
        if rid and rid not in records:
            errors.append(f"scene {i}: asset {rid} is not in script.assets (no licence on record)")
        src = str((scene.get("visual") or {}).get("src") or "")
        if src.startswith("assets/") and "/media/" in src and not (media / Path(src).name).exists():
            warnings.append(f"scene {i}: {Path(src).name} not fetched yet")
    for rid, rec in records.items():
        code = rec.get("license_code") or "unknown"
        for key in URL_KEYS:
            if rec.get(key) and assets.scrub_url(str(rec[key])) != rec[key]:
                errors.append(f"{rid}: {key} carries a credential parameter")
        if not assets.license_allowed(code, commercial_only=False):
            errors.append(f"{rid}: licence {code} is refused by the licence gate")
            continue
        if not assets.license_allowed(code, commercial_only=True):
            warnings.append(f"{rid}: {code} is non-commercial, keep it out of monetized videos")
        if assets.LICENSES[code].attribution_required and not (rec.get("credit") and rec.get("page_url")):
            errors.append(f"{rid}: {code} needs a credit and a landing page")
    return errors, warnings


def main(argv: list[str]) -> int:
    argv = saved_file(argv)  # Kiro's PostFileSave sends file_path as JSON on stdin
    if len(argv) != 1:
        print(__doc__)
        return 2
    target = Path(argv[0])
    project = target.parent if target.suffix == ".json" else target
    if not (project / "script.json").exists():
        print(f"no script.json in {project}, nothing to check")
        return 0
    errors, warnings = check(project)
    for line in errors:
        print(f"ERROR {line}", file=sys.stderr)
    for line in warnings:
        print(f"warn  {line}")
    print(f"assets {project.name}: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
