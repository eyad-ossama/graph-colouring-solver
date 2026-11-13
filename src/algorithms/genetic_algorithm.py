"""GA loop + the 'lower k' loop (reused by MA) (owner: M3).

Contract:  solve(graph, config=None, time_limit=None) -> SolverResult

Idea (fixed-k design): the GA answers "can the graph be coloured with k
colours?".  solve() starts with the safe k = max_degree + 1, and every time
the GA finds a colouring with 0 conflicts it lowers k to
(colours used - 1) and tries again, until the GA fails or the time runs out.

A GA failure at k does NOT prove k is impossible (only Backtracking can
prove that); the result is an UPPER BOUND on the chromatic number.

`run_ga` is the part M4 reuses: pass `improve=` (a function (child, k) -> child)
to add the local-search step of the Memetic Algorithm without copying code.
"""
from __future__ import annotations

import random
import time

from src.core import GAConfig, make_result, num_colours_used
from . import ga_operators as ops


def run_ga(graph, k, config, rng, deadline=None, improve=None,
           counters=None, history=None, gen_offset=0):
    """Run the GA for a fixed k.

    Returns (best_individual, best_fitness, timed_out).
    best_fitness == 0  <=>  a proper k-colouring was found.

    improve  : optional callable(individual, k) -> individual, applied to each
               child after crossover + mutation (this is the MA hook).
    counters : dict updated in place: "generations", "evaluations".
    history  : list appended with {"gen", "k", "best_conflicts", "avg_conflicts"}.
    """
    if counters is None:
        counters = {"generations": 0, "evaluations": 0}
    if history is None:
        history = []
    size = config.population_size

    pop = ops.init_population(graph, k, size, rng)
    fits = [ops.fitness(graph, ind) for ind in pop]
    counters["evaluations"] += size

    def record(gen):
        history.append({"gen": gen_offset + gen, "k": k,
                        "best_conflicts": min(fits),
                        "avg_conflicts": sum(fits) / len(fits)})

    record(0)
    for gen in range(1, config.generations + 1):
        best_i = min(range(size), key=lambda i: fits[i])
        if fits[best_i] == 0:
            break
        if deadline is not None and time.perf_counter() >= deadline:
            return pop[best_i], fits[best_i], True

        children = []
        while len(children) < size:
            p1 = ops.select_parent(pop, fits, config.selection, rng)
            p2 = ops.select_parent(pop, fits, config.selection, rng)
            if rng.random() < config.crossover_rate:
                c1, c2 = ops.crossover(p1, p2, config.crossover, rng)
            else:
                c1, c2 = list(p1), list(p2)
            for c in (c1, c2):
                c = ops.mutate(graph, c, k, config.mutation_rate,
                               config.mutation, rng)
                if improve is not None:
                    c = improve(c, k)
                children.append(c)
        children = children[:size]
        child_fits = [ops.fitness(graph, c) for c in children]
        counters["evaluations"] += len(children)

        pop, fits = ops.select_survivors(pop, fits, children, child_fits,
                                         config.survivors,
                                         config.elitism_count, size)
        counters["generations"] += 1
        record(gen)

    best_i = min(range(size), key=lambda i: fits[i])
    return pop[best_i], fits[best_i], False


def solve(graph, config=None, time_limit=None, *, algorithm="ga", improve=None):
    """Colour `graph` with as few colours as the GA can find.

    status = "solved"  : the loop ended by itself (GA failed to lower k, or
                         k reached 1); colouring = best valid colouring.
    status = "timeout" : time_limit reached; colouring = best valid colouring
                         so far (None if none was found yet).
    stats: generations, evaluations, k_start, k_best (actual number of
           colours in the best valid colouring), k_failed (the attempted k
           where the GA stopped without finding a valid colouring, or None).

    Note: exhausting the generation budget is not a proof that no colouring
    exists. The shared result contract currently has only "solved" and
    "timeout" statuses, so when no valid colouring has been found the result
    uses "timeout" as the not-found fallback; check colouring/is_valid too.
    """
    if config is None:
        config = GAConfig()
    if time_limit is not None and time_limit < 0:
        raise ValueError("time_limit must be >= 0 or None")

    start = time.perf_counter()
    deadline = None if time_limit is None else start + time_limit
    rng = random.Random(config.seed)
    counters = {"generations": 0, "evaluations": 0}
    history = []
    stats = {"k_start": 0, "k_best": None, "k_failed": None}

    def finish(status, colouring):
        stats.update(counters)
        return make_result(graph, algorithm, status, colouring,
                           time.perf_counter() - start, stats=stats,
                           history=history)

    if graph.n == 0:
        return finish("solved", [])

    k = graph.max_degree() + 1            # always enough colours
    stats["k_start"] = k
    best = None
    gen_offset = 0

    while k >= 1:
        ind, fit, timed_out = run_ga(graph, k, config, rng, deadline, improve,
                                     counters, history, gen_offset)
        gen_offset = history[-1]["gen"] + 1 if history else gen_offset
        if fit == 0:
            best = ind
            used_colours = num_colours_used(ind)
            stats["k_best"] = used_colours
            # Try to improve on the actual number of colours in this solution,
            # which can be lower than the current allowed limit k.
            k = used_colours - 1
            continue
        if timed_out:
            return finish("timeout", best)
        stats["k_failed"] = k             # GA gave up: NOT a proof
        break

    return finish("solved" if best is not None else "timeout", best)
