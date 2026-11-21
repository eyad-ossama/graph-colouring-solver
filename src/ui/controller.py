"""GUI logic without any widgets (owner: M5).

Everything the GUI has to DECIDE lives here, so it can be unit-tested without
a display: reading the user's input, turning text fields into GAConfig /
MAConfig, running the solvers, and describing a result for the screen.

The one rule of the project that matters most for the GUI:
    ALWAYS SHOW THE VALIDATOR'S VERDICT, NOT THE SOLVER'S CLAIM.
`describe_result` therefore re-checks every colouring with
src.core.validation and ignores `result.is_valid` / `result.status` when they
disagree with the validator (and says so on screen).
"""
from __future__ import annotations

import csv
import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import (Any, Callable, Dict, List, Mapping, Optional, Sequence,
                    Tuple)

from src.core import (GAConfig, Graph, GraphParseError, MAConfig,
                      SolverResult, count_conflicts, is_valid, load_graph,
                      parse_edge_list)
from src.core.validation import num_colours_used

# ---------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLES_DIR = REPO_ROOT / "data" / "examples"
BENCHMARKS_DIR = REPO_ROOT / "data" / "benchmarks"

MAX_VERTICES = 5000             # the GUI refuses bigger graphs (drawing, memory)
DEFAULT_TIME_LIMIT = 10.0

ALGORITHMS = ("backtracking", "ga", "ma")
SELECTIONS = ("backtracking", "ga", "ma", "compare")
ALGORITHM_LABELS = {
    "backtracking": "Backtracking (exact)",
    "ga": "Genetic Algorithm (GA)",
    "ma": "Memetic Algorithm (MA)",
    "dummy": "Dummy (random mock)",
}
SELECTION_LABELS = {
    "backtracking": "Backtracking (exact)",
    "ga": "Genetic Algorithm (GA)",
    "ma": "Memetic Algorithm (MA)",
    "compare": "Compare all three",
}
SHORT_LABELS = {"backtracking": "Backtracking", "ga": "GA", "ma": "MA",
                "dummy": "Dummy"}


class InputError(ValueError):
    """A problem with what the user typed. The message is safe to show."""


# ---------------------------------------------------------------------------
# graph input
# ---------------------------------------------------------------------------
def build_graph(vertices_text: str, edges_text: str) -> Graph:
    """Turn the two input boxes into a Graph (raises InputError).

    edges_text   : edge list, one edge per line ("A B" or "A,B"); it may also
                   contain M1's `n=7` / `vertices: A B C` declaration and
                   '#' comments.
    vertices_text: OPTIONAL. A number ("7" -> vertices 0..6) or a list of
                   names ("A B C D"); needed only to add isolated vertices
                   or to fix the vertex order.
    The declaration is appended AFTER the edges so that error messages keep
    the line numbers of the edge box.
    """
    text = edges_text
    declaration = vertices_text.strip()
    if declaration:
        if re.fullmatch(r"\d+", declaration):
            line = f"n={declaration}"
        else:
            line = "vertices: " + declaration
        text = edges_text.rstrip("\n") + "\n" + line + "\n"
    try:
        graph = parse_edge_list(text)
    except GraphParseError as exc:
        raise InputError(str(exc)) from exc
    except ValueError as exc:                           # e.g. huge n
        raise InputError(str(exc)) from exc
    if graph.n > MAX_VERTICES:
        raise InputError(
            f"the graph has {graph.n} vertices; the GUI accepts at most "
            f"{MAX_VERTICES}")
    return graph


def graph_to_text(graph: Graph) -> str:
    """Edge-list text for a Graph (round-trips through parse_edge_list).

    Used to show files loaded from DIMACS (.col) in the edge box, so what the
    user sees is exactly what will be solved. A `vertices:` line is written
    only when it is needed (isolated vertices or a different vertex order).
    """
    lines: List[str] = []
    first_seen: List[str] = []
    seen = set()
    for u, v in graph.edges:
        for x in (graph.names[u], graph.names[v]):
            if x not in seen:
                seen.add(x)
                first_seen.append(x)
    if graph.n > 0 and first_seen != graph.names:
        lines.append("vertices: " + " ".join(graph.names))
    lines.extend(f"{graph.names[u]} {graph.names[v]}" for u, v in graph.edges)
    return "\n".join(lines) + ("\n" if lines else "")


def describe_graph(graph: Graph) -> str:
    """One-line summary: '5 vertices, 5 edges (2 isolated)'."""
    isolated = sum(1 for v in range(graph.n) if graph.degree(v) == 0)
    text = "1 vertex" if graph.n == 1 else f"{graph.n} vertices"
    text += f", {graph.num_edges} edge" + ("" if graph.num_edges == 1 else "s")
    if isolated:
        text += f" ({isolated} isolated)"
    return text


def error_line_number(message: str) -> Optional[int]:
    """Line number inside an 'line 3: ...' parser message, else None."""
    m = re.match(r"line (\d+):", message)
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------------------
# examples and files
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ExampleGraph:
    name: str                   # file name without extension
    path: str
    chi: Optional[int] = None   # known chromatic number (examples only)
    kind: str = "example"       # "example" | "benchmark"

    @property
    def label(self) -> str:
        if self.kind == "benchmark":
            return f"{self.name}  (benchmark)"
        if self.chi is not None:
            return f"{self.name}  (χ = {self.chi})"
        return self.name


def list_examples(examples_dir: os.PathLike = EXAMPLES_DIR,
                  benchmarks_dir: os.PathLike = BENCHMARKS_DIR
                  ) -> List[ExampleGraph]:
    """Example graphs for the dropdown: data/examples/*.txt (M1) first, then
    any benchmark graphs M6 has added to data/benchmarks/ (.col or .txt)."""
    result: List[ExampleGraph] = []
    examples_dir, benchmarks_dir = Path(examples_dir), Path(benchmarks_dir)
    chi: Dict[str, int] = {}
    chi_file = examples_dir / "expected_chi.json"
    if chi_file.is_file():
        try:
            chi = json.loads(chi_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            chi = {}
    if examples_dir.is_dir():
        for p in sorted(examples_dir.glob("*.txt")):
            result.append(ExampleGraph(p.stem, str(p), chi.get(p.stem)))
    if benchmarks_dir.is_dir():
        for p in sorted(list(benchmarks_dir.glob("*.col"))
                        + list(benchmarks_dir.glob("*.txt"))):
            result.append(ExampleGraph(p.stem, str(p), None, "benchmark"))
    return result


def read_graph_file(path: str) -> str:
    """Text to show in the edge box for a graph file (.col or edge list).

    DIMACS files are parsed and converted back to edge-list text; edge-list
    files are shown as they are (comments included). Raises InputError.
    """
    try:
        if os.path.splitext(path)[1].lower() == ".col":
            return graph_to_text(load_graph(path))
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except GraphParseError as exc:
        raise InputError(f"{os.path.basename(path)}: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise InputError(f"{os.path.basename(path)} is not a text file") from exc
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc.strerror or exc}") from exc


# ---------------------------------------------------------------------------
# parameters
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ParamSpec:
    key: str
    label: str
    kind: str                       # "int" | "float" | "choice"
    default: Any
    help: str
    group: str                      # "general" | "ga" | "ma"
    choices: Tuple[str, ...] = ()
    minimum: Optional[float] = None
    maximum: Optional[float] = None


GA_KEYS = ("population_size", "generations", "crossover_rate",
           "mutation_rate", "selection", "crossover", "mutation",
           "survivors", "elitism_count", "seed")
MA_KEYS = ("local_search_rate", "local_search_steps")


def param_specs() -> List[ParamSpec]:
    """Every field the GUI shows, in screen order.

    Default values are READ FROM the config classes (M3/M4 own them), so if
    they change a default the GUI follows automatically.
    """
    from src.core.result import (CROSSOVERS, MUTATIONS, SELECTIONS as SELS,
                                 SURVIVORS)
    d = MAConfig()
    return [
        ParamSpec("time_limit", "Time limit (s)", "float", DEFAULT_TIME_LIMIT,
                  "Maximum wall-clock seconds for EACH algorithm. In "
                  "'Compare all three' every algorithm gets the same limit. "
                  "When it is reached the best result so far is shown.",
                  "general", minimum=0.01, maximum=86400),
        ParamSpec("seed", "Random seed", "int", d.seed,
                  "Same seed + same settings = same result (reproducible). "
                  "Used by GA and MA; backtracking is deterministic.",
                  "general", minimum=0, maximum=2**32 - 1),
        ParamSpec("population_size", "Population size", "int",
                  d.population_size,
                  "Number of colourings kept in every generation. Larger = "
                  "more diversity but slower generations. Minimum 2.",
                  "ga", minimum=2, maximum=100000),
        ParamSpec("generations", "Max generations", "int", d.generations,
                  "Generation budget for each attempt with a fixed number "
                  "of colours k. The attempt also stops at 0 conflicts or "
                  "at the time limit.", "ga", minimum=1, maximum=10**7),
        ParamSpec("crossover_rate", "Crossover rate", "float",
                  d.crossover_rate,
                  "Probability that two selected parents are recombined "
                  "(otherwise they are copied unchanged). Range 0 to 1.",
                  "ga", minimum=0.0, maximum=1.0),
        ParamSpec("mutation_rate", "Mutation rate (per gene)", "float",
                  d.mutation_rate,
                  "Probability that a gene (the colour of one vertex) is "
                  "changed. Too low = no new material; too high = random "
                  "search. Range 0 to 1.", "ga", minimum=0.0, maximum=1.0),
        ParamSpec("selection", "Parent selection", "choice", d.selection,
                  "tournament: the best of 3 random individuals wins. "
                  "roulette: the fewer conflicts, the bigger the chance.",
                  "ga", choices=tuple(SELS)),
        ParamSpec("crossover", "Crossover", "choice", d.crossover,
                  "one_point: child = start of parent A + end of parent B. "
                  "uniform: every gene comes from A or B at random.",
                  "ga", choices=tuple(CROSSOVERS)),
        ParamSpec("mutation", "Mutation", "choice", d.mutation,
                  "random: recolour genes with a random colour. "
                  "conflict_directed: recolour only vertices that are in a "
                  "conflict, with their least-clashing colour.",
                  "ga", choices=tuple(MUTATIONS)),
        ParamSpec("survivors", "Survivor selection", "choice", d.survivors,
                  "generational: children replace the parents (except the "
                  "elite). mu_plus_lambda: parents and children compete and "
                  "the best survive.", "ga", choices=tuple(SURVIVORS)),
        ParamSpec("elitism_count", "Elitism (elite count)", "int",
                  d.elitism_count,
                  "Number of best individuals copied unchanged into the "
                  "next generation (used by 'generational'). Between 0 and "
                  "the population size.", "ga", minimum=0, maximum=100000),
        ParamSpec("local_search_rate", "Local-search rate", "float",
                  d.local_search_rate,
                  "MA only: fraction of children improved by local search "
                  "(min-conflicts repair). 0 behaves like a plain GA. "
                  "Range 0 to 1.", "ma", minimum=0.0, maximum=1.0),
        ParamSpec("local_search_steps", "Local-search steps", "int",
                  d.local_search_steps,
                  "MA only: maximum repair steps for each improved child. "
                  "More steps = stronger but slower local search.",
                  "ma", minimum=0, maximum=10**6),
    ]


def relevant_keys(selection: str) -> List[str]:
    """Which fields matter for the chosen algorithm (the others are ignored,
    so a typo in a hidden field never blocks a run)."""
    keys = ["time_limit"]
    if selection in ("ga", "ma", "compare"):
        keys += list(GA_KEYS)
    if selection in ("ma", "compare"):
        keys += list(MA_KEYS)
    return keys


def parse_params(values: Mapping[str, str], selection: str) -> Dict[str, Any]:
    """Convert the text fields to typed values and check every range.

    Raises InputError listing ALL problems (one per line) so the user can fix
    them in one go.
    """
    specs = {s.key: s for s in param_specs()}
    wanted = relevant_keys(selection)
    out: Dict[str, Any] = {}
    problems: List[str] = []
    for key in wanted:
        spec = specs[key]
        raw = str(values.get(key, "")).strip()
        try:
            if spec.kind == "choice":
                if raw not in spec.choices:
                    raise ValueError(f"choose one of: {', '.join(spec.choices)}")
                out[key] = raw
                continue
            if raw == "":
                raise ValueError("this field is empty")
            if spec.kind == "int":
                try:
                    value: Any = int(raw)
                except ValueError:
                    raise ValueError("must be a whole number") from None
            else:
                try:
                    value = float(raw.replace(",", "."))
                except ValueError:
                    raise ValueError("must be a number") from None
                if value != value or value in (float("inf"), float("-inf")):
                    raise ValueError("must be a finite number")
            if spec.minimum is not None and value < spec.minimum:
                raise ValueError(f"must be at least {spec.minimum:g}")
            if spec.maximum is not None and value > spec.maximum:
                raise ValueError(f"must be at most {spec.maximum:g}")
            if key == "time_limit" and value <= 0:
                raise ValueError("must be greater than 0")
            out[key] = value
        except ValueError as exc:
            problems.append(f"• {spec.label}: {exc}")
    if ("elitism_count" in out and "population_size" in out
            and out["elitism_count"] > out["population_size"]):
        problems.append("• Elitism (elite count): cannot be larger than the "
                        "population size")
    if problems:
        raise InputError("Please fix these fields:\n" + "\n".join(problems))
    return out


def make_config(algorithm: str, params: Mapping[str, Any]):
    """GAConfig / MAConfig / None (backtracking has no configuration)."""
    if algorithm == "backtracking":
        return None
    try:
        ga_fields = {k: params[k] for k in GA_KEYS}
        if algorithm == "ga":
            return GAConfig(**ga_fields)
        if algorithm == "ma":
            return MAConfig(**ga_fields,
                            **{k: params[k] for k in MA_KEYS})
    except KeyError as exc:
        raise InputError(f"missing parameter {exc}") from exc
    except ValueError as exc:                       # __post_init__ checks
        raise InputError(str(exc)) from exc
    raise ValueError(f"unknown algorithm {algorithm!r}")


def config_summary(config) -> str:
    """Compact text of a config for tables / CSV ('' for backtracking)."""
    if config is None:
        return ""
    keys = list(GA_KEYS) + (list(MA_KEYS) if isinstance(config, MAConfig) else [])
    return ", ".join(f"{k}={getattr(config, k)}" for k in keys)


# ---------------------------------------------------------------------------
# running
# ---------------------------------------------------------------------------
@dataclass
class RunRecord:
    """One finished run: everything the screen and the CSV need."""
    run_id: int
    algorithm: str
    graph: Graph
    graph_label: str
    result: SolverResult
    time_limit: float
    config: Any = None
    known_chi: Optional[int] = None
    started_at: str = field(default_factory=lambda: time.strftime("%H:%M:%S"))


def get_solver(name: str) -> Callable[..., SolverResult]:
    """The solve() function of an algorithm (imported lazily so a broken
    module of another member only affects its own algorithm)."""
    if name == "backtracking":
        from src.algorithms import backtracking as module
    elif name == "ga":
        from src.algorithms import genetic_algorithm as module
    elif name == "ma":
        from src.algorithms import memetic_algorithm as module
    elif name == "dummy":
        from src.core import dummy_solver as module
    else:
        raise ValueError(f"unknown algorithm {name!r}")
    return module.solve


def algorithms_for(selection: str) -> List[str]:
    if selection == "compare":
        return list(ALGORITHMS)
    if selection in ALGORITHMS or selection == "dummy":
        return [selection]
    raise ValueError(f"unknown selection {selection!r}")


def run_selection(graph: Graph, selection: str, params: Mapping[str, Any],
                  graph_label: str = "custom graph", known_chi: Optional[int] = None,
                  first_run_id: int = 1,
                  on_start: Optional[Callable[[str], None]] = None,
                  on_result: Optional[Callable[[RunRecord], None]] = None,
                  solvers: Optional[Mapping[str, Callable[..., SolverResult]]] = None
                  ) -> List[RunRecord]:
    """Run one algorithm, or all three one after the other (so the timings
    are not disturbed by each other). BLOCKING: the GUI calls it in a worker
    thread. Every algorithm gets the same graph, seed and time limit.
    """
    time_limit = float(params["time_limit"])
    records: List[RunRecord] = []
    for offset, name in enumerate(algorithms_for(selection)):
        if on_start:
            on_start(name)
        config = make_config(name, params) if name != "dummy" else None
        solver = (solvers or {}).get(name) or get_solver(name)
        result = solver(graph, config, time_limit)
        record = RunRecord(first_run_id + offset, name, graph, graph_label,
                           result, time_limit, config, known_chi)
        records.append(record)
        if on_result:
            on_result(record)
    return records


# ---------------------------------------------------------------------------
# describing a result for the screen
# ---------------------------------------------------------------------------
@dataclass
class ResultView:
    """What to show for one run. Built only from the validator's findings."""
    title: str
    verdict: str                    # "valid" | "invalid" | "none"
    banner: str
    banner_kind: str                # "ok" | "warn" | "error" | "info"
    summary: str                    # one compact line under the picture
    notes: List[str]
    rows: List[Tuple[str, str]]     # (metric, value) for the details table
    conflicts: Optional[int]
    colours: Optional[int]
    colouring: Optional[List[int]]  # None if there is nothing to draw


STAT_LABELS = [
    ("nodes", "Search nodes"),
    ("backtracks", "Backtracks"),
    ("k_reached", "Last k tried"),
    ("lower_bound", "Lower bound on χ"),
    ("proved_optimal", "Proved optimal"),
    ("generations", "Generations"),
    ("evaluations", "Fitness evaluations"),
    ("k_start", "Start k (max degree + 1)"),
    ("k_best", "Best k found"),
    ("k_failed", "k where the search gave up"),
    ("ls_calls", "Local-search calls"),
    ("ls_steps", "Local-search steps"),
    ("ls_moves", "Local-search moves"),
    ("ls_conflicts_removed", "Conflicts removed by local search"),
]
_KNOWN_STAT_KEYS = {k for k, _ in STAT_LABELS}


def _fmt_stat(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        return f"{value:,.3f}"
    return str(value)


def _fmt_time(seconds: float) -> str:
    if seconds < 1:
        return f"{seconds * 1000:.1f} ms"
    return f"{seconds:.3f} s"


def describe_result(record: RunRecord) -> ResultView:
    """Re-check the colouring with the validator and build the screen text."""
    graph, result = record.graph, record.result
    name = ALGORITHM_LABELS.get(record.algorithm, record.algorithm)
    colouring = list(result.colouring) if result.colouring is not None else None

    drawable = colouring is not None and len(colouring) == graph.n
    conflicts: Optional[int] = None
    if drawable:
        try:
            conflicts = count_conflicts(graph, colouring)
        except (ValueError, TypeError):
            drawable = False
    valid = drawable and is_valid(graph, colouring)
    colours = num_colours_used(colouring) if drawable else None
    if not drawable:
        colouring = None

    notes: List[str] = []
    stats = result.stats or {}
    limit = record.time_limit
    hit_limit = (result.status == "timeout"
                 and result.runtime_sec >= 0.95 * limit)

    # ---- verdict (validator only) ----
    if valid:
        verdict, kind = "valid", "ok"
        banner = "✔ VALID colouring (checked by the validator)"
    elif drawable:
        verdict, kind = "invalid", "error"
        banner = f"✘ INVALID colouring: {conflicts} conflicting edge(s)"
    else:
        verdict, kind = "none", "warn"
        banner = "No colouring found"

    # ---- disagreement with the solver ----
    if bool(result.is_valid) != bool(valid):
        notes.append("⚠ The solver reported is_valid="
                     f"{bool(result.is_valid)} but the validator says "
                     f"{bool(valid)}. The validator's verdict is shown.")
        kind = "error"
    if result.status == "solved" and not valid and record.algorithm != "dummy":
        notes.append("⚠ The solver says 'solved' but its colouring did not "
                     "pass the validator.")
        kind = "error"

    # ---- timeouts ----
    if hit_limit:
        notes.append(f"⏱ Time limit reached ({limit:g} s).")
        if valid:
            notes.append("The best valid colouring found so far is shown.")
            if kind == "ok":
                kind = "warn"
        elif record.algorithm == "backtracking":
            notes.append("Backtracking tries k = 1, 2, 3, … and has no "
                         "colouring until the first k succeeds, so there is "
                         "nothing to draw.")
        else:
            notes.append("No valid colouring was found in time.")
    elif result.status == "timeout" and not valid:
        notes.append("The search ended without finding a valid colouring "
                     "(for GA/MA this is NOT a proof that none exists).")

    if record.algorithm == "backtracking":
        if "lower_bound" in stats and stats.get("lower_bound"):
            if stats.get("proved_optimal") and valid:
                notes.append(f"Optimal: χ(G) = {colours}, proved by "
                             "exhaustive search (all smaller k failed).")
            else:
                notes.append(f"Proved so far: χ(G) ≥ {stats['lower_bound']}.")
    elif valid and record.algorithm in ("ga", "ma"):
        notes.append(f"{colours} colours found: an upper bound on χ(G), "
                     "not a proof of optimality.")

    if record.known_chi is not None and valid:
        gap = colours - record.known_chi
        if gap == 0:
            notes.append(f"Matches the known χ = {record.known_chi}.")
        elif gap > 0:
            notes.append(f"Known χ = {record.known_chi}: this colouring uses "
                         f"{gap} more colour(s) than necessary.")

    # ---- compact summary line ----
    pieces = []
    if colours is not None:
        pieces.append(f"{colours} colour" + ("" if colours == 1 else "s"))
    pieces.append(_fmt_time(result.runtime_sec))
    if conflicts:
        pieces.append(f"{conflicts} conflict(s)")
    summary = " · ".join(pieces)

    # ---- details table ----
    verdict_text = {"valid": "valid", "invalid": "INVALID",
                    "none": "no colouring"}[verdict]
    rows: List[Tuple[str, str]] = [
        ("Algorithm", name),
        ("Solver status", result.status),
        ("Validator verdict", verdict_text),
        ("Colours used", str(colours) if colours is not None else "—"),
        ("Conflicting edges", str(conflicts) if conflicts is not None else "—"),
        ("Runtime", _fmt_time(result.runtime_sec)),
        ("Time limit", f"{limit:g} s"),
    ]
    for key, label in STAT_LABELS:
        if key in stats:
            rows.append((label, _fmt_stat(stats[key])))
    for key in stats:
        if key not in _KNOWN_STAT_KEYS:
            rows.append((str(key), _fmt_stat(stats[key])))
    if record.config is not None:
        rows.append(("Parameters", config_summary(record.config)))

    return ResultView(title=name, verdict=verdict, banner=banner,
                      banner_kind=kind, summary=summary, notes=notes,
                      rows=rows, conflicts=conflicts, colours=colours,
                      colouring=colouring)


# ---------------------------------------------------------------------------
# run-history table and CSV export
# ---------------------------------------------------------------------------
TABLE_COLUMNS = ("Run", "Graph", "Algorithm", "Status", "Validator",
                 "Colours", "Time (s)", "Effort")


def _effort(record: RunRecord) -> str:
    stats = record.result.stats or {}
    if "nodes" in stats:
        return f"{stats['nodes']:,} nodes"
    if "generations" in stats:
        return f"{stats['generations']:,} gens / {stats.get('evaluations', 0):,} evals"
    return ""


def summary_row(record: RunRecord) -> Tuple[str, ...]:
    view = describe_result(record)
    return (str(record.run_id), record.graph_label,
            SHORT_LABELS.get(record.algorithm, record.algorithm),
            record.result.status,
            {"valid": "valid", "invalid": "INVALID",
             "none": "none"}[view.verdict],
            str(view.colours) if view.colours is not None else "—",
            f"{record.result.runtime_sec:.3f}", _effort(record))


CSV_COLUMNS = ("run", "time_of_day", "graph", "vertices", "edges",
               "algorithm", "solver_status", "validator", "colours_used",
               "conflicting_edges", "runtime_sec", "time_limit_sec",
               "stats", "parameters")


def export_records_csv(path: str, records: Sequence[RunRecord]) -> None:
    """Write the run history to a CSV file (UTF-8 with BOM so Excel opens
    it correctly)."""
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(CSV_COLUMNS)
        for r in records:
            view = describe_result(r)
            w.writerow([
                r.run_id, r.started_at, r.graph_label, r.graph.n,
                r.graph.num_edges, r.algorithm, r.result.status,
                view.verdict,
                view.colours if view.colours is not None else "",
                view.conflicts if view.conflicts is not None else "",
                f"{r.result.runtime_sec:.6f}", r.time_limit,
                json.dumps(r.result.stats, sort_keys=True, default=str),
                config_summary(r.config),
            ])
