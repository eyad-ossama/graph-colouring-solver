"""Generate standard DIMACS (.col) benchmark graphs and expected_chi.json (owner: M6)."""
from __future__ import annotations

import json
import os
import random
from typing import List, Tuple


def _mycielski_edges(order: int) -> Tuple[int, List[Tuple[int, int]]]:
    """Build Mycielski graph M_order (order >= 2, chromatic number = order)."""
    n = 2
    edges: List[Tuple[int, int]] = [(1, 2)]
    for _ in range(2, order):
        new_edges = list(edges)
        for u, v in edges:
            new_edges.append((u, n + v))
            new_edges.append((n + u, v))
        apex = 2 * n + 1
        for i in range(1, n + 1):
            new_edges.append((n + i, apex))
        n = apex
        edges = new_edges
    return n, edges


def _queen_edges(board_size: int) -> Tuple[int, List[Tuple[int, int]]]:
    """Build N x N chessboard Queen graph (1-based vertex indexing)."""
    n = board_size * board_size
    edges: List[Tuple[int, int]] = []
    for r1 in range(board_size):
        for c1 in range(board_size):
            u = r1 * board_size + c1 + 1
            for r2 in range(board_size):
                for c2 in range(board_size):
                    v = r2 * board_size + c2 + 1
                    if u < v and (r1 == r2 or c1 == c2 or abs(r1 - r2) == abs(c1 - c2)):
                        edges.append((u, v))
    return n, edges


def _erdos_renyi_edges(n: int, p: float, seed: int) -> Tuple[int, List[Tuple[int, int]]]:
    """Build reproducible random graph G(n, p) in 1-based DIMACS indexing."""
    rng = random.Random(seed)
    edges: List[Tuple[int, int]] = []
    for u in range(1, n + 1):
        for v in range(u + 1, n + 1):
            if rng.random() < p:
                edges.append((u, v))
    return n, edges


def _write_dimacs(path: str, comment: str, n: int, edges: List[Tuple[int, int]]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"c {comment}\n")
        f.write(f"p edge {n} {len(edges)}\n")
        for u, v in edges:
            f.write(f"e {u} {v}\n")


def generate_all_benchmarks(bench_dir: str = os.path.join("data", "benchmarks")) -> None:
    os.makedirs(bench_dir, exist_ok=True)

    specs = [
        # (name, builder_fn, source, known_chi)
        ("myciel3", lambda: _mycielski_edges(4), "DIMACS COLOR02 (Mycielski)", 4),
        ("myciel4", lambda: _mycielski_edges(5), "DIMACS COLOR02 (Mycielski)", 5),
        ("myciel5", lambda: _mycielski_edges(6), "DIMACS COLOR02 (Mycielski)", 6),
        ("queen5_5", lambda: _queen_edges(5), "DIMACS COLOR02 (Chessboard Queen)", 5),
        ("queen6_6", lambda: _queen_edges(6), "DIMACS COLOR02 (Chessboard Queen)", 7),
        ("queen7_7", lambda: _queen_edges(7), "DIMACS COLOR02 (Chessboard Queen)", 7),
        ("random_25_sparse", lambda: _erdos_renyi_edges(25, 0.20, 101), "Synthetic Erdos-Renyi G(25, 0.2)", None),
        ("random_25_medium", lambda: _erdos_renyi_edges(25, 0.50, 102), "Synthetic Erdos-Renyi G(25, 0.5)", None),
        ("random_25_dense", lambda: _erdos_renyi_edges(25, 0.75, 103), "Synthetic Erdos-Renyi G(25, 0.75)", None),
    ]

    expected_chi = {}
    md_lines = [
        "# Benchmark Graphs (Owner: M6)",
        "",
        "Standard DIMACS `.col` benchmarks and synthetic density-controlled graphs used to evaluate",
        "Backtracking Search, Genetic Algorithm (GA), and Memetic Algorithm (MA).",
        "",
        "| Instance Name | Vertices ($V$) | Edges ($E$) | Density | Source | Best-Known $\\chi(G)$ |",
        "| :--- | :---: | :---: | :---: | :--- | :---: |",
    ]

    for name, builder, source, chi in specs:
        n, edges = builder()
        col_path = os.path.join(bench_dir, f"{name}.col")
        _write_dimacs(col_path, f"{name} | {source}", n, edges)
        if chi is not None:
            expected_chi[name] = chi
        density = (2.0 * len(edges)) / (n * (n - 1)) if n > 1 else 0.0
        chi_str = str(chi) if chi is not None else "Unknown (Empirical)"
        md_lines.append(f"| `{name}.col` | {n} | {len(edges)} | {density:.2f} | {source} | {chi_str} |")

    with open(os.path.join(bench_dir, "expected_chi.json"), "w", encoding="utf-8") as f:
        json.dump(expected_chi, f, indent=2)

    with open(os.path.join(bench_dir, "README.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")

    print(f"[OK] Generated {len(specs)} benchmark files + expected_chi.json + README.md in '{bench_dir}'.")


if __name__ == "__main__":
    generate_all_benchmarks()