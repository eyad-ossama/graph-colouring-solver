"""Tests for the GUI (owner: M5).

Three layers:
  1. controller.py  : input parsing, parameters, running, describing results
  2. graph_view.py  : drawing (matplotlib Agg, no window)
  3. panels.py/app.py: the real widget code driven through a fake tkinter
     (tests/fake_tk.py) so it runs without a display.
  + one optional test that opens a REAL Tk window when a display exists.
"""
import csv
import json
import os
import time

import matplotlib
matplotlib.use("Agg")
import pytest

from src.core import Graph, SolverResult, make_result, parse_edge_list
from src.ui import controller as ctl
from src.ui import graph_view as gv

ROOT = os.path.join(os.path.dirname(__file__), "..")
EXAMPLES = os.path.join(ROOT, "data", "examples")


def defaults(**over):
    d = {s.key: str(s.default) for s in ctl.param_specs()}
    d.update({k: str(v) for k, v in over.items()})
    return d


def example_text(name):
    with open(os.path.join(EXAMPLES, name + ".txt"), encoding="utf-8") as f:
        return f.read()


# ===========================================================================
# 1. controller: graph input
# ===========================================================================
class TestGraphInput:
    def test_edges_only(self):
        g = ctl.build_graph("", "A B\nB C\nC A\n")
        assert (g.n, g.num_edges) == (3, 3)

    def test_vertices_number_adds_isolated(self):
        g = ctl.build_graph("5", "0 1\n1 2\n")
        assert g.n == 5 and g.degree(4) == 0

    def test_vertices_names_add_isolated(self):
        g = ctl.build_graph("A B C D", "A B")
        assert g.n == 4 and g.num_edges == 1

    def test_empty_text_is_empty_graph(self):
        assert ctl.build_graph("", "").n == 0

    def test_self_loop_is_a_clear_error_with_line(self):
        with pytest.raises(ctl.InputError) as e:
            ctl.build_graph("", "A B\nC C\n")
        assert "line 2" in str(e.value)
        assert ctl.error_line_number(str(e.value)) == 2

    def test_bad_line(self):
        with pytest.raises(ctl.InputError):
            ctl.build_graph("", "A B C\n")

    def test_undeclared_vertex(self):
        with pytest.raises(ctl.InputError):
            ctl.build_graph("2", "0 5\n")

    def test_duplicate_edges_ignored(self):
        assert ctl.build_graph("", "A B\nB A\nA B\n").num_edges == 1

    def test_too_many_vertices(self):
        with pytest.raises(ctl.InputError):
            ctl.build_graph(str(ctl.MAX_VERTICES + 1), "")

    def test_all_examples_parse(self):
        for ex in ctl.list_examples():
            g = ctl.build_graph("", ctl.read_graph_file(ex.path))
            assert g.n >= 1

    def test_graph_to_text_round_trip(self):
        for name in ("petersen", "disconnected", "single_vertex", "k5"):
            g = ctl.build_graph("", example_text(name))
            g2 = ctl.build_graph("", ctl.graph_to_text(g))
            assert g2.names == g.names and g2.edges == g.edges

    def test_dimacs_file_is_shown_as_edge_list(self, tmp_path):
        p = tmp_path / "tri.col"
        p.write_text("c demo\np edge 3 3\ne 1 2\ne 2 3\ne 1 3\n")
        g = ctl.build_graph("", ctl.read_graph_file(str(p)))
        assert g.n == 3 and g.num_edges == 3

    def test_bad_file(self, tmp_path):
        p = tmp_path / "bad.col"
        p.write_text("e 1 2\n")
        with pytest.raises(ctl.InputError):
            ctl.read_graph_file(str(p))
        with pytest.raises(ctl.InputError):
            ctl.read_graph_file(str(tmp_path / "missing.txt"))

    def test_describe_graph(self):
        assert ctl.describe_graph(ctl.build_graph("3", "0 1")) == \
            "3 vertices, 1 edge (1 isolated)"
        assert ctl.describe_graph(ctl.build_graph("1", "")) == "1 vertex, 0 edges (1 isolated)"


class TestExamples:
    def test_list_has_chi_from_json(self):
        labels = {e.name: e.chi for e in ctl.list_examples()}
        with open(os.path.join(EXAMPLES, "expected_chi.json")) as f:
            expected = json.load(f)
        for name, chi in expected.items():
            assert labels[name] == chi

    def test_benchmarks_listed(self, tmp_path):
        (tmp_path / "myciel3.col").write_text("p edge 2 1\ne 1 2\n")
        items = ctl.list_examples(EXAMPLES, tmp_path)
        assert any(e.kind == "benchmark" and e.name == "myciel3" for e in items)

    def test_missing_dirs_are_fine(self, tmp_path):
        assert ctl.list_examples(tmp_path / "a", tmp_path / "b") == []


# ===========================================================================
# 1b. controller: parameters
# ===========================================================================
class TestParameters:
    def test_defaults_come_from_config_classes(self):
        from src.core import MAConfig
        cfg = ctl.make_config("ma", ctl.parse_params(defaults(), "ma"))
        assert cfg == MAConfig()

    def test_ga_config_type(self):
        from src.core import GAConfig, MAConfig
        cfg = ctl.make_config("ga", ctl.parse_params(defaults(), "ga"))
        assert type(cfg) is GAConfig and not isinstance(cfg, MAConfig)

    def test_backtracking_needs_only_time_limit(self):
        p = ctl.parse_params({"time_limit": "5", "population_size": "junk"},
                             "backtracking")
        assert p == {"time_limit": 5.0}
        assert ctl.make_config("backtracking", p) is None

    def test_hidden_ma_fields_do_not_block_ga(self):
        ctl.parse_params(defaults(local_search_rate="oops"), "ga")

    def test_all_problems_listed_together(self):
        with pytest.raises(ctl.InputError) as e:
            ctl.parse_params(defaults(population_size="x", mutation_rate="2",
                                      time_limit="0"), "ga")
        msg = str(e.value)
        assert "Population size" in msg and "Mutation rate" in msg and "Time limit" in msg

    @pytest.mark.parametrize("key,val", [
        ("population_size", "1"), ("generations", "0"), ("crossover_rate", "-0.1"),
        ("elitism_count", "-1"), ("seed", "abc"), ("time_limit", "nan"),
        ("time_limit", "inf"), ("selection", "bogus"), ("local_search_steps", "-3"),
        ("local_search_rate", "1.5"), ("generations", "2.5"), ("population_size", ""),
    ])
    def test_rejects_bad_values(self, key, val):
        with pytest.raises(ctl.InputError):
            ctl.parse_params(defaults(**{key: val}), "ma")

    def test_elitism_cannot_exceed_population(self):
        with pytest.raises(ctl.InputError):
            ctl.parse_params(defaults(population_size=10, elitism_count=11), "ga")

    def test_decimal_comma_accepted(self):
        assert ctl.parse_params(defaults(time_limit="2,5"), "backtracking")["time_limit"] == 2.5

    def test_selection_helpers(self):
        assert ctl.algorithms_for("compare") == ["backtracking", "ga", "ma"]
        with pytest.raises(ValueError):
            ctl.algorithms_for("nope")

    def test_every_spec_has_help_and_valid_default(self):
        for s in ctl.param_specs():
            assert s.help
            ctl.parse_params(defaults(), "compare")


# ===========================================================================
# 1c. controller: running and describing
# ===========================================================================
class TestRunning:
    def test_compare_runs_three_with_valid_results(self):
        g = ctl.build_graph("", example_text("petersen"))
        started, got = [], []
        recs = ctl.run_selection(
            g, "compare", ctl.parse_params(defaults(time_limit=5), "compare"),
            "petersen", 3, first_run_id=7, on_start=started.append,
            on_result=got.append)
        assert started == ["backtracking", "ga", "ma"]
        assert [r.run_id for r in recs] == [7, 8, 9] and len(got) == 3
        for r in recs:
            v = ctl.describe_result(r)
            assert v.verdict == "valid" and v.colours == 3
            assert any("known χ" in n for n in v.notes)

    def test_backtracking_proof_note(self):
        g = ctl.build_graph("", example_text("k5"))
        (r,) = ctl.run_selection(g, "backtracking", {"time_limit": 5.0})
        v = ctl.describe_result(r)
        assert any("proved by exhaustive search" in n for n in v.notes)

    def test_ga_note_is_not_a_proof(self):
        g = ctl.build_graph("", example_text("triangle"))
        (r,) = ctl.run_selection(g, "ga", ctl.parse_params(defaults(time_limit=5), "ga"))
        v = ctl.describe_result(r)
        assert any("not a proof" in n for n in v.notes)

    def test_backtracking_timeout_is_explained(self):
        # dense random graph that cannot be solved in 50 ms
        import random
        r = random.Random(1)
        n = 80
        edges = [(i, j) for i in range(n) for j in range(i + 1, n) if r.random() < 0.5]
        g = Graph(n, edges)
        (rec,) = ctl.run_selection(g, "backtracking", {"time_limit": 0.05})
        v = ctl.describe_result(rec)
        assert rec.result.status == "timeout"
        assert v.verdict == "none" and v.colouring is None
        assert any("Time limit reached" in n for n in v.notes)
        assert v.banner_kind == "warn"

    def test_unknown_algorithm(self):
        with pytest.raises(ValueError):
            ctl.get_solver("nope")

    def test_custom_solver_injection(self):
        g = ctl.build_graph("", "A B")
        called = []

        def fake(graph, config, time_limit):
            called.append(time_limit)
            return make_result(graph, "ga", "solved", [0, 1], 0.0)
        ctl.run_selection(g, "ga", ctl.parse_params(defaults(time_limit=3), "ga"),
                          solvers={"ga": fake})
        assert called == [3.0]


class TestValidatorWins:
    """The GUI must show the validator's verdict, never the solver's claim."""

    def _lying_record(self):
        g = ctl.build_graph("", "A B\nB C\nC A\n")
        liar = SolverResult(algorithm="ga", status="solved", colouring=[0, 0, 1],
                            num_colours=2, is_valid=True, runtime_sec=0.01)
        return ctl.RunRecord(1, "ga", g, "triangle", liar, 5.0)

    def test_invalid_colouring_is_reported_invalid(self):
        v = ctl.describe_result(self._lying_record())
        assert v.verdict == "invalid" and v.conflicts == 1
        assert v.banner_kind == "error" and "INVALID" in v.banner
        assert any("validator says" in n for n in v.notes)

    def test_wrong_length_colouring_is_not_drawn(self):
        rec = self._lying_record()
        rec.result.colouring = [0, 1]
        v = ctl.describe_result(rec)
        assert v.verdict == "none" and v.colouring is None

    def test_solver_claiming_invalid_but_valid(self):
        g = ctl.build_graph("", "A B")
        res = SolverResult("ma", "solved", [0, 1], 2, False, 0.0)
        v = ctl.describe_result(ctl.RunRecord(1, "ma", g, "x", res, 5.0))
        assert v.verdict == "valid"

    def test_dummy_solver_invalid_output_shown_invalid(self):
        g = ctl.build_graph("", example_text("k5"))
        for seed in range(30):             # find a seed where the mock is wrong
            (rec,) = ctl.run_selection(
                g, "dummy", {"time_limit": 1.0, "seed": seed})
            if not rec.result.is_valid:
                assert ctl.describe_result(rec).verdict == "invalid"
                return
        pytest.fail("dummy solver never produced an invalid colouring")


class TestTableAndCsv:
    def test_summary_row_and_csv(self, tmp_path):
        g = ctl.build_graph("", example_text("odd_cycle"))
        recs = ctl.run_selection(
            g, "compare", ctl.parse_params(defaults(time_limit=3), "compare"), "odd_cycle")
        assert len(ctl.summary_row(recs[0])) == len(ctl.TABLE_COLUMNS)
        path = tmp_path / "out.csv"
        ctl.export_records_csv(str(path), recs)
        rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
        assert [r["algorithm"] for r in rows] == ["backtracking", "ga", "ma"]
        assert all(r["validator"] == "valid" and r["colours_used"] == "3" for r in rows)
        assert json.loads(rows[0]["stats"])["proved_optimal"] is True
        assert "population_size" in rows[2]["parameters"]
        assert "local_search_rate" in rows[2]["parameters"]


# ===========================================================================
# 2. graph_view
# ===========================================================================
class TestGraphView:
    def test_layout(self):
        g = parse_edge_list(example_text("petersen"))
        a, b = gv.compute_layout(g), gv.compute_layout(g)
        assert a == b and len(a) == 10
        assert gv.compute_layout(Graph(0)) == []
        assert gv.compute_layout(Graph(1)) == [(0.0, 0.0)]
        assert len(gv.compute_layout(Graph(600, [(0, 1)]))) == 600   # circular

    def test_colours(self):
        assert gv.colour_for(0) == gv.PALETTE[0]
        generated = {gv.colour_for(i) for i in range(20, 60)}
        assert len(generated) == 40
        assert gv.text_colour_for("#000000") == "#FFFFFF"
        assert gv.text_colour_for("#FFFFFF") == "#000000"

    def test_draw_valid(self):
        g = parse_edge_list("A B\nB C\nC A\n")
        fig = gv.new_figure()
        ax = fig.add_subplot(111)
        info = gv.draw_graph(ax, g, [0, 1, 2])
        assert info == {"conflict_edges": 0, "colours": 3}
        fig.canvas.draw()

    def test_draw_invalid_marks_conflicts(self):
        g = parse_edge_list("A B\nB C\nC A\n")
        fig = gv.new_figure()
        info = gv.draw_graph(fig.add_subplot(111), g, [0, 0, 1])
        assert info["conflict_edges"] == 1
        fig.canvas.draw()

    @pytest.mark.parametrize("bad", [None, [0, 1], [0, 1, -1], [0, 1, "x"]])
    def test_undrawable_colourings_draw_plain_graph(self, bad):
        g = parse_edge_list("A B\nB C\nC A\n")
        fig = gv.new_figure()
        info = gv.draw_graph(fig.add_subplot(111), g, bad)
        assert info["colours"] == 0
        fig.canvas.draw()

    def test_empty_and_big_graphs(self):
        fig = gv.new_figure()
        gv.draw_graph(fig.add_subplot(111), Graph(0), None)
        n = 300
        g = Graph(n, [(i, (i * 7 + 1) % n) for i in range(n) if i != (i * 7 + 1) % n])
        gv.draw_graph(fig.add_subplot(111), g, [i % 25 for i in range(n)])
        fig.canvas.draw()

    def test_history_plot(self):
        g = parse_edge_list(example_text("petersen"))
        (rec,) = ctl.run_selection(g, "ga", ctl.parse_params(defaults(time_limit=3), "ga"))
        fig = gv.new_figure(8, 4)
        assert gv.draw_history(fig, [("GA", rec.result)]) == 1
        fig.canvas.draw()

    def test_history_without_data(self):
        fig = gv.new_figure()
        res = SolverResult("backtracking", "solved", [0], 1, True, 0.0)
        assert gv.draw_history(fig, [("BT", res)]) == 0

    def test_save_picture(self, tmp_path):
        g = parse_edge_list("A B\nB C\n")
        for ext in ("png", "svg", "pdf"):
            p = tmp_path / f"x.{ext}"
            gv.save_picture(str(p), [("one", g, [0, 1, 0]), ("two", g, None)])
            assert p.stat().st_size > 500
        with pytest.raises(ValueError):
            gv.save_picture(str(tmp_path / "e.png"), [])


# ===========================================================================
# 3. widgets through a fake tkinter
# ===========================================================================
@pytest.fixture
def gui(monkeypatch):
    from tests import fake_tk
    dialogs = {}
    fake_tk.install(monkeypatch, dialogs)
    import importlib
    app = importlib.import_module("src.ui.app")
    panels = importlib.import_module("src.ui.panels")
    root = fake_tk.FakeWidget()
    instance = app.GraphColouringApp(root)
    instance.dialogs = dialogs
    instance.panels = panels
    yield instance
    for name in ("src.ui.panels", "src.ui.app"):
        import sys
        sys.modules.pop(name, None)


def wait_done(gui, timeout=30):
    end = time.time() + timeout
    while gui.running and time.time() < end:
        gui._poll()
        time.sleep(0.02)
    gui._poll()
    assert not gui.running, "run did not finish"


def set_graph(gui, text, vertices=""):
    gui.input_panel.set_texts(vertices, text)


class TestGuiFlow:
    def test_starts_with_hint_and_all_algorithms_listed(self, gui):
        assert "Type edges" in gui.input_panel.status.cget("text")
        assert len(gui.examples) >= 9

    def test_live_check_ok_and_error(self, gui):
        set_graph(gui, "A B\nB C\n")
        gui._live_check()
        assert "3 vertices, 2 edges" in gui.input_panel.status.cget("text")
        set_graph(gui, "A B\nC C\n")
        gui._live_check()
        assert "line 2" in gui.input_panel.status.cget("text")
        assert gui.input_panel.text.tags.get("error_line")

    def test_apply_draws_preview(self, gui):
        set_graph(gui, "A B\nB C\nC A\n")
        gui.on_apply()
        assert gui.graph.n == 3 and len(gui.layout) == 3
        assert len(gui.results.cards) == 1

    def test_apply_invalid_shows_error_dialog(self, gui):
        set_graph(gui, "A A\n")
        gui.on_apply()
        assert gui.dialogs["showerror"]
        assert gui.graph is None

    def test_empty_graph_cannot_run(self, gui):
        gui.on_run()
        assert gui.dialogs["showerror"] and not gui.running

    def test_choose_example(self, gui):
        ex = next(e for e in gui.examples if e.name == "petersen")
        gui.on_example(ex)
        assert gui.graph.n == 10 and gui._graph_label == "petersen"
        gui.algo_panel.mode_var.set("backtracking")
        gui.algo_panel.vars["time_limit"].set("5")
        gui.on_run()
        assert gui.running
        wait_done(gui)
        assert len(gui.records) == 1
        view = gui._run_views[0]
        assert view.verdict == "valid" and view.colours == 3
        assert any("Matches the known" in n for n in view.notes)
        assert len(gui.results.table.rows) == 1

    def test_compare_all_three(self, gui):
        set_graph(gui, example_text("odd_cycle"))
        gui.algo_panel.mode_var.set("compare")
        gui.algo_panel.vars["time_limit"].set("5")
        gui.on_run()
        assert len(gui.results.cards) == 3
        wait_done(gui)
        assert [r.algorithm for r in gui.records] == ["backtracking", "ga", "ma"]
        assert all(v.verdict == "valid" for v in gui._run_views)
        assert len(gui.results.table.rows) == 3
        assert "Finished" in gui.run_status.cget("text")
        # ids keep growing across runs
        gui.on_run()
        wait_done(gui)
        assert [r.run_id for r in gui.records] == [1, 2, 3, 4, 5, 6]

    def test_bad_parameters_block_run_and_name_the_field(self, gui):
        set_graph(gui, "A B\n")
        gui.algo_panel.mode_var.set("ga")
        gui.algo_panel.vars["population_size"].set("abc")
        gui.on_run()
        msg = gui.dialogs["showerror"][-1][0][1]
        assert "Population size" in msg and not gui.running

    def test_elitism_too_large_blocked(self, gui):
        set_graph(gui, "A B\n")
        gui.algo_panel.mode_var.set("ga")
        gui.algo_panel.vars["population_size"].set("5")
        gui.algo_panel.vars["elitism_count"].set("9")
        gui.on_run()
        assert not gui.running and gui.dialogs["showerror"]

    def test_edited_example_forgets_known_chi(self, gui):
        ex = next(e for e in gui.examples if e.name == "triangle")
        gui.on_example(ex)
        set_graph(gui, "A B\nB C\nC A\nC D\n")      # edit
        gui.algo_panel.mode_var.set("backtracking")
        gui.on_run()
        wait_done(gui)
        assert gui.records[-1].known_chi is None

    def test_solver_exception_is_reported_not_crashing(self, gui, monkeypatch):
        set_graph(gui, "A B\n")
        gui.algo_panel.mode_var.set("backtracking")

        def boom(*a, **k):
            raise RuntimeError("kaput")
        monkeypatch.setattr(ctl, "get_solver", lambda name: boom)
        gui.on_run()
        wait_done(gui)
        assert "kaput" in gui.dialogs["showerror"][-1][0][1]
        assert gui.run_button.cget("state") == "normal"

    def test_run_button_disabled_while_running(self, gui, monkeypatch):
        set_graph(gui, "A B\n")
        gui.algo_panel.mode_var.set("backtracking")
        gate = []

        def slow(graph, config, tl):
            while not gate:
                time.sleep(0.01)
            return make_result(graph, "backtracking", "solved", [0, 1], 0.0)
        monkeypatch.setattr(ctl, "get_solver", lambda name: slow)
        gui.on_run()
        assert gui.running and gui.run_button.cget("state") == "disabled"
        gui.on_run()                                  # ignored: already running
        gui.on_clear()                                # ignored too
        assert gui.graph is not None
        gate.append(1)
        wait_done(gui)
        assert gui.run_button.cget("state") == "normal"

    def test_mode_switch_enables_fields(self, gui):
        ap = gui.algo_panel
        ap.mode_var.set("backtracking")
        ap._mode_changed()
        assert all(w.cget("state") == "disabled" for w in ap._widgets["ga"])
        ap.mode_var.set("ga")
        ap._mode_changed()
        assert all(w.cget("state") != "disabled" for w in ap._widgets["ga"])
        assert all(w.cget("state") == "disabled" for w in ap._widgets["ma"])
        ap.mode_var.set("ma")
        ap._mode_changed()
        assert all(w.cget("state") != "disabled" for w in ap._widgets["ma"])

    def test_reset_defaults(self, gui):
        gui.algo_panel.vars["population_size"].set("7")
        gui.algo_panel.reset_defaults()
        assert gui.algo_panel.vars["population_size"].get() == str(ctl.MAConfig().population_size)

    def test_load_file_and_export(self, gui, tmp_path):
        p = tmp_path / "g.col"
        p.write_text("p edge 4 4\ne 1 2\ne 2 3\ne 3 4\ne 4 1\n")
        gui.dialogs["askopenfilename_return"] = str(p)
        gui.on_load_file()
        assert gui.graph.n == 4 and gui._graph_label == "g"
        gui.algo_panel.mode_var.set("backtracking")
        gui.on_run()
        wait_done(gui)
        out = tmp_path / "r.csv"
        gui.dialogs["asksaveasfilename_return"] = str(out)
        gui.on_export_csv()
        assert out.exists() and "backtracking" in out.read_text(encoding="utf-8-sig")
        img = tmp_path / "pic.png"
        gui.dialogs["asksaveasfilename_return"] = str(img)
        gui.on_save_image()
        assert img.stat().st_size > 1000
        gui.on_clear_history()
        assert gui.records == [] and not gui.results.table.rows

    def test_clear(self, gui):
        set_graph(gui, "A B\n")
        gui.on_apply()
        gui.on_clear()
        assert gui.graph is None and gui.input_panel.get_texts() == ("", "")

    def test_export_without_runs_informs(self, gui):
        gui.on_export_csv()
        assert gui.dialogs["showinfo"]


# ===========================================================================
# 4. optional: a REAL Tk window (skipped without tkinter / display)
# ===========================================================================
def test_real_tk_window_smoke():
    tk = pytest.importorskip("tkinter")
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display available")
    try:
        from src.ui.app import GraphColouringApp
        app = GraphColouringApp(root)
        app.input_panel.set_texts("", "A B\nB C\nC A\n")
        app.algo_panel.mode_var.set("compare")
        app.algo_panel.vars["time_limit"].set("3")
        app.on_run()
        end = time.time() + 30
        while app.running and time.time() < end:
            root.update()
            time.sleep(0.02)
        root.update()
        assert [r.result.is_valid for r in app.records] == [True, True, True]
    finally:
        root.destroy()
