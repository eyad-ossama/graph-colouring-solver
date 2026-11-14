# Experimental Evaluation, Results, and Discussion (Owner: M6)

## 1. Experimental Setup & Benchmark Datasets
To evaluate the correctness, scalability, and solution quality of **Backtracking Search**, **Genetic Algorithm (GA)**, and **Memetic Algorithm (MA)**, experiments were conducted across **18 graph instances** divided into two suites:
1. **Unit & Structural Examples (`data/examples/`, 9 graphs):** Small graphs with mathematically proven chromatic numbers $\chi(G)$ (`single_vertex`, `empty_graph`, `triangle`, `even_cycle`, `odd_cycle`, `bipartite`, `disconnected`, `k5`, `petersen`) to verify exactness.
2. **DIMACS & Density-Controlled Benchmarks (`data/benchmarks/`, 9 graphs):**
   - **Mycielski Series (`myciel3`, `myciel4`, `myciel5`):** Triangle-free graphs with increasing chromatic numbers ($\chi = 4, 5, 6$) designed to defeat greedy and degree-based heuristics.
   - **Queen Series (`queen5_5`, `queen6_6`, `queen7_7`):** Dense chessboard conflict graphs ($\chi = 5, 7, 7$).
   - **Erdős–Rényi Random Graphs $G(25, p)$:** Three 25-vertex graphs with sparse ($p=0.20, E=68$), medium ($p=0.50, E=147$), and dense ($p=0.75, E=230$) edge densities.

### Reproducibility & Fair Comparison Protocol
- **Single Source of Truth:** Every returned colouring was verified exclusively through `src/core/validation.py` (`is_valid` and `num_colours_used`).
- **Multi-Seed Evaluation:** Because Backtracking is deterministic, it was executed once per instance. Because GA and MA are stochastic, each was executed across **10 independent random seeds (`seed = 0..9`)** under identical time limits (`3.0s` for examples, `5.0s` for benchmarks) and population settings (`population_size = 80`, `generations = 300` on benchmarks).

---

## 2. Main Comparative Results (Backtracking vs. GA vs. MA)

### 2.1 Results on Structural Examples (`data/examples/`)
All three solvers achieved **100% validity** and found the **exact optimal $\chi(G)$** across every run (`Std = 0.0`):
- **Backtracking** solved all 9 small instances in **$\le 0.0001\text{ s}$** (visiting only 1 to 15 search nodes).
- **GA and MA** also achieved 100% exactness on all 9 instances, taking `0.0002s–1.4789s` due to population initialization and iterative lower-$k$ refinement loops.

### 2.2 Results on DIMACS & Random Benchmarks (`data/benchmarks/`)

| Benchmark Instance | $V$ | $E$ | Known $\chi$ | Backtracking Colours (Time / Nodes) | GA Best / Mean $\pm$ Std (Time) | MA Best / Mean $\pm$ Std (Time) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `myciel3` | 11 | 20 | 4 | **4** (`0.0004s` / 73) | **4** / `4.0 ± 0.0` (`0.44s`) | **4** / `4.0 ± 0.0` (`2.06s`) |
| `myciel4` | 23 | 71 | 5 | **5** (`0.1527s` / 32,849) | **5** / `5.0 ± 0.0` (`0.64s`) | **5** / `5.0 ± 0.0` (`2.92s`) |
| `myciel5` | 47 | 236 | 6 | **Timeout** (`5.00s` / 1,234,581) | **6** / `6.0 ± 0.0` (`2.26s`) | **6** / `6.0 ± 0.0` (`4.50s`) |
| `queen5_5` | 25 | 160 | 5 | **5** (`0.0004s` / 37) | **5** / `6.1 ± 0.99` (`1.57s`) | **5** / **`5.0 ± 0.0`** (`3.48s`) |
| `queen6_6` | 36 | 290 | 7 | **7** (`0.0614s` / 11,609) | 8 / `8.6 ± 0.52` (`2.73s`) | **7** / **`7.2 ± 0.42`** (`4.37s`) |
| `queen7_7` | 49 | 476 | 7 | **7** (`2.7173s` / 447,097) | 10 / `10.4 ± 0.52` (`5.00s`) | **7** / **`7.8 ± 0.79`** (`5.01s`) |
| `random_25_sparse` | 25 | 68 | 4* | **4** (`0.0004s` / 32) | **4** / `4.2 ± 0.42` (`0.67s`) | **4** / **`4.0 ± 0.0`** (`2.51s`) |
| `random_25_medium` | 25 | 147 | 7* | **7** (`0.0018s` / 208) | **7** / `7.7 ± 0.67` (`1.29s`) | **7** / **`7.0 ± 0.0`** (`3.42s`) |
| `random_25_dense` | 25 | 230 | 11* | **11** (`0.0008s` / 80) | 12 / `12.3 ± 0.48` (`1.52s`) | **11** / **`11.0 ± 0.0`** (`4.87s`) |

*\*Exact $\chi$ verified by Backtracking Search. All reported solutions achieved 100% validity (`is_valid = True`).*

### Key Findings from the Benchmark Comparison
1. **Exponential Breakdown of Exact Backtracking (`myciel5`):**
   - While degree-ordered pruning solves structured graphs like `queen5_5` in 37 nodes (`0.0004s`), triangle-free Mycielski graphs lack local cliques to trigger early pruning. Consequently, Backtracking scales from `73` nodes (`myciel3`) $\rightarrow$ `32,849` nodes (`myciel4`) $\rightarrow$ **`1,234,581` nodes (`Timeout`)** on `myciel5` ($V=47$).
   - By contrast, both **GA (`2.26s`)** and **MA (`4.50s`)** consistently find the exact optimal **6-colouring across 10/10 seeds (`Std = 0.0`)**.
2. **Superiority of Memetic Algorithm (MA) over Plain GA on Dense/Hard Graphs:**
   - On `queen6_6`, `queen7_7`, and `random_25_dense`, plain GA becomes trapped in local optima (`mean = 8.6`, `10.4`, and `12.3` colours, never reaching optimal $\chi$).
   - **MA reaches the exact optimal $\chi$ on every single benchmark** (`5` on `queen5_5`, `7` on `queen6_6`, `7` on `queen7_7`, and `11` on `random_25_dense`) with zero variance (`Std = 0.0`) on 7 out of 9 benchmarks.
   - Furthermore, MA requires roughly **half the outer GA evaluations** of plain GA (e.g., `26,880` vs `50,368` on `queen6_6`; `21,680` vs `63,536` on `queen7_7`) because individual hill-climbing repairs edge conflicts immediately after crossover/mutation.

---

## 3. Evolution Across Generations (`fig1_ga_vs_ma_convergence.png`)
Tracking `best_conflicts` and `avg_conflicts` per generation across `myciel4`, `myciel5`, `queen5_5`, and `queen6_6` demonstrates two distinct phases:
- **Rapid Conflict Drop in MA:** In early generations of each $k$-reduction stage, MA's local search repairs conflicting vertices in offspring before selection, driving `best_conflicts` to `0` in substantially fewer generations than GA.
- **Stepwise Lower-$k$ Staircase:** Each time a valid colouring (`conflicts = 0`) is found, the solver decrements $k \leftarrow \text{colours\_used} - 1$ and re-evaluates the population, producing characteristic upward spikes in conflicts followed by convergence toward $\chi(G)$.

---

## 4. One-Factor-at-a-Time Parameter Sensitivity Analysis
Each parameter was varied independently on `myciel4` ($V=23, E=71, \chi=5$) across **10 seeds** (`population_size=80`, `generations=250`, `time_limit=3.0s`). All configurations found the optimal 5 colours (`100%` valid), isolating the impact on **convergence speed (evaluations and runtime)**:

| Algorithm | Parameter | Tested Value | Mean Colours | Mean Runtime (s) | Mean Outer Evaluations |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **GA** | `selection` | **`tournament`** | 5.0 | **0.6504** | **23,904** |
| **GA** | `selection` | `roulette` | 5.0 | 0.7753 | 25,536 |
| **GA** | `crossover` | `one_point` | 5.0 | 0.5496 | 23,904 |
| **GA** | `crossover` | **`uniform`** | 5.0 | **0.5170** | **23,728** |
| **GA** | `mutation` | `random` | 5.0 | **0.4575** | 23,904 |
| **GA** | `mutation` | **`conflict_directed`** | 5.0 | 0.6561 | **22,240** |
| **GA** | `survivors` | **`generational`** | 5.0 | **0.4830** | **23,904** |
| **GA** | `survivors` | `mu_plus_lambda` | 5.0 | 0.5315 | 24,344 |
| **GA** | `population_size` | `30` / `60` / `100` / `150` | 5.0 | `0.22` / `0.43` / `0.57` / `0.97` | `9,651` / `18,228` / `29,650` / `43,905` |
| **GA** | `elitism_count` | `0` / **`2`** / `5` | 5.0 | `0.5424` / `0.5479` / `0.6178` | `24,416` / **`23,904`** / `24,120` |
| **MA** | `local_search_rate` | `0.0` (Plain GA) | 5.0 | 0.5826 | 23,904 |
| **MA** | `local_search_rate` | **`0.2` (Default)** | 5.0 | 2.6886 | **20,896** |
| **MA** | `local_search_rate` | `0.5` | 5.0 | 3.0120 | **13,144** |
| **MA** | `local_search_rate` | `1.0` | 5.0 | 3.0215 | **7,584** |
| **MA** | `local_search_steps` | `0` / `20` / **`50`** / `100` | 5.0 | `0.75` / `1.47` / `2.92` / `3.01` | `23,904` / `21,096` / **`18,080`** / `12,520` |

### Scientific Interpretation of Parameter Effects
1. **Selection (`tournament` vs. `roulette`):** Tournament selection converges faster (`23,904` vs `25,536` evaluations) because it maintains constant selection pressure even late in evolution when most chromosomes have nearly identical conflict counts (`1` or `2` conflicts), whereas fitness-proportionate roulette selection loses discrimination power.
2. **Crossover (`uniform` vs. `one_point`):** Uniform crossover slightly outperforms one-point crossover (`23,728` vs `23,904` evaluations) because graph vertices are unordered; adjacent indices in the chromosome array do not necessarily form connected subgraphs.
3. **Mutation (`conflict_directed` vs. `random`):** Conflict-directed mutation reduces required evaluations (`22,240` vs `23,904`) by specifically recolouring endpoints of conflicting edges rather than perturbing conflict-free vertices.
4. **Population Size & Elitism:** `elitism_count = 2` prevents stochastic loss of the best colouring found so far (`23,904` vs `24,416` evaluations without elitism), while `elitism_count = 5` slightly slows exploration. Larger populations (`80–100`) balance diversity on hard graphs (`queen6_6`, `queen7_7`) against per-generation runtime.
5. **MA Local Search Rate & Steps (The Exploration–Exploitation Trade-off):**
   - Setting `local_search_rate = 0.0` reduces MA identically to plain GA (`23,904` outer evaluations).
   - Increasing `local_search_rate` to `0.2`, `0.5`, and `1.0` monotonically cuts outer GA evaluations by **12.6%**, **45.0%**, and **68.3%** (`7,584` evaluations at `1.0`).
   - However, applying hill-climbing to 100% of offspring increases inner computational overhead (`3.02s`). Therefore, **`local_search_rate = 0.2`–`0.3` with `local_search_steps = 50`** achieves the optimal balance between runtime efficiency and global optimality.

---

## 5. Generated Figures (`results/figures/`)
- **`fig1_ga_vs_ma_convergence.png`:** Best and average conflict trajectories across generations for GA vs. MA on `myciel4`, `myciel5`, `queen5_5`, and `queen6_6`.
- **`fig2_benchmarks_colours_comparison.png`:** Bar chart comparing colours achieved by Backtracking, GA, and MA against the optimal chromatic number $\chi(G)$ across all 9 benchmark instances.
- **`fig3_parameter_sensitivity.png`:** Four-panel sensitivity plot illustrating the effect of population size, elitism count, MA local search rate, and MA local search steps.
