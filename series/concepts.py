"""Concept map maths: prerequisite layers (Kahn's algorithm, which is also the cycle check), per-concept
status and the learning-path frontier. Pure functions over [{id, prereqs, ...}] in display order."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def layers(concepts: list[dict[str, Any]]) -> list[list[str]]:
    """Concept ids in prerequisite layers; layer 0 needs nothing. A cycle raises ValueError naming it."""
    graph = {c["id"]: list(c.get("prereqs", [])) for c in concepts}
    pos = {c["id"]: i for i, c in enumerate(concepts)}
    waiting = {n: sum(p in graph for p in ps) for n, ps in graph.items()}
    needed_by: dict[str, list[str]] = {n: [] for n in graph}
    for n, ps in graph.items():
        for p in ps:
            if p in graph:
                needed_by[p].append(n)
    out: list[list[str]] = []
    layer = sorted((n for n, k in waiting.items() if k == 0), key=pos.__getitem__)
    while layer:
        out.append(layer)
        nxt = []
        for n in layer:
            for m in needed_by[n]:
                waiting[m] -= 1
                if waiting[m] == 0:
                    nxt.append(m)
        layer = sorted(nxt, key=pos.__getitem__)
    left = {n for n, k in waiting.items() if k > 0}
    if left:  # every node left still waits on another node left, so following prereqs must loop
        node, path = min(left, key=pos.__getitem__), []
        while node not in path:
            path.append(node)
            node = next(p for p in graph[node] if p in left)
        loop = [*path[path.index(node) :], node]
        raise ValueError(f"concept map has a cycle: {' -> '.join(loop)}")
    return out


def status(concepts: list[dict[str, Any]], covered: Iterable[str]) -> dict[str, str]:
    """{id: covered | ready | locked}: ready means every prerequisite is covered."""
    done = set(covered)
    return {
        c["id"]: "covered" if c["id"] in done else "ready" if all(p in done for p in c.get("prereqs", [])) else "locked"
        for c in concepts
    }


def frontier(concepts: list[dict[str, Any]], covered: Iterable[str]) -> list[str]:
    """The ready concepts in learning-path order: layer first, then display position."""
    st = status(concepts, covered)
    return [cid for layer in layers(concepts) for cid in layer if st[cid] == "ready"]
