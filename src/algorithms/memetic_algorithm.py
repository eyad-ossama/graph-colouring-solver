"""MA loop: GA + local search on children (reuse M3's code, don't copy) (owner: M4).

Contract (see README / section 5 of the plan):
    solve(graph, config, time_limit) -> SolverResult
Build the result with `src.core.make_result(...)` so validity is computed by
the shared validator. Always take a seed, always respect time_limit, never
modify the input graph.
"""
from src.core import Graph, SolverResult, make_result  # noqa: F401


def solve(graph, config=None, time_limit=None):
    raise NotImplementedError("M4: implement this")
