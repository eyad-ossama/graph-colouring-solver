"""Reading graphs from user text and from files (owner: M1).

EDGE-LIST TEXT (user input in the GUI / simple files)
-----------------------------------------------------
    # comments start with '#'
    A B          <- one edge per line; separators: spaces and/or commas
    B, C
    n=7          <- OPTIONAL: declares vertices "0".."6" (isolated vertices!)
    vertices: A B C D   <- OPTIONAL alternative: declares vertices and their order

* Without n= / vertices:, vertices are created in order of first appearance.
* With n= or vertices:, an edge using an undeclared vertex is an error.
* n= and vertices: cannot be combined.
* Self-loops -> error. Duplicate edges (also reversed) -> silently ignored.
* Empty text -> empty graph (n = 0); the GUI should tell the user.

DIMACS .col (benchmarks)
------------------------
    c comment
    p edge N M     (also accepts 'p col N M')
    e u v          (1-based vertex numbers)
Vertex names become "1".."N" so they match the file.
"""
from __future__ import annotations

import os
import re
from typing import Dict, List, Optional, Tuple

from .graph_model import Graph


class GraphParseError(ValueError):
    """Raised with a human-readable message (includes the line number)."""


def _err(lineno: int, msg: str) -> GraphParseError:
    return GraphParseError(f"line {lineno}: {msg}")


def parse_edge_list(text: str) -> Graph:
    declared_n: Optional[int] = None
    declared_names: Optional[List[str]] = None
    raw_edges: List[Tuple[int, str, str]] = []

    for lineno, line in enumerate(text.splitlines(), start=1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue

        m = re.fullmatch(r"[nN]\s*=\s*(\S+)", line)
        if m:
            if declared_n is not None:
                raise _err(lineno, "n= declared twice")
            if declared_names is not None:
                raise _err(lineno, "use either n= or vertices:, not both")
            try:
                declared_n = int(m.group(1))
            except ValueError:
                raise _err(lineno, f"n must be a whole number, got {m.group(1)!r}")
            if declared_n < 0:
                raise _err(lineno, "n must be >= 0")
            continue

        m = re.match(r"vertices\s*[:=]\s*(.*)", line, re.IGNORECASE)
        if m:
            if declared_names is not None:
                raise _err(lineno, "vertices: declared twice")
            if declared_n is not None:
                raise _err(lineno, "use either n= or vertices:, not both")
            names = [t for t in re.split(r"[\s,]+", m.group(1)) if t]
            if len(set(names)) != len(names):
                raise _err(lineno, "duplicate name in vertices: list")
            declared_names = names
            continue

        tokens = [t for t in re.split(r"[\s,]+", line) if t]
        if len(tokens) != 2:
            raise _err(lineno, f"expected an edge like 'A B', got {line!r}")
        a, b = tokens
        if a == b:
            raise _err(lineno, f"self-loop on vertex {a!r} is not allowed")
        raw_edges.append((lineno, a, b))

    # decide the vertex list
    if declared_n is not None:
        names = [str(i) for i in range(declared_n)]
        strict = True
    elif declared_names is not None:
        names = list(declared_names)
        strict = True
    else:
        names, strict = [], False
        seen = set()
        for _, a, b in raw_edges:
            for x in (a, b):
                if x not in seen:
                    seen.add(x)
                    names.append(x)

    index: Dict[str, int] = {name: i for i, name in enumerate(names)}
    edges: List[Tuple[int, int]] = []
    for lineno, a, b in raw_edges:
        for x in (a, b):
            if x not in index:
                raise _err(lineno, f"vertex {x!r} is not declared (declared: "
                                   f"{'n=' + str(len(names)) if declared_n is not None else 'vertices: list'})")
        edges.append((index[a], index[b]))
    return Graph(len(names), edges, names)


def parse_dimacs(text: str) -> Graph:
    n: Optional[int] = None
    edges: List[Tuple[int, int]] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        parts = line.split()
        if not parts:
            continue
        tag = parts[0]
        if tag == "c":
            continue
        if tag == "p":
            if n is not None:
                raise _err(lineno, "second 'p' line")
            if len(parts) < 4 or parts[1] not in ("edge", "edges", "col"):
                raise _err(lineno, "expected 'p edge <vertices> <edges>'")
            try:
                n = int(parts[2])
            except ValueError:
                raise _err(lineno, f"vertex count must be a whole number, got {parts[2]!r}")
            if n < 0:
                raise _err(lineno, "vertex count must be >= 0")
        elif tag == "e":
            if n is None:
                raise _err(lineno, "'e' line before the 'p' line")
            if len(parts) < 3:
                raise _err(lineno, "expected 'e <u> <v>'")
            try:
                u, v = int(parts[1]), int(parts[2])
            except ValueError:
                raise _err(lineno, f"edge endpoints must be whole numbers: {line!r}")
            if not (1 <= u <= n and 1 <= v <= n):
                raise _err(lineno, f"edge ({u}, {v}) is outside 1..{n}")
            if u == v:
                raise _err(lineno, f"self-loop on vertex {u} is not allowed")
            edges.append((u - 1, v - 1))
        # any other tag (some benchmark files add extra lines) is ignored
    if n is None:
        raise GraphParseError("no 'p edge <vertices> <edges>' line found")
    return Graph(n, edges, [str(i) for i in range(1, n + 1)])


def load_graph(path: str) -> Graph:
    """Load a graph file: '.col' -> DIMACS, anything else -> edge-list text."""
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if os.path.splitext(path)[1].lower() == ".col":
        return parse_dimacs(text)
    return parse_edge_list(text)
