"""Tests for the GA (owner: M3)."""
import itertools
import json
import os
import random

import pytest

from src.core import Graph, GAConfig, count_conflicts, is_valid, load_graph
from src.algorithms import ga_operators as ops
from src.algorithms.genetic_algorithm import run_ga, solve

EXAMPLES = os.path.join(os.path.dirname(__file__), "..", "data", "examples")
with open(os.path.join(EXAMPLES, "expected_chi.json")) as f:
    CHI = json.load(f)


def example(name):
    return load_graph(os.path.join(EXAMPLES, name + ".txt"))


def random_graph(n, p, seed):
    r = random.Random(seed)
    return Graph(n, [(i, j) for i in range(n) for j in range(i + 1, n)
                     if r.random() < p])


# ---- operators ---------------------------------------------------------
def test_init_population_shape_and_range():
    rng = random.Random(1)
    pop = ops.init_population(example("petersen"), 3, 20, rng)
    assert len(pop) == 20
    assert all(len(ind) == 10 and all(0 <= c < 3 for c in ind) for ind in pop)


def test_fitness_is_conflict_count():
    g = example("triangle")
    assert ops.fitness(g, [0, 0, 0]) == 3
    assert ops.fitness(g, [0, 1, 2]) == 0


@pytest.mark.parametrize("method", ["tournament", "roulette"])
def test_selection_returns_a_member_and_prefers_good(method):
    rng = random.Random(0)
    pop = [[0], [1], [2], [3]]
    fits = [10, 10, 10, 0]
    picks = [ops.select_parent(pop, fits, method, rng)[0] for _ in range(400)]
    assert set(picks) <= {0, 1, 2, 3}
    assert picks.count(3) > 100            # the best is picked most often


def test_roulette_works_when_all_fitness_equal():
    rng = random.Random(0)
    assert ops.roulette_select([[0], [1]], [5, 5], rng) in ([0], [1])


@pytest.mark.parametrize("method", ["one_point", "uniform"])
def test_crossover_genes_come_from_parents_and_inputs_unchanged(method):
    rng = random.Random(3)
    p1, p2 = [0] * 10, [1] * 10
    c1, c2 = ops.crossover(p1, p2, method, rng)
    assert p1 == [0] * 10 and p2 == [1] * 10
    assert len(c1) == len(c2) == 10
    for a, b in zip(c1, c2):               # the two children are complementary
        assert {a, b} == {0, 1}


def test_one_point_has_exactly_one_switch():
    rng = random.Random(5)
    for _ in range(30):
        c1, _ = ops.one_point_crossover([0] * 8, [1] * 8, rng)
        switches = sum(1 for a, b in zip(c1, c1[1:]) if a != b)
        assert switches == 1


def test_crossover_single_gene():
    rng = random.Random(0)
    assert ops.one_point_crossover([1], [2], rng) == ([1], [2])


@pytest.mark.parametrize("method", ["random", "conflict_directed"])
def test_mutation_keeps_range_and_does_not_modify_input(method):
    g = example("k5")
    rng = random.Random(2)
    ind = [0] * 5
    out = ops.mutate(g, ind, 5, 1.0, method, rng)
    assert ind == [0] * 5
    assert len(out) == 5 and all(0 <= c < 5 for c in out)


def test_random_mutation_rate_zero_changes_nothing():
    rng = random.Random(0)
    assert ops.random_mutation([0, 1, 2], 3, 0.0, rng) == [0, 1, 2]


def test_conflict_directed_only_touches_conflicting_vertices():
    g = Graph(4, [(0, 1)])                 # vertices 2, 3 are isolated
    rng = random.Random(0)
    ind = [0, 0, 1, 2]
    for _ in range(50):
        out = ops.conflict_directed_mutation(g, ind, 3, 1.0, rng)
        assert out[2:] == [1, 2]


def test_conflict_directed_leaves_valid_individual_alone():
    g = example("triangle")
    assert ops.conflict_directed_mutation(g, [0, 1, 2], 3, 1.0,
                                          random.Random(0)) == [0, 1, 2]


def test_conflict_directed_recolours_to_fewest_clashes():
    g = Graph(3, [(0, 1), (0, 2)])
    rng = random.Random(0)
    # vertex 0 clashes with 1; neighbours use colours 0 and 1 -> best is 2
    assert ops.best_colour_for(g, [0, 0, 1], 0, 3, rng) == 2


def test_generational_survivors_keep_elite():
    parents, pf = [[0], [1], [2]], [0, 5, 9]
    children, cf = [[7], [8], [9]], [3, 4, 6]
    pop, fit = ops.select_survivors(parents, pf, children, cf,
                                    "generational", 1, 3)
    assert pop[0] == [0] and fit[0] == 0   # elite survived
    assert len(pop) == 3 and fit == [0, 3, 4]


def test_mu_plus_lambda_keeps_best_of_both():
    parents, pf = [[0], [1]], [0, 9]
    children, cf = [[7], [8]], [3, 4]
    pop, fit = ops.select_survivors(parents, pf, children, cf,
                                    "mu_plus_lambda", 0, 2)
    assert fit == [0, 3]


def test_unknown_options_rejected():
    rng = random.Random(0)
    with pytest.raises(ValueError):
        ops.select_parent([[0]], [0], "nope", rng)
    with pytest.raises(ValueError):
        ops.crossover([0], [0], "nope", rng)
    with pytest.raises(ValueError):
        ops.mutate(example("triangle"), [0, 0, 0], 3, 0.1, "nope", rng)
    with pytest.raises(ValueError):
        ops.select_survivors([[0]], [0], [[0]], [0], "nope", 0, 1)


# ---- GA loop -----------------------------------------------------------
def test_run_ga_reaches_zero_with_true_chi():
    g = example("petersen")
    cfg = GAConfig(seed=1)
    rng = random.Random(cfg.seed)
    ind, fit, timed_out = run_ga(g, CHI["petersen"], cfg, rng)
    assert fit == 0 and not timed_out and is_valid(g, ind)


@pytest.mark.parametrize("name", ["triangle", "k5", "odd_cycle", "petersen"])
def test_run_ga_never_claims_success_below_chi(name):
    g = example(name)
    cfg = GAConfig(seed=2, generations=60)
    ind, fit, _ = run_ga(g, CHI[name] - 1, cfg, random.Random(2))
    assert fit > 0
    assert count_conflicts(g, ind) == fit


@pytest.mark.parametrize("name", sorted(CHI))
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_solve_valid_and_not_below_chi(name, seed):
    g = example(name)
    r = solve(g, GAConfig(seed=seed), time_limit=20)
    assert r.algorithm == "ga"
    assert r.is_valid                      # decided by the validator
    assert r.num_colours >= CHI[name]      # can never beat the true optimum
    assert r.stats["k_best"] is not None


@pytest.mark.parametrize("name", ["triangle", "k5", "even_cycle", "petersen"])
def test_solve_finds_optimum_on_small_graphs(name):
    g = example(name)
    for seed in (1, 2, 3):
        assert solve(g, GAConfig(seed=seed), time_limit=20).num_colours == CHI[name]


def test_same_seed_same_result():
    g = random_graph(25, 0.3, 7)
    a = solve(g, GAConfig(seed=5, generations=80), time_limit=20)
    b = solve(g, GAConfig(seed=5, generations=80), time_limit=20)
    assert a.colouring == b.colouring
    assert a.history == b.history
    assert a.stats["evaluations"] == b.stats["evaluations"]


def test_history_format_and_convergence():
    g = random_graph(30, 0.3, 4)
    r = solve(g, GAConfig(seed=1), time_limit=20)
    assert r.history
    first = r.history[0]
    assert {"gen", "k", "best_conflicts", "avg_conflicts"} <= set(first)
    k0 = r.history[0]["k"]
    run0 = [h for h in r.history if h["k"] == k0]
    assert run0[-1]["best_conflicts"] <= run0[0]["best_conflicts"]
    assert r.stats["generations"] >= 0 and r.stats["evaluations"] > 0


def test_every_option_combination_runs_and_is_valid():
    g = random_graph(15, 0.3, 1)
    for sel, cx, mu, sv in itertools.product(
            ["tournament", "roulette"], ["one_point", "uniform"],
            ["random", "conflict_directed"],
            ["generational", "mu_plus_lambda"]):
        cfg = GAConfig(selection=sel, crossover=cx, mutation=mu,
                       survivors=sv, generations=100, seed=1)
        r = solve(g, cfg, time_limit=20)
        assert r.is_valid, (sel, cx, mu, sv)


def test_time_limit_is_respected():
    g = random_graph(60, 0.5, 3)
    r = solve(g, GAConfig(generations=100000, population_size=200), time_limit=0.3)
    assert r.runtime_sec < 2.0
    assert r.status in ("solved", "timeout")
    if r.colouring is not None:
        assert r.is_valid


def test_zero_time_limit_returns_without_crashing():
    r = solve(random_graph(20, 0.4, 1), GAConfig(), time_limit=0)
    assert r.status == "timeout"
    assert not r.is_valid or r.colouring is not None


def test_input_graph_not_modified():
    g = example("petersen")
    before = (g.n, list(g.edges), [list(a) for a in g.adj])
    solve(g, GAConfig(seed=1), time_limit=10)
    assert (g.n, list(g.edges), [list(a) for a in g.adj]) == before


def test_empty_and_isolated_graphs():
    assert solve(Graph(0), GAConfig(), time_limit=5).status == "solved"
    r = solve(example("empty_graph"), GAConfig(), time_limit=5)
    assert r.is_valid and r.num_colours == 1
    r = solve(example("single_vertex"), GAConfig(), time_limit=5)
    assert r.is_valid and r.num_colours == 1


def test_improve_hook_is_called():
    calls = []

    def improve(ind, k):
        calls.append(k)
        assert 1 <= k <= 4
        return ind

    solve(example("petersen"), GAConfig(seed=1, generations=5), time_limit=10,
          improve=improve)
    assert calls
