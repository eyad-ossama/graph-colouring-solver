"""GUI entry point (owner: M5).

Run from the repository root:

    python -m src.ui.app

Window layout
-------------
left  : tab "1. Graph"  (vertices, edges, examples, load file)
        tab "2. Algorithm" (algorithm + all GA / MA parameters)
        [Run] button, progress bar, status line
right : tabs  Coloured graph | Details | Convergence | Run history

Threading: the solvers run in ONE background thread and talk to the window
only through a queue that the main thread polls every 100 ms. Tk is never
touched from the worker thread, so the window stays responsive and a
time-out is simply a result that arrives at the time limit.
"""
from __future__ import annotations

import os
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import List, Optional, Tuple

from src.ui import controller as ctl
from src.ui import graph_view as gv
from src.ui.panels import (AlgorithmPanel, GraphInputPanel, ResultsView,
                           STATUS_COLOURS)

LIVE_CHECK_DELAY_MS = 500
POLL_MS = 100


class GraphColouringApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Graph Colouring Solver — AI310 / CS361, Project 16")
        root.geometry("1320x820")
        root.minsize(1050, 680)

        self.examples = ctl.list_examples()
        self.graph = None                      # last graph that was drawn / run
        self.layout: List[Tuple[float, float]] = []
        self._applied_key: Optional[Tuple[str, str]] = None
        self._example: Optional[Tuple[ctl.ExampleGraph, Tuple[str, str]]] = None
        self._graph_label = "custom graph"
        self.records: List[ctl.RunRecord] = []
        self._run_records: List[ctl.RunRecord] = []
        self._run_views: List[ctl.ResultView] = []
        self._run_graph = None
        self._run_layout: List[Tuple[float, float]] = []
        self._next_run_id = 1
        self._queue: "queue.Queue" = queue.Queue()
        self._worker: Optional[threading.Thread] = None
        self.running = False
        self._current_algo: Optional[str] = None
        self._algo_started = 0.0
        self._time_limit = 0.0
        self._live_job = None

        self._build()
        self._live_check()                     # sets the initial status line
        root.bind("<F5>", lambda e: self.on_run())
        root.after(POLL_MS, self._poll)

    # ------------------------------------------------------------------ UI
    def _build(self) -> None:
        paned = ttk.Panedwindow(self.root, orient="horizontal")
        paned.pack(fill="both", expand=True)

        left = ttk.Frame(paned, padding=4)
        left.rowconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)
        self.tabs = ttk.Notebook(left)
        self.tabs.grid(row=0, column=0, sticky="nsew")
        self.input_panel = GraphInputPanel(
            self.tabs, self.examples, on_example=self.on_example,
            on_load_file=self.on_load_file, on_clear=self.on_clear,
            on_apply=self.on_apply, on_changed=self._schedule_live_check)
        self.algo_panel = AlgorithmPanel(self.tabs)
        self.tabs.add(self.input_panel, text="1. Graph")
        self.tabs.add(self.algo_panel, text="2. Algorithm")

        run_box = ttk.Frame(left, padding=(0, 8, 0, 0))
        run_box.grid(row=1, column=0, sticky="ew")
        run_box.columnconfigure(0, weight=1)
        self.run_button = ttk.Button(run_box, text="▶  Run  (F5)",
                                     command=self.on_run)
        self.run_button.grid(row=0, column=0, sticky="ew")
        self.progress = ttk.Progressbar(run_box, mode="indeterminate")
        self.progress.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        self.run_status = tk.Label(run_box, text="Ready.", anchor="w",
                                   justify="left", wraplength=340)
        self.run_status.grid(row=2, column=0, sticky="ew", pady=(4, 0))

        self.results = ResultsView(
            paned, on_save_image=self.on_save_image,
            on_export_csv=self.on_export_csv,
            on_clear_history=self.on_clear_history)
        paned.add(left, weight=0)
        paned.add(self.results, weight=1)

    # ---------------------------------------------------------- graph input
    def _schedule_live_check(self) -> None:
        if self._live_job is not None:
            self.root.after_cancel(self._live_job)
        self._live_job = self.root.after(LIVE_CHECK_DELAY_MS, self._live_check)

    def _live_check(self) -> None:
        """Validate the text while the user types (no drawing)."""
        self._live_job = None
        vertices, edges = self.input_panel.get_texts()
        if not vertices.strip() and not edges.strip():
            self.input_panel.set_status(
                "Type edges, pick an example or load a file.", "info")
            self.input_panel.mark_error_line(None)
            return
        try:
            graph = ctl.build_graph(vertices, edges)
        except ctl.InputError as exc:
            self.input_panel.set_status("✘ " + str(exc), "error")
            self.input_panel.mark_error_line(ctl.error_line_number(str(exc)))
            return
        self.input_panel.mark_error_line(None)
        if graph.n == 0:
            self.input_panel.set_status(
                "The graph is empty: add at least one vertex or edge.", "error")
        else:
            self.input_panel.set_status("✔ " + ctl.describe_graph(graph), "ok")

    def _parse_input(self, show_errors: bool = True):
        """Build the Graph from the boxes. Returns None (and shows why)."""
        vertices, edges = self.input_panel.get_texts()
        try:
            graph = ctl.build_graph(vertices, edges)
        except ctl.InputError as exc:
            self.input_panel.set_status("✘ " + str(exc), "error")
            self.input_panel.mark_error_line(ctl.error_line_number(str(exc)))
            if show_errors:
                self.tabs.select(self.input_panel)
                messagebox.showerror("Invalid graph", str(exc))
            return None
        if graph.n == 0:
            msg = "The graph is empty: add at least one vertex or edge."
            self.input_panel.set_status(msg, "error")
            if show_errors:
                self.tabs.select(self.input_panel)
                messagebox.showerror("Invalid graph", msg)
            return None
        self.input_panel.mark_error_line(None)
        self.input_panel.set_status("✔ " + ctl.describe_graph(graph), "ok")
        return graph

    def _adopt_graph(self, graph) -> None:
        """Remember the graph and (re)compute its layout if the text changed."""
        key = self.input_panel.get_texts()
        if key != self._applied_key or self.graph is None:
            self.layout = gv.compute_layout(graph)
            self._applied_key = key
        self.graph = graph
        if self._example is not None and self._example[1] != key:
            self._example = None              # the user edited the example
            self._graph_label = "custom graph"
            self.input_panel.clear_example_selection()

    def on_apply(self) -> None:
        if self.running:
            return
        graph = self._parse_input()
        if graph is None:
            return
        self._adopt_graph(graph)
        self.results.show_preview(graph, self.layout,
                                  ctl.describe_graph(graph))

    def on_example(self, example: ctl.ExampleGraph) -> None:
        if self.running:
            return
        try:
            text = ctl.read_graph_file(example.path)
        except ctl.InputError as exc:
            messagebox.showerror("Cannot load example", str(exc))
            return
        self.input_panel.set_texts("", text)
        self._example = (example, self.input_panel.get_texts())
        self._graph_label = example.name
        self._applied_key = None
        self.on_apply()
        self._example = (example, self.input_panel.get_texts())

    def on_load_file(self) -> None:
        if self.running:
            return
        path = filedialog.askopenfilename(
            title="Load a graph file",
            filetypes=[("Graph files", "*.txt *.col"), ("DIMACS", "*.col"),
                       ("Text", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        try:
            text = ctl.read_graph_file(path)
        except ctl.InputError as exc:
            messagebox.showerror("Cannot load file", str(exc))
            return
        self.input_panel.set_texts("", text)
        self.input_panel.clear_example_selection()
        self._example = None
        self._graph_label = os.path.splitext(os.path.basename(path))[0]
        self._applied_key = None
        self.on_apply()

    def on_clear(self) -> None:
        if self.running:
            return
        self.input_panel.set_texts("", "")
        self.input_panel.clear_example_selection()
        self._example = None
        self._graph_label = "custom graph"
        self.graph = None
        self._applied_key = None
        self.results.show_empty()
        self._live_check()

    # ----------------------------------------------------------------- run
    def on_run(self) -> None:
        if self.running:
            return
        selection = self.algo_panel.get_selection()
        graph = self._parse_input()
        if graph is None:
            return
        try:
            params = ctl.parse_params(self.algo_panel.get_values(), selection)
            for name in ctl.algorithms_for(selection):    # config checks
                ctl.make_config(name, params)
        except ctl.InputError as exc:
            self.tabs.select(self.algo_panel)
            messagebox.showerror("Invalid parameters", str(exc))
            return
        self._adopt_graph(graph)

        known = None
        if self._example is not None:
            known = self._example[0].chi
        label = self._graph_label
        if label == "custom graph":
            label = f"custom (n={graph.n}, m={graph.num_edges})"

        notice = ""
        if selection in ("backtracking", "compare") and graph.n > 150:
            notice = " Backtracking is exponential and may hit the time limit."

        self._run_graph = graph
        self._run_layout = self.layout
        self._run_records, self._run_views = [], []
        self._time_limit = params["time_limit"]
        algorithms = ctl.algorithms_for(selection)
        self.results.begin_run(graph, algorithms, self.layout)
        self._set_running(True, "Starting…" + notice)

        first_id = self._next_run_id
        self._next_run_id += len(algorithms)

        def work():
            try:
                ctl.run_selection(
                    graph, selection, params, label, known, first_id,
                    on_start=lambda a: self._queue.put(("start", a)),
                    on_result=lambda r: self._queue.put(("result", r)))
                self._queue.put(("done", None))
            except Exception as exc:                      # noqa: BLE001
                self._queue.put(("error", f"{type(exc).__name__}: {exc}"))

        self._worker = threading.Thread(target=work, daemon=True)
        self._worker.start()

    def _set_running(self, running: bool, message: str = "") -> None:
        self.running = running
        self.run_button.configure(state="disabled" if running else "normal")
        if running:
            self.progress.start(12)
        else:
            self.progress.stop()
        self.run_status.configure(text=message)

    def _poll(self) -> None:
        """Main-thread side of the queue (called every POLL_MS)."""
        try:
            while True:
                kind, payload = self._queue.get_nowait()
                self._handle(kind, payload)
        except queue.Empty:
            pass
        if self.running and self._current_algo:
            elapsed = time.perf_counter() - self._algo_started
            self.run_status.configure(
                text=f"Running {ctl.SHORT_LABELS.get(self._current_algo)}… "
                     f"{elapsed:.1f} s (limit {self._time_limit:g} s per algorithm)")
        self.root.after(POLL_MS, self._poll)

    def _handle(self, kind: str, payload) -> None:
        if kind == "start":
            self._current_algo = payload
            self._algo_started = time.perf_counter()
            self.results.mark_running(payload)
        elif kind == "result":
            record: ctl.RunRecord = payload
            view = ctl.describe_result(record)
            self.records.append(record)
            self._run_records.append(record)
            self._run_views.append(view)
            self.results.show_result(record, view, self._run_layout)
            self.results.add_history_row(record)
            self.results.show_details(self._run_records, self._run_views)
            self.results.show_convergence(self._run_records)
        elif kind == "done":
            self._current_algo = None
            self._set_running(False, self._finish_message())
            self.results.set_caption(self._finish_caption())
        elif kind == "error":
            self._current_algo = None
            self.results.show_error(self._current_or_none(), payload)
            self._set_running(False, "Error: " + payload)
            messagebox.showerror("Solver error", payload)

    def _current_or_none(self) -> Optional[str]:
        names = [r.algorithm for r in self._run_records]
        for name in ctl.algorithms_for(self.algo_panel.get_selection()):
            if name not in names:
                return name
        return None

    def _finish_message(self) -> str:
        parts = []
        for rec, view in zip(self._run_records, self._run_views):
            parts.append(f"{ctl.SHORT_LABELS[rec.algorithm]}: "
                         f"{view.colours if view.colours is not None else 'no'} "
                         f"colours, {view.verdict}")
        return "Finished. " + " | ".join(parts)

    def _finish_caption(self) -> str:
        return f"{self._run_graph.n} vertices, {self._run_graph.num_edges} edges"

    # ------------------------------------------------------------- outputs
    def on_save_image(self) -> None:
        if self._run_records:
            items = [(f"{ctl.ALGORITHM_LABELS[r.algorithm]}\n{v.summary}",
                      r.graph, v.colouring)
                     for r, v in zip(self._run_records, self._run_views)]
            layout = self._run_layout
        elif self.graph is not None:
            items = [("Graph", self.graph, None)]
            layout = self.layout
        else:
            messagebox.showinfo("Save image", "There is no graph to save yet.")
            return
        path = filedialog.asksaveasfilename(
            title="Save image", defaultextension=".png",
            filetypes=[("PNG image", "*.png"), ("SVG", "*.svg"), ("PDF", "*.pdf")])
        if not path:
            return
        try:
            gv.save_picture(path, items, layout)
        except Exception as exc:                          # noqa: BLE001
            messagebox.showerror("Save image", f"Could not save: {exc}")

    def on_export_csv(self) -> None:
        if not self.records:
            messagebox.showinfo("Export CSV", "Run an algorithm first.")
            return
        path = filedialog.asksaveasfilename(
            title="Export run history", defaultextension=".csv",
            filetypes=[("CSV file", "*.csv")])
        if not path:
            return
        try:
            ctl.export_records_csv(path, self.records)
        except OSError as exc:
            messagebox.showerror("Export CSV", f"Could not save: {exc}")

    def on_clear_history(self) -> None:
        self.records = []
        self.results.clear_history_rows()


def main() -> None:
    try:                                   # sharper text on Windows
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)    # type: ignore[attr-defined]
    except Exception:                                      # noqa: BLE001
        pass
    root = tk.Tk()
    GraphColouringApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
