# AI310 / CS361 - Project 16: Graph Colouring Solver

Colour the vertices of a graph so that no two connected vertices share a
colour, using as few colours as possible. Three solvers: **Backtracking**,
**Genetic Algorithm (GA)**, **Memetic Algorithm (MA)**, plus a GUI, metrics
and experiments.

## Team and ownership (one owner per file)

| Member | Role | Files |
|---|---|---|
| M1 | Core, data, testing | `src/core/*`, `data/examples/`, `tests/test_core.py`, `requirements.txt` |
| M2 | Backtracking | `src/algorithms/backtracking.py`, `tests/test_backtracking.py` |
| M3 | Genetic Algorithm | `src/algorithms/ga_operators.py`, `genetic_algorithm.py`, `tests/test_ga.py` |
| M4 | Memetic Algorithm | `src/algorithms/local_search.py`, `memetic_algorithm.py`, `tests/test_ma.py` |
| M5 | GUI | `src/ui/*` |
| M6 | Experiments, results, report | `src/evaluation/*`, `data/benchmarks/`, `results/`, `docs/report/` |

Everyone: `docs/literature.md` (one paper each). Do not edit another
member's file; ask them or open an Issue.

## Setup

```bash
pip install -r requirements.txt
python -m pytest          # run from the repo root
```

## The shared contract (do not change without telling the whole group)

* Vertices are integers `0..n-1`. A colouring is a `list[int]`;
  `colouring[i]` is the colour of vertex `i`.
* Read a graph: `from src.core import parse_edge_list, parse_dimacs, load_graph`.
* Validity is decided ONLY by `src.core.validation` (`count_conflicts`,
  `is_valid`, `conflicting_vertices`).
* Every algorithm exposes: `solve(graph, config, time_limit) -> SolverResult`
  and builds its result with `make_result(...)`, which fills `is_valid` and
  `num_colours` with the validator. A solver must never decide validity itself.
* GA and MA take a `seed` (Backtracking is deterministic and needs none);
  every solver respects `time_limit` (`status="timeout"`) and never modifies
  the input graph. On a timeout GA/MA return the best valid colouring found
  so far; Backtracking returns `colouring=None` and reports
  `stats["lower_bound"]` (every smaller k was proved impossible).
* When `colouring is None`, `num_colours == 0`: check `colouring is None`
  before averaging colour counts.
* GA and MA failing to colour with `k` colours does NOT prove `k` is
  impossible. Only Backtracking can prove it. Report GA/MA as upper bounds.

```python
from src.core import Graph, GAConfig, make_result, parse_edge_list
from src.core import dummy_solver              # mock solver until yours exists

g = parse_edge_list("A B\nB C\nC A")
result = dummy_solver.solve(g, GAConfig(seed=1), time_limit=5)
print(result.colouring, result.is_valid, result.num_colours)
```

### Input format (edge list)

```
# comment
A B          one edge per line (spaces and/or commas)
B C
n=7          optional: declares vertices "0".."6" (to include isolated vertices)
vertices: A B C D     optional alternative: declares vertices and their order
```
Self-loops are an error; duplicate edges are ignored. DIMACS `.col` files
(1-based `e u v` lines) are read by `parse_dimacs` / `load_graph`.

## Working rules

* `main` always runs (`python -m pytest` passes). One branch per member
  (`m1-core`, `m2-backtracking`, ...). Merge by pull request.
* Review pairs: M1<->M2, M3<->M4, M5<->M6.
* Any change to the contract above is announced to the group first.
* 20-minute weekly sync.
