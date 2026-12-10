"""Charts and tables for the report (owner: M6).

    python -m src.evaluation.plots

reads results/raw/*.csv (written by experiments.py) and writes
    results/figures/*.png
    results/tables/*.md and *.csv
Every figure/table can be rebuilt from the raw CSVs; nothing is typed by hand.
"""
from __future__ import annotations

import csv
import os
import statistics
from typing import Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from . import experiments as ex  # noqa: E402

FIG_DIR = os.path.join(ex.RESULTS_DIR, "figures")
TAB_DIR = os.path.join(ex.RESULTS_DIR, "tables")
COLOURS = {"backtracking": "#4C72B0", "ga": "#DD8452", "ma": "#55A868"}
NAMES = {"backtracking": "Backtracking", "ga": "GA", "ma": "MA"}


def _have(name: str) -> bool:
    return os.path.exists(os.path.join(ex.RAW_DIR, name + ".csv"))


def _fmt(v, nd=2):
    if v is None or v == "":
        return "-"
    if isinstance(v, float):
        return f"{v:.{nd}f}"
    return str(v)


def _save_table(name: str, header: List[str], rows: List[List], note: str = ""):
    os.makedirs(TAB_DIR, exist_ok=True)
    with open(os.path.join(TAB_DIR, name + ".csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    md = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    md += ["| " + " | ".join(_fmt(c) for c in r) + " |" for r in rows]
    with open(os.path.join(TAB_DIR, name + ".md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n" + (("\n" + note + "\n") if note else ""))


def _fig(name: str, fig):
    os.makedirs(FIG_DIR, exist_ok=True)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, name + ".png"), dpi=150)
    plt.close(fig)


def _order(instances: List[str]) -> List[str]:
    from .benchmarks import BENCHMARKS
    names = [b.name for b in BENCHMARKS]
    return sorted(instances, key=lambda x: names.index(x) if x in names else 99)


# --------------------------------------------------------------------------
# BT vs GA vs MA
# --------------------------------------------------------------------------
def compare_outputs():
    if not _have("compare"):
        return
    summ = ex.summarise(ex.read_rows("compare"), keys=("instance", "algorithm"))
    by = {(s["instance"], s["algorithm"]): s for s in summ}
    insts = _order(sorted({s["instance"] for s in summ}))

    # table: one row per instance and algorithm
    rows = []
    for i in insts:
        for a in ("backtracking", "ga", "ma"):
            s = by.get((i, a))
            if not s:
                continue
            chi = s["reference"]
            ref = _fmt(chi, 0) + ("" if s["reference_is_known_chi"] else "*")
            if a == "backtracking":
                colours = "no colouring" if s["success_rate"] == 0 else _fmt(s["best_colours"], 0)
                lb = _fmt(s["lower_bound"], 0)
                work = f"{_fmt(s['mean_nodes'], 0)} nodes"
                outcome = ("PROVED optimal" if s["status_solved"] == 1 else f"timeout, chi >= {lb}")
            else:
                colours = (f"{_fmt(s['mean_colours'])} +- {_fmt(s['std_colours'])} "
                           f"(best {_fmt(s['best_colours'], 0)}, worst {_fmt(s['worst_colours'], 0)})")
                work = f"{_fmt(s['mean_generations'], 0)} gen / {_fmt(s['mean_evaluations'], 0)} evals"
                if a == "ma":
                    work += f" + {_fmt(s['mean_ls_steps'], 0)} LS steps"
                outcome = f"hit {int(round(s['hit_rate'] * s['runs']))}/{s['runs']}"
            rows.append([i, ref, NAMES[a], colours, _fmt(s["success_rate"] * 100, 0) + "%",
                         outcome, _fmt(s["mean_time"]), work])
    _save_table("compare", ["Instance", "chi (ref)", "Algorithm", "Colours (valid runs)",
                            "Valid", "Outcome", "Mean time (s)", "Work"], rows,
                "chi (ref): published chromatic number; `*` = no published value, best colouring "
                "found by any run (an upper bound only). hit = runs that reached the reference. "
                "All colourings were checked by the shared validator.")

    # figure 1: mean colours
    fig, ax = plt.subplots(figsize=(11, 4.6))
    w = 0.26
    for j, a in enumerate(("backtracking", "ga", "ma")):
        xs, ys, es, fails = [], [], [], []
        for k, i in enumerate(insts):
            s = by.get((i, a))
            if s is None:
                continue
            x = k + (j - 1) * w
            if s["mean_colours"] is None:
                fails.append(x)
            else:
                xs.append(x); ys.append(s["mean_colours"]); es.append(s["std_colours"] or 0)
        ax.bar(xs, ys, w, yerr=es, capsize=2, color=COLOURS[a], label=NAMES[a])
        if fails:
            ax.scatter(fails, [0.4] * len(fails), marker="x", s=60, color="k",
                       label="Backtracking: timeout, no colouring" if a == "backtracking" else None, zorder=5)
    for k, i in enumerate(insts):
        r = by[(i, "ga")]["reference"]
        if r is not None:
            ax.plot([k - 0.45, k + 0.45], [r, r], color="red", lw=1.6,
                    label="chi / best known" if k == 0 else None)
    ax.set_xticks(range(len(insts)))
    ax.set_xticklabels(insts, rotation=30, ha="right")
    ax.set_ylabel("colours used (mean +- std over seeds)")
    ax.set_title(f"Colours used, same time limit ({ex.TIME_LIMIT:.0f} s) for every algorithm")
    ax.legend(ncol=2, fontsize=8)
    _fig("compare_colours", fig)

    # figure 2: runtime
    fig, ax = plt.subplots(figsize=(11, 4.2))
    for j, a in enumerate(("backtracking", "ga", "ma")):
        xs = [k + (j - 1) * w for k, i in enumerate(insts) if (i, a) in by]
        ys = [max(by[(i, a)]["mean_time"], 1e-3) for i in insts if (i, a) in by]
        ax.bar(xs, ys, w, color=COLOURS[a], label=NAMES[a])
    ax.set_yscale("log")
    ax.set_xticks(range(len(insts)))
    ax.set_xticklabels(insts, rotation=30, ha="right")
    ax.set_ylabel("mean runtime (s, log scale)")
    ax.set_title("Runtime until the solver stopped (a bar at the time limit = timeout)")
    ax.legend(fontsize=8)
    _fig("compare_runtime", fig)


# --------------------------------------------------------------------------
# factor studies
# --------------------------------------------------------------------------
def factor_outputs():
    if not _have("factors"):
        return
    rows = ex.read_rows("factors")
    for algo in ("ga", "ma"):
        rs = [r for r in rows if r["algorithm"] == algo]
        if not rs:
            continue
        for inst in sorted({r["instance"] for r in rs}):
            sub = [r for r in rs if r["instance"] == inst]
            summ = ex.summarise(sub, keys=("setting",))
            order = list(dict.fromkeys(r["setting"] for r in sub))
            tab = []
            for s in sorted(summ, key=lambda s: order.index(s["setting"])):
                tab.append([s["setting"], _fmt(s["mean_colours"]), _fmt(s["std_colours"]),
                            _fmt(s["best_colours"], 0), _fmt(s["worst_colours"], 0),
                            _fmt(s["hit_rate"] * 100 if s["hit_rate"] is not None else None, 0) + "%",
                            _fmt(s["mean_time"]), _fmt(s["mean_evaluations"], 0)])
            _save_table(f"factors_{algo}_{inst}",
                        ["Setting", "Mean colours", "Std", "Best", "Worst", "Hit chi", "Mean time (s)", "Mean evals"],
                        tab, f"{algo.upper()} on {inst}, {len(sub) // len(order)} seeds per setting, "
                             f"time limit {ex.FACTOR_TIME_LIMIT:.0f} s. Fewer colours is better.")
            # figure: one panel per factor
            factors = list(dict.fromkeys(s.split("=")[0] for s in order))
            ncol = 3 if len(factors) > 4 else len(factors)
            nrow = (len(factors) + ncol - 1) // ncol
            fig, axes = plt.subplots(nrow, ncol, figsize=(3.6 * ncol, 3.8 * nrow), sharey=True, squeeze=False)
            for ax in axes.flat[len(factors):]:
                ax.axis("off")
            for ax, f in zip(axes.flat, factors):
                labs = [s for s in order if s.startswith(f + "=")]
                data = [[float(r["colours"]) for r in sub if r["setting"] == s and r["valid"] == "True"]
                        for s in labs]
                ax.boxplot(data, widths=0.55, patch_artist=True,
                           boxprops=dict(facecolor=COLOURS[algo], alpha=0.6))
                ax.set_xticks(range(1, len(labs) + 1))
                ax.set_xticklabels([s.split("=", 1)[1].replace(",", "\n").replace(":", "=") for s in labs],
                                   fontsize=7)
                ax.set_title(f, fontsize=10)
                ax.grid(axis="y", alpha=0.3)
            for r_ in range(nrow):
                axes[r_][0].set_ylabel("colours used (lower is better)")
            fig.suptitle(f"{algo.upper()} on {inst}: one factor at a time (10 seeds each)")
            _fig(f"factors_{algo}_{inst}", fig)


def ls_outputs():
    if not _have("ls"):
        return
    rows = ex.read_rows("ls")
    for inst in sorted({r["instance"] for r in rows}):
        sub = [r for r in rows if r["instance"] == inst]
        summ = {s["setting"]: s for s in ex.summarise(sub, keys=("setting",))}
        order = list(dict.fromkeys(r["setting"] for r in sub))
        tab = [[s, _fmt(summ[s]["mean_colours"]), _fmt(summ[s]["std_colours"]),
                _fmt(summ[s]["best_colours"], 0), _fmt(summ[s]["mean_time"]),
                _fmt(summ[s]["mean_generations"], 0), _fmt(summ[s]["mean_evaluations"], 0),
                _fmt(summ[s]["mean_ls_steps"], 0)] for s in order]
        _save_table(f"ls_{inst}", ["Setting", "Mean colours", "Std", "Best", "Mean time (s)",
                                   "Mean gens", "Mean evals", "Mean LS steps"], tab,
                    f"MA on {inst}. rate=* uses steps=50; steps=* uses rate=0.2. rate=0.0 is a plain GA.")
        fig, axes = plt.subplots(1, 2, figsize=(9, 4))
        for ax, pref, title in ((axes[0], "rate=", "local_search_rate (steps=50)"),
                                (axes[1], "steps=", "local_search_steps (rate=0.2)")):
            labs = [s for s in order if s.startswith(pref)]
            data = [[float(r["colours"]) for r in sub if r["setting"] == s and r["valid"] == "True"] for s in labs]
            ax.boxplot(data, widths=0.55, patch_artist=True, boxprops=dict(facecolor=COLOURS["ma"], alpha=0.6))
            ax.set_xticks(range(1, len(labs) + 1))
            ax.set_xticklabels([s.split("=")[1] for s in labs])
            ax.set_title(title)
            ax.set_ylabel("colours used")
            ax.grid(axis="y", alpha=0.3)
        fig.suptitle(f"MA local-search parameters on {inst} (10 seeds each)")
        _fig(f"ls_{inst}", fig)


# --------------------------------------------------------------------------
# backtracking pruning
# --------------------------------------------------------------------------
def bt_outputs():
    if not _have("bt_pruning"):
        return
    rows = ex.read_rows("bt_pruning")
    insts = list(dict.fromkeys(r["instance"] for r in rows))
    variants = list(ex.BT_VARIANTS)
    cell = {(r["instance"], r["setting"]): r for r in rows}
    tab = []
    for i in insts:
        line = [i]
        for v in variants:
            r = cell.get((i, v))
            line.append("-" if r is None else (f"{int(float(r['nodes'])):,}" if r["status"] == "solved"
                                                else f">{int(float(r['nodes'])):,} (timeout)"))
        tab.append(line)
    _save_table("bt_pruning", ["Instance"] + variants, tab,
                "Search nodes until the chromatic number was proved (k = 1, 2, ... all exhausted). "
                "Same exact algorithm in every column; only vertex ordering / symmetry breaking differ.")
    fig, ax = plt.subplots(figsize=(10, 4.2))
    w = 0.2
    palette = ["#999999", "#4C72B0", "#C44E52", "#55A868"]
    for j, v in enumerate(variants):
        ys = [max(float(cell[(i, v)]["nodes"]), 1) if (i, v) in cell else 1 for i in insts]
        ax.bar([k + (j - 1.5) * w for k in range(len(insts))], ys, w, label=v, color=palette[j])
    ax.set_yscale("log")
    ax.set_xticks(range(len(insts)))
    ax.set_xticklabels(insts, rotation=30, ha="right")
    ax.set_ylabel("search nodes (log scale)")
    ax.set_title("Backtracking: effect of vertex ordering and symmetry breaking")
    ax.legend(fontsize=8)
    _fig("bt_pruning", fig)


# --------------------------------------------------------------------------
# performance across generations
# --------------------------------------------------------------------------
def curve_outputs():
    path = os.path.join(ex.RAW_DIR, "curves.csv")
    if not os.path.exists(path):
        return
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    cases = list(dict.fromkeys((r["instance"], r["k"]) for r in rows))
    summary = []
    fig, axes = plt.subplots(2, len(cases), figsize=(5 * len(cases), 7), squeeze=False)
    for c, (inst, k) in enumerate(cases):
        for algo in ("ga", "ma"):
            runs: Dict[str, Dict[int, tuple]] = {}
            totals, times = [], []
            for r in rows:
                if r["instance"] == inst and r["k"] == k and r["algorithm"] == algo:
                    runs.setdefault(r["seed"], {})[int(r["gen"])] = (float(r["best_conflicts"]), float(r["avg_conflicts"]))
                    totals.append((r["seed"], float(r["total_evaluations"]), float(r["runtime_sec"])))
            if not runs:
                continue
            last = max(max(g) for g in runs.values())
            xs = list(range(last + 1))
            best = [[g.get(x, g[max(g)])[0] for x in xs] for g in runs.values()]   # pad: converged -> last value
            avg = [[g.get(x, g[max(g)])[1] for x in xs] for g in runs.values()]
            mb = [statistics.fmean(col) for col in zip(*best)]
            lo = [min(col) for col in zip(*best)]
            hi = [max(col) for col in zip(*best)]
            ma_ = [statistics.fmean(col) for col in zip(*avg)]
            ax = axes[0][c]
            ax.plot(xs, mb, color=COLOURS[algo], label=f"{NAMES[algo]} best (mean)")
            ax.fill_between(xs, lo, hi, color=COLOURS[algo], alpha=0.18)
            ax2 = axes[1][c]
            ax2.plot(xs, ma_, color=COLOURS[algo], label=f"{NAMES[algo]} population average")
            solved = sum(1 for g in runs.values() if g[max(g)][0] == 0)
            seeds_t = {s: t for s, _, t in totals}
            summary.append([inst, k, NAMES[algo], f"{solved}/{len(runs)}",
                            _fmt(statistics.fmean(
                                [max(g) for g in runs.values() if g[max(g)][0] == 0]) if solved else None, 0),
                            _fmt(statistics.fmean(seeds_t.values()))])
        axes[0][c].set_title(f"{inst}, k = {k}: best conflicts")
        axes[1][c].set_title(f"{inst}, k = {k}: average conflicts")
        for r_ in (0, 1):
            axes[r_][c].set_xlabel("generation")
            axes[r_][c].set_ylabel("conflicting edges")
            axes[r_][c].legend(fontsize=8)
            axes[r_][c].grid(alpha=0.3)
    fig.suptitle("Performance across generations (fixed k, mean of seeds; band = min..max)")
    _fig("convergence", fig)
    _save_table("convergence", ["Instance", "k", "Algorithm", "Seeds reaching 0 conflicts",
                                "Mean generations to 0 (solved runs)", "Mean runtime (s)"], summary,
                "Fixed palette size k, up to 300 generations, default parameters. "
                "MA does more work per generation (local search), see the runtime column.")

    hp = os.path.join(ex.RAW_DIR, "solver_history.csv")
    if os.path.exists(hp):
        with open(hp, newline="", encoding="utf-8") as f:
            hr = list(csv.DictReader(f))
        insts = list(dict.fromkeys(r["instance"] for r in hr))
        fig, axes = plt.subplots(1, len(insts), figsize=(6 * len(insts), 4), squeeze=False)
        for ax, inst in zip(axes[0], insts):
            for algo in ("ga", "ma"):
                pts = [(int(r["gen"]), float(r["best_conflicts"]), int(r["k"])) for r in hr
                       if r["instance"] == inst and r["algorithm"] == algo]
                ax.plot([p[0] for p in pts], [p[1] for p in pts], color=COLOURS[algo], label=NAMES[algo], lw=1.2)
            ax.set_title(f"{inst}: full solver run (seed 1)\nconflicts restart each time k is lowered")
            ax.set_xlabel("generation (all k stages in a row)")
            ax.set_ylabel("best conflicts")
            ax.legend()
            ax.grid(alpha=0.3)
        _fig("solver_history", fig)


# --------------------------------------------------------------------------
# equal-time check
# --------------------------------------------------------------------------
def longrun_outputs():
    if not (_have("longrun") and _have("compare")):
        return
    long_rows = ex.read_rows("longrun")
    insts = _order(sorted({r["instance"] for r in long_rows}))
    base = [r for r in ex.read_rows("compare") if r["instance"] in insts and r["algorithm"] in ("ga", "ma")]
    for r in base:
        r["setting"] = "default"
    tab, labels, means = [], [], {}
    for inst in insts:
        for algo in ("ga", "ma"):
            for setting, desc in (("default", "500 generations"), ("long", f"{ex.LONG_GENERATIONS} generations")):
                src = base if setting == "default" else long_rows
                sub = [r for r in src if r["instance"] == inst and r["algorithm"] == algo
                       and r["setting"] == setting]
                if not sub:
                    continue
                s_ = ex.summarise(sub, keys=("instance", "algorithm", "setting"))[0]
                tab.append([inst, NAMES[algo], desc, _fmt(s_["mean_colours"]), _fmt(s_["std_colours"]),
                            _fmt(s_["best_colours"], 0), _fmt(s_["worst_colours"], 0),
                            _fmt(s_["mean_time"]), _fmt(s_["mean_evaluations"], 0)])
                means[(inst, algo, setting)] = s_["mean_colours"]
    _save_table("longrun", ["Instance", "Algorithm", "Generation budget", "Mean colours", "Std",
                            "Best", "Worst", "Mean time (s)", "Mean evals"], tab,
                f"Time limit {ex.TIME_LIMIT:.0f} s for every row. With the large budget the TIME limit "
                "stops the run, so GA and MA get (almost) the same wall-clock time.")
    fig, ax = plt.subplots(figsize=(7, 4))
    w = 0.2
    combos = [("ga", "default"), ("ga", "long"), ("ma", "default"), ("ma", "long")]
    hatch = {"default": "", "long": "//"}
    for j, (algo, setting) in enumerate(combos):
        ax.bar([k + (j - 1.5) * w for k in range(len(insts))],
               [means.get((i, algo, setting), 0) or 0 for i in insts], w, color=COLOURS[algo],
               hatch=hatch[setting], edgecolor="white",
               label=f"{NAMES[algo]} ({'500 gen' if setting == 'default' else 'long run'})")
    ax.set_xticks(range(len(insts)))
    ax.set_xticklabels(insts)
    ax.set_ylabel("mean colours (lower is better)")
    ax.set_title("Equal-time check: does a bigger GA budget close the gap to MA?")
    ax.legend(fontsize=8)
    _fig("longrun", fig)


# --------------------------------------------------------------------------
# E1b: the nine small example graphs
# --------------------------------------------------------------------------
def examples_outputs():
    if not _have("examples"):
        return
    rows = ex.read_rows("examples")
    summ = {(x["instance"], x["algorithm"]): x for x in ex.summarise(rows, keys=("instance", "algorithm"))}
    insts = list(dict.fromkeys(r["instance"] for r in rows))
    from .benchmarks import load_examples
    size = {n: (g.n, g.num_edges) for n, g, _ in load_examples()}
    tab = []
    for i in insts:
        b, g_, m_ = summ[(i, "backtracking")], summ[(i, "ga")], summ[(i, "ma")]
        tab.append([i, size[i][0], size[i][1], _fmt(b["chi_known"], 0), _fmt(b["best_colours"], 0),
                    f"{_fmt(g_['mean_colours'])} ({int(round(g_['hit_rate'] * g_['runs']))}/{g_['runs']})",
                    f"{_fmt(m_['mean_colours'])} ({int(round(m_['hit_rate'] * m_['runs']))}/{m_['runs']})"])
    _save_table("examples", ["Graph", "V", "E", "Known chi", "Backtracking", "GA mean (hit)", "MA mean (hit)"],
                tab, "The nine example graphs of data/examples, 10 seeds, 10 s limit. hit = runs that reached the known chi.")


# --------------------------------------------------------------------------
# E2: SEPARATE figures per algorithm and graph
# --------------------------------------------------------------------------
def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def separate_history_outputs():
    """One figure per algorithm per graph from a full solver run (result.history):
    left = whole run (sawtooth, dotted line where k is lowered),
    right = only the last phase (the final k, i.e. the hardest one)."""
    path = os.path.join(ex.RAW_DIR, "histories.csv")
    if not os.path.exists(path):
        return
    rows = _read(path)
    for inst in list(dict.fromkeys(r["instance"] for r in rows)):
        for algo in ("ga", "ma"):
            rs = [r for r in rows if r["instance"] == inst and r["algorithm"] == algo]
            if not rs:
                continue
            gens = list(range(len(rs)))
            best = [float(r["best_conflicts"]) for r in rs]
            avg = [float(r["avg_conflicts"]) for r in rs]
            ks = [int(r["k"]) for r in rs]
            fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
            ax = axes[0]
            ax.plot(gens, avg, color=COLOURS[algo], alpha=0.45, label="average conflicts")
            ax.plot(gens, best, color=COLOURS[algo], lw=1.6, label="best conflicts")
            for i in range(1, len(ks)):
                if ks[i] != ks[i - 1]:
                    ax.axvline(i, color="grey", ls=":", lw=0.8)
            ax.set_title(f"whole run (k lowered {len(set(ks)) - 1} times)")
            ax.set_xlabel("generation (all k stages in a row)")
            ax.set_ylabel("conflicting edges")
            ax.legend(fontsize=8); ax.grid(alpha=0.3)
            last = [i for i, k in enumerate(ks) if k == ks[-1]]
            ax = axes[1]
            ax.plot(range(len(last)), [avg[i] for i in last], color=COLOURS[algo], alpha=0.45, label="average conflicts")
            ax.plot(range(len(last)), [best[i] for i in last], color=COLOURS[algo], lw=1.6, label="best conflicts")
            ax.set_title(f"last phase only (k = {ks[-1]}, the final stage)")
            ax.set_xlabel("generation within this phase")
            ax.legend(fontsize=8); ax.grid(alpha=0.3)
            fin = rs[0]["final_colours"]
            fig.suptitle(f"{NAMES[algo]} on {inst} (seed 1): final result {fin if fin else 'none'} colours, "
                         f"{rs[0]['runtime_sec']} s")
            _fig(f"{algo}_convergence_{inst}", fig)


def separate_fixedk_outputs():
    """Mean best/average conflicts for a FIXED k, one figure per algorithm per graph."""
    path = os.path.join(ex.RAW_DIR, "curves.csv")
    if not os.path.exists(path):
        return
    rows = _read(path)
    for inst, k in list(dict.fromkeys((r["instance"], r["k"]) for r in rows)):
        for algo in ("ga", "ma"):
            runs: Dict[str, Dict[int, tuple]] = {}
            for r in rows:
                if r["instance"] == inst and r["k"] == k and r["algorithm"] == algo:
                    runs.setdefault(r["seed"], {})[int(r["gen"])] = (float(r["best_conflicts"]), float(r["avg_conflicts"]))
            if not runs:
                continue
            last = max(max(g) for g in runs.values())
            xs = list(range(last + 1))
            best = [[g.get(x, g[max(g)])[0] for x in xs] for g in runs.values()]
            avg = [[g.get(x, g[max(g)])[1] for x in xs] for g in runs.values()]
            fig, ax = plt.subplots(figsize=(6.4, 3.9))
            mb = [statistics.fmean(c) for c in zip(*best)]
            ax.plot(xs, mb, color=COLOURS[algo], lw=1.8, label="best (mean of seeds)")
            ax.fill_between(xs, [min(c) for c in zip(*best)], [max(c) for c in zip(*best)],
                            color=COLOURS[algo], alpha=0.18, label="best (min..max)")
            ax.plot(xs, [statistics.fmean(c) for c in zip(*avg)], color="grey", lw=1.2, ls="--",
                    label="population average (mean)")
            ax.set_xlabel("generation"); ax.set_ylabel("conflicting edges")
            ax.set_title(f"{NAMES[algo]} on {inst}, fixed k = {k} ({len(runs)} seeds)")
            ax.legend(fontsize=8); ax.grid(alpha=0.3)
            _fig(f"{algo}_fixedk_{inst}", fig)


# --------------------------------------------------------------------------
# final defaults, chosen from E3 and E4
# --------------------------------------------------------------------------
DEFAULTS = {"selection": "tournament", "crossover": "one_point", "mutation": "conflict_directed",
            "population": "100", "survivors": "generational", "elitism": "2"}


def defaults_outputs():
    """For each factor: the level with the lowest average mean-colours over the graphs,
    compared with the current default.  `clear` = the gain is larger than the larger
    standard deviation (otherwise: no visible difference, keep the default)."""
    if not _have("factors"):
        return
    rows = ex.read_rows("factors")
    graphs = [g for g in dict.fromkeys(r["instance"] for r in rows)
              if any(r["instance"] == g and r["setting"].startswith("population=population_size:20") for r in rows)]
    tab = []
    for algo in ("ga", "ma"):
        per_graph = {}
        for g in graphs:
            sub = [r for r in rows if r["instance"] == g and r["algorithm"] == algo]
            per_graph[g] = {s["setting"]: s for s in ex.summarise(sub, keys=("setting",))}
        for factor, options in ex.FACTORS.items():
            labels = [ex._label(factor, c) for c in options]
            level_name = lambda lab: lab.split(":", 1)[1].split(",")[0] if factor not in ("population", "elitism") else lab.split(":")[-1]
            stats = {}
            for lab in labels:
                ms = [per_graph[g][lab]["mean_colours"] for g in graphs if lab in per_graph[g]
                      and per_graph[g][lab]["mean_colours"] is not None]
                sd = [per_graph[g][lab]["std_colours"] or 0 for g in graphs if lab in per_graph[g]]
                if ms:
                    stats[lab] = (statistics.fmean(ms), max(sd))
            if not stats:
                continue
            dflt = next((l for l in labels if level_name(l).replace("elitism_count:", "") == DEFAULTS[factor]), labels[0])
            best = min(stats, key=lambda l: stats[l][0])
            gain = stats[dflt][0] - stats[best][0]
            clear = "yes" if gain > max(stats[dflt][1], stats[best][1]) else "no (within noise)"
            tab.append([algo.upper(), factor, level_name(dflt), _fmt(stats[dflt][0]),
                        level_name(best), _fmt(stats[best][0]), _fmt(gain), clear])
    _save_table("defaults", ["Algo", "Factor", "Current default", "Mean colours", "Best level",
                             "Mean colours", "Gain", "Clear gain?"], tab,
                "Mean colours averaged over the E3 graphs (" + ", ".join(graphs) + "). "
                "Clear gain = larger than the larger standard deviation of the two settings. "
                "Change a default only where the gain is clear AND the same level is not worse for the other algorithm.")


def main():
    compare_outputs()
    factor_outputs()
    ls_outputs()
    bt_outputs()
    curve_outputs()
    longrun_outputs()
    examples_outputs()
    separate_history_outputs()
    separate_fixedk_outputs()
    defaults_outputs()
    print("figures ->", FIG_DIR, "\ntables  ->", TAB_DIR)


if __name__ == "__main__":
    main()
