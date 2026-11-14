"""Tests for the local search and the MA (owner: M4)."""
import json
import os
import random

import pytest

from src.core import (Graph, GAConfig, MAConfig, count_conflicts, is_valid,
                      load_graph)
from src.algorithms.local_search import min_conflicts_repair
from src.algorithms import genetic_algorithm as ga
from src.algorithms import memetic_algorithm as ma

EXAMPLES = os.path.join(os.path.dirname(__file__), "..", "data", "examples")
with open(os.path.join(EXAMPLES, "expected_chi.json")) as f:
    CHI = json.load(f)


def example(name):
    return load_graph(os.path.join(EXAMPLES, name + ".txt"))


def random_graph(n, p, seed):
    r = random.Random(seed)
    return Graph(n, [(i, j) for i in range(n) for j in range(i + 1, n)
                     if r.random() < p])


# ---- local search (standalone) -------------------------------------------
@pytest.mark.parametrize("seed", range(20))
def test_local_search_never_increases_conflicts(seed):
    g = random_graph(30, 0.2, seed)
    rng = random.Random(seed)
    k = g.max_degree() // 2 + 2
    col = [rng.randrange(k) for _ in range(g.n)]
    new, info = min_conflicts_repair(g, col, k, 100, rng)
    assert count_conflicts(g, new) <= count_conflicts(g, col)
    # the bookkeeping inside the search agrees with the validator
    assert info["conflicts_before"] == count_conflicts(g, col)
    assert info["conflicts_after"] == count_conflicts(g, new)


def test_local_search_does_not_modify_input_and_stays_in_palette():
    g = example("petersen")
    rng = random.Random(1)
    col = [0] * g.n
    copy = list(col)
    new, _ = min_conflicts_repair(g, col, 3, 50, rng)
    assert col == copy
    assert all(0 <= c < 3 for c in new) and len(new) == g.n


def test_local_search_zero_steps_is_a_noop():
    g = example("triangle")
    new, info = min_conflicts_repair(g, [0, 0, 0], 3, 0, random.Random(0))
    assert new == [0, 0, 0] and info["steps"] == 0 and info["moves"] == 0


def test_local_search_leaves_a_valid_colouring_alone():
    g = example("triangle")
    new, info = min_conflicts_repair(g, [0, 1, 2], 3, 50, random.Random(0))
    assert new == [0, 1, 2] and info["steps"] == 0


def test_local_search_with_one_colour_cannot_move():
    g = example("triangle")
    new, info = min_conflicts_repair(g, [0, 0, 0], 1, 50, random.Random(0))
    assert new == [0, 0, 0] and info["moves"] == 0


def test_local_search_repairs_an_easy_case():
    g = example("even_cycle")               # 2-colourable
    new, info = min_conflicts_repair(g, [0] * g.n, 3, 200, random.Random(2))
    assert is_valid(g, new)
    assert info["conflicts_after"] == 0


def test_local_search_is_reproducible():
    g = random_graph(25, 0.2, 3)
    col = [random.Random(9).randrange(4) for _ in range(g.n)]
    a, _ = min_conflicts_repair(g, col, 4, 80, random.Random(5))
    b, _ = min_conflicts_repair(g, col, 4, 80, random.Random(5))
    assert a == b


# ---- memetic algorithm ---------------------------------------------------
@pytest.mark.parametrize("name", sorted(CHI))
def test_ma_finds_the_chromatic_number_on_examples(name):
    g = example(name)
    res = ma.solve(g, MAConfig(seed=1, population_size=40, generations=200))
    assert res.algorithm == "ma"
    assert res.is_valid
    assert res.num_colours == CHI[name]


def test_ma_with_rate_zero_equals_plain_ga():
    g = random_graph(20, 0.25, 4)
    common = dict(seed=5, population_size=30, generations=100)
    plain = ga.solve(g, GAConfig(**common))
    memetic = ma.solve(g, MAConfig(local_search_rate=0.0, **common))
    assert memetic.colouring == plain.colouring
    assert memetic.history == plain.history
    assert memetic.stats["ls_calls"] == 0


def test_ma_is_reproducible_and_history_has_ga_format():
    g = random_graph(20, 0.25, 6)
    cfg = MAConfig(seed=7, population_size=30, generations=60)
    a, b = ma.solve(g, cfg), ma.solve(g, cfg)
    assert a.colouring == b.colouring and a.history == b.history
    assert a.history and {"gen", "best_conflicts", "avg_conflicts"} <= set(a.history[0])


def test_ma_reports_local_search_counts():
    g = random_graph(20, 0.3, 8)
    res = ma.solve(g, MAConfig(seed=2, population_size=20, generations=30,
                               local_search_rate=1.0, local_search_steps=10))
    assert res.stats["ls_calls"] > 0
    assert res.stats["ls_steps"] >= res.stats["ls_moves"] >= 0
    assert res.stats["ls_conflicts_removed"] >= 0


def test_ma_does_not_modify_the_graph():
    g = example("petersen")
    edges, adj = list(g.edges), [list(a) for a in g.adj]
    ma.solve(g, MAConfig(seed=1, population_size=20, generations=20))
    assert g.edges == edges and g.adj == adj


def test_ma_respects_time_limit():
    g = random_graph(150, 0.5, 1)
    res = ma.solve(g, MAConfig(seed=1, population_size=60, generations=5000),
                   time_limit=0.5)
    assert res.runtime_sec < 5.0
    assert res.status in ("solved", "timeout")


def test_ma_accepts_default_config_and_empty_graph():
    assert ma.solve(Graph(0)).is_valid
    assert ma.solve(example("triangle")).is_valid


def test_ma_accepts_a_plain_ga_config():
    res = ma.solve(example("triangle"), GAConfig(seed=1, population_size=20,
                                                 generations=50))
    assert res.is_valid and res.algorithm == "ma"