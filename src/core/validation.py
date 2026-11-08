"""The ONLY place that decides whether a colouring is valid (owner: M1).

A colouring is a list[int]: colouring[i] = colour (>= 0) of vertex i.
Solvers must never decide validity themselves; they call these functions
(or `make_result`, which does).
"""
from __future__ import annotations

import numbers
from typing import List, Optional, Sequence

from .graph_model import Graph


def _check_length(graph: Graph, colouring: Sequence[int]) -> None:
    if len(colouring) != graph.n:
        raise ValueError(
            f"colouring has {len(colouring)} entries but the graph has {graph.n} vertices")


def count_conflicts(graph: Graph, colouring: Sequence[int]) -> int:
    """Number of edges whose two endpoints have the same colour."""
    _check_length(graph, colouring)
    return sum(1 for u, v in graph.edges if colouring[u] == colouring[v])


def conflicting_vertices(graph: Graph, colouring: Sequence[int]) -> List[int]:
    """Sorted vertices that are an endpoint of at least one conflicting edge."""
    _check_length(graph, colouring)
    bad = set()
    for u, v in graph.edges:
        if colouring[u] == colouring[v]:
            bad.add(u)
            bad.add(v)
    return sorted(bad)


def is_valid(graph: Graph, colouring: Optional[Sequence[int]]) -> bool:
    """True iff `colouring` is a proper colouring of `graph`.

    Never raises: None, wrong length, negative or non-integer colours -> False.
    """
    if colouring is None or len(colouring) != graph.n:
        return False
    for c in colouring:
        if isinstance(c, bool) or not isinstance(c, numbers.Integral) or c < 0:
            return False
    return count_conflicts(graph, colouring) == 0


def num_colours_used(colouring: Sequence[int]) -> int:
    """Number of distinct colours actually used."""
    return len(set(colouring))
