"""DELETE /api/library/{slug} removes the rendered files and leaves the script."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import HTTPException

from common import paths
from ui import server


def test_delete_video_removes_output_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out, proj = tmp_path / "output", tmp_path / "projects"
    (out / "demo").mkdir(parents=True)
    for name in ("demo.mp4", "demo.thumb.jpg", "demo.meta.json"):
        (out / "demo" / name).write_text("x")
    (proj / "demo").mkdir(parents=True)
    (proj / "demo" / "script.json").write_text("{}")
    (out / "keep").mkdir()
    (out / "keep" / "keep.meta.json").write_text("{}")
    for mod in (server, paths):
        monkeypatch.setattr(mod, "OUTPUT", out)

    assert server.delete_video("demo") == {"deleted": "demo"}
    assert not (out / "demo").exists()
    assert (proj / "demo" / "script.json").exists() and (out / "keep").exists()
    with pytest.raises(HTTPException) as err:
        server.delete_video("demo")
    assert err.value.status_code == 404
    with pytest.raises(HTTPException) as bad:
        server.delete_video("../keep")
    assert bad.value.status_code == 400
