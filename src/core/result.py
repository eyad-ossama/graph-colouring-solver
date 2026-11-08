"""Result and config types shared by every algorithm (owner: M1).

M1 defines the FIELDS. M3 (GA) and M4 (MA) own the DEFAULT VALUES: the ones
below are provisional so that everybody can start; change them freely, but
do not rename/remove fields without announcing it to the group.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from .graph_model import Graph
from .validation import is_valid, num_colours_used

ALGORITHMS = ("backtracking", "ga", "ma", "dummy")   # "dummy" = M1's mock solver
STATUSES = ("solved", "timeout")

SELECTIONS = ("tournament", "roulette")
CROSSOVERS = ("one_point", "uniform")
MUTATIONS = ("random", "conflict_directed")
SURVIVORS = ("generational", "mu_plus_lambda")


@dataclass
class SolverResult:
    algorithm: str                      # "backtracking" | "ga" | "ma"
    status: str                         # "solved" | "timeout"
    colouring: Optional[List[int]] = None
    num_colours: int = 0                # distinct colours used
    is_valid: bool = False              # filled by the validator, NEVER by a solver
    runtime_sec: float = 0.0
    # backtracking: nodes, backtracks | ga/ma: generations, evaluations
    stats: Dict[str, Any] = field(default_factory=dict)
    # GA/MA only: [{"gen": i, "best_conflicts": x, "avg_conflicts": y}, ...]
    history: List[Dict[str, Any]] = field(default_factory=list)


def make_result(graph: Graph, algorithm: str, status: str,
                colouring: Optional[Sequence[int]], runtime_sec: float,
                stats: Optional[Dict[str, Any]] = None,
                history: Optional[List[Dict[str, Any]]] = None) -> SolverResult:
    """Build a SolverResult the right way: validity and colour count are
    computed HERE by the validator, so a solver cannot claim a wrong answer.
    Every solver should end with `return make_result(...)`.

    Note: `status` is passed through as given. The UI/experiments must trust
    `result.is_valid`, not the solver's status.
    """
    if algorithm not in ALGORITHMS:
        raise ValueError(f"unknown algorithm {algorithm!r}; expected one of {ALGORITHMS}")
    if status not in STATUSES:
        raise ValueError(f"unknown status {status!r}; expected one of {STATUSES}")

    col = list(colouring) if colouring is not None else None
    return SolverResult(
        algorithm=algorithm,
        status=status,
        colouring=col,
        num_colours=num_colours_used(col) if col is not None else 0,
        is_valid=is_valid(graph, col),
        runtime_sec=float(runtime_sec),
        stats=dict(stats) if stats else {},
        history=list(history) if history else [],
    )


@dataclass
class GAConfig:
    population_size: int = 100
    generations: int = 500
    crossover_rate: float = 0.9
    mutation_rate: float = 0.02
    selection: str = "tournament"       # "tournament" | "roulette"
    crossover: str = "one_point"        # "one_point" | "uniform"
    mutation: str = "random"            # "random" | "conflict_directed"
    survivors: str = "generational"     # "generational" | "mu_plus_lambda"
    elitism_count: int = 2
    seed: int = 42

    def __post_init__(self) -> None:
        if self.population_size < 2:
            raise ValueError("population_size must be >= 2")
        if self.generations < 1:
            raise ValueError("generations must be >= 1")
        for name in ("crossover_rate", "mutation_rate"):
            if not 0.0 <= getattr(self, name) <= 1.0:
                raise ValueError(f"{name} must be in [0, 1]")
        if not 0 <= self.elitism_count <= self.population_size:
            raise ValueError("elitism_count must be in [0, population_size]")
        for name, allowed in (("selection", SELECTIONS), ("crossover", CROSSOVERS),
                              ("mutation", MUTATIONS), ("survivors", SURVIVORS)):
            if getattr(self, name) not in allowed:
                raise ValueError(f"{name} must be one of {allowed}, got {getattr(self, name)!r}")


@dataclass
class MAConfig(GAConfig):
    local_search_rate: float = 0.2      # fraction of children improved (0 = plain GA)
    local_search_steps: int = 50

    def __post_init__(self) -> None:
        super().__post_init__()
        if not 0.0 <= self.local_search_rate <= 1.0:
            raise ValueError("local_search_rate must be in [0, 1]")
        if self.local_search_steps < 0:
            raise ValueError("local_search_steps must be >= 0")
