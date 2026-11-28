"""Live check of every vault source: one search per media source, one data fetch per data source.
    python scripts/vault_check.py [--query chess]
Prints "source: ok N" or "source: skipped <reason>". Never prints a key. Results land in the 24 h cache,
so running it twice in a day makes almost no requests.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import vault  # noqa: E402
from vault.http import SourceError  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--query", default="chess")
    a = ap.parse_args()
    bad = 0
    for name, src in vault.SOURCES.items():
        kind = src.kinds[0]
        out = vault.search(a.query, kinds=(kind,), sources=[name], commercial_only=src.commercial_api, limit=4)
        if out["results"]:
            print(f"{name}: ok {len(out['results'])} {kind} (blocked {out['blocked']})")
        else:
            bad += 1
            why = out["skipped"][0]["reason"] if out["skipped"] else f"no results (blocked {out['blocked']})"
            print(f"{name}: skipped {why}")
    owid = [h["id"] for h in vault.data_search("gdp per capita", sources=["owid"])["results"][:3]]
    for source, ind in [("worldbank", "SP.DYN.LE00.IN"), *(("owid", slug) for slug in owid)]:
        try:
            rec = vault.data_fetch(source, ind, "IND")
            print(f"{source} {ind}: ok {len(rec['data']['points'])} points, {rec['license_code']}")
            if source == "owid":
                break  # one usable OWID chart is enough
        except PermissionError as exc:
            print(f"{source} {ind}: blocked ({exc})")  # the gate working, not a failure
        except (LookupError, ValueError, SourceError) as exc:
            bad += 1
            print(f"{source} {ind}: skipped {type(exc).__name__}: {exc}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
