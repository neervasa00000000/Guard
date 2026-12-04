"""95% percentile interval for a mean of cell entropies.

Each draw resamples the names inside a cell with replacement, recomputes the
class entropy from those names' prior masses, then averages the cells.
"""
from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np

DRAWS = 10000


def _cell_scores(payload):
    prior, labels, draws, seed = payload
    weight_table = np.asarray(prior, dtype=np.float64)
    weight_table = weight_table / weight_table.sum()
    n = int(weight_table.shape[0])
    inverses = []
    for item in labels:
        _, inverse = np.unique(np.asarray(item), return_inverse=True)
        inverses.append(inverse.astype(np.int64, copy=False))
    rng = np.random.Generator(np.random.PCG64(int(seed)))
    scores = np.empty((len(inverses), int(draws)), dtype=np.float64)
    for draw in range(int(draws)):
        chosen = rng.integers(0, n, size=n)
        weight = weight_table[chosen]
        weight = weight / weight.sum()
        for method, inverse in enumerate(inverses):
            mass = np.bincount(inverse[chosen], weights=weight)
            kept = mass[mass > 0]
            value = float(-(kept * np.log2(kept)).sum())
            if abs(value) < 1e-12:
                value = 0.0
            scores[method, draw] = value
    return scores


def mean_bits_interval(priors, label_sets, seed: int, draws: int = DRAWS):
    """Return one (low, high) pair per method, in label order.

    priors[cell] is that cell's prior. label_sets[cell] is a list of class-id
    arrays, one per method, and every cell uses the same method order.
    """
    jobs = []
    for index, (prior, labels) in enumerate(zip(priors, label_sets)):
        jobs.append((np.asarray(prior, dtype=np.float64), labels, int(draws), int(seed) + index))
    workers = min(8, os.cpu_count() or 1, len(jobs))
    if workers <= 1:
        parts = [_cell_scores(job) for job in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            parts = list(pool.map(_cell_scores, jobs))
    total = np.sum(np.stack(parts, axis=0), axis=0) / len(parts)
    low = np.quantile(total, 0.025, axis=1)
    high = np.quantile(total, 0.975, axis=1)
    center = total.mean(axis=1)
    return [
        (float(low[i]), float(high[i]), float(center[i]))
        for i in range(total.shape[0])
    ]
