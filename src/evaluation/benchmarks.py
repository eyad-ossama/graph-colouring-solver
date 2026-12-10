"""Benchmark instances for the experiments (owner: M6).

The instances are the classic DIMACS colouring families:

  * mycielN  -- Mycielski graphs: triangle-free but needs many colours.
  * queenN_N -- queen graphs: one vertex per square of an N x N chessboard,
                two squares are adjacent if a queen can move between them.
  * gnp_*    -- random graphs G(n, p), generated with a fixed seed.

IMPORTANT (honesty note for the report): the myciel* and queen* files in
data/benchmarks/ are produced HERE by the standard constructions, they are
not downloads. Their size (n, m) and chromatic number match the published
DIMACS instances; the vertex numbering may differ. To use the original files
just drop them into data/benchmarks/ (same names, '.col') and run again.

`BENCHMARKS` is the single table of instances: name, family, known chi (or
None when unknown), where the value comes from.
"""
from __future__ import annotations

import os
import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from src.core import Graph, load_graph

BENCH_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data", "benchmarks")
BENCH_DIR = os.path.normpath(BENCH_DIR)
EXAMPLES_DIR = os.path.normpath(os.path.join(BENCH_DIR, "..", "examples"))


# --------------------------------------------------------------------------
# generators
# --------------------------------------------------------------------------
def mycielski(levels: int) -> Graph:
    """Mycielski graph. levels=2 -> K2, 3 -> C5, 4 -> Groetzsch (DIMACS myciel3),
    5 -> myciel4 (23 v), 6 -> myciel5 (47 v), 7 -> myciel6 (95 v)."""
    n, edges = 2, [(0, 1)]
    for _ in range(levels - 2):
        # copy every vertex v -> u_v (adjacent to v's neighbours) + one apex w
        new_edges = list(edges)
        for (a, b) in edges:
            new_edges.append((a, n + b))
            new_edges.append((b, n + a))
        w = 2 * n
        for v in range(n):
            new_edges.append((n + v, w))
        n, edges = 2 * n + 1, new_edges
    return Graph(n, edges, [str(i) for i in range(1, n + 1)])


def queen_graph(size: int) -> Graph:
    cells = [(r, c) for r in range(size) for c in range(size)]
    idx = {cell: i for i, cell in enumerate(cells)}
    edges = []
    for (r1, c1) in cells:
        for (r2, c2) in cells:
            if idx[(r1, c1)] < idx[(r2, c2)] and (
                    r1 == r2 or c1 == c2 or abs(r1 - r2) == abs(c1 - c2)):
                edges.append((idx[(r1, c1)], idx[(r2, c2)]))
    n = size * size
    return Graph(n, edges, [str(i) for i in range(1, n + 1)])


def random_gnp(n: int, p: float, seed: int) -> Graph:
    rng = random.Random(seed)
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < p]
    return Graph(n, edges, [str(i) for i in range(1, n + 1)])


def to_dimacs(graph: Graph, comment: str = "") -> str:
    lines = [f"c {comment}"] if comment else []
    lines.append(f"p edge {graph.n} {graph.num_edges}")
    lines += [f"e {u + 1} {v + 1}" for u, v in graph.edges]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# the table of instances
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Instance:
    name: str
    family: str
    chi: Optional[int]          # chromatic number if known, else None
    chi_source: str             # where the value comes from
    path: str                   # absolute path of the file


def _bench(name, family, chi, src):
    return Instance(name, family, chi, src, os.path.join(BENCH_DIR, name + ".col"))


_DIMACS = "DIMACS / Trick's colouring page (published chi)"
BENCHMARKS: List[Instance] = [
    _bench("myciel3", "mycielski", 4, _DIMACS),
    _bench("myciel4", "mycielski", 5, _DIMACS),
    _bench("myciel5", "mycielski", 6, _DIMACS),
    _bench("queen5_5", "queen", 5, _DIMACS),
    _bench("queen6_6", "queen", 7, _DIMACS),
    _bench("queen7_7", "queen", 7, _DIMACS),
    _bench("queen8_8", "queen", 9, _DIMACS),
    _bench("gnp_30_0.2", "random", None, "random, seed 11"),
    _bench("gnp_50_0.3", "random", None, "random, seed 12"),
    _bench("gnp_80_0.5", "random", None, "random, seed 13"),
]

_RANDOM = {"gnp_30_0.2": (30, 0.2, 11), "gnp_50_0.3": (50, 0.3, 12),
           "gnp_80_0.5": (80, 0.5, 13)}


def _build(name: str) -> Graph:
    if name.startswith("myciel"):
        return mycielski(int(name[len("myciel"):]) + 1)
    if name.startswith("queen"):
        return queen_graph(int(name[len("queen"):].split("_")[0]))
    n, p, seed = _RANDOM[name]
    return random_gnp(n, p, seed)


def write_benchmark_files(overwrite: bool = False) -> List[str]:
    """Create the .col files that do not exist yet (never overwrites a file
    someone copied in from the real DIMACS set, unless overwrite=True)."""
    os.makedirs(BENCH_DIR, exist_ok=True)
    written = []
    for inst in BENCHMARKS:
        if os.path.exists(inst.path) and not overwrite:
            continue
        g = _build(inst.name)
        with open(inst.path, "w", encoding="utf-8") as f:
            f.write(to_dimacs(g, f"{inst.name}: generated by src/evaluation/benchmarks.py"))
        written.append(inst.path)
    return written


def load_instance(inst: Instance) -> Graph:
    if not os.path.exists(inst.path):
        write_benchmark_files()
    return load_graph(inst.path)


def load_examples() -> List[Tuple[str, Graph, int]]:
    """M1's tiny graphs with known chi (data/examples/)."""
    import json
    with open(os.path.join(EXAMPLES_DIR, "expected_chi.json"), encoding="utf-8") as f:
        chi = json.load(f)
    out = []
    for name, k in chi.items():
        out.append((name, load_graph(os.path.join(EXAMPLES_DIR, name + ".txt")), k))
    return out


def by_name(names) -> List[Instance]:
    table = {i.name: i for i in BENCHMARKS}
    return [table[n] for n in names]
