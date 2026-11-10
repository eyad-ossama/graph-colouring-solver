# Backtracking flowchart (owner: M2)

Paste into https://mermaid.live to export PNG/SVG for the report.

```mermaid
flowchart TD
    A([Start: graph, time_limit]) --> B[Order vertices: most constrained first]
    B --> C[k = 1]
    C --> D[depth = 0, nothing coloured]
    D --> E{Time limit reached?}
    E -- yes --> T([Return status = timeout, colouring = None])
    E -- no --> F{depth = n ?}
    F -- yes --> G([All vertices coloured: return solved, k colours = optimal])
    F -- no --> H[v = order at depth]
    H --> I[Find next colour c < limit not used by coloured neighbours of v]
    I --> J{Such c exists?}
    J -- yes --> K[Colour v with c, depth = depth + 1, nodes + 1]
    K --> E
    J -- no --> L{depth = 0 ?}
    L -- no --> M[Uncolour v, depth = depth - 1, backtracks + 1]
    M --> E
    L -- yes --> N[No k-colouring exists: k = k + 1]
    N --> D
```

`limit = min(k, colours opened so far + 1)` (symmetry breaking).
