# Backtracking: states, actions, state space (owner: M2)

## Problem as a search problem
| Item | Definition |
|---|---|
| **State** | A partial colouring: the first `d` vertices of the chosen vertex order have a colour in {0..k-1}, the rest are uncoloured. |
| **Initial state** | Nothing coloured (`d = 0`). |
| **Action** | Give the next vertex `v` a colour `c` that no already-coloured neighbour of `v` has. |
| **Transition** | `d -> d + 1`. |
| **Goal test** | `d = n` (all vertices coloured). Because every action respects the neighbours, a goal state is automatically a valid colouring. |
| **Cost** | Not needed: we want the smallest `k`, found by trying k = 1, 2, 3, ... |

## State space size
Without any pruning each of the `n` vertices can take any of `k` colours, so
there are about **k^n** complete assignments. Checking the neighbours (the
action definition) removes the invalid branches early, but the worst case is
still exponential. That is why backtracking only works on small / medium
graphs and why a time limit is mandatory.

## How k is searched
For k = 1, 2, 3, ...: run the depth-first search for "is a k-colouring
possible?". The first k that succeeds is the chromatic number, because all
smaller k were fully explored and failed. So a solved result is a **proof of
optimality** (`stats["proved_optimal"] = True`).

## Pruning (parts of backtracking itself, not an extra algorithm)
1. **Neighbour check** - only colours not used by coloured neighbours.
2. **Vertex order, most constrained first** (`constrained_order`): start from
   the max-degree vertex, then take the vertex with the most already-ordered
   neighbours (ties: higher degree). Failures are found near the root.
3. **Symmetry breaking**: vertex at depth `d` may use colours
   `0 .. min(k-1, used)` where `used` = colours opened so far. Colourings that
   differ only by renaming colours are explored once.

## Evidence (node counts; reproduce with the snippet below)
Random graph G(n, p) with `random.Random(seed)`:

| Graph | plain | symmetry only | ordering only | both |
|---|---|---|---|---|
| n=20, p=0.3, seed=1 | 708 | 185 | 43 | 29 |
| n=25, p=0.3, seed=2 | 74,713 | 18,345 | 57 | 43 |
| n=30, p=0.2, seed=3 | 11,530 | 2,029 | 51 | 37 |
| n=25, p=0.5, seed=4 | 14,316,474 | 20,177 | 572,798 | **862** |

Node counts are deterministic; running time is not (it depends on the
machine). The plain search on the last graph needed about 24 s on one
machine and finished within a 20 s limit on another, while the pruned search
needs milliseconds. All variants give the same chromatic number (chi = 7 for
the last graph).

```python
import random
from src.core import Graph
from src.algorithms.backtracking import solve
def rnd(n, p, seed):
    r = random.Random(seed)
    return Graph(n, [(i, j) for i in range(n) for j in range(i+1, n) if r.random() < p])
g = rnd(25, 0.5, 4)
for o, s in [(False, False), (False, True), (True, False), (True, True)]:
    r = solve(g, time_limit=120, use_ordering=o, use_symmetry=s)
    print(o, s, r.status, r.num_colours, r.stats["nodes"])
```

## Timeout behaviour and limitation
Because k goes up from 1, backtracking holds **no valid colouring** until its
first solution. On timeout it returns `colouring=None`, `status="timeout"`
(the validator then reports `is_valid=False`). It still reports
`stats["lower_bound"] = k_reached`: all smaller k were fully explored and
failed, so chi >= k_reached. Starting from a greedy upper
bound would fix this, but it needs the TA's confirmation that it is not an
"extra algorithm" (-5 marks), so it is NOT implemented.

## Stats reported
`nodes` (successful assignments), `backtracks` (undo steps), `k_reached`
(last k tried), `lower_bound` (chi >= this; equals chi when solved),
`proved_optimal`.
