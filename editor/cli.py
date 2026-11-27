"""Editor jobs, run by the UI's job manager (and by hand):

python -m editor.cli plan <slug> [--no-llm]
python -m editor.cli build <slug> [--force]
"""

from __future__ import annotations

import argparse
import sys

from editor import project


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("plan", help="quality checks, descriptions, matching, fit and recommendations")
    pl.add_argument("slug")
    pl.add_argument("--no-llm", action="store_true", help="file-name descriptions and keyword matching only")
    bd = sub.add_parser("build", help='"Stitch it": measure the voice, fit, make proxies, write script.json')
    bd.add_argument("slug")
    bd.add_argument("--force", action="store_true", help="overwrite script.json even if it was edited after Stitch")
    a = p.parse_args(argv)
    if not project.exists(a.slug) or not all(c.isalnum() or c in "-_" for c in a.slug):
        print(f"no editor project {a.slug!r} (projects/<slug>/edit.json)", file=sys.stderr)
        return 2
    try:
        if a.cmd == "plan":
            from editor.plan import run_plan

            run_plan(a.slug, use_llm=not a.no_llm)
        else:
            from editor.build import build

            build(a.slug, force=a.force)
    except ValueError as exc:  # a message for the creator, not a traceback
        print(f"ERROR {exc}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
