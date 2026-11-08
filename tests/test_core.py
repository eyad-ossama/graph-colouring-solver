"""Tests for the shared core (owner: M1)."""
import itertools
import json
import os

import pytest

from src.core import (Graph, count_conflicts, is_valid, conflicting_vertices,
                      num_colours_used, SolverResult, GAConfig, MAConfig,
                      make_result, parse_edge_list, parse_dimacs, load_graph,
                      GraphParseError)
from src.core import dummy_solver

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, "data", "examples")


def triangle():
    return Graph(3, [(0, 1), (1, 2), (2, 0)])


def brute_force_chi(g):
    """Smallest k with a proper k-colouring (only for tiny graphs)."""
    if g.n == 0:
        return 0
    for k in range(1, g.n + 1):
        for col in itertools.product(range(k), repeat=g.n):
            if count_conflicts(g, col) == 0:
                return k
    raise AssertionError("unreachable")


# ---------------- Graph ----------------
class TestGraph:
    def test_basic(self):
        g = triangle()
        assert g.n == 3 and g.num_edges == 3
        assert g.neighbors(0) == [1, 2]
        assert g.degree(1) == 2 and g.max_degree() == 2
        assert g.has_edge(0, 2) and g.has_edge(2, 0)
        assert g.edges == [(0, 1), (0, 2), (1, 2)]

    def test_duplicates_and_reversed_ignored(self):
        g = Graph(3, [(0, 1), (1, 0), (0, 1)])
        assert g.edges == [(0, 1)]

    def test_self_loop_rejected(self):
        with pytest.raises(ValueError):
            Graph(3, [(1, 1)])

    def test_out_of_range_rejected(self):
        with pytest.raises(ValueError):
            Graph(3, [(0, 3)])
        with pytest.raises(ValueError):
            Graph(3, [(-1, 2)])

    def test_isolated_vertices_and_empty(self):
        g = Graph(4, [(0, 1)])
        assert g.neighbors(3) == [] and g.degree(3) == 0
        e = Graph(0)
        assert e.n == 0 and e.max_degree() == 0 and e.edges == []

    def test_names(self):
        g = Graph(2, [(0, 1)], names=["A", "B"])
        assert g.names == ["A", "B"] and g.index_of("B") == 1
        with pytest.raises(ValueError):
            Graph(2, names=["A"])
        with pytest.raises(ValueError):
            Graph(2, names=["A", "A"])

    def test_negative_n(self):
        with pytest.raises(ValueError):
            Graph(-1)


# ---------------- Validator ----------------
class TestValidator:
    def test_valid_colouring(self):
        g = triangle()
        assert count_conflicts(g, [0, 1, 2]) == 0
        assert is_valid(g, [0, 1, 2])
        assert conflicting_vertices(g, [0, 1, 2]) == []

    def test_one_conflict(self):
        g = triangle()
        assert count_conflicts(g, [0, 0, 1]) == 1
        assert not is_valid(g, [0, 0, 1])
        assert conflicting_vertices(g, [0, 0, 1]) == [0, 1]

    def test_all_same_colour(self):
        g = triangle()
        assert count_conflicts(g, [5, 5, 5]) == 3
        assert conflicting_vertices(g, [5, 5, 5]) == [0, 1, 2]

    def test_colour_names_do_not_matter(self):
        g = triangle()
        assert is_valid(g, [7, 3, 9])

    def test_invalid_inputs_never_valid(self):
        g = triangle()
        assert not is_valid(g, None)
        assert not is_valid(g, [0, 1])            # too short
        assert not is_valid(g, [0, 1, 2, 3])      # too long
        assert not is_valid(g, [0, 1, -1])        # negative colour
        assert not is_valid(g, [0, 1, 2.0])       # not an int
        assert not is_valid(g, [0, 1, True])      # bool is not a colour

    def test_wrong_length_raises_in_counters(self):
        with pytest.raises(ValueError):
            count_conflicts(triangle(), [0, 1])
        with pytest.raises(ValueError):
            conflicting_vertices(triangle(), [0, 1])

    def test_edgeless_and_empty_graphs(self):
        assert is_valid(Graph(3), [0, 0, 0])      # 1 colour is fine without edges
        assert is_valid(Graph(0), [])
        assert num_colours_used([0, 0, 0]) == 1
        assert num_colours_used([]) == 0

    def test_bipartite_two_colours_even_cycle(self):
        c4 = Graph(4, [(0, 1), (1, 2), (2, 3), (3, 0)])
        assert is_valid(c4, [0, 1, 0, 1])
        assert not is_valid(c4, [0, 1, 1, 0])

    def test_odd_cycle_needs_three(self):
        c5 = Graph(5, [(0, 1), (1, 2), (2, 3), (3, 4), (4, 0)])
        assert not is_valid(c5, [0, 1, 0, 1, 0])  # last edge (4,0) clashes
        assert is_valid(c5, [0, 1, 0, 1, 2])

    def test_k5_needs_five(self):
        k5 = Graph(5, itertools.combinations(range(5), 2))
        assert is_valid(k5, [0, 1, 2, 3, 4])
        assert not is_valid(k5, [0, 1, 2, 3, 3])


# ---------------- Edge-list parser ----------------
class TestEdgeList:
    def test_simple(self):
        g = parse_edge_list("A B\nB C\nC A\n")
        assert g.n == 3 and g.num_edges == 3 and g.names == ["A", "B", "C"]

    def test_comments_blank_lines_commas(self):
        g = parse_edge_list("# hi\n\nA, B   # trailing\nB,C\n")
        assert g.names == ["A", "B", "C"] and g.edges == [(0, 1), (1, 2)]

    def test_duplicates_ignored(self):
        g = parse_edge_list("A B\nB A\nA B")
        assert g.num_edges == 1

    def test_self_loop_error_mentions_line(self):
        with pytest.raises(GraphParseError, match="line 2"):
            parse_edge_list("A B\nC C")

    def test_bad_line(self):
        with pytest.raises(GraphParseError, match="line 1"):
            parse_edge_list("A B C")
        with pytest.raises(GraphParseError):
            parse_edge_list("A")

    def test_n_declares_isolated_vertices(self):
        g = parse_edge_list("n=5\n0 1")
        assert g.n == 5 and g.degree(4) == 0 and g.names == ["0", "1", "2", "3", "4"]

    def test_n_zero_and_empty_text(self):
        assert parse_edge_list("n=0").n == 0
        assert parse_edge_list("").n == 0

    def test_vertices_line_declares_order_and_isolated(self):
        g = parse_edge_list("vertices: D C B A\nA B")
        assert g.names == ["D", "C", "B", "A"]
        assert g.degree(g.index_of("C")) == 0

    def test_undeclared_vertex_errors_when_declared(self):
        with pytest.raises(GraphParseError, match="not declared"):
            parse_edge_list("n=3\n0 7")
        with pytest.raises(GraphParseError, match="not declared"):
            parse_edge_list("vertices: A B\nA Z")

    def test_declaration_errors(self):
        with pytest.raises(GraphParseError):
            parse_edge_list("n=3\nvertices: A B")
        with pytest.raises(GraphParseError):
            parse_edge_list("n=3\nn=4")
        with pytest.raises(GraphParseError):
            parse_edge_list("n=abc")
        with pytest.raises(GraphParseError):
            parse_edge_list("n=-2")
        with pytest.raises(GraphParseError):
            parse_edge_list("vertices: A A")

    def test_disconnected(self):
        g = parse_edge_list("A B\nC D")
        assert g.n == 4 and g.num_edges == 2


# ---------------- DIMACS parser ----------------
class TestDimacs:
    def test_basic(self):
        g = parse_dimacs("c demo\np edge 4 3\ne 1 2\ne 2 3\ne 3 1\n")
        assert g.n == 4 and g.num_edges == 3 and g.degree(3) == 0
        assert g.names == ["1", "2", "3", "4"]

    def test_duplicates_and_extra_lines_ignored(self):
        g = parse_dimacs("p col 3 4\nn 1 5\ne 1 2\ne 2 1\ne 2 3\n")
        assert g.edges == [(0, 1), (1, 2)]

    def test_errors(self):
        with pytest.raises(GraphParseError, match="no 'p"):
            parse_dimacs("c nothing here")
        with pytest.raises(GraphParseError, match="before"):
            parse_dimacs("e 1 2\np edge 2 1")
        with pytest.raises(GraphParseError, match="outside"):
            parse_dimacs("p edge 2 1\ne 1 3")
        with pytest.raises(GraphParseError, match="self-loop"):
            parse_dimacs("p edge 2 1\ne 2 2")
        with pytest.raises(GraphParseError):
            parse_dimacs("p edge x 1")


# ---------------- Example graphs ----------------
class TestExamples:
    with open(os.path.join(EXAMPLES, "expected_chi.json")) as _f:
        EXPECTED = json.load(_f)

    @pytest.mark.parametrize("name", sorted(EXPECTED))
    def test_chromatic_number_matches_brute_force(self, name):
        g = load_graph(os.path.join(EXAMPLES, name + ".txt"))
        assert brute_force_chi(g) == self.EXPECTED[name]

    def test_every_example_file_is_listed(self):
        files = {f[:-4] for f in os.listdir(EXAMPLES) if f.endswith(".txt")}
        assert files == set(self.EXPECTED)

    def test_known_shapes(self):
        load = lambda n: load_graph(os.path.join(EXAMPLES, n + ".txt"))
        p = load("petersen")
        assert p.n == 10 and p.num_edges == 15 and all(p.degree(v) == 3 for v in range(10))
        assert load("k5").num_edges == 10
        assert load("bipartite").num_edges == 9
        d = load("disconnected")
        assert d.n == 6 and d.num_edges == 4 and d.degree(d.index_of("F")) == 0

    def test_load_graph_dimacs_by_extension(self, tmp_path):
        f = tmp_path / "t.col"
        f.write_text("p edge 3 3\ne 1 2\ne 2 3\ne 1 3\n")
        assert load_graph(str(f)).num_edges == 3


# ---------------- Result / configs ----------------
class TestResultAndConfigs:
    def test_make_result_fills_validity_and_colours(self):
        g = triangle()
        r = make_result(g, "ga", "solved", [0, 1, 2], 0.5, stats={"generations": 3})
        assert isinstance(r, SolverResult)
        assert r.is_valid and r.num_colours == 3 and r.runtime_sec == 0.5
        assert r.stats == {"generations": 3} and r.history == []

    def test_make_result_catches_a_lying_solver(self):
        g = triangle()
        r = make_result(g, "ga", "solved", [0, 0, 1], 0.1)   # solver claims "solved"
        assert r.is_valid is False                            # validator disagrees

    def test_make_result_none_colouring(self):
        r = make_result(triangle(), "backtracking", "timeout", None, 1.0)
        assert r.colouring is None and r.num_colours == 0 and not r.is_valid

    def test_make_result_copies_input(self):
        col = [0, 1, 2]
        r = make_result(triangle(), "ma", "solved", col, 0.0)
        col[0] = 9
        assert r.colouring == [0, 1, 2]

    def test_make_result_rejects_unknown_names(self):
        with pytest.raises(ValueError):
            make_result(triangle(), "tabu", "solved", [0, 1, 2], 0.0)
        with pytest.raises(ValueError):
            make_result(triangle(), "ga", "maybe", [0, 1, 2], 0.0)

    def test_configs_defaults_and_inheritance(self):
        ga, ma = GAConfig(), MAConfig()
        assert ga.selection == "tournament" and ga.seed == 42
        assert ma.local_search_rate == 0.2 and ma.population_size == ga.population_size
        assert isinstance(ma, GAConfig)

    def test_config_validation(self):
        with pytest.raises(ValueError):
            GAConfig(selection="bogus")
        with pytest.raises(ValueError):
            GAConfig(mutation_rate=1.5)
        with pytest.raises(ValueError):
            GAConfig(population_size=1)
        with pytest.raises(ValueError):
            GAConfig(population_size=10, elitism_count=11)
        with pytest.raises(ValueError):
            MAConfig(local_search_rate=-0.1)
        with pytest.raises(ValueError):
            MAConfig(local_search_steps=-1)
        MAConfig(local_search_rate=0.0)   # allowed: behaves like a plain GA


# ---------------- Dummy solver ----------------
class TestDummySolver:
    def test_runs_end_to_end_and_is_checked_by_validator(self):
        g = parse_edge_list("A B\nB C\nC A")
        r = dummy_solver.solve(g, GAConfig(seed=1), time_limit=1.0)
        assert r.algorithm == "dummy" and len(r.colouring) == 3
        assert r.is_valid == (count_conflicts(g, r.colouring) == 0)
        assert r.status == ("solved" if r.is_valid else "timeout")

    def test_deterministic_per_seed(self):
        g = Graph(10, [(i, (i + 1) % 10) for i in range(10)])
        a = dummy_solver.solve(g, GAConfig(seed=7)).colouring
        b = dummy_solver.solve(g, GAConfig(seed=7)).colouring
        assert a == b

    def test_does_not_modify_graph(self):
        g = triangle()
        before = (g.n, list(g.edges), [list(a) for a in g.adj])
        dummy_solver.solve(g)
        assert before == (g.n, list(g.edges), [list(a) for a in g.adj])

    def test_empty_graph(self):
        r = dummy_solver.solve(Graph(0))
        assert r.colouring == [] and r.is_valid
