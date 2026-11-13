"""Hill-climbing / min-conflicts repair (owner: M4).

Standalone: this module imports nothing from M3's code, only the shared
Graph and validator from src.core (used by the tests, not by the search).
Rule of the search: the number of conflicting edges NEVER increases.

How one step works
------------------
1. Pick a random vertex v that is an endpoint of a conflicting edge.
2. For every OTHER colour c in 0..k-1 count how many neighbours of v have c.
3. Take the colour with the fewest clashes (ties are broken at random).
4. Accept the move only if it does not make v's clashes worse
   (new clashes <= current clashes). Otherwise the step is wasted.
Stop when there are no conflicts left or `max_steps` steps were used.

Speed: we keep clashes[v] (neighbours of v with the same colour as v) up to
date after each move, so one step costs O(n + deg(v) + k) and we never
re-count all the edges.
"""
from __future__ import annotations

from typing import Dict, List, Sequence, Tuple


def min_conflicts_repair(graph, colouring: Sequence[int], k: int,
                         max_steps: int, rng) -> Tuple[List[int], Dict[str, int]]:
    """Repair `colouring` with at most `max_steps` min-conflicts steps.

    graph      : src.core.Graph (read only)
    colouring  : list of colours (the input list is NOT modified)
    k          : the palette is 0..k-1; moves only use these colours
    max_steps  : step budget (0 = return an unchanged copy)
    rng        : random.Random, so a run is reproducible from one seed

    Returns (new_colouring, info). info has:
        steps             steps used (accepted or rejected)
        moves             steps where a vertex really changed colour
        conflicts_before  conflicting edges at the start
        conflicts_after   conflicting edges at the end (always <= before)
    """
    col = list(colouring)
    n = graph.n
    adj = graph.adj

    # clashes[v] = number of neighbours of v that have the same colour as v
    clashes = [sum(1 for u in adj[v] if col[u] == col[v]) for v in range(n)]
    conflicts = sum(clashes) // 2          # every conflicting edge counted twice
    before = conflicts
    steps = moves = 0

    while steps < max_steps and conflicts > 0:
        bad = [x for x in range(n) if clashes[x] > 0]
        v = rng.choice(bad)
        steps += 1

        old = col[v]
        others = [c for c in range(k) if c != old]
        if not others:                     # k = 1: no other colour exists
            break

        counts = [0] * k                   # neighbours of v per colour
        for u in adj[v]:
            if 0 <= col[u] < k:
                counts[col[u]] += 1
        best = min(counts[c] for c in others)
        if best > clashes[v]:              # every move would be worse: reject
            continue

        new = rng.choice([c for c in others if counts[c] == best])

        # apply the move and update the bookkeeping around v
        for u in adj[v]:
            if col[u] == old:
                clashes[u] -= 1
            elif col[u] == new:
                clashes[u] += 1
        conflicts += best - clashes[v]
        col[v] = new
        clashes[v] = best
        moves += 1

    info = {"steps": steps, "moves": moves,
            "conflicts_before": before, "conflicts_after": conflicts}
    return col, info