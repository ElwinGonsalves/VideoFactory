"""Secret guard for the Kiro hooks in `.kiro/hooks/secret-guard.json`.

    python scripts/secret_guard.py --staged     # PreToolUse (shell): exit 2 blocks a git commit or push while a key is staged
    python scripts/secret_guard.py --worktree   # Agent Stop: also checks unstaged and untracked (not ignored) files

It looks for the actual values in .env (so a pasted Groq, Pixabay or Freesound key is caught whatever its shape)
and a few well-known key formats. It names the file and the .env variable, never the value.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = {
    "a Groq key": re.compile(r"gsk_[A-Za-z0-9]{20,}"),
    "a Google API key": re.compile(r"AIza[0-9A-Za-z_-]{30,}"),
    "a private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}
SKIP = (".env.example",)  # names only, by convention
GIT_WRITE = re.compile(r"\bgit\b[^|;&]*\b(commit|push)\b")


def env_values(path: Path) -> dict[str, str]:
    """NAME -> value for every .env line whose value is long enough to be a real secret."""
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        name, sep, value = line.partition("=")
        value = value.strip().strip("\"'")
        if sep and not line.lstrip().startswith("#") and len(value) >= 12:
            out[name.strip()] = value
    return out


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace").stdout  # fmt: skip


def added_lines(worktree: bool) -> dict[str, list[str]]:
    """File -> added lines in the staged diff (and, with worktree, unstaged changes and untracked files)."""
    files: dict[str, list[str]] = {}
    diffs = [git("diff", "--cached", "-U0", "--no-color")]
    if worktree:
        diffs.append(git("diff", "-U0", "--no-color"))
    for diff in diffs:
        current = ""
        for line in diff.splitlines():
            if line.startswith("+++ "):
                current = line[6:] if line.startswith("+++ b/") else ""
            elif line.startswith("+") and current:
                files.setdefault(current, []).append(line[1:])
    if worktree:
        for name in git("ls-files", "--others", "--exclude-standard").splitlines():
            p = ROOT / name
            if p.is_file() and p.stat().st_size < 2_000_000:
                files.setdefault(name, []).extend(p.read_text(encoding="utf-8", errors="replace").splitlines())
    return files


def findings(files: dict[str, list[str]], secrets: dict[str, str]) -> list[str]:
    out = []
    for name, lines in files.items():
        if name.endswith(SKIP):
            continue
        text = "\n".join(lines)
        out += [f"{name} contains the value of {var} from .env" for var, value in secrets.items() if value in text]
        out += [f"{name} contains {label}" for label, rx in PATTERNS.items() if rx.search(text)]
    return out


def shell_command() -> str | None:
    """The command of a PreToolUse event on stdin, or None when the event does not carry it."""
    if sys.stdin is None or sys.stdin.isatty():
        return None
    try:
        event = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return None
    tool_input = event.get("tool_input") if isinstance(event, dict) else None
    command = (tool_input or {}).get("command") if isinstance(tool_input, dict) else None
    return command if isinstance(command, str) and command else None


def main(argv: list[str]) -> int:
    worktree = "--worktree" in argv
    command = None if worktree else shell_command()
    if command is not None and not GIT_WRITE.search(command):
        return 0  # only commits and pushes are gated, so unstaging a leaked key always stays possible
    hits = findings(added_lines(worktree), env_values(ROOT / ".env"))
    if not hits:
        print("secret guard: clean")
        return 0
    if not worktree and command is None:
        # the IDE sent no command text: warn the agent instead of blocking a command that might be the fix
        print("secret guard: a secret is staged, unstage it before committing:\n" + "\n".join(f"- {h}" for h in hits))
        return 0
    where = "changed files" if worktree else "staged files"
    print(f"secret guard: a secret is in the {where}. Remove it (keys belong in .env only):", file=sys.stderr)
    for hit in hits:
        print(f"- {hit}", file=sys.stderr)
    return 2  # exit 2 blocks a PreToolUse call; on Stop it is reported to the agent


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
