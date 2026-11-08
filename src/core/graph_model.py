"""Graph class (owner: M1).

Vertices are integers 0..n-1. `names[i]` is the display name of vertex i
(e.g. "A", "B" or "1", "2"). The graph is simple and undirected: self-loops
are rejected, duplicate edges are ignored. Treat a Graph as READ-ONLY.
"""
from __future__ import annotations

import operator
from typing import Iterable, List, Optional, Sequence, Tuple


class Graph:
    def __init__(self, n: int, edges: Iterable[Tuple[int, int]] = (),
                 names: Optional[Sequence[str]] = None):
        n = operator.index(n)
        if n < 0:
            raise ValueError(f"number of vertices must be >= 0, got {n}")

        if names is None:
            names = [str(i) for i in range(n)]
        else:
            names = [str(x) for x in names]
            if len(names) != n:
                raise ValueError(f"expected {n} names, got {len(names)}")
            if len(set(names)) != n:
                raise ValueError("vertex names must be unique")

        adj_sets = [set() for _ in range(n)]
        for e in edges:
            u, v = e
            u, v = operator.index(u), operator.index(v)
            if not (0 <= u < n and 0 <= v < n):
                raise ValueError(f"edge ({u}, {v}) uses a vertex outside 0..{n - 1}")
            if u == v:
                raise ValueError(f"self-loop on vertex {u} is not allowed")
            adj_sets[u].add(v)
            adj_sets[v].add(u)

        self.n: int = n
        self.names: List[str] = names
        self.adj: List[List[int]] = [sorted(s) for s in adj_sets]
        # each edge once, as (u, v) with u < v, sorted
        self.edges: List[Tuple[int, int]] = sorted(
            (u, v) for u in range(n) for v in self.adj[u] if u < v)
        self._edge_set = frozenset(self.edges)
        self._index = {name: i for i, name in enumerate(self.names)}

    # ---- queries -------------------------------------------------------
    def neighbors(self, v: int) -> List[int]:
        """Neighbours of v (sorted). Do not modify the returned list."""
        return self.adj[v]

    def degree(self, v: int) -> int:
        return len(self.adj[v])

    def max_degree(self) -> int:
        return max((len(a) for a in self.adj), default=0)

    def has_edge(self, u: int, v: int) -> bool:
        return (u, v) in self._edge_set or (v, u) in self._edge_set

    @property
    def num_edges(self) -> int:
        return len(self.edges)

    def index_of(self, name: str) -> int:
        """Vertex index for a display name (KeyError if unknown)."""
        return self._index[name]

    def __repr__(self) -> str:
        return f"Graph(n={self.n}, edges={self.num_edges})"
