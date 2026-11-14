# MA flowchart (owner: M4)

Paste into https://mermaid.live to export PNG/SVG for the report.

```mermaid
flowchart TD
    A([Start: graph, MAConfig, time_limit]) --> B[k = max degree + 1; best = None]
    B --> C[Create random population using colours 0..k-1]
    C --> D[Evaluate fitness: number of conflicting edges]
    D --> E{Best fitness = 0?}

    E -- Yes --> F[Save valid individual as best]
    F --> G[Count actual colours used; set k = actual count - 1]
    G --> H{k >= 1?}
    H -- Yes --> C
    H -- No --> S([Return best valid colouring; status = solved])

    E -- No --> I{Time limit reached?}
    I -- Yes --> T([Return best valid colouring found so far, or None; status = timeout])
    I -- No --> J{Generation budget exhausted?}

    J -- No --> K[Select parents: tournament or roulette]
    K --> L[Crossover: one-point or uniform]
    L --> M[Mutation: random or conflict-directed]
    M --> N{"Random number < local_search_rate?"}
    N -- Yes --> N1["Local search: min-conflicts repair of the child, at most local_search_steps steps, conflicts never increase"]
    N -- No --> O
    N1 --> O[Evaluate children]
    O --> P[Select survivors: generational with elitism, or mu + lambda]
    P --> Q[Record best and average conflicts in history]
    Q --> E

    J -- Yes --> R[Record k as k_failed; stop trying smaller k]
    R --> V{A valid best colouring exists?}
    V -- Yes --> S
    V -- No --> U([Return None; status = timeout fallback])

    classDef m4 fill:#F5C4B3,stroke:#993C1D,color:#4A1B0C
    class N,N1 m4
```

**Important interpretation:** the MA is the GA of M3 plus one extra step: after
mutation, each child is improved by local search with probability
`local_search_rate`. The repair uses the current `k` as its palette, and the
improved child is evaluated afterwards, so the improvement is inherited by the
next generation. With `local_search_rate = 0` the extra step is never taken and
the run is identical to the plain GA with the same seed.

As in the GA, reaching the generation limit at a particular `k` does **not**
prove that a `k`-colouring is impossible; only the exact Backtracking solver can
prove that. The MA result also reports `ls_calls`, `ls_steps`, `ls_moves` and
`ls_conflicts_removed` in `stats`.