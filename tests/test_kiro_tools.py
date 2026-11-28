"""The scripts behind the Kiro hooks and the VideoFactory MCP server."""

from __future__ import annotations

import json
from pathlib import Path

from scripts import check_assets, hook_tests, secret_guard, vf_mcp


def _project(tmp_path: Path, records: list[dict], scenes: list[dict]) -> Path:
    proj = tmp_path / "p"
    proj.mkdir()
    (proj / "script.json").write_text(json.dumps({"scenes": scenes, "assets": records}), encoding="utf-8")
    return proj


def test_check_assets_flags_refused_licence_missing_record_and_key_in_url(tmp_path):
    recs = [
        {"id": "ok", "license_code": "cc-by", "credit": "x", "page_url": "https://a"},
        {"id": "nd", "license_code": "cc-by-nd", "credit": "x", "page_url": "https://a"},
        {"id": "nocredit", "license_code": "cc-by"},
        {"id": "keyed", "license_code": "cc0", "url": "https://a/x.jpg?key=SECRET"},
        {"id": "nc", "license_code": "cc-by-nc", "credit": "x", "page_url": "https://a"},
        {"id": "mine", "license_code": "user-owned"},
    ]
    scenes = [{"asset": "ok"}, {"asset": "ghost"}, {"visual": {"src": "assets/p/media/s01.jpg"}}]
    errors, warnings = check_assets.check(_project(tmp_path, recs, scenes))
    text = "\n".join(errors)
    assert "scene 2: asset ghost" in text
    assert "nd: licence cc-by-nd" in text
    assert "nocredit: cc-by needs a credit" in text
    assert "keyed: url carries a credential" in text and "SECRET" not in text
    assert not any(e.startswith(("ok:", "nc:", "mine:")) for e in errors)
    assert any("nc: cc-by-nc is non-commercial" in w for w in warnings)
    assert any("s01.jpg not fetched yet" in w for w in warnings)


def test_check_assets_cli_exit_codes(tmp_path):
    clean = _project(tmp_path, [{"id": "a", "license_code": "cc0"}], [{"asset": "a"}])
    assert check_assets.main([str(clean / "script.json")]) == 0
    assert check_assets.main([str(tmp_path / "missing")]) == 0  # nothing to check yet
    (clean / "script.json").write_text(json.dumps({"scenes": [{"asset": "b"}]}), encoding="utf-8")
    assert check_assets.main([str(clean)]) == 1


def test_hooks_read_the_saved_path_from_the_post_file_save_event(tmp_path, monkeypatch):
    import io
    import sys

    bad = _project(tmp_path, [{"id": "a", "license_code": "unknown"}], [{"asset": "a"}]) / "script.json"
    event = json.dumps({"hook_event_name": "PostFileSave", "file_path": str(bad)})
    monkeypatch.setattr(sys, "stdin", io.StringIO(event))
    assert check_assets.main([]) == 1
    monkeypatch.setattr(sys, "stdin", io.StringIO(event))
    assert hook_tests.saved_file([]) == [str(bad)]
    for name in ("asset-validation.json", "tests-on-save.json"):  # Kiro substitutes no {{filePath}} template
        hook = json.loads((hook_tests.ROOT / ".kiro" / "hooks" / name).read_text(encoding="utf-8"))
        assert "{{" not in hook["hooks"][0]["action"]["command"]


def test_command_hooks_run_through_the_python_launcher():
    """Fresh clone, git worktree or macOS/Linux: no hook hard-codes .venv\\Scripts\\python.exe."""
    import shutil
    import subprocess

    haunt = "node --no-warnings --experimental-strip-types frontend/scripts/haunt-rules.check.ts"
    commands = [h["action"]["command"] for f in sorted((hook_tests.ROOT / ".kiro" / "hooks").glob("*.json"))
                for h in json.loads(f.read_text(encoding="utf-8"))["hooks"] if h["action"]["type"] == "command"]  # fmt: skip
    assert len(commands) == 5
    for cmd in commands:
        if cmd != haunt:
            node, launcher, script, *_ = cmd.split()
            assert (node, launcher) == ("node", "scripts/hook_run.mjs") and (hook_tests.ROOT / script).is_file(), cmd
    if shutil.which("node"):  # the launcher finds a Python here and passes the exit code through
        run = subprocess.run(["node", "scripts/hook_run.mjs", "-c", "import sys; sys.exit(3)"], cwd=hook_tests.ROOT)
        assert run.returncode == 3


def test_secret_guard_names_the_variable_never_the_value(tmp_path):
    env = tmp_path / ".env"
    env.write_text("GROQ_API_KEY=abcdefghijklmnop1234\nSHORT=abc\n# X=commentedoutvalue123\n", encoding="utf-8")
    secrets = secret_guard.env_values(env)
    assert secrets == {"GROQ_API_KEY": "abcdefghijklmnop1234"}
    hits = secret_guard.findings({"a.py": ["k = 'abcdefghijklmnop1234'"], ".env.example": ["abcdefghijklmnop1234"],
                                  "b.md": ["gsk_" + "x" * 24]}, secrets)  # fmt: skip
    assert hits == ["a.py contains the value of GROQ_API_KEY from .env", "b.md contains a Groq key"]
    assert secret_guard.GIT_WRITE.search('git -C "x y" commit -m "m"')
    assert not secret_guard.GIT_WRITE.search("git reset HEAD .env; echo commit")


def test_hook_tests_finds_the_covering_test_files():
    names = {p.name for p in hook_tests.related_tests(hook_tests.ROOT / "pipeline" / "coldspots.py")}
    assert "test_coldspots.py" in names
    assert hook_tests.related_tests(hook_tests.ROOT / "tests" / "test_kiro_tools.py")[0].name == "test_kiro_tools.py"
    assert "test_kiro_tools.py" in {p.name for p in hook_tests.related_tests(hook_tests.ROOT / "scripts" / "vf_mcp.py")}


def test_mcp_server_lists_and_calls_tools(tmp_path, monkeypatch):
    init = vf_mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init["result"]["serverInfo"]["name"] == "videofactory"
    assert vf_mcp.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    names = {t["name"] for t in vf_mcp.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]}
    assert {"vault_search", "series_memory", "coldspots", "check_assets", "probe_video"} <= names
    styles = vf_mcp.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "list_styles"}})
    assert json.loads(styles["result"]["content"][0]["text"])["lemo_shadow_puppet"]["engine"] == "lemo_opuscar"

    import common

    _project(tmp_path, [{"id": "a", "license_code": "unknown"}], [{"asset": "a"}])
    monkeypatch.setattr(common, "PROJECTS", tmp_path)
    got = vf_mcp.handle({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                         "params": {"name": "check_assets", "arguments": {"slug": "p"}}})  # fmt: skip
    assert "licence unknown is refused" in got["result"]["content"][0]["text"]
    bad = vf_mcp.handle({"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                         "params": {"name": "check_assets", "arguments": {"slug": "../x"}}})  # fmt: skip
    assert bad["result"]["isError"]
    assert vf_mcp.handle({"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "rm"}})["error"]


def test_mcp_example_auto_approves_exactly_the_read_only_tools():
    example = json.loads((vf_mcp.ROOT / ".kiro" / "settings" / "mcp.example.json").read_text(encoding="utf-8"))
    assert set(example["mcpServers"]["videofactory"]["autoApprove"]) == set(vf_mcp.TOOLS)
    assert "<absolute path to video-factory>" in example["mcpServers"]["videofactory"]["command"]  # no real paths
