"""Runs instances x algorithms x seeds and computes statistics (owner: M6).

ONE COMMAND reproduces every number in the report:

    python -m src.evaluation.experiments --suite all     # everything (long)
    python -m src.evaluation.experiments --suite quick   # smoke test (~1 min)
    python -m src.evaluation.experiments --suite compare # one experiment only
    python -m src.evaluation.plots                       # figures + tables

Suites
------
compare   BT vs GA vs MA on every benchmark, same time limit, same validator
factors   one-factor-at-a-time study of GA and MA options (10 seeds each)
ls        MA only: local_search_rate and local_search_steps
bt        Backtracking with / without ordering and symmetry breaking
curves    best/avg conflicts per generation for GA and MA (fixed k)
longrun   equal-time check: GA and MA with a huge generation budget
          (python -m src.evaluation.experiments --suite longrun --hard queen7_7 gnp_50_0.3)

Rules followed (from the team plan): same time limit for every algorithm,
seeds are the fixed list 1..N (never cherry-picked), the validator -- through
`make_result` -- decides validity, and every single run is logged (setting +
seed) in results/raw/*.csv.  Nothing here modifies another member's code: the
solvers are only *called* through their public `solve(...)` / `run_ga(...)`.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import random
import statistics
import sys
import time
from dataclasses import asdict, replace
from typing import Callable, Dict, Iterable, List, Optional, Sequence

from src.algorithms import backtracking, genetic_algorithm, memetic_algorithm
from src.algorithms.local_search import min_conflicts_repair
from src.core import GAConfig, MAConfig, SolverResult

from . import benchmarks as bm

RESULTS_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "results"))
RAW_DIR = os.path.join(RESULTS_DIR, "raw")

TIME_LIMIT = 10.0            # compare: same for all three algorithms
FACTOR_TIME_LIMIT = 5.0
SEEDS = list(range(1, 11))   # fixed, never cherry-picked

FIELDS = ["experiment", "instance", "algorithm", "setting", "seed", "time_limit",
          "status", "valid", "colours", "chi_known", "runtime_sec", "nodes",
          "backtracks", "lower_bound", "generations", "evaluations", "ls_calls",
          "ls_steps", "k_start", "k_failed", "config"]


# --------------------------------------------------------------------------
# one run
# --------------------------------------------------------------------------
def run_one(experiment: str, inst_name: str, graph, chi: Optional[int],
            algorithm: str, setting: str, seed: int, time_limit: float,
            config=None, **solver_kwargs) -> Dict:
    """Run one solver once and return one flat result row."""
    if algorithm == "backtracking":
        res: SolverResult = backtracking.solve(graph, None, time_limit, **solver_kwargs)
    elif algorithm == "ga":
        res = genetic_algorithm.solve(graph, config, time_limit)
    elif algorithm == "ma":
        res = memetic_algorithm.solve(graph, config, time_limit)
    else:
        raise ValueError(algorithm)
    s = res.stats
    # `is_valid` and `num_colours` come from the validator via make_result.
    return {
        "experiment": experiment, "instance": inst_name, "algorithm": algorithm,
        "setting": setting, "seed": seed, "time_limit": time_limit,
        "status": res.status, "valid": res.is_valid,
        "colours": res.num_colours if res.is_valid else "",
        "chi_known": chi if chi is not None else "",
        "runtime_sec": round(res.runtime_sec, 4),
        "nodes": s.get("nodes", ""), "backtracks": s.get("backtracks", ""),
        "lower_bound": s.get("lower_bound", ""),
        "generations": s.get("generations", ""), "evaluations": s.get("evaluations", ""),
        "ls_calls": s.get("ls_calls", ""), "ls_steps": s.get("ls_steps", ""),
        "k_start": s.get("k_start", ""), "k_failed": s.get("k_failed", ""),
        "config": json.dumps(asdict(config) if config is not None else solver_kwargs,
                             sort_keys=True),
    }


class RawLog:
    """Append-only CSV with resume support (a crashed long run can continue)."""

    def __init__(self, name: str, resume: bool = True):
        os.makedirs(RAW_DIR, exist_ok=True)
        self.path = os.path.join(RAW_DIR, name + ".csv")
        self.done = set()
        fresh = not (resume and os.path.exists(self.path))
        if not fresh:
            with open(self.path, newline="", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    self.done.add(self._key(r))
        self._f = open(self.path, "w" if fresh else "a", newline="", encoding="utf-8")
        self._w = csv.DictWriter(self._f, fieldnames=FIELDS)
        if fresh:
            self._w.writeheader()

    @staticmethod
    def _key(r):
        return (r["instance"], r["algorithm"], r["setting"], str(r["seed"]))

    def has(self, instance, algorithm, setting, seed) -> bool:
        return (instance, algorithm, setting, str(seed)) in self.done

    def add(self, row: Dict):
        self._w.writerow(row)
        self._f.flush()

    def close(self):
        self._f.close()


def _write_manifest(suite: str, extra: Dict):
    os.makedirs(RAW_DIR, exist_ok=True)
    path = os.path.join(RAW_DIR, "manifest_" + suite + ".json")
    info = {"suite": suite, "date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "python": sys.version.split()[0], "platform": platform.platform(),
            "seeds": SEEDS, "default_GAConfig": asdict(GAConfig()),
            "default_MAConfig": asdict(MAConfig())}
    info.update(extra)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2)


def _progress(msg: str):
    print(msg, flush=True)


# --------------------------------------------------------------------------
# experiment 1: BT vs GA vs MA
# --------------------------------------------------------------------------
def exp_compare(instances, seeds, time_limit=TIME_LIMIT, resume=True):
    log = RawLog("compare", resume)
    _write_manifest("compare", {"time_limit": time_limit, "instances": [i.name for i in instances]})
    for inst in instances:
        g = bm.load_instance(inst)
        # Backtracking is deterministic: one run is enough.
        if not log.has(inst.name, "backtracking", "default", 0):
            row = run_one("compare", inst.name, g, inst.chi, "backtracking",
                          "default", 0, time_limit)
            log.add(row)
            _progress(f"[compare] {inst.name} backtracking -> {row['colours']} {row['status']}")
        for algo, cfg_cls in (("ga", GAConfig), ("ma", MAConfig)):
            for seed in seeds:
                if log.has(inst.name, algo, "default", seed):
                    continue
                cfg = cfg_cls(seed=seed)
                row = run_one("compare", inst.name, g, inst.chi, algo, "default",
                              seed, time_limit, cfg)
                log.add(row)
            _progress(f"[compare] {inst.name} {algo} done")
    log.close()


# --------------------------------------------------------------------------
# experiment 2: one factor at a time (GA and MA)
# --------------------------------------------------------------------------
FACTORS: Dict[str, List[Dict]] = {
    # levels of experiment E3 in the final team plan
    "selection": [{"selection": "tournament"}, {"selection": "roulette"}],
    "crossover": [{"crossover": "one_point"}, {"crossover": "uniform"}],
    "mutation": [{"mutation": "random"}, {"mutation": "conflict_directed"}],
    "population": [{"population_size": 20}, {"population_size": 50},
                   {"population_size": 100}, {"population_size": 200}],
    "survivors": [{"survivors": "generational"}, {"survivors": "mu_plus_lambda"}],
    "elitism": [{"elitism_count": 0}, {"elitism_count": 2}, {"elitism_count": 10}],
}


def _label(factor: str, change: Dict) -> str:
    return factor + "=" + ",".join(f"{k}:{v}" for k, v in change.items())


def _cfg_key(cfg) -> str:
    d = asdict(cfg); d.pop("seed", None)
    return json.dumps(d, sort_keys=True)


def exp_factors(instances, seeds, algos=("ga", "ma"), time_limit=FACTOR_TIME_LIMIT, resume=True):
    """E3. One factor at a time from the default configuration.  A setting that
    equals the default (or another setting already run) is not run twice: the
    same row is copied under the new label (the base setting is named in the
    CSV, and the runs are identical by construction)."""
    log = RawLog("factors", resume)
    _write_manifest("factors", {"time_limit": time_limit, "factors": FACTORS,
                                "instances": [i.name for i in instances]})
    for inst in instances:
        g = bm.load_instance(inst)
        for algo in algos:
            base = GAConfig() if algo == "ga" else MAConfig()
            cache: Dict[tuple, Dict] = {}
            for factor, options in FACTORS.items():
                for change in options:
                    setting = _label(factor, change)
                    for seed in seeds:
                        if log.has(inst.name, algo, setting, seed):
                            continue
                        cfg = replace(base, seed=seed, **change)
                        key = (_cfg_key(cfg), seed)
                        if key in cache:
                            row = dict(cache[key]); row["setting"] = setting
                        else:
                            row = run_one("factors", inst.name, g, inst.chi, algo,
                                          setting, seed, time_limit, cfg)
                            cache[key] = row
                        log.add(row)
                    _progress(f"[factors] {inst.name} {algo} {setting} done")
    log.close()


# --------------------------------------------------------------------------
# experiment 3: MA local-search parameters
# --------------------------------------------------------------------------
LS_RATES = [0.0, 0.1, 0.2, 0.5, 1.0]
LS_STEPS = [10, 50, 200]


def exp_ls(instances, seeds, time_limit=FACTOR_TIME_LIMIT, resume=True):
    """E4. local_search_rate (steps 50) and local_search_steps (rate 0.2)."""
    log = RawLog("ls", resume)
    _write_manifest("ls", {"time_limit": time_limit, "rates": LS_RATES, "steps": LS_STEPS,
                           "instances": [i.name for i in instances]})
    for inst in instances:
        g = bm.load_instance(inst)
        settings = ([(f"rate={r}", dict(local_search_rate=r, local_search_steps=50)) for r in LS_RATES]
                    + [(f"steps={s}", dict(local_search_rate=0.2, local_search_steps=s)) for s in LS_STEPS])
        cache: Dict[tuple, Dict] = {}
        for label, change in settings:
            for seed in seeds:
                if log.has(inst.name, "ma", label, seed):
                    continue
                cfg = MAConfig(seed=seed, **change)
                key = (_cfg_key(cfg), seed)
                if key in cache:
                    row = dict(cache[key]); row["setting"] = label
                else:
                    row = run_one("ls", inst.name, g, inst.chi, "ma", label, seed, time_limit, cfg)
                    cache[key] = row
                log.add(row)
            _progress(f"[ls] {inst.name} {label} done")
    log.close()


# --------------------------------------------------------------------------
# experiment 4: Backtracking pruning (plain vs ordering vs symmetry)
# --------------------------------------------------------------------------
BT_VARIANTS = {"plain": dict(use_ordering=False, use_symmetry=False),
               "ordering": dict(use_ordering=True, use_symmetry=False),
               "symmetry": dict(use_ordering=False, use_symmetry=True),
               "ordering+symmetry": dict(use_ordering=True, use_symmetry=True)}


def exp_bt(time_limit=20.0, resume=True):
    log = RawLog("bt_pruning", resume)
    _write_manifest("bt", {"time_limit": time_limit, "variants": BT_VARIANTS})
    graphs = [(n, g, k) for n, g, k in bm.load_examples() if g.n >= 5 and n != "empty_graph"]
    graphs += [(i.name, bm.load_instance(i), i.chi) for i in
               bm.by_name(["myciel3", "myciel4", "queen5_5", "queen6_6", "gnp_30_0.2"])]
    for name, g, chi in graphs:
        for label, kw in BT_VARIANTS.items():
            if log.has(name, "backtracking", label, 0):
                continue
            log.add(run_one("bt", name, g, chi, "backtracking", label, 0, time_limit, **kw))
        _progress(f"[bt] {name} done")
    log.close()


# --------------------------------------------------------------------------
# experiment 1b: the nine small example graphs of data/examples (sanity check)
# --------------------------------------------------------------------------
def exp_examples(seeds, time_limit=TIME_LIMIT, resume=True):
    log = RawLog("examples", resume)
    _write_manifest("examples", {"time_limit": time_limit})
    for name, g, chi in bm.load_examples():
        if not log.has(name, "backtracking", "default", 0):
            log.add(run_one("examples", name, g, chi, "backtracking", "default", 0, time_limit))
        for algo, cls in (("ga", GAConfig), ("ma", MAConfig)):
            for seed in seeds:
                if log.has(name, algo, "default", seed):
                    continue
                log.add(run_one("examples", name, g, chi, algo, "default", seed, time_limit, cls(seed=seed)))
        _progress(f"[examples] {name} done")
    log.close()


# --------------------------------------------------------------------------
# experiment 2: one full solver run per algorithm and graph (separate plots)
# --------------------------------------------------------------------------
HIST_GRAPHS = ["queen6_6", "queen7_7", "myciel5", "gnp_50_0.3", "gnp_80_0.5"]


def exp_histories(seed=1, time_limit=TIME_LIMIT):
    """result.history of GA and MA (one run each) -> results/raw/histories.csv.
    The history holds one phase per k; plots.py draws one figure per algorithm."""
    os.makedirs(RAW_DIR, exist_ok=True)
    _write_manifest("histories", {"seed": seed, "time_limit": time_limit, "graphs": HIST_GRAPHS})
    with open(os.path.join(RAW_DIR, "histories.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["instance", "algorithm", "gen", "k", "best_conflicts", "avg_conflicts",
                    "final_colours", "valid", "runtime_sec"])
        for name in HIST_GRAPHS:
            g = bm.load_instance(bm.by_name([name])[0])
            for algo, cls, solver in (("ga", GAConfig, genetic_algorithm), ("ma", MAConfig, memetic_algorithm)):
                res = solver.solve(g, cls(seed=seed), time_limit)
                for h in res.history:
                    w.writerow([name, algo, h["gen"], h["k"], h["best_conflicts"],
                                round(h["avg_conflicts"], 4),
                                res.num_colours if res.is_valid else "", res.is_valid,
                                round(res.runtime_sec, 3)])
                _progress(f"[histories] {name} {algo} done")


# --------------------------------------------------------------------------
# experiment 6: equal-time check (is MA better only because it runs longer?)
# --------------------------------------------------------------------------
LONG_GENERATIONS = 20000     # large enough that the TIME limit, not the generation cap, stops the run


def exp_longrun(instances, seeds, time_limit=TIME_LIMIT, resume=True):
    """GA and MA with a huge generation budget, so both use (almost) the whole
    time limit.  Compared with the default-budget rows of `compare`."""
    log = RawLog("longrun", resume)
    _write_manifest("longrun", {"time_limit": time_limit, "generations": LONG_GENERATIONS,
                                "instances": [i.name for i in instances]})
    for inst in instances:
        g = bm.load_instance(inst)
        for algo, cls in (("ga", GAConfig), ("ma", MAConfig)):
            for seed in seeds:
                if log.has(inst.name, algo, "long", seed):
                    continue
                cfg = cls(seed=seed, generations=LONG_GENERATIONS)
                log.add(run_one("longrun", inst.name, g, inst.chi, algo, "long", seed, time_limit, cfg))
            _progress(f"[longrun] {inst.name} {algo} done")
    log.close()


# --------------------------------------------------------------------------
# experiment 5: performance across generations
# --------------------------------------------------------------------------
def run_curve(graph, k: int, algo: str, seed: int, generations: int = 300):
    """Convergence of ONE GA/MA run for a FIXED palette size k.

    Uses M3's `run_ga` directly (and, for MA, M4's `min_conflicts_repair`
    through the same `improve` hook that memetic_algorithm.solve uses), so the
    loop is the real one.  Returns [(gen, best_conflicts, avg_conflicts), ...].
    """
    cfg = (GAConfig if algo == "ga" else MAConfig)(seed=seed, generations=generations)
    rng = random.Random(cfg.seed)
    improve = None
    if algo == "ma":
        ls_rng = random.Random(cfg.seed + 1)

        def improve(child, kk):
            if ls_rng.random() >= cfg.local_search_rate:
                return child
            return min_conflicts_repair(graph, child, kk, cfg.local_search_steps, ls_rng)[0]
    hist: List[Dict] = []
    counters = {"generations": 0, "evaluations": 0}
    t0 = time.perf_counter()
    run_ga = genetic_algorithm.run_ga
    run_ga(graph, k, cfg, rng, None, improve, counters, hist, 0)
    elapsed = time.perf_counter() - t0
    return ([(h["gen"], h["best_conflicts"], h["avg_conflicts"]) for h in hist],
            counters, elapsed)


CURVE_CASES = [("queen6_6", 8), ("queen7_7", 8), ("myciel5", 6), ("gnp_50_0.3", 6), ("gnp_80_0.5", 15)]


def exp_curves(seeds, resume=True):
    """Writes results/raw/curves.csv: one row per (instance, k, algo, seed, gen)."""
    os.makedirs(RAW_DIR, exist_ok=True)
    path = os.path.join(RAW_DIR, "curves.csv")
    _write_manifest("curves", {"cases": CURVE_CASES, "generations": 300})
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["instance", "k", "algorithm", "seed", "gen", "best_conflicts",
                    "avg_conflicts", "total_evaluations", "runtime_sec"])
        for name, k in CURVE_CASES:
            g = bm.load_instance(bm.by_name([name])[0])
            for algo in ("ga", "ma"):
                for seed in seeds:
                    curve, counters, elapsed = run_curve(g, k, algo, seed)
                    for gen, b, a in curve:
                        w.writerow([name, k, algo, seed, gen, b, round(a, 4),
                                    counters["evaluations"], round(elapsed, 3)])
                _progress(f"[curves] {name} k={k} {algo} done")


# --------------------------------------------------------------------------
# statistics (also used by plots.py)
# --------------------------------------------------------------------------
def read_rows(name: str) -> List[Dict]:
    with open(os.path.join(RAW_DIR, name + ".csv"), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _num(x):
    return None if x in ("", None) else float(x)


def summarise(rows: Iterable[Dict], keys=("instance", "algorithm", "setting")) -> List[Dict]:
    """Group rows by `keys` and compute the statistics used in the report."""
    rows = list(rows)
    groups: Dict[tuple, List[Dict]] = {}
    for r in rows:
        groups.setdefault(tuple(r[k] for k in keys), []).append(r)
    # Reference value per instance: the published chi when known; otherwise the
    # best valid colouring any run found on that instance (an upper bound only).
    ref: Dict[str, float] = {}
    for r in rows:
        c = _num(r["chi_known"])
        if c is None and r["valid"] == "True":
            c = _num(r["colours"])
        if c is not None:
            ref[r["instance"]] = min(ref.get(r["instance"], c), c)
    out = []
    for key, rs in groups.items():
        valid = [r for r in rs if r["valid"] == "True"]
        cols = [_num(r["colours"]) for r in valid]
        times = [float(r["runtime_sec"]) for r in rs]
        chi = _num(rs[0]["chi_known"])
        reference = ref.get(rs[0]["instance"])
        best = min(cols) if cols else None
        d = dict(zip(keys, key))
        d.update({
            "runs": len(rs),
            "success_rate": len(valid) / len(rs),                       # found any valid colouring
            "mean_colours": statistics.fmean(cols) if cols else None,
            "std_colours": statistics.pstdev(cols) if len(cols) > 1 else 0.0 if cols else None,
            "best_colours": best,
            "worst_colours": max(cols) if cols else None,
            "chi_known": chi,
            "reference": reference,
            "reference_is_known_chi": chi is not None,
            "hit_rate": (sum(1 for c in cols if reference is not None and c <= reference) / len(rs))
                        if reference is not None else None,             # reached the reference
            "mean_gap": (statistics.fmean(cols) - reference) if (cols and reference is not None) else None,
            "mean_time": statistics.fmean(times),
            "median_time": statistics.median(times),
        })
        for field in ("nodes", "backtracks", "generations", "evaluations", "ls_steps"):
            vals = [_num(r[field]) for r in rs if _num(r.get(field)) is not None]
            d["mean_" + field] = statistics.fmean(vals) if vals else None
        d["status_solved"] = sum(1 for r in rs if r["status"] == "solved") / len(rs)
        lbs = [_num(r["lower_bound"]) for r in rs if _num(r.get("lower_bound")) is not None]
        d["lower_bound"] = max(lbs) if lbs else None
        out.append(d)
    return out


# --------------------------------------------------------------------------
# command line
# --------------------------------------------------------------------------
HARD = ["queen6_6", "gnp_80_0.5"]          # graphs for E3 / E4 / equal-time check
SMALL_SET = ["myciel3", "myciel4", "queen5_5", "gnp_30_0.2"]


def main(argv: Optional[Sequence[str]] = None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--suite", default="quick",
                   choices=["quick", "all", "compare", "examples", "factors", "ls", "bt", "curves", "histories", "longrun"])
    p.add_argument("--seeds", type=int, default=len(SEEDS), help="number of seeds (1..N)")
    p.add_argument("--time-limit", type=float, default=None)
    p.add_argument("--hard", nargs="*", default=HARD, help="graphs for factors/ls")
    p.add_argument("--no-resume", action="store_true", help="start the CSVs from scratch")
    a = p.parse_args(argv)
    resume = not a.no_resume
    bm.write_benchmark_files()
    seeds = list(range(1, a.seeds + 1))

    if a.suite == "quick":
        exp_compare(bm.by_name(SMALL_SET), seeds[:2], a.time_limit or 3.0, resume=False)
        exp_bt(5.0, resume=False)
        return
    suites = (["compare", "examples", "bt", "curves", "histories", "factors", "ls", "longrun"]
              if a.suite == "all" else [a.suite])
    for s in suites:
        if s == "compare":
            exp_compare(bm.BENCHMARKS, seeds, a.time_limit or TIME_LIMIT, resume)
        elif s == "factors":
            exp_factors(bm.by_name(a.hard), seeds, time_limit=a.time_limit or FACTOR_TIME_LIMIT, resume=resume)
        elif s == "ls":
            exp_ls(bm.by_name(a.hard), seeds, a.time_limit or FACTOR_TIME_LIMIT, resume)
        elif s == "bt":
            exp_bt(a.time_limit or 20.0, resume)
        elif s == "longrun":
            exp_longrun(bm.by_name(a.hard), seeds, a.time_limit or TIME_LIMIT, resume)
        elif s == "curves":
            exp_curves(seeds, resume)
        elif s == "examples":
            exp_examples(seeds, a.time_limit or TIME_LIMIT, resume)
        elif s == "histories":
            exp_histories(time_limit=a.time_limit or TIME_LIMIT)


if __name__ == "__main__":
    main()
