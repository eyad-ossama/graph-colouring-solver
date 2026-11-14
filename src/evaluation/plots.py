"""Generate publication-ready plots from results/ for the final report (owner: M6).

Usage:
    py -m src.evaluation.plots
"""
from __future__ import annotations

import csv
import json
import os
from typing import Any, Dict, List

import matplotlib.pyplot as plt

RESULTS_DIR = "results"
FIGURES_DIR = os.path.join(RESULTS_DIR, "figures")


def _read_csv(path: str) -> List[Dict[str, str]]:
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def plot_evolution_curves() -> None:
    hist_path = os.path.join(RESULTS_DIR, "evolution_history.json")
    if not os.path.exists(hist_path):
        return
    with open(hist_path, "r", encoding="utf-8") as f:
        data: Dict[str, Any] = json.load(f)

    names = [k for k in data if data[k]["ga"]["history"] or data[k]["ma"]["history"]]
    if not names:
        return

    fig, axes = plt.subplots(1, len(names), figsize=(4.5 * len(names), 3.8), dpi=300)
    if len(names) == 1:
        axes = [axes]

    for ax, name in zip(axes, names):
        ga_h = data[name]["ga"]["history"]
        ma_h = data[name]["ma"]["history"]

        if ga_h:
            ax.plot([r["gen"] for r in ga_h], [r["best_conflicts"] for r in ga_h],
                    label=f"GA Best (k={data[name]['ga']['num_colours']})", color="#059669", linewidth=1.8)
            ax.plot([r["gen"] for r in ga_h], [r["avg_conflicts"] for r in ga_h],
                    label="GA Avg", color="#6ee7b7", linestyle="--", linewidth=1.2)
        if ma_h:
            ax.plot([r["gen"] for r in ma_h], [r["best_conflicts"] for r in ma_h],
                    label=f"MA Best (k={data[name]['ma']['num_colours']})", color="#d97706", linewidth=2.0)
            ax.plot([r["gen"] for r in ma_h], [r["avg_conflicts"] for r in ma_h],
                    label="MA Avg", color="#fcd34d", linestyle=":", linewidth=1.3)

        ax.set_title(f"Instance: {name}", fontsize=10, fontweight="bold")
        ax.set_xlabel("Generation", fontsize=9)
        ax.set_ylabel("Conflicts (Fitness)", fontsize=9)
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=7.5, loc="upper right")

    fig.suptitle("Evolution of Best & Average Conflicts Across Generations (GA vs MA)", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES_DIR, "fig1_ga_vs_ma_convergence.png"))
    plt.close(fig)


def plot_benchmark_colours() -> None:
    sum_path = os.path.join(RESULTS_DIR, "main_summary.csv")
    if not os.path.exists(sum_path):
        return
    rows = [r for r in _read_csv(sum_path) if r["suite"] == "benchmarks"]
    graphs = list(dict.fromkeys(r["graph"] for r in rows))
    if not graphs:
        return

    lookup = {(r["graph"], r["algorithm"]): r for r in rows}
    x = list(range(len(graphs)))
    width = 0.25

    def _val(g: str, algo: str) -> float:
        raw = lookup.get((g, algo), {}).get("mean_colours", "0")
        try:
            return float(raw)
        except ValueError:
            return 0.0

    bt_vals = [_val(g, "Backtracking") for g in graphs]
    ga_vals = [_val(g, "GA") for g in graphs]
    ma_vals = [_val(g, "MA") for g in graphs]
    chi_vals = [float(lookup[(g, "GA")]["known_chi"] or 0) for g in graphs]

    fig, ax = plt.subplots(figsize=(10, 4.5), dpi=300)
    ax.bar([i - width for i in x], bt_vals, width, label="Backtracking (0 = Timeout)", color="#7c3aed")
    ax.bar(x, ga_vals, width, label="Genetic Algorithm (Mean k)", color="#059669")
    ax.bar([i + width for i in x], ma_vals, width, label="Memetic Algorithm (Mean k)", color="#d97706")

    for i, c in enumerate(chi_vals):
        if c > 0:
            ax.plot([i - 0.38, i + 0.38], [c, c], color="#dc2626", linestyle="--", linewidth=1.8,
                    label="Optimal χ(G)" if i == 0 else "")

    ax.set_xticks(x)
    ax.set_xticklabels(graphs, rotation=25, ha="right", fontsize=8.5)
    ax.set_ylabel("Number of Colours Used (Lower is Better)", fontsize=9.5)
    ax.set_title("Benchmark Comparison: Colours Found vs Optimal Chromatic Number χ(G)", fontsize=11.5, fontweight="bold")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=8.5)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES_DIR, "fig2_benchmarks_colours_comparison.png"))
    plt.close(fig)


def plot_parameter_sensitivity() -> None:
    sens_path = os.path.join(RESULTS_DIR, "parameter_sensitivity.csv")
    if not os.path.exists(sens_path):
        return
    rows = _read_csv(sens_path)

    groups = [
        ("population_size", "Population Size (GA)", "#1d4ed8"),
        ("elitism_count", "Elitism Count (GA)", "#059669"),
        ("local_search_rate", "MA Local Search Rate (0 = GA)", "#d97706"),
        ("local_search_steps", "MA Local Search Steps", "#be123c"),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(9.5, 6.5), dpi=300)
    for ax, (factor, title, color) in zip(axes.flat, groups):
        sub = [r for r in rows if r["factor"] == factor]
        labels = [r["value"] for r in sub]
        means = [float(r["mean_colours"]) for r in sub]
        stds = [float(r["std_colours"]) for r in sub]

        ax.errorbar(labels, means, yerr=stds, fmt="-o", color=color, linewidth=2, capsize=4)
        ax.set_title(title, fontsize=10, fontweight="bold")
        ax.set_ylabel("Mean Colours (myciel4, 10 seeds)", fontsize=8.5)
        ax.grid(True, alpha=0.3)

    fig.suptitle("One-Factor-at-a-Time Parameter Sensitivity Analysis", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES_DIR, "fig3_parameter_sensitivity.png"))
    plt.close(fig)


def main() -> None:
    os.makedirs(FIGURES_DIR, exist_ok=True)
    plot_evolution_curves()
    plot_benchmark_colours()
    plot_parameter_sensitivity()
    print(f"[DONE] Figures saved inside '{FIGURES_DIR}/'.")


if __name__ == "__main__":
    main()