# GA flowchart (owner: M3)

Paste into https://mermaid.live to export PNG/SVG for the report.

```mermaid
flowchart TD
    A([Start: graph, config, time_limit]) --> B[k = max degree + 1; best = None]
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
    M --> N[Optional improve step: used by MA]
    N --> O[Evaluate children]
    O --> P[Select survivors: generational with elitism, or mu + lambda]
    P --> Q[Record best and average conflicts in history]
    Q --> E

    J -- Yes --> R[Record k as k_failed; stop trying smaller k]
    R --> V{A valid best colouring exists?}
    V -- Yes --> S
    V -- No --> U([Return None; status = timeout fallback])
```

**Important interpretation:** reaching the generation limit at a particular `k` means
the GA did not find a valid colouring within its search budget. It does **not**
prove that a `k`-colouring is impossible. Only the exact Backtracking solver can
prove infeasibility. In the current shared `SolverResult` contract, the only
statuses are `solved` and `timeout`; therefore, if the GA exhausts its generation
budget without ever finding a valid colouring, it returns `None` with the
`timeout` fallback status. The UI and experiments should check `colouring` /
`is_valid`, not infer proof of infeasibility from that status.

The MA (M4) uses the same loop with an extra local-search step after mutation
for selected children.
