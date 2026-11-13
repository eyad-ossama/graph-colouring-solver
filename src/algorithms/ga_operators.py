"""GA operators (owner: M3): init, selection, crossover, mutation, survivors.

M4 reuses these for the MA, so every function:
  * takes the random generator `rng` (a random.Random) as an argument, so a
    run is reproducible from one seed;
  * never modifies its inputs (it returns new lists);
  * never decides validity itself (fitness = src.core.count_conflicts).

Encoding: an individual (chromosome) is a list of n ints; gene i is the
colour of vertex i, in 0..k-1.  Fitness = number of conflicting edges
(minimise; 0 means a proper colouring).
"""
from __future__ import annotations

from src.core import count_conflicts, conflicting_vertices

TOURNAMENT_SIZE = 3


# ---- encoding / fitness / initial population --------------------------
def random_individual(n, k, rng):
    return [rng.randrange(k) for _ in range(n)]


def init_population(graph, k, size, rng):
    return [random_individual(graph.n, k, rng) for _ in range(size)]


def fitness(graph, individual):
    """Number of conflicting edges (lower is better, 0 = valid)."""
    return count_conflicts(graph, individual)


# ---- parent selection --------------------------------------------------
def tournament_select(population, fits, rng, tournament_size=TOURNAMENT_SIZE):
    """Pick `tournament_size` random individuals, return the best of them."""
    size = min(tournament_size, len(population))
    contenders = rng.sample(range(len(population)), size)
    best = min(contenders, key=lambda i: fits[i])
    return population[best]


def roulette_select(population, fits, rng):
    """Fitness-proportionate selection for a MINIMISATION problem.

    Weight = (worst - fit + 1): the fewer conflicts, the bigger the slice.
    The +1 keeps every weight >= 1 so even the worst can be picked.
    """
    worst = max(fits)
    weights = [worst - f + 1 for f in fits]
    return rng.choices(population, weights=weights, k=1)[0]


def select_parent(population, fits, method, rng):
    if method == "tournament":
        return tournament_select(population, fits, rng)
    if method == "roulette":
        return roulette_select(population, fits, rng)
    raise ValueError(f"unknown selection {method!r}")


# ---- crossover ---------------------------------------------------------
def one_point_crossover(p1, p2, rng):
    n = len(p1)
    if n < 2:
        return list(p1), list(p2)
    cut = rng.randrange(1, n)
    return p1[:cut] + p2[cut:], p2[:cut] + p1[cut:]


def uniform_crossover(p1, p2, rng):
    c1, c2 = [], []
    for a, b in zip(p1, p2):
        if rng.random() < 0.5:
            c1.append(a)
            c2.append(b)
        else:
            c1.append(b)
            c2.append(a)
    return c1, c2


def crossover(p1, p2, method, rng):
    """Return two new children (the parents are not modified)."""
    if method == "one_point":
        return one_point_crossover(p1, p2, rng)
    if method == "uniform":
        return uniform_crossover(p1, p2, rng)
    raise ValueError(f"unknown crossover {method!r}")


# ---- mutation ----------------------------------------------------------
def _num_mutations(n, rate, rng):
    """How many genes to mutate: each of the n genes with probability rate."""
    return sum(1 for _ in range(n) if rng.random() < rate)


def random_mutation(ind, k, rate, rng):
    """Each gene is recoloured with probability `rate` to a random colour."""
    child = list(ind)
    for i in range(len(child)):
        if rng.random() < rate:
            child[i] = rng.randrange(k)
    return child


def best_colour_for(graph, ind, v, k, rng):
    """Colour in 0..k-1 with the fewest clashes among v's neighbours
    (ties broken at random)."""
    counts = [0] * k
    for u in graph.neighbors(v):
        c = ind[u]
        if 0 <= c < k:
            counts[c] += 1
    low = min(counts)
    return rng.choice([c for c in range(k) if counts[c] == low])


def conflict_directed_mutation(graph, ind, k, rate, rng):
    """Same number of mutations as random mutation (n * rate on average) but
    each one hits a vertex that is IN a conflict and gives it the colour with
    the fewest clashes. A conflict-free individual is left unchanged."""
    child = list(ind)
    bad = conflicting_vertices(graph, child)
    if not bad:
        return child
    for _ in range(_num_mutations(len(child), rate, rng)):
        v = rng.choice(bad)
        child[v] = best_colour_for(graph, child, v, k, rng)
    return child


def mutate(graph, ind, k, rate, method, rng):
    if method == "random":
        return random_mutation(ind, k, rate, rng)
    if method == "conflict_directed":
        return conflict_directed_mutation(graph, ind, k, rate, rng)
    raise ValueError(f"unknown mutation {method!r}")


# ---- survivor selection ------------------------------------------------
def select_survivors(parents, parent_fits, children, child_fits,
                     method, elitism_count, size):
    """Build the next generation. Returns (population, fits).

    generational   : the children replace the parents, except that the
                     `elitism_count` best parents are kept.
    mu_plus_lambda : parents and children compete; the best `size` survive
                     (elitism is automatic).
    """
    if method == "generational":
        elite_idx = sorted(range(len(parents)), key=lambda i: parent_fits[i])
        elite_idx = elite_idx[:elitism_count]
        child_idx = sorted(range(len(children)), key=lambda i: child_fits[i])
        child_idx = child_idx[:size - len(elite_idx)]
        pop = [parents[i] for i in elite_idx] + [children[i] for i in child_idx]
        fit = [parent_fits[i] for i in elite_idx] + [child_fits[i] for i in child_idx]
        return pop, fit
    if method == "mu_plus_lambda":
        pool = list(parents) + list(children)
        pool_fit = list(parent_fits) + list(child_fits)
        idx = sorted(range(len(pool)), key=lambda i: pool_fit[i])[:size]
        return [pool[i] for i in idx], [pool_fit[i] for i in idx]
    raise ValueError(f"unknown survivors {method!r}")