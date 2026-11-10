"""Exact backtracking solver (owner: M2).

Contract:  solve(graph, config=None, time_limit=None) -> SolverResult

Idea: for k = 1, 2, 3, ... ask "can the graph be coloured with k colours?"
by a depth-first search over partial colourings. The first k that works is
the chromatic number, because every smaller k was exhausted (proved
impossible). So a "solved" result from this module is a PROOF of optimality.

Search problem (see docs/report/states_actions_state_space.md):
    state   = partial colouring (the first `depth` vertices of the order
              have a colour)
    initial = nothing coloured
    action  = give the next vertex a colour that none of its already
              coloured neighbours has
    goal    = every vertex coloured

Pruning / ordering (all PART OF backtracking, not a separate algorithm):
    1. a colour is only tried if no coloured neighbour uses it (the action)
    2. vertex ordering: "most constrained first" (use_ordering)
    3. symmetry breaking: a vertex may only open the NEXT unused colour
       (use_symmetry), so colourings that differ only by renaming colours
       are not explored twice.
`use_ordering=False, use_symmetry=False` gives the plain version; it exists
only so the report can compare node counts before / after pruning.

The search is iterative (explicit stack), so big graphs do not hit Python's
recursion limit.

Timeout: backtracking tries k = 1, 2, 3, ... so it holds NO valid colouring
until the very first solution. On timeout it therefore returns
colouring=None, status="timeout" (is_valid will be False). It still reports
stats["lower_bound"] = k_reached: every smaller k was fully explored and
failed, so the chromatic number is at least k_reached.
"""
import time

from src.core import make_result

_CHECK_EVERY = 256          # look at the clock once every N search steps


class _Timeout(Exception):
    """Raised inside the search when the time limit is reached."""


def constrained_order(graph):
    """Static 'most constrained first' vertex order.

    Start with the highest-degree vertex; then repeatedly take the vertex
    that has the most neighbours already in the order (ties: higher degree,
    then smaller index). Vertices with many coloured neighbours have the
    fewest free colours, so failures are found early (fail-first).
    """
    n = graph.n
    placed = [False] * n
    seen_nbrs = [0] * n          # number of already-ordered neighbours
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
    """Return a list with a proper k-colouring, or None if none exists.

    Raises _Timeout if `deadline` (a time.perf_counter() value) passes.
    `counters` is a dict updated in place: nodes, backtracks, steps.
    """
    n = graph.n
    adj = graph.adj
    colour = [-1] * n
    next_c = [0] * (n + 1)       # next colour to try at each depth
    used = [0] * (n + 1)         # colours opened by the first `depth` vertices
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

        if c < limit:                      # action: colour v with c, go deeper
            colour[v] = c
            next_c[depth] = c + 1
            used[depth + 1] = max(used[depth], c + 1)
            depth += 1
            next_c[depth] = 0
            counters["nodes"] += 1
        else:                              # dead end: undo and go back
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
           lower_bound (chi >= lower_bound: all k below k_reached were
           exhausted; equals the chromatic number when solved),
           proved_optimal (True only if solved: all smaller k exhausted).
    """
    if time_limit is not None and time_limit < 0:
        raise ValueError("time_limit must be >= 0 or None")

    start = time.perf_counter()
    deadline = None if time_limit is None else start + time_limit
    counters = {"nodes": 0, "backtracks": 0, "steps": 0}
    stats = {"nodes": 0, "backtracks": 0, "k_reached": 0,
             "lower_bound": 0, "proved_optimal": False}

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
            stats["lower_bound"] = k     # all smaller k were exhausted
            colouring = _try_k(graph, order, k, use_symmetry, deadline,
                               counters)
            if colouring is not None:
                stats["proved_optimal"] = True
                return finish("solved", colouring)
    except _Timeout:
        return finish("timeout", None)

    # unreachable: k = n always works for a simple graph
    raise AssertionError("no colouring found with n colours")
