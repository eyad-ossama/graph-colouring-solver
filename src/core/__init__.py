"""Shared foundation (owner: M1). Everyone imports from here; nobody edits it
without telling the group first (see README, section 'Working rules')."""
from .graph_model import Graph
from .validation import (count_conflicts, is_valid, conflicting_vertices,
                         num_colours_used)
from .result import SolverResult, GAConfig, MAConfig, make_result
from .graph_io import (parse_edge_list, parse_dimacs, load_graph,
                       GraphParseError)

__all__ = ["Graph", "count_conflicts", "is_valid", "conflicting_vertices",
           "num_colours_used", "SolverResult", "GAConfig", "MAConfig",
           "make_result", "parse_edge_list", "parse_dimacs", "load_graph",
           "GraphParseError"]
