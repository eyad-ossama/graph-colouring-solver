# Example graphs (owner: M1)

Tiny graphs whose chromatic number is known. `expected_chi.json` maps each
file name (without `.txt`) to its chromatic number; M5 can use it for the
example dropdown and everyone can use it as a correctness check.
`tests/test_core.py` proves each value by brute force.

Format: see `src/core/graph_io.py` (edge list; optional `n=7` or
`vertices: A B C` line to declare isolated vertices).
