# GA flowchart (owner: M3)

Paste into https://mermaid.live to export PNG/SVG for the report.

```mermaid
flowchart TD
    A([Start: graph, config, time_limit]) --> B[k = max degree + 1, best = None]
    B --> C[Create random population with colours 0..k-1]
    C --> D[Fitness of each = number of conflicting edges]
    D --> E{Best fitness = 0 ?}
    E -- yes --> F[best = that colouring, k = colours used - 1]
    F --> G{k >= 1 ?}
    G -- yes --> C
    G -- no --> Z([Return best, status = solved])
    E -- no --> H{Time limit reached?}
    H -- yes --> T([Return best valid so far, status = timeout])
    H -- no --> I{Generation limit reached?}
    I -- yes --> Y([GA gave up at k: return best, status = solved])
    I -- no --> J[Select 2 parents: tournament or roulette]
    J --> K[Crossover with prob. crossover_rate: one-point or uniform]
    K --> L[Mutation: random or conflict-directed]
    L --> M[Evaluate children]
    M --> N[Survivors: generational + elitism or mu + lambda]
    N --> O[Record best and average conflicts in history]
    O --> E
```

The MA (M4) is the same loop with one extra box after "Mutation":
local search on a fraction of the children.
