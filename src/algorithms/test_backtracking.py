"""Tests for backtracking (owner: M2)."""
import itertools
import json
import os
import random

import pytest

from src.core import Graph, load_graph, is_valid, count_conflicts
from src.algorithms.backtracking import solve, constrained_order

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, "data", "examples")
with open(os.path.join(EXAMPLES, "expected_chi.json")) as f:
    EXPECTED = json.load(f)

SWITCHES = [(False, False), (True, False), (False, True), (True, True)]


def random_graph(n, p, seed):
    r = random.Random(seed)
    return Graph(n, [(i, j) for i in range(n) for j in range(i + 1, n)
                     if r.random() < p])


def brute_force_chi(g):
    for k in range(1, g.n + 1):
        for col in itertools.product(range(k), repeat=g.n):
            if count_conflicts(g, col) == 0:
                return k
    return 0


@pytest.mark.parametrize("name", sorted(EXPECTED))
@pytest.mark.parametrize("ordering,symmetry", SWITCHES)
def test_known_chromatic_numbers(name, ordering, symmetry):
    g = load_graph(os.path.join(EXAMPLES, name + ".txt"))
    r = solve(g, use_ordering=ordering, use_symmetry=symmetry)
    assert r.algorithm == "backtracking"
    assert r.status == "solved"
    assert r.is_valid
    assert r.num_colours == EXPECTED[name]
    assert r.stats["proved_optimal"] is True


def test_empty_graph_zero_vertices():
    r = solve(Graph(0))
    assert r.status == "solved" and r.colouring == []
    assert r.is_valid and r.num_colours == 0


def test_matches_brute_force_on_random_small_graphs():
    for seed in range(25):
        g = random_graph(6, 0.45, seed)
        r = solve(g)
        assert r.is_valid
        assert r.num_colours == brute_force_chi(g), f"seed {seed}"


def test_pruned_and_plain_agree():
    for seed in range(10):
        g = random_graph(12, 0.35, seed)
        results = [solve(g, use_ordering=o, use_symmetry=s)
                   for o, s in SWITCHES]
        assert len({r.num_colours for r in results}) == 1


def test_pruning_reduces_nodes():
    g = random_graph(25, 0.3, 2)
    plain = solve(g, use_ordering=False, use_symmetry=False)
    pruned = solve(g)
    assert pruned.stats["nodes"] < plain.stats["nodes"]


def test_stats_present():
    r = solve(load_graph(os.path.join(EXAMPLES, "petersen.txt")))
    assert r.stats["nodes"] > 0
    assert r.stats["backtracks"] >= 0
    assert r.stats["k_reached"] == 3
    assert r.runtime_sec >= 0


def test_timeout_zero_returns_no_colouring():
    g = random_graph(30, 0.3, 1)
    r = solve(g, time_limit=0)
    assert r.status == "timeout"
    assert r.colouring is None and not r.is_valid
    assert r.stats["proved_optimal"] is False


def test_lower_bound_when_solved_equals_chi():
    for name, chi in EXPECTED.items():
        g = load_graph(os.path.join(EXAMPLES, name + ".txt"))
        assert solve(g).stats["lower_bound"] == chi


def test_lower_bound_on_timeout_is_k_reached_and_sound():
    g = random_graph(80, 0.5, 7)
    r = solve(g, time_limit=0.2)
    if r.status == "timeout":
        assert r.stats["lower_bound"] == r.stats["k_reached"] >= 1
    # soundness: a timed-out bound never exceeds the true chromatic number
    small = random_graph(8, 0.5, 3)
    chi = solve(small).num_colours
    assert solve(small, time_limit=0).stats["lower_bound"] <= chi


def test_timeout_is_respected_on_hard_graph():
    g = random_graph(80, 0.5, 7)
    r = solve(g, time_limit=0.2)
    assert r.runtime_sec < 3.0
    if r.status == "timeout":
        assert r.colouring is None and not r.is_valid
    else:
        assert r.is_valid


def test_negative_time_limit_rejected():
    with pytest.raises(ValueError):
        solve(Graph(2, [(0, 1)]), time_limit=-1)


def test_does_not_modify_graph():
    g = random_graph(10, 0.4, 3)
    adj_before = [list(a) for a in g.adj]
    edges_before = list(g.edges)
    solve(g)
    assert g.adj == adj_before and g.edges == edges_before


def test_config_is_ignored():
    from src.core import GAConfig
    g = Graph(3, [(0, 1), (1, 2), (2, 0)])
    assert solve(g, GAConfig()).num_colours == 3


def test_large_path_no_recursion_error():
    n = 3000
    g = Graph(n, [(i, i + 1) for i in range(n - 1)])
    r = solve(g)
    assert r.status == "solved" and r.is_valid and r.num_colours == 2


def test_constrained_order_is_a_permutation():
    g = random_graph(15, 0.3, 5)
    assert sorted(constrained_order(g)) == list(range(15))
