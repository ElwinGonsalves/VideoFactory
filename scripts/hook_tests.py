"""Tests on save, run by the Kiro hook `.kiro/hooks/tests-on-save.json`. Kiro sends the saved file as `file_path`
in the PostFileSave JSON on stdin; by hand, pass it as the argument:

    python scripts/hook_tests.py <file.py>

Runs `ruff check` on the file, then only the pytest files that cover it: the file itself if it is a test,
tests/test_<stem>.py, and every test file that imports the module. Exit 1 when ruff or a test fails.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"


def related_tests(path: Path) -> list[Path]:
    """Test files for a source file inside the repo (empty when nothing covers it)."""
    rel = path.resolve().relative_to(ROOT)
    if rel.parts[0] == "tests":
        return [path] if path.name.startswith("test_") else []
    module = ".".join(rel.with_suffix("").parts)
    package, _, stem = module.rpartition(".")
    imports = re.compile(
        rf"\b(import {re.escape(module)}\b|from {re.escape(module)} import|from {re.escape(package)} import [^\n]*\b{stem}\b)"
        if package
        else rf"\b(import {stem}\b|from {stem} import)"
    )
    found = {TESTS / f"test_{stem}.py"} if (TESTS / f"test_{stem}.py").exists() else set()
    for test in TESTS.glob("test_*.py"):
        if imports.search(test.read_text(encoding="utf-8", errors="replace")):
            found.add(test)
    return sorted(found)


def saved_file(argv: list[str]) -> list[str]:
    """argv for a manual run; otherwise the file_path of the PostFileSave event Kiro sends as JSON on stdin."""
    if argv or sys.stdin is None:
        return argv
    try:
        if sys.stdin.isatty():
            return []
        path = json.loads(sys.stdin.read() or "{}").get("file_path")
    except (OSError, ValueError, AttributeError):
        return []
    return [path] if isinstance(path, str) and path else []


def main(argv: list[str]) -> int:
    argv = saved_file(argv)
    if len(argv) != 1 or not argv[0].endswith(".py"):
        print("usage: hook_tests.py <file.py>")
        return 0
    path = Path(argv[0]) if Path(argv[0]).is_absolute() else ROOT / argv[0]
    if not path.exists() or ROOT not in path.resolve().parents:
        print(f"{argv[0]}: not a file in this repo, skipped")
        return 0
    py = sys.executable
    lint = subprocess.run([py, "-m", "ruff", "check", str(path)], cwd=ROOT, capture_output=True, text=True)
    tests = related_tests(path)
    if not tests:
        print(lint.stdout.strip() or lint.stderr.strip() or "ruff ok", "\nno tests cover this file")
        if lint.returncode:
            print(lint.stdout or lint.stderr, file=sys.stderr)
        return lint.returncode
    run = subprocess.run([py, "-m", "pytest", "-q", "-x", *map(str, tests)], cwd=ROOT, capture_output=True, text=True)
    # stderr too: an interpreter without ruff fails with an empty stdout ("No module named ruff")
    report = f"{lint.stdout.strip() or lint.stderr.strip() or 'ruff ok'}\npytest {' '.join(t.name for t in tests)}\n{run.stdout[-3000:]}"
    if lint.returncode or run.returncode:
        print(report, file=sys.stderr)  # Kiro passes stderr to the agent when the hook fails
        return 1
    print(report.splitlines()[-1] if report.strip() else "ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
