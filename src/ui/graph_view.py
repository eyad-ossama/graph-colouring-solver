"""Draws the coloured graph and the GA/MA convergence plots (owner: M5).

This module is PURE MATPLOTLIB: it knows nothing about Tkinter, so it can be
unit-tested and used to export PNG files for the report without opening a
window. The Tkinter code (panels.py) only embeds the figures made here.

Conventions
-----------
* A colouring is a list[int]; colouring[i] is the colour of vertex i.
* The picture never trusts a solver: conflicting edges / vertices are found
  again here with the shared validator (src.core.validation).
* Conflicting edges are drawn red + dashed, conflicting vertices get a red
  outline, so an INVALID colouring is obvious at a glance.
* Figures are plain `matplotlib.figure.Figure` objects (no pyplot), which is
  the recommended way to embed matplotlib in a GUI toolkit.
"""
from __future__ import annotations

import colorsys
import numbers
from typing import Dict, List, Optional, Sequence, Tuple

import networkx as nx
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator

from src.core import Graph, conflicting_vertices, count_conflicts

Layout = List[Tuple[float, float]]

# ---------------------------------------------------------------------------
# colours
# ---------------------------------------------------------------------------
# 20 clearly different colours (the first 8 are the colour-blind-safe
# Okabe-Ito set). Colour numbers beyond the palette are generated.
PALETTE: List[str] = [
    "#E69F00", "#56B4E9", "#009E73", "#F0E442", "#0072B2", "#D55E00",
    "#CC79A7", "#999999",
    "#8DD3C7", "#BEBADA", "#FB8072", "#80B1D3", "#FDB462", "#B3DE69",
    "#FCCDE5", "#BC80BD", "#CCEBC5", "#A6761D", "#66A61E", "#1B9E77",
]
UNCOLOURED = "#D9D9D9"
CONFLICT_RED = "#D62728"
EDGE_GREY = "#8C8C8C"
NODE_OUTLINE = "#333333"
MAX_LABELLED_VERTICES = 80      # above this the vertex names are hidden
MAX_LAYOUT_SPRING = 500         # above this a circular layout is used
MAX_LEGEND_ENTRIES = 8


def colour_for(c: int) -> str:
    """Hex colour for colour number c (palette first, then generated)."""
    if 0 <= c < len(PALETTE):
        return PALETTE[c]
    # golden-ratio hue walk: neighbours in c are far apart in hue
    hue = (c * 0.61803398875) % 1.0
    r, g, b = colorsys.hsv_to_rgb(hue, 0.55, 0.92)
    return "#%02X%02X%02X" % (int(r * 255), int(g * 255), int(b * 255))


def text_colour_for(hex_colour: str) -> str:
    """Black or white, whichever is readable on top of hex_colour."""
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return "#000000" if luminance > 150 else "#FFFFFF"


def colouring_is_drawable(graph: Graph, colouring) -> bool:
    """True if `colouring` can be drawn: right length, non-negative ints."""
    if colouring is None or len(colouring) != graph.n:
        return False
    for c in colouring:
        if isinstance(c, bool) or not isinstance(c, numbers.Integral) or c < 0:
            return False
    return True


# ---------------------------------------------------------------------------
# layout
# ---------------------------------------------------------------------------
def compute_layout(graph: Graph, seed: int = 7) -> Layout:
    """Vertex positions (list of (x, y)), reproducible for a given seed.

    Every connected component is laid out on its own (spring layout up to
    500 vertices, circular beyond that) and the components are placed side
    by side in a grid. Isolated vertices (no edges) go on a row below.
    Laying the whole graph out in one go makes the spring layout push the
    components far apart, which squeezes each of them into a tiny cluster.
    """
    n = graph.n
    if n == 0:
        return []
    if n == 1:
        return [(0.0, 0.0)]
    g = nx.Graph()
    g.add_nodes_from(range(n))
    g.add_edges_from(graph.edges)
    comps = [sorted(c) for c in nx.connected_components(g) if len(c) > 1]
    comps.sort(key=len, reverse=True)
    isolated = [v for v in range(n) if graph.degree(v) == 0]
    pos = {}
    if comps:
        biggest = len(comps[0])
        per_row = 1
        while per_row * per_row < len(comps):
            per_row += 1
        gap = 2.6
        for idx, comp in enumerate(comps):
            sub = g.subgraph(comp)
            if len(comp) > MAX_LAYOUT_SPRING:
                sp = nx.circular_layout(sub)
            else:
                iterations = 100 if len(comp) <= 150 else 50
                sp = nx.spring_layout(sub, seed=seed, iterations=iterations)
            scale = max(0.4, (len(comp) / biggest) ** 0.5)
            row, col = divmod(idx, per_row)
            cx, cy = col * gap, -row * gap
            for v in comp:
                pos[v] = (cx + scale * float(sp[v][0]),
                          cy + scale * float(sp[v][1]))
    if isolated:
        per_row = 10
        if pos:
            xs = [p[0] for p in pos.values()]
            ys = [p[1] for p in pos.values()]
            x_min, x_max = min(xs), max(xs)
            y_start = min(ys) - 0.35 * ((max(ys) - min(ys)) or 1.0)
        else:
            x_min, x_max, y_start = -1.0, 1.0, 0.0
        for idx, v in enumerate(isolated):
            row, col = divmod(idx, per_row)
            in_row = min(per_row, len(isolated) - row * per_row)
            if in_row == 1:
                x = (x_min + x_max) / 2
            else:
                x = x_min + (x_max - x_min) * col / (in_row - 1)
            pos[v] = (float(x), y_start - 0.25 * row)
    return [pos[v] for v in range(n)]


# ---------------------------------------------------------------------------
# figures
# ---------------------------------------------------------------------------
def new_figure(width: float = 5.0, height: float = 4.0) -> Figure:
    """A Figure that lays itself out (works on old and new matplotlib)."""
    try:
        return Figure(figsize=(width, height), dpi=100, layout="constrained")
    except TypeError:                                   # matplotlib < 3.5
        return Figure(figsize=(width, height), dpi=100,
                      constrained_layout=True)


def _node_size(n: int) -> float:
    """Marker area in points^2: big for tiny graphs, small for big ones."""
    return max(25.0, min(900.0, 9000.0 / max(n, 1)))


def _label_size(n: int) -> int:
    if n <= 12:
        return 12
    if n <= 30:
        return 10
    if n <= 50:
        return 8
    return 6


def draw_graph(ax, graph: Graph, colouring: Optional[Sequence[int]] = None,
               layout: Optional[Layout] = None, title: Optional[str] = None,
               show_legend: bool = True) -> Dict[str, int]:
    """Draw `graph` on the matplotlib axes `ax`.

    colouring=None (or not drawable) draws the plain grey graph (preview).
    Returns {"conflict_edges": int, "colours": int} found by the validator,
    so callers can show the same numbers the picture is based on.
    """
    ax.clear()
    ax.set_axis_off()
    info = {"conflict_edges": 0, "colours": 0}
    if title:
        ax.set_title(title, fontsize=10)
    if graph.n == 0:
        ax.text(0.5, 0.5, "Empty graph", ha="center", va="center",
                transform=ax.transAxes, color="#777777")
        return info

    pos = layout if layout is not None and len(layout) == graph.n \
        else compute_layout(graph)
    drawable = colouring_is_drawable(graph, colouring)

    bad_edges, bad_vertices = [], set()
    if drawable:
        bad_vertices = set(conflicting_vertices(graph, colouring))
        info["conflict_edges"] = count_conflicts(graph, colouring)
        bad_edges = [(u, v) for u, v in graph.edges
                     if colouring[u] == colouring[v]]
        info["colours"] = len(set(colouring))
    bad_set = set(bad_edges)

    good_segments = [(pos[u], pos[v]) for u, v in graph.edges
                     if (u, v) not in bad_set]
    bad_segments = [(pos[u], pos[v]) for u, v in bad_edges]
    width = 1.4 if graph.n <= 60 else 0.6
    if good_segments:
        ax.add_collection(LineCollection(good_segments, colors=EDGE_GREY,
                                         linewidths=width, zorder=1))
    if bad_segments:
        ax.add_collection(LineCollection(bad_segments, colors=CONFLICT_RED,
                                         linewidths=width + 1.6,
                                         linestyles="dashed", zorder=2))

    if drawable:
        face = [colour_for(c) for c in colouring]
    else:
        face = [UNCOLOURED] * graph.n
    edge_col = [CONFLICT_RED if v in bad_vertices else NODE_OUTLINE
                for v in range(graph.n)]
    edge_w = [3.0 if v in bad_vertices else 1.0 for v in range(graph.n)]
    xs = [p[0] for p in pos]
    ys = [p[1] for p in pos]
    ax.scatter(xs, ys, s=_node_size(graph.n), c=face, edgecolors=edge_col,
               linewidths=edge_w, zorder=3)

    if graph.n <= MAX_LABELLED_VERTICES:
        fs = _label_size(graph.n)
        for v in range(graph.n):
            ax.text(pos[v][0], pos[v][1], graph.names[v], ha="center",
                    va="center", fontsize=fs, zorder=4,
                    color=text_colour_for(face[v]))

    # equal aspect + padding so nodes at the border are not clipped
    pad = 0.18
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)
    dx = (x_max - x_min) or 1.0
    dy = (y_max - y_min) or 1.0
    ax.set_xlim(x_min - pad * dx, x_max + pad * dx)
    ax.set_ylim(y_min - 1.5 * pad * dy, y_max + pad * dy)
    ax.set_aspect("equal", adjustable="box")

    if drawable and show_legend:
        _draw_colour_legend(ax, colouring, bool(bad_edges))
    return info


def _draw_colour_legend(ax, colouring: Sequence[int], has_conflicts: bool):
    counts: Dict[int, int] = {}
    for c in colouring:
        counts[c] = counts.get(c, 0) + 1
    used = sorted(counts)
    handles = [Patch(facecolor=colour_for(c), edgecolor=NODE_OUTLINE,
                     label=f"{c}: {counts[c]}") for c in used[:MAX_LEGEND_ENTRIES]]
    if len(used) > MAX_LEGEND_ENTRIES:
        handles.append(Patch(facecolor="none", edgecolor="none",
                             label=f"+{len(used) - MAX_LEGEND_ENTRIES} more"))
    if has_conflicts:
        handles.append(Line2D([0], [0], color=CONFLICT_RED, lw=2.5,
                              linestyle="--", label="conflict"))
    kwargs = dict(handles=handles, fontsize=8, ncol=min(len(handles), 3),
                  title="colour: vertices", title_fontsize=8, frameon=False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 0.0), **kwargs)


def draw_history(fig: Figure, items: Sequence[Tuple[str, object]]) -> int:
    """Plot best / average conflicts per generation, one panel per solver.

    items: [(label, SolverResult), ...]. Only results that have a history
    (GA and MA) get a panel. Returns the number of panels drawn.

    The GA/MA lower k step by step, so the history contains several "phases"
    (one per k). A dotted vertical line marks the generation where k changed:
    right after it the conflicts jump up because there is one colour less.
    """
    fig.clear()
    with_history = [(label, r) for label, r in items
                    if getattr(r, "history", None)]
    if not with_history:
        fig.text(0.5, 0.5,
                 "No convergence data.\nOnly GA and MA record a history of "
                 "conflicts per generation.", ha="center", va="center",
                 color="#777777")
        return 0

    axes = fig.subplots(1, len(with_history), sharey=True, squeeze=False)[0]
    for ax, (label, result) in zip(axes, with_history):
        hist = result.history
        gens = [h["gen"] for h in hist]
        best = [h["best_conflicts"] for h in hist]
        avg = [h["avg_conflicts"] for h in hist]
        ax.plot(gens, avg, color="#999999", linewidth=1.4, label="average")
        ax.plot(gens, best, color="#0072B2", linewidth=2.0, label="best")
        # mark each change of k
        changes = []
        for i in range(1, len(hist)):
            k_prev, k_now = hist[i - 1].get("k"), hist[i].get("k")
            if k_now is not None and k_prev is not None and k_now != k_prev:
                changes.append((gens[i], k_now))
        for gen, k_now in changes[:25]:
            ax.axvline(gen, color="#D55E00", linestyle=":", linewidth=1.0)
        if changes:
            ax.plot([], [], color="#D55E00", linestyle=":",
                    label="k lowered")
        ax.set_title(f"{label}: conflicts per generation", fontsize=10)
        ax.set_xlabel("generation (all k attempts in sequence)")
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
    axes[0].set_ylabel("conflicting edges (fitness, lower is better)")
    return len(with_history)


def save_picture(path: str, items: Sequence[Tuple[str, Graph, Optional[Sequence[int]]]],
                 layout: Optional[Layout] = None, dpi: int = 150) -> None:
    """Save one PNG with a panel per item: [(title, graph, colouring), ...].

    Used by the GUI "Save image" button and by the report scripts. The
    format follows the extension (.png, .svg, .pdf).
    """
    if not items:
        raise ValueError("nothing to save")
    n = len(items)
    fig = new_figure(5.0 * n, 4.6)
    axes = fig.subplots(1, n, squeeze=False)[0]
    for ax, (title, graph, colouring) in zip(axes, items):
        draw_graph(ax, graph, colouring, layout, title)
    fig.savefig(path, dpi=dpi)
