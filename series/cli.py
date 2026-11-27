"""Series jobs the UI runs in the background (kind `llm`). Results land in data/series/<id>/ and the API reads
them back; each run overwrites the previous file.

    python -m series.cli plan <series_id> --count 3 [--no-llm]   -> proposals.json
    python -m series.cli suggest-concepts <series_id>             -> concepts.suggested.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common import ROOT, db, write_json  # noqa: E402
from llm.providers import LLMError  # noqa: E402
from series import planner, store  # noqa: E402

DATA = ROOT / "data" / "series"


def out_dir(series_id: str) -> Path:
    return DATA / series_id


def cmd_plan(a: argparse.Namespace) -> int:
    notes: list[str] = []
    basis = planner.basis(store.list_episodes(a.series_id))
    proposals = planner.plan(a.series_id, a.count, use_llm=not a.no_llm, notes=notes)
    for n in notes:
        print(f"  {n}", flush=True)
    for p in proposals:
        print(f"{p['id']} [{p['source']}] {p['title']} | {', '.join(p['concepts']) or 'no concept'}", flush=True)
    write_json(out_dir(a.series_id) / "proposals.json",
               {"created_at": db.now(), "basis": basis, "proposals": proposals, "notes": notes})  # fmt: skip
    return 0


def cmd_suggest(a: argparse.Namespace) -> int:
    note = ""
    try:
        concepts = planner.suggest_concepts(a.series_id)
    except LLMError as exc:
        concepts, note = [], f"the language model could not be reached ({str(exc)[:160]}); add concepts by hand"
        print(f"  {note}", flush=True)
    for c in concepts:
        print(f"{c['id']}: {c['label']}" + (f" (needs {', '.join(c['prereqs'])})" if c["prereqs"] else ""), flush=True)
    write_json(out_dir(a.series_id) / "concepts.suggested.json",
               {"created_at": db.now(), "concepts": concepts, "note": note})  # fmt: skip
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("plan")
    pl.add_argument("series_id")
    pl.add_argument("--count", type=int, default=3, choices=range(1, 11), metavar="1..10")
    pl.add_argument("--no-llm", action="store_true", help="plan from the learning path only")
    pl.set_defaults(func=cmd_plan)
    sg = sub.add_parser("suggest-concepts")
    sg.add_argument("series_id")
    sg.set_defaults(func=cmd_suggest)
    a = p.parse_args(argv)
    if store.get_series(a.series_id) is None:
        print(f"unknown series {a.series_id}", file=sys.stderr)
        return 2
    return a.func(a)


if __name__ == "__main__":
    raise SystemExit(main())
