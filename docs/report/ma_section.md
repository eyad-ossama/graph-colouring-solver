# Memetic Algorithm (MA): local search, parameter rationale (owner: M4)

## 1. Overview

The Memetic Algorithm (MA) is the Genetic Algorithm (GA) of M3 with one extra
step: after crossover and mutation, each child may be improved by a **local
search** before it is evaluated and enters the next generation.

The MA does not copy any GA code. The GA loop (including the "lower k" loop)
has a hook, `improve(child, k) -> child`, which is called on every child after
mutation. The MA passes the local search through this hook, so the MA and the
GA run exactly the same code except for this step. The result is tagged
`algorithm = "ma"`, has the same `history` format as the GA, and its `stats`
additionally report `ls_calls`, `ls_steps`, `ls_moves` and
`ls_conflicts_removed`.

The improved child keeps its improvement and is passed on to the next
generation (Lamarckian inheritance); the fitness of the child is computed
after the local search.

The flowchart is in `docs/diagrams/ma_flowchart.md`.

## 2. Local search design (min-conflicts repair)

**Input:** the graph (read only), a colouring, the palette size `k`
(colours 0..k-1), a step budget `local_search_steps` and a random generator.

**One step:**

1. Pick a random vertex `v` that is an endpoint of a conflicting edge.
2. For every other colour `c` in 0..k-1, count how many neighbours of `v`
   have colour `c` (its *clashes* with `c`).
3. Take the colour with the fewest clashes; ties are broken at random.
4. Accept the move only if the new number of clashes of `v` is **less than or
   equal to** its current number. Otherwise the step is rejected (it still
   uses one step of the budget).

The search stops when there are no conflicts left or the step budget is used.

**Properties (all covered by tests in `tests/test_ma.py`):**

- The number of conflicting edges **never increases** (a move is accepted only
  if it does not make the chosen vertex worse).
- The input colouring is not modified; a new list is returned.
- Only colours 0..k-1 are used, so a valid k-colouring stays a k-colouring.
- With the same random generator the result is reproducible.
- A colouring that is already valid is returned unchanged (0 steps).

**Why min-conflicts?** It is the natural local search for a problem whose
fitness is the number of conflicting edges: it works on the same quantity the
GA is trying to minimise, it is simple, and it needs no extra data structure
beyond the graph.

**Why are sideways moves allowed (new clashes equal to current clashes)?**
Many colourings sit on plateaus where no move is strictly better. Accepting
equal moves lets the search walk along a plateau instead of stopping, and it
cannot make the colouring worse because the conflicts never increase.

**Why are the clash counts kept up to date?** The search stores, for every
vertex, the number of neighbours with the same colour. After a move only the
neighbours of the changed vertex are updated, so a step costs about
O(n + deg(v) + k) and the edges are never re-counted from scratch.

**Not a fourth algorithm.** The local search is only a component inside the
MA: it is never run alone by the application and is not offered as a separate
solver.

## 3. Parameters

| Parameter | Default | Range | Effect | Justification |
|---|---|---|---|---|
| `local_search_rate` | 0.2 | 0 to 1 | Probability that a child is improved by local search. `0` makes the run identical to the plain GA with the same seed. | In the tuning runs (section 4), any rate above 0 gave a large improvement; above about 0.1 the extra gain is small while the run time keeps growing. 0.2 is a compromise between quality and cost. |
| `local_search_steps` | 50 | 0 and above | Maximum number of repair steps per improved child. `0` makes the run identical to the plain GA. | Above about 25 steps the improvement was marginal in the tuning runs. 50 leaves a safety margin for larger graphs, and the search stops early as soon as the child has no conflicts. |
| `population_size`, `generations`, `crossover_rate`, `mutation_rate`, `selection`, `crossover`, `mutation`, `survivors`, `elitism_count`, `seed` | same as the GA | : | Defined and justified in the GA section (M3). | They are kept identical to the GA so that a difference between GA and MA comes from the local-search step alone. |

The default values are provisional until the final experiments are done.

## 4. Preliminary tuning experiment

**Setup.** Three random graphs (60 vertices with edge probability 0.3, 100
vertices with 0.2, and 80 vertices with 0.5), 5 seeds per setting,
`population_size = 50`, `generations = 150`. The table shows the average
number of colours of the best valid colouring (lower is better). All
colourings were checked by the shared validator. The chromatic number of
these graphs is not known, so the values are upper bounds.

**Effect of `local_search_rate`** (`local_search_steps = 50`); rate 0 is the
plain GA:

| rate | 60 vertices | 100 vertices | 80 vertices |
|---|---|---|---|
| 0 (GA) | 11.2 | 14.2 | 26 |
| 0.1 | 7 | 8 | 13.6 |
| 0.2 | 7 | 8 | 13.6 |
| 0.5 | 7 | 8 | 13.2 |
| 1.0 | 7 | 7.6 | 13.6 |

**Effect of `local_search_steps`** (`local_search_rate = 0.2`); steps 0 is the
plain GA:

| steps | 60 vertices | 100 vertices | 80 vertices |
|---|---|---|---|
| 0 (GA) | 11.2 | 14.2 | 26 |
| 10 | 7.4 | 8 | 13.8 |
| 25 | 7 | 8 | 13.8 |
| 50 | 7 | 8 | 13.6 |
| 100 | 7 | 7.8 | 13.4 |
| 200 | 7 | 7.8 | 13 |

**Observations.**

- Adding local search reduces the number of colours a lot (for example from
  14.2 to 8 on the 100-vertex graph). This is much larger than the effect of
  tuning the two parameters.
- Beyond a rate of about 0.1 and about 25 steps the differences between
  settings are half a colour or less, which is within the noise of 5 seeds.
- The cost grows with both parameters: on the 100-vertex graph a rate of 1.0
  took roughly 4 to 5 times as long as a rate of 0.1.

**Limitations.** These are small preliminary runs on random graphs, with only
5 seeds. They are used only to choose the default values. The official results
on the benchmark instances are in the Experiments and Results section (M6):
**[M6 / M4: add the final table and plot here when available]**.

## 5. Application of the MA to graph colouring

- **Encoding:** a colouring is a list of length n; gene `i` is the colour of
  vertex `i`, an integer in 0..k-1.
- **Fitness:** the number of conflicting edges (to be minimised, goal 0),
  computed by the shared validator.
- **Fixed-k design:** the MA answers "can the graph be coloured with k
  colours?". It starts with `k = max degree + 1`, which is always enough, and
  each time a colouring with 0 conflicts is found it lowers `k` to
  (colours used - 1) and tries again, until it fails or the time limit is
  reached.
- **Result and status:** the best valid colouring found, built with
  `make_result`; the validity is decided by the validator, not by the solver.

## 6. Limitations

- If the MA fails at some `k`, this does **not** prove that a k-colouring does
  not exist. The MA result is an upper bound on the chromatic number; only the
  exact Backtracking solver can prove that a number of colours is impossible.
- The local search makes each generation more expensive; the benefit is
  measured in section 4 and in the official experiments.
- The use of `k` as the palette depends on the GA passing the current `k` to
  the `improve` hook (agreed with M3).

## 7. Literature

**[Add after reading the paper yourself: one entry on local search in
evolutionary graph colouring. A candidate named in the team plan is Galinier
and Hao (1999); check the exact title, venue and year before citing.]**