"""Integration tests (owner: M1).

They check that the three solvers respect the shared contract in README:
every result goes through make_result + the validator, Backtracking gives the
exact chromatic number, GA/MA never beat it (they are upper bounds), solvers
never modify the graph and always respect time_limit.

Configs are small on purpose so the whole file runs in a few seconds.
"""
import json
import time
from pathlib import Path

import pytest

from src.core import (GAConfig, Graph, MAConfig, count_conflicts, is_valid,
                      load_graph, num_colours_used, parse_dimacs,
                      parse_edge_list)
from src.algorithms import backtracking, genetic_algorithm, memetic_algorithm

EXAMPLES = Path(__file__).resolve().parent.parent / "data" / "examples"
EXPECTED = json.loads((EXAMPLES / "expected_chi.json").read_text())
NAMES = sorted(EXPECTED)

FAST_GA = dict(population_size=30, generations=150, seed=7)


def ga_cfg(**kw):
    return GAConfig(**{**FAST_GA, **kw})


def ma_cfg(**kw):
    return MAConfig(**{**FAST_GA, **kw})


SOLVERS = {
    "backtracking": lambda g, t=5: backtracking.solve(g, None, t),
    "ga": lambda g, t=5: genetic_algorithm.solve(g, ga_cfg(), t),
    "ma": lambda g, t=5: memetic_algorithm.solve(g, ma_cfg(), t),
}


def example(name):
    return load_graph(str(EXAMPLES / f"{name}.txt"))


def mycielski(steps):
    """Triangle-free graph whose chromatic number is steps + 2.
    steps=4 gives the 47-vertex graph (myciel5 in DIMACS, chi = 6)."""
    n, edges = 2, [(0, 1)]
    for _ in range(steps):
        new = list(edges)
        for u, v in edges:
            new += [(u, n + v), (v, n + u)]
        w = 2 * n
        new += [(n + i, w) for i in range(n)]
        edges, n = new, w + 1
    return Graph(n, edges)


def check_result_contract(graph, r, algorithm):
    """What every SolverResult must look like, whatever the solver."""
    assert r.algorithm == algorithm
    assert r.status in ("solved", "timeout")
    assert r.runtime_sec >= 0
    assert isinstance(r.stats, dict)
    if r.colouring is None:
        assert r.num_colours == 0
        assert r.is_valid is False
    else:
        assert len(r.colouring) == graph.n
        # is_valid / num_colours must agree with the shared validator
        assert r.is_valid == is_valid(graph, r.colouring)
        assert r.num_colours == num_colours_used(r.colouring)


# ---------------------------------------------------------------------------
# 1. every solver x every example
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("algo", sorted(SOLVERS))
def test_every_solver_on_every_example_is_valid(algo, name):
    g = example(name)
    r = SOLVERS[algo](g)
    check_result_contract(g, r, algo)
    assert r.colouring is not None
    assert r.is_valid and count_conflicts(g, r.colouring) == 0


@pytest.mark.parametrize("name", NAMES)
def test_backtracking_equals_known_chromatic_number(name):
    r = backtracking.solve(example(name), None, 5)
    assert r.status == "solved"
    assert r.num_colours == EXPECTED[name]
    assert r.stats["proved_optimal"] is True


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("algo", ["ga", "ma"])
def test_ga_ma_never_beat_the_chromatic_number(algo, name):
    r = SOLVERS[algo](example(name))
    assert r.num_colours >= EXPECTED[name]


# ---------------------------------------------------------------------------
# 2. solvers must not modify the input graph
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("algo", sorted(SOLVERS))
def test_solver_does_not_modify_graph(algo):
    g = example("petersen")
    before = (g.n, list(g.edges), [list(a) for a in g.adj], list(g.names))
    SOLVERS[algo](g)
    assert (g.n, list(g.edges), [list(a) for a in g.adj], list(g.names)) == before


# ---------------------------------------------------------------------------
# 3. time limits and timeouts
# ---------------------------------------------------------------------------
def test_backtracking_timeout_gives_lower_bound_not_colouring():
    g = mycielski(4)                     # 47 vertices, chi = 6
    r = backtracking.solve(g, None, 0.5)
    check_result_contract(g, r, "backtracking")
    assert r.status == "timeout"
    assert r.colouring is None and r.num_colours == 0
    assert r.stats["proved_optimal"] is False
    assert 1 <= r.stats["lower_bound"] <= 6   # never claims more than chi


@pytest.mark.parametrize("algo", sorted(SOLVERS))
def test_time_limit_is_respected(algo):
    g = mycielski(4)
    limit = 1.0
    t0 = time.time()
    r = SOLVERS[algo](g, limit)
    elapsed = time.time() - t0
    check_result_contract(g, r, algo)
    assert elapsed < limit + 1.0          # small slack for one generation/check


@pytest.mark.parametrize("algo", ["ga", "ma"])
def test_ga_ma_on_mycielski_return_valid_upper_bound(algo):
    g = mycielski(4)
    r = SOLVERS[algo](g, 3)
    assert r.colouring is not None and r.is_valid
    assert r.num_colours >= 6


# ---------------------------------------------------------------------------
# 4. reproducibility (same seed, same result)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("algo", ["ga", "ma"])
def test_same_seed_same_result(algo):
    g = example("petersen")
    a, b = SOLVERS[algo](g), SOLVERS[algo](g)
    assert a.colouring == b.colouring
    assert a.history == b.history


def test_ma_with_zero_local_search_matches_ga():
    g = example("petersen")
    a = genetic_algorithm.solve(g, ga_cfg(seed=3), 5)
    b = memetic_algorithm.solve(g, ma_cfg(seed=3, local_search_rate=0.0), 5)
    assert a.colouring == b.colouring
    assert a.history == b.history


# ---------------------------------------------------------------------------
# 5. history format used by the plots (GA / MA only)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("algo", ["ga", "ma"])
def test_history_has_plot_fields(algo):
    r = SOLVERS[algo](example("odd_cycle"))
    assert r.history, "GA/MA must record per-generation history"
    for h in r.history:
        assert {"gen", "k", "best_conflicts", "avg_conflicts"} <= set(h)
        assert h["best_conflicts"] <= h["avg_conflicts"] + 1e-9


def test_backtracking_has_no_history():
    r = backtracking.solve(example("triangle"), None, 5)
    assert not r.history


# ---------------------------------------------------------------------------
# 6. both input formats lead to the same answer
# ---------------------------------------------------------------------------
def test_edge_list_and_dimacs_agree():
    text = "A B\nB C\nC D\nD E\nE A\n"
    dimacs = "c 5-cycle\np edge 5 5\ne 1 2\ne 2 3\ne 3 4\ne 4 5\ne 5 1\n"
    g1, g2 = parse_edge_list(text), parse_dimacs(dimacs)
    assert g1.n == g2.n and len(g1.edges) == len(g2.edges)
    r1 = backtracking.solve(g1, None, 5)
    r2 = backtracking.solve(g2, None, 5)
    assert r1.num_colours == r2.num_colours == 3
