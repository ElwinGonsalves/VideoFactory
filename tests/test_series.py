"""Series workspace (lane B): concept maths, the episode log, continuity, the planner, the Batch hook-up and
the /api/series routes. No network and no subprocess: providers are stubs, the job manager is replaced."""

from __future__ import annotations

import pytest

from series import concepts as cm
from series import store

GT = [
    {"id": "payoff-matrix", "label": "Payoff matrix", "summary": "A table of outcomes.", "prereqs": []},
    {"id": "dominant-strategy", "label": "Dominant strategy", "summary": "Best whatever others do.",
     "prereqs": ["payoff-matrix"]},
    {"id": "nash-equilibrium", "label": "Nash equilibrium", "summary": "Nobody gains by switching alone.",
     "prereqs": ["payoff-matrix"]},
    {"id": "prisoners-dilemma", "label": "Prisoner's dilemma", "summary": "Rational players defect.",
     "prereqs": ["dominant-strategy", "nash-equilibrium"]},
    {"id": "repeated-games", "label": "Repeated games", "summary": "The shadow of the future.",
     "prereqs": ["prisoners-dilemma"]},
]  # fmt: skip


# ------------------------------------------------------------------ concepts (AC 2)
def test_layers_status_and_frontier() -> None:
    assert cm.layers(GT) == [
        ["payoff-matrix"],
        ["dominant-strategy", "nash-equilibrium"],
        ["prisoners-dilemma"],
        ["repeated-games"],
    ]
    st = cm.status(GT, ["payoff-matrix", "dominant-strategy"])
    assert st == {"payoff-matrix": "covered", "dominant-strategy": "covered", "nash-equilibrium": "ready",
                  "prisoners-dilemma": "locked", "repeated-games": "locked"}  # fmt: skip
    assert cm.frontier(GT, []) == ["payoff-matrix"]
    assert cm.frontier(GT, ["payoff-matrix"]) == ["dominant-strategy", "nash-equilibrium"]


def test_cycle_is_named() -> None:
    with pytest.raises(ValueError, match="concept map has a cycle: a -> b -> a"):
        cm.layers([{"id": "a", "prereqs": ["b"]}, {"id": "b", "prereqs": ["a"]}])
    with pytest.raises(ValueError, match="cycle: x -> x"):
        cm.layers([{"id": "x", "prereqs": ["x"]}])
    sid = store.create_series("Game Theory in 60")["id"]
    store.set_concepts(sid, [{"id": "payoff-matrix", "label": "P"}, {"id": "nash-equilibrium", "label": "N",
                                                                      "prereqs": ["payoff-matrix"]}])  # fmt: skip
    with pytest.raises(ValueError, match="concept map has a cycle"):
        store.set_concepts(sid, [{"id": "payoff-matrix", "label": "P", "prereqs": ["nash-equilibrium"]},
                                 {"id": "nash-equilibrium", "label": "N", "prereqs": ["payoff-matrix"]}])  # fmt: skip
