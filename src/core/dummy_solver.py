"""MOCK solver (owner: M1) -- NOT a real algorithm.

Purpose: let M5 (GUI) and M6 (experiments) run the whole pipeline before the
real solvers exist. It paints vertices with random colours, so its answer is
often INVALID on purpose: the validator, not the solver, decides validity.
It must never appear in the report as one of our algorithms.
"""
from __future__ import annotations

import random
import time
from typing import Optional

from .graph_model import Graph
from .result import SolverResult, make_result


def solve(graph: Graph, config=None, time_limit: Optional[float] = None) -> SolverResult:
    start = time.perf_counter()
    seed = getattr(config, "seed", 0) if config is not None else 0
    rng = random.Random(seed)
    k = graph.max_degree() + 1
    colouring = [rng.randrange(k) for _ in range(graph.n)]
    elapsed = time.perf_counter() - start
    result = make_result(graph, "dummy", "timeout", colouring, elapsed,
                         stats={"mock": True})
    # status only says "did the mock happen to produce a valid answer"
    result.status = "solved" if result.is_valid else "timeout"
    return result
