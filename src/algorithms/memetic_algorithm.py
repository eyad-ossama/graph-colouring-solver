"""MA loop: GA + local search on children (reuse M3's code, don't copy) (owner: M4).

Contract (see README / section 5 of the plan):
    solve(graph, config, time_limit) -> SolverResult
Build the result with `src.core.make_result(...)` so validity is computed by
the shared validator. Always take a seed, always respect time_limit, never
modify the input graph.

Design: the MA is the GA of M3 plus ONE extra step. M3's `genetic_algorithm`
already has the whole GA loop and the "lower k" loop, and it offers a hook:
`improve(child, k) -> child`, called on every child after crossover + mutation.
We plug the local search (min-conflicts repair) into that hook, so no GA code
is copied here.

  * local_search_rate  : probability that a child is improved (0 = plain GA)
  * local_search_steps : step budget of the repair for that child

The result is tagged algorithm="ma" and has the same history format as the
GA; stats gets extra keys ls_calls, ls_steps, ls_moves, ls_conflicts_removed.
"""
from __future__ import annotations

import random
from dataclasses import asdict

from src.core import Graph, MAConfig, SolverResult  # noqa: F401
from . import genetic_algorithm as ga
from .local_search import min_conflicts_repair


def solve(graph, config=None, time_limit=None):
    if config is None:
        config = MAConfig()
    elif not isinstance(config, MAConfig):      # e.g. a plain GAConfig
        config = MAConfig(**asdict(config))

    # Separate random stream for the local search, so that with
    # local_search_rate = 0 the GA's own stream is untouched and the run is
    # identical to the plain GA with the same seed.
    ls_rng = random.Random(config.seed + 1)
    counts = {"ls_calls": 0, "ls_steps": 0, "ls_moves": 0,
              "ls_conflicts_removed": 0}

    def improve(child, k):
        if ls_rng.random() >= config.local_search_rate:
            return child                        # this child is not improved
        # k is the current number of colours, passed by M3's GA loop.
        repaired, info = min_conflicts_repair(
            graph, child, k, config.local_search_steps, ls_rng)
        counts["ls_calls"] += 1
        counts["ls_steps"] += info["steps"]
        counts["ls_moves"] += info["moves"]
        counts["ls_conflicts_removed"] += (info["conflicts_before"]
                                           - info["conflicts_after"])
        return repaired

    result = ga.solve(graph, config, time_limit, algorithm="ma", improve=improve)
    result.stats.update(counts)
    return result