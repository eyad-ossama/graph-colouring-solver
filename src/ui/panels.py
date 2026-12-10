"""Input / algorithm / parameter / results panels (owner: M5).

Tkinter widgets only. All decisions (parsing, validation, running, describing
results) are in controller.py; all drawing is in graph_view.py. The panels
just show things and report user actions through callbacks.

Panels
------
GraphInputPanel : vertices box, edge-list box, example dropdown, load file,
                  clear, apply, live status line (green = ok, red = error).
AlgorithmPanel  : algorithm choice (Backtracking / GA / MA / Compare all) and
                  every GAConfig / MAConfig field + seed + time limit.
ResultsView     : tabs: coloured graph(s) | details | convergence | history.
"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Callable, Dict, List, Optional, Sequence

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from src.ui import controller as ctl
from src.ui import graph_view as gv

BANNER_COLOURS = {          # kind -> (background, foreground)
    "ok": ("#d4edda", "#155724"),
    "warn": ("#fff3cd", "#856404"),
    "error": ("#f8d7da", "#721c24"),
    "info": ("#e2e3e5", "#383d41"),
}
STATUS_COLOURS = {"ok": "#1a7f37", "error": "#c62828", "info": "#555555"}


def bold_font(widget) -> tkfont.Font:
    """A bold copy of the default font."""
    f = tkfont.nametofont("TkDefaultFont").copy()
    f.configure(weight="bold")
    return f


class Tooltip:
    """Small yellow help box shown when the mouse rests on a widget."""

    def __init__(self, widget, text: str, delay_ms: int = 450):
        self.widget, self.text, self.delay = widget, text, delay_ms
        self._job = None
        self._tip = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _event=None):
        self._cancel()
        self._job = self.widget.after(self.delay, self._show)

    def _cancel(self):
        if self._job is not None:
            self.widget.after_cancel(self._job)
            self._job = None

    def _show(self):
        if self._tip is not None or not self.text:
            return
        x = self.widget.winfo_rootx() + 16
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self._tip = tk.Toplevel(self.widget)
        self._tip.wm_overrideredirect(True)
        self._tip.wm_geometry(f"+{x}+{y}")
        tk.Label(self._tip, text=self.text, justify="left", wraplength=340,
                 background="#ffffe0", relief="solid", borderwidth=1,
                 padx=6, pady=4).pack()

    def _hide(self, _event=None):
        self._cancel()
        if self._tip is not None:
            self._tip.destroy()
            self._tip = None


# ===========================================================================
# graph input
# ===========================================================================
class GraphInputPanel(ttk.Frame):
    HELP = ("One edge per line:  A B   (or  A,B ).  Lines starting with # are "
            "comments.\nVertices are created from the edges; use the Vertices "
            "box for isolated vertices.")

    def __init__(self, master, examples: Sequence[ctl.ExampleGraph],
                 on_example: Callable[[ctl.ExampleGraph], None],
                 on_load_file: Callable[[], None],
                 on_clear: Callable[[], None],
                 on_apply: Callable[[], None],
                 on_changed: Callable[[], None]):
        super().__init__(master, padding=8)
        self._examples = list(examples)
        self._on_example = on_example
        self._on_changed = on_changed
        self.columnconfigure(1, weight=1)
        self.rowconfigure(4, weight=1)

        ttk.Label(self, text="Example graph:").grid(row=0, column=0, sticky="w")
        self.example_var = tk.StringVar(value="")
        self.example_box = ttk.Combobox(
            self, textvariable=self.example_var, state="readonly",
            values=[e.label for e in self._examples])
        self.example_box.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        self.example_box.bind("<<ComboboxSelected>>", self._example_chosen)
        Tooltip(self.example_box, "Small graphs with a known chromatic number "
                "(from data/examples) and any benchmark graphs in "
                "data/benchmarks.")

        buttons = ttk.Frame(self)
        buttons.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 6))
        ttk.Button(buttons, text="Load file…", command=on_load_file).pack(side="left")
        ttk.Button(buttons, text="Clear", command=on_clear).pack(side="left", padx=6)
        ttk.Button(buttons, text="Draw graph (Ctrl+Enter)",
                   command=on_apply).pack(side="right")

        ttk.Label(self, text="Vertices (optional):").grid(row=2, column=0, sticky="w")
        self.vertices_var = tk.StringVar(value="")
        self.vertices_entry = ttk.Entry(self, textvariable=self.vertices_var)
        self.vertices_entry.grid(row=2, column=1, sticky="ew", padx=(6, 0))
        self.vertices_var.trace_add("write", lambda *_: on_changed())
        Tooltip(self.vertices_entry,
                "Leave empty to create vertices from the edges. Type a number "
                "(e.g. 7 = vertices 0..6) or names (e.g. A B C D) to add "
                "isolated vertices.")

        ttk.Label(self, text="Edges (one per line):").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(8, 2))
        frame = ttk.Frame(self)
        frame.grid(row=4, column=0, columnspan=2, sticky="nsew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.text = tk.Text(frame, width=34, height=12, wrap="none",
                            font="TkFixedFont", undo=True)
        self.text.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.text.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.text.configure(yscrollcommand=scroll.set)
        self.text.tag_configure("error_line", background="#f8d7da")
        self.text.bind("<<Modified>>", self._modified)
        self.text.bind("<Control-Return>", lambda e: (on_apply(), "break")[1])

        ttk.Label(self, text=self.HELP, foreground="#666666",
                  wraplength=330, justify="left").grid(
            row=5, column=0, columnspan=2, sticky="w", pady=(6, 2))
        self.status = tk.Label(self, text="", anchor="w", justify="left",
                               wraplength=330)
        self.status.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(4, 0))

    # ---- events ----
    def _example_chosen(self, _event=None):
        index = self.example_box.current()
        if 0 <= index < len(self._examples):
            self._on_example(self._examples[index])

    def _modified(self, _event=None):
        if self.text.edit_modified():
            self.text.edit_modified(False)
            self._on_changed()

    # ---- access ----
    def get_texts(self):
        """(vertices_text, edges_text)"""
        return self.vertices_var.get(), self.text.get("1.0", "end-1c")

    def set_texts(self, vertices: str, edges: str) -> None:
        self.vertices_var.set(vertices)
        self.text.delete("1.0", "end")
        self.text.insert("1.0", edges)
        self.text.edit_modified(False)
        self.mark_error_line(None)

    def set_status(self, message: str, kind: str = "info") -> None:
        self.status.configure(text=message,
                              foreground=STATUS_COLOURS.get(kind, "#555555"))

    def mark_error_line(self, line: Optional[int]) -> None:
        self.text.tag_remove("error_line", "1.0", "end")
        if line is not None and line >= 1:
            self.text.tag_add("error_line", f"{line}.0", f"{line}.end+1c")

    def clear_example_selection(self) -> None:
        self.example_var.set("")


# ===========================================================================
# algorithm + parameters
# ===========================================================================
class AlgorithmPanel(ttk.Frame):
    def __init__(self, master, on_mode_changed: Optional[Callable[[], None]] = None):
        super().__init__(master, padding=8)
        self._on_mode_changed = on_mode_changed
        self.mode_var = tk.StringVar(value="compare")
        self.vars: Dict[str, tk.StringVar] = {}
        self._widgets: Dict[str, List[tk.Widget]] = {"ga": [], "ma": [], "seed": []}
        self.specs = ctl.param_specs()
        self.columnconfigure(0, weight=1)

        box = ttk.LabelFrame(self, text="Algorithm", padding=6)
        box.grid(row=0, column=0, sticky="ew")
        for key in ctl.SELECTIONS:
            ttk.Radiobutton(box, text=ctl.SELECTION_LABELS[key],
                            value=key, variable=self.mode_var,
                            command=self._mode_changed).pack(anchor="w")

        general = ttk.LabelFrame(self, text="Run settings", padding=6)
        general.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        ga = ttk.LabelFrame(
            self, text="Genetic Algorithm parameters (also used by MA)",
            padding=6)
        ga.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        ma = ttk.LabelFrame(self, text="Memetic Algorithm only", padding=6)
        ma.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        for f in (general, ga, ma):
            f.columnconfigure(1, weight=1)

        parents = {"general": general, "ga": ga, "ma": ma}
        rows = {"general": 0, "ga": 0, "ma": 0}
        for spec in self.specs:
            parent = parents[spec.group]
            r = rows[spec.group]
            rows[spec.group] += 1
            label = ttk.Label(parent, text=spec.label)
            label.grid(row=r, column=0, sticky="w", pady=2)
            var = tk.StringVar(value=str(spec.default))
            self.vars[spec.key] = var
            if spec.kind == "choice":
                widget = ttk.Combobox(parent, textvariable=var, width=18,
                                      state="readonly", values=list(spec.choices))
            else:
                widget = ttk.Entry(parent, textvariable=var, width=20)
            widget.grid(row=r, column=1, sticky="ew", padx=(8, 0), pady=2)
            Tooltip(label, spec.help)
            Tooltip(widget, spec.help)
            if spec.group in ("ga", "ma"):
                self._widgets[spec.group].append(widget)
            if spec.key == "seed":
                self._widgets["seed"].append(widget)

        ttk.Button(self, text="Reset to defaults",
                   command=self.reset_defaults).grid(
            row=4, column=0, sticky="e", pady=(8, 0))
        self.hint = ttk.Label(self, text="", foreground="#666666",
                              wraplength=330, justify="left")
        self.hint.grid(row=5, column=0, sticky="ew", pady=(6, 0))
        self._mode_changed()

    # ---- behaviour ----
    def _set_enabled(self, widgets, enabled: bool) -> None:
        for w in widgets:
            if isinstance(w, ttk.Combobox):
                w.configure(state="readonly" if enabled else "disabled")
            else:
                w.configure(state="normal" if enabled else "disabled")

    def _mode_changed(self) -> None:
        mode = self.mode_var.get()
        self._set_enabled(self._widgets["ga"], mode in ("ga", "ma", "compare"))
        self._set_enabled(self._widgets["ma"], mode in ("ma", "compare"))
        # backtracking is deterministic, so the seed is only for GA / MA
        self._set_enabled(self._widgets["seed"],
                          mode in ("ga", "ma", "compare"))
        hints = {
            "backtracking": "Backtracking is exact and deterministic: only "
                            "the time limit applies. It may time out on big "
                            "graphs.",
            "ga": "GA uses the genetic parameters above. It finds good "
                  "colourings but cannot prove the minimum.",
            "ma": "MA = GA + local search on a fraction of the children "
                  "(set it to 0 to get a plain GA).",
            "compare": "All three algorithms run one after the other on the "
                       "same graph with the same seed and time limit.",
        }
        self.hint.configure(text=hints.get(mode, ""))
        if self._on_mode_changed:
            self._on_mode_changed()

    def reset_defaults(self) -> None:
        for spec in ctl.param_specs():
            self.vars[spec.key].set(str(spec.default))

    # ---- access ----
    def get_selection(self) -> str:
        return self.mode_var.get()

    def get_values(self) -> Dict[str, str]:
        return {k: v.get() for k, v in self.vars.items()}


# ===========================================================================
# results
# ===========================================================================
class ResultCard(ttk.Frame):
    """One picture of the graph + verdict banner + short summary."""

    def __init__(self, master, title: str):
        super().__init__(master, padding=4, relief="groove")
        self.rowconfigure(2, weight=1)
        self.columnconfigure(0, weight=1)
        self.title_label = ttk.Label(self, text=title, font=bold_font(self))
        self.title_label.grid(row=0, column=0, sticky="w")
        self.banner = tk.Label(self, text="", anchor="w", justify="left",
                               wraplength=300, padx=6, pady=3)
        self.banner.grid(row=1, column=0, sticky="ew", pady=(2, 4))
        self.figure = gv.new_figure(4.2, 3.8)
        self.ax = self.figure.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.figure, master=self)
        self.canvas.get_tk_widget().grid(row=2, column=0, sticky="nsew")
        self.notes = tk.Label(self, text="", anchor="w", justify="left",
                              wraplength=300, foreground="#444444")
        self.notes.grid(row=3, column=0, sticky="ew", pady=(4, 0))

    def set_banner(self, text: str, kind: str = "info") -> None:
        bg, fg = BANNER_COLOURS.get(kind, BANNER_COLOURS["info"])
        self.banner.configure(text=text, background=bg, foreground=fg)

    def show_graph(self, graph, colouring, layout, summary: str = "") -> None:
        gv.draw_graph(self.ax, graph, colouring, layout, summary or None)
        self.canvas.draw_idle()

    def show_view(self, graph, view: ctl.ResultView, layout) -> None:
        self.set_banner(view.banner, view.banner_kind)
        self.show_graph(graph, view.colouring, layout, view.summary)
        self.notes.configure(text="\n".join(view.notes))


class ResultsView(ttk.Frame):
    """Right-hand side: the four result tabs."""

    PLACEHOLDER = ("Enter or load a graph, choose an algorithm and press "
                   "Run.\nThe coloured graph appears here.")

    def __init__(self, master, on_save_image: Callable[[], None],
                 on_export_csv: Callable[[], None],
                 on_clear_history: Callable[[], None]):
        super().__init__(master)
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.notebook = ttk.Notebook(self)
        self.notebook.grid(row=0, column=0, sticky="nsew")
        self.cards: List[ResultCard] = []
        self._card_algorithms: List[str] = []

        # tab 1: coloured graph(s)
        self.graph_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.graph_tab, text="Coloured graph")
        self.graph_tab.rowconfigure(1, weight=1)
        self.graph_tab.columnconfigure(0, weight=1)
        bar = ttk.Frame(self.graph_tab, padding=(6, 4))
        bar.grid(row=0, column=0, sticky="ew")
        self.caption = ttk.Label(bar, text="", font=bold_font(self))
        self.caption.pack(side="left")
        ttk.Button(bar, text="Save image…", command=on_save_image).pack(side="right")
        self.cards_frame = ttk.Frame(self.graph_tab)
        self.cards_frame.grid(row=1, column=0, sticky="nsew")
        self.cards_frame.rowconfigure(0, weight=1)
        self.placeholder = ttk.Label(self.cards_frame, text=self.PLACEHOLDER,
                                     foreground="#777777", justify="center")
        self.placeholder.grid(row=0, column=0)

        # tab 2: details
        self.details_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.details_tab, text="Details")
        self.details_tab.rowconfigure(0, weight=1)
        self.details_tab.columnconfigure(0, weight=1)
        self.details = ttk.Treeview(self.details_tab, show="headings",
                                    columns=("metric",), height=18)
        self.details.heading("metric", text="Metric")
        self.details.column("metric", width=240, anchor="w")
        self.details.grid(row=0, column=0, sticky="nsew")
        ds = ttk.Scrollbar(self.details_tab, orient="vertical",
                           command=self.details.yview)
        ds.grid(row=0, column=1, sticky="ns")
        self.details.configure(yscrollcommand=ds.set)

        # tab 3: convergence
        self.conv_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.conv_tab, text="Convergence (GA / MA)")
        self.conv_tab.rowconfigure(0, weight=1)
        self.conv_tab.columnconfigure(0, weight=1)
        self.conv_figure = gv.new_figure(9, 4.2)
        self.conv_canvas = FigureCanvasTkAgg(self.conv_figure, master=self.conv_tab)
        self.conv_canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")
        gv.draw_history(self.conv_figure, [])
        self.conv_canvas.draw_idle()

        # tab 4: history
        self.hist_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.hist_tab, text="Run history")
        self.hist_tab.rowconfigure(1, weight=1)
        self.hist_tab.columnconfigure(0, weight=1)
        hbar = ttk.Frame(self.hist_tab, padding=(6, 4))
        hbar.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Button(hbar, text="Export CSV…", command=on_export_csv).pack(side="left")
        ttk.Button(hbar, text="Clear history",
                   command=on_clear_history).pack(side="left", padx=6)
        self.table = ttk.Treeview(self.hist_tab, show="headings",
                                  columns=ctl.TABLE_COLUMNS)
        widths = (45, 150, 100, 80, 80, 60, 75, 170)
        for col, w in zip(ctl.TABLE_COLUMNS, widths):
            self.table.heading(col, text=col)
            self.table.column(col, width=w, anchor="w")
        self.table.grid(row=1, column=0, sticky="nsew")
        ts = ttk.Scrollbar(self.hist_tab, orient="vertical",
                           command=self.table.yview)
        ts.grid(row=1, column=1, sticky="ns")
        self.table.configure(yscrollcommand=ts.set)

    # ---- tab 1 ----
    def _clear_cards(self) -> None:
        for card in self.cards:
            card.destroy()
        self.cards = []
        self._card_algorithms = []
        self.placeholder.grid_remove()

    def _grid_cards(self) -> None:
        for c in range(3):
            self.cards_frame.columnconfigure(c, weight=0, uniform="")
        for i, card in enumerate(self.cards):
            card.grid(row=0, column=i, sticky="nsew", padx=3, pady=3)
            self.cards_frame.columnconfigure(i, weight=1, uniform="cards")

    def show_empty(self) -> None:
        self._clear_cards()
        self.caption.configure(text="")
        self.placeholder.grid(row=0, column=0)

    def show_preview(self, graph, layout, caption: str) -> None:
        """The plain (uncoloured) graph, before any run."""
        self._clear_cards()
        card = ResultCard(self.cards_frame, "Graph preview")
        card.set_banner(caption, "info")
        card.show_graph(graph, None, layout)
        self.cards = [card]
        self._grid_cards()
        self.caption.configure(text="")
        self.notebook.select(self.graph_tab)

    def begin_run(self, graph, algorithms: Sequence[str], layout) -> None:
        """One waiting card per algorithm, filled in as results arrive."""
        self._clear_cards()
        for name in algorithms:
            card = ResultCard(self.cards_frame, ctl.ALGORITHM_LABELS[name])
            card.set_banner("waiting…", "info")
            card.show_graph(graph, None, layout)
            self.cards.append(card)
            self._card_algorithms.append(name)
        self._grid_cards()
        self.caption.configure(text="Running…")
        self.notebook.select(self.graph_tab)

    def mark_running(self, algorithm: str) -> None:
        if algorithm in self._card_algorithms:
            card = self.cards[self._card_algorithms.index(algorithm)]
            card.set_banner("running…", "info")

    def show_result(self, record: ctl.RunRecord, view: ctl.ResultView, layout) -> None:
        if record.algorithm in self._card_algorithms:
            card = self.cards[self._card_algorithms.index(record.algorithm)]
            card.show_view(record.graph, view, layout)

    def show_error(self, algorithm: Optional[str], message: str) -> None:
        if algorithm in self._card_algorithms:
            card = self.cards[self._card_algorithms.index(algorithm)]
            card.set_banner("Error: " + message, "error")

    def set_caption(self, text: str) -> None:
        self.caption.configure(text=text)

    # ---- tab 2 ----
    def show_details(self, records: Sequence[ctl.RunRecord],
                     views: Sequence[ctl.ResultView]) -> None:
        cols = ["metric"] + [f"r{i}" for i in range(len(records))]
        self.details.configure(columns=cols)
        self.details.heading("metric", text="Metric")
        self.details.column("metric", width=240, anchor="w")
        for i, rec in enumerate(records):
            self.details.heading(f"r{i}", text=ctl.SHORT_LABELS.get(
                rec.algorithm, rec.algorithm))
            self.details.column(f"r{i}", width=260, anchor="w")
        self.details.delete(*self.details.get_children())
        order: List[str] = []
        for view in views:
            for metric, _ in view.rows:
                if metric not in order:
                    order.append(metric)
        for metric in order:
            values = []
            for view in views:
                values.append(dict(view.rows).get(metric, "—"))
            self.details.insert("", "end", values=[metric] + values)

    # ---- tab 3 ----
    def show_convergence(self, records: Sequence[ctl.RunRecord]) -> None:
        items = [(ctl.SHORT_LABELS.get(r.algorithm, r.algorithm), r.result)
                 for r in records]
        gv.draw_history(self.conv_figure, items)
        self.conv_canvas.draw_idle()

    # ---- tab 4 ----
    def add_history_row(self, record: ctl.RunRecord) -> None:
        self.table.insert("", 0, values=ctl.summary_row(record))

    def clear_history_rows(self) -> None:
        self.table.delete(*self.table.get_children())
