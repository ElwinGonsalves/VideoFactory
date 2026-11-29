"""Per-line directions in the Stitching Room: validated, kept in range, and passed to the planner."""
from __future__ import annotations

import pytest

from editor import plan as eplan
from editor import project
from llm.tasks import _directions_block


def _plan() -> dict:
    p = project.new_plan("dir-test", "T")
    p["lines"] = ["one", "two"]
    return p


def test_directions_are_cleaned_and_kept_in_range() -> None:
    out = project.validate_update(_plan(), {"directions": {"0": "  show a payoff table ", "1": "", "5": "gone", "x": "no"}})
    assert out["directions"] == {"0": "show a payoff table"}
    assert project.validate_update(_plan(), {"directions": {"0": "y" * 999}})["directions"]["0"] == "y" * 300
    with pytest.raises(ValueError):
        project.validate_update(_plan(), {"directions": ["not", "a", "dict"]})


def test_planner_sees_directions() -> None:
    p = {"directions": {"1": "a payoff table", "bad": "x", "0": " "}}
    assert eplan.directions(p) == {1: "a payoff table"}
    block = _directions_block({1: "a payoff table", 9: "out of range"}, 3)
    assert "1: a payoff table" in block and "out of range" not in block
    assert _directions_block(None, 3) == ""
