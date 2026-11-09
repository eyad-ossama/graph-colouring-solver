

import time

from src.core import Graph, SolverResult, make_result 

_CHECK_EVERY = 256         


class _Timeout(Exception):
    """Raised inside the search when the time limit is reached."""


def constrained_order(graph):
  
    n = graph.n
    placed = [False] * n
    seen_nbrs = [0] * n          
    order = []
    for _ in range(n):
        best = -1
        best_key = None
        for v in range(n):
            if placed[v]:
                continue
            key = (seen_nbrs[v], graph.degree(v), -v)
            if best_key is None or key > best_key:
                best, best_key = v, key
        placed[best] = True
        order.append(best)
        for u in graph.neighbors(best):
            seen_nbrs[u] += 1
    return order


def _try_k(graph, order, k, use_symmetry, deadline, counters):
   
    n = graph.n
    adj = graph.adj
    colour = [-1] * n
    next_c = [0] * (n + 1)      
    used = [0] * (n + 1)        
    depth = 0

    while depth >= 0:
        if depth == n:
            return colour

        counters["steps"] += 1
        if deadline is not None and counters["steps"] % _CHECK_EVERY == 1:
            if time.perf_counter() >= deadline:
                raise _Timeout()

        v = order[depth]
        limit = min(k, used[depth] + 1) if use_symmetry else k
        nbr_colours = {colour[u] for u in adj[v]}
        c = next_c[depth]
        while c < limit and c in nbr_colours:
            c += 1

        if c < limit:                     
            colour[v] = c
            next_c[depth] = c + 1
            used[depth + 1] = max(used[depth], c + 1)
            depth += 1
            next_c[depth] = 0
            counters["nodes"] += 1
        else:                              
            colour[v] = -1
            depth -= 1
            counters["backtracks"] += 1
            if depth >= 0:
                colour[order[depth]] = -1
    return None


def solve(graph, config=None, time_limit=None, *,
          use_ordering=True, use_symmetry=True):
    """Find an optimal colouring by exact backtracking.

    config      : ignored (backtracking has no parameters and no randomness);
                  accepted so every solver has the same signature.
    time_limit  : seconds (None = no limit).
    use_ordering, use_symmetry : keyword-only switches, used only to compare
                  plain vs pruned search in the experiments.

    stats: nodes, backtracks, k_reached (last k tried),
           proved_optimal (True only if solved: all smaller k exhausted).
    """
    if time_limit is not None and time_limit < 0:
        raise ValueError("time_limit must be >= 0 or None")

    start = time.perf_counter()
    deadline = None if time_limit is None else start + time_limit
    counters = {"nodes": 0, "backtracks": 0, "steps": 0}
    stats = {"nodes": 0, "backtracks": 0, "k_reached": 0,
             "proved_optimal": False}

    def finish(status, colouring):
        stats["nodes"] = counters["nodes"]
        stats["backtracks"] = counters["backtracks"]
        return make_result(graph, "backtracking", status, colouring,
                           time.perf_counter() - start, stats=stats)

    if graph.n == 0:
        stats["proved_optimal"] = True
        return finish("solved", [])

    order = (constrained_order(graph) if use_ordering
             else list(range(graph.n)))

    try:
        for k in range(1, graph.n + 1):
            stats["k_reached"] = k
            colouring = _try_k(graph, order, k, use_symmetry, deadline,
                               counters)
            if colouring is not None:
                stats["proved_optimal"] = True
                return finish("solved", colouring)
    except _Timeout:
        return finish("timeout", None)

   
    raise AssertionError("no colouring found with n colours")