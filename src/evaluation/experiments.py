"""Automated benchmark evaluation & parameter sensitivity experiments (owner: M6).

Usage:
    py -m src.evaluation.experiments                    # Full 10-seed benchmark suite
    py -m src.evaluation.experiments --quick            # Fast 3-seed verification run
    py -m src.evaluation.experiments --sensitivity-only # Run part [3/3] only (10 seeds)
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
from typing import Any, Dict, List, Optional, Tuple

from src.algorithms import backtracking, genetic_algorithm, memetic_algorithm
from src.core.graph_io import load_graph
from src.core.result import (
    CROSSOVERS,
    GAConfig,
    MAConfig,
    MUTATIONS,
    SELECTIONS,
    SURVIVORS,
)
from src.evaluation.setup_benchmarks import generate_all_benchmarks

RESULTS_DIR = "results"


def _load_dataset(folder: str) -> List[Tuple[str, str, Any, Optional[int]]]:
    chi_path = os.path.join(folder, "expected_chi.json")
    expected: Dict[str, int] = {}
    if os.path.exists(chi_path):
        with open(chi_path, "r", encoding="utf-8") as f:
            expected = json.load(f)

    items = []
    for fname in sorted(os.listdir(folder)):
        if fname.endswith((".txt", ".col")):
            stem = os.path.splitext(fname)[0]
            g = load_graph(os.path.join(folder, fname))
            items.append((stem, os.path.basename(folder), g, expected.get(stem)))
    return items


def _graph_size(g: Any) -> Tuple[int, int]:
    n = getattr(g, "n", len(getattr(g, "adj", [])))
    m = len(getattr(g, "edges", []))
    return n, m


def _write_csv(path: str, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def run_main_comparison(datasets: List[Tuple[str, str, Any, Optional[int]]], seeds: List[int]) -> None:
    print("\n=== [1/3] Running Main Comparison (Backtracking vs GA vs MA) ===")
    raw_rows: List[Dict[str, Any]] = []
    summary_rows: List[Dict[str, Any]] = []

    for name, suite, g, known_chi in datasets:
        n, m = _graph_size(g)
        t_limit = 3.0 if suite == "examples" else 5.0
        gens = 200 if suite == "examples" else 300
        pop = 60 if suite == "examples" else 80
        print(f"  -> {suite}/{name} (V={n}, E={m}, chi={known_chi}) ...")

        # 1. Backtracking (deterministic, 1 run)
        bt_res = backtracking.solve(g, time_limit=t_limit)
        raw_rows.append({
            "suite": suite, "graph": name, "vertices": n, "edges": m,
            "known_chi": known_chi or "", "algorithm": "backtracking", "seed": 0,
            "status": bt_res.status, "is_valid": bt_res.is_valid,
            "num_colours": bt_res.num_colours if bt_res.is_valid else "",
            "runtime_sec": round(bt_res.runtime_sec, 6),
            "effort": bt_res.stats.get("nodes", 0),
        })
        summary_rows.append({
            "suite": suite, "graph": name, "vertices": n, "edges": m,
            "known_chi": known_chi or "", "algorithm": "Backtracking",
            "valid_rate": "100%" if bt_res.is_valid else "0%",
            "best_colours": bt_res.num_colours if bt_res.is_valid else "Timeout",
            "mean_colours": bt_res.num_colours if bt_res.is_valid else "Timeout",
            "std_colours": 0.0,
            "mean_runtime_sec": round(bt_res.runtime_sec, 4),
            "mean_effort": bt_res.stats.get("nodes", 0),
        })

        # 2. GA and MA across multiple seeds
        for algo_label, solver_fn, cfg_cls in [
            ("GA", genetic_algorithm.solve, GAConfig),
            ("MA", memetic_algorithm.solve, MAConfig),
        ]:
            valid_cols: List[int] = []
            runtimes: List[float] = []
            efforts: List[int] = []

            for s in seeds:
                cfg = cfg_cls(population_size=pop, generations=gens, seed=s)
                res = solver_fn(g, config=cfg, time_limit=t_limit)
                effort_val = res.stats.get("evaluations", res.stats.get("generations", 0))
                raw_rows.append({
                    "suite": suite, "graph": name, "vertices": n, "edges": m,
                    "known_chi": known_chi or "", "algorithm": algo_label.lower(), "seed": s,
                    "status": res.status, "is_valid": res.is_valid,
                    "num_colours": res.num_colours if res.is_valid else "",
                    "runtime_sec": round(res.runtime_sec, 6),
                    "effort": effort_val,
                })
                runtimes.append(res.runtime_sec)
                efforts.append(effort_val)
                if res.is_valid:
                    valid_cols.append(res.num_colours)

            v_rate = int(round(100 * len(valid_cols) / len(seeds)))
            summary_rows.append({
                "suite": suite, "graph": name, "vertices": n, "edges": m,
                "known_chi": known_chi or "", "algorithm": algo_label,
                "valid_rate": f"{v_rate}%",
                "best_colours": min(valid_cols) if valid_cols else "N/A",
                "mean_colours": round(statistics.mean(valid_cols), 2) if valid_cols else "N/A",
                "std_colours": round(statistics.stdev(valid_cols), 2) if len(valid_cols) > 1 else 0.0,
                "mean_runtime_sec": round(statistics.mean(runtimes), 4),
                "mean_effort": int(round(statistics.mean(efforts))),
            })

    _write_csv(os.path.join(RESULTS_DIR, "main_comparison_raw.csv"), raw_rows)
    _write_csv(os.path.join(RESULTS_DIR, "main_summary.csv"), summary_rows)


def run_evolution_history() -> None:
    print("\n=== [2/3] Recording Evolution History (GA vs MA across generations) ===")
    targets = ["myciel4", "myciel5", "queen5_5", "queen6_6"]
    history_payload: Dict[str, Any] = {}

    for name in targets:
        path = os.path.join("data", "benchmarks", f"{name}.col")
        if not os.path.exists(path):
            continue
        g = load_graph(path)
        ga_res = genetic_algorithm.solve(
            g, config=GAConfig(population_size=80, generations=300, seed=42), time_limit=6.0
        )
        ma_res = memetic_algorithm.solve(
            g, config=MAConfig(population_size=80, generations=300, local_search_rate=0.3, local_search_steps=50, seed=42),
            time_limit=6.0,
        )
        history_payload[name] = {
            "ga": {
                "num_colours": ga_res.num_colours,
                "is_valid": ga_res.is_valid,
                "runtime_sec": round(ga_res.runtime_sec, 4),
                "history": ga_res.history,
            },
            "ma": {
                "num_colours": ma_res.num_colours,
                "is_valid": ma_res.is_valid,
                "runtime_sec": round(ma_res.runtime_sec, 4),
                "history": ma_res.history,
            },
        }
        print(f"  -> {name}: GA={ga_res.num_colours} cols ({len(ga_res.history)} gens) | "
              f"MA={ma_res.num_colours} cols ({len(ma_res.history)} gens)")

    with open(os.path.join(RESULTS_DIR, "evolution_history.json"), "w", encoding="utf-8") as f:
        json.dump(history_payload, f, indent=2)


def run_parameter_sensitivity(seeds: List[int]) -> None:
    print("\n=== [3/3] Running One-Factor-at-a-Time Parameter Sensitivity ===")
    g = load_graph(os.path.join("data", "benchmarks", "myciel4.col"))
    summary_rows: List[Dict[str, Any]] = []

    experiments: List[Tuple[str, str, str, Dict[str, Any]]] = []
    for sel in SELECTIONS:
        experiments.append(("GA", "selection", sel, {"selection": sel}))
    for cx in CROSSOVERS:
        experiments.append(("GA", "crossover", cx, {"crossover": cx}))
    for mut in MUTATIONS:
        experiments.append(("GA", "mutation", mut, {"mutation": mut}))
    for surv in SURVIVORS:
        experiments.append(("GA", "survivors", surv, {"survivors": surv}))
    for pop in [30, 60, 100, 150]:
        experiments.append(("GA", "population_size", str(pop), {"population_size": pop}))
    for elit in [0, 2, 5]:
        experiments.append(("GA", "elitism_count", str(elit), {"elitism_count": elit}))
    for ls_rate in [0.0, 0.2, 0.5, 1.0]:
        experiments.append(("MA", "local_search_rate", str(ls_rate), {"local_search_rate": ls_rate}))
    for ls_steps in [0, 20, 50, 100]:
        experiments.append(("MA", "local_search_steps", str(ls_steps), {"local_search_steps": ls_steps}))

    for algo, factor, val_label, overrides in experiments:
        cols: List[int] = []
        times: List[float] = []
        evals: List[int] = []
        for s in seeds:
            params: Dict[str, Any] = {"population_size": 80, "generations": 250, "seed": s}
            params.update(overrides)
            if algo == "GA":
                cfg = GAConfig(**params)
                res = genetic_algorithm.solve(g, config=cfg, time_limit=3.0)
            else:
                cfg = MAConfig(**params)
                res = memetic_algorithm.solve(g, config=cfg, time_limit=3.0)
            if res.is_valid:
                cols.append(res.num_colours)
            times.append(res.runtime_sec)
            evals.append(res.stats.get("evaluations", res.stats.get("generations", 0)))

        summary_rows.append({
            "algorithm": algo,
            "factor": factor,
            "value": val_label,
            "best_colours": min(cols) if cols else "N/A",
            "mean_colours": round(statistics.mean(cols), 2) if cols else "N/A",
            "std_colours": round(statistics.stdev(cols), 2) if len(cols) > 1 else 0.0,
            "mean_runtime_sec": round(statistics.mean(times), 4),
            "mean_evaluations": int(round(statistics.mean(evals))),
        })
        print(f"  -> {algo} | {factor}={val_label}: mean_cols={summary_rows[-1]['mean_colours']}, "
              f"time={summary_rows[-1]['mean_runtime_sec']}s")

    _write_csv(os.path.join(RESULTS_DIR, "parameter_sensitivity.csv"), summary_rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Graph Colouring benchmark experiments (M6).")
    parser.add_argument("--quick", action="store_true", help="Run 3 seeds instead of 10 for quick testing.")
    parser.add_argument("--sensitivity-only", action="store_true", help="Run only part [3/3] parameter sensitivity.")
    args = parser.parse_args()

    os.makedirs(RESULTS_DIR, exist_ok=True)
    if not os.path.exists(os.path.join("data", "benchmarks", "myciel3.col")):
        generate_all_benchmarks()

    seeds = list(range(3 if args.quick else 10))
    if args.sensitivity_only:
        run_parameter_sensitivity(seeds)
    else:
        datasets = _load_dataset(os.path.join("data", "examples")) + _load_dataset(os.path.join("data", "benchmarks"))
        run_main_comparison(datasets, seeds)
        run_evolution_history()
        run_parameter_sensitivity(seeds)

    print(f"\n[DONE] All experiment results saved inside '{RESULTS_DIR}/'.")


if __name__ == "__main__":
    main()