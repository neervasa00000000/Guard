"""Common scores. A deterministic box reveals a class id and nothing else."""
from __future__ import annotations

import numpy as np

SUMMARY_COLUMNS = (
    "item",
    "n",
    "bits",
    "top1",
    "top10",
    "truth_in",
    "worst_off",
    "worst_off_p99",
    "area_cost",
    "status",
    "note",
)


def _normalise(prior: np.ndarray) -> np.ndarray:
    prior = np.asarray(prior, dtype=np.float64)
    total = float(prior.sum())
    if total <= 0:
        raise ValueError("prior mass must be positive")
    return prior / total


def shannon(prior: np.ndarray) -> float:
    prior = _normalise(prior)
    kept = prior[prior > 0]
    return float(-(kept * np.log2(kept)).sum())


def class_masses(prior: np.ndarray, class_id: np.ndarray):
    prior = _normalise(prior)
    class_id = np.asarray(class_id)
    _, inverse = np.unique(class_id, return_inverse=True)
    mass = np.bincount(inverse, weights=prior)
    return inverse, mass


def bits_leaked(prior: np.ndarray, class_id: np.ndarray) -> float:
    """Mutual information for a deterministic observation. Equals H(class)."""
    _, mass = class_masses(prior, class_id)
    kept = mass[mass > 0]
    value = float(-(kept * np.log2(kept)).sum())
    if abs(value) < 1e-12:
        return 0.0
    return value


def pointwise_leak(prior: np.ndarray, class_id: np.ndarray) -> np.ndarray:
    """-log2 of the prior mass of each name's class."""
    prior = _normalise(prior)
    inverse, mass = class_masses(prior, class_id)
    safe = np.maximum(mass, np.finfo(np.float64).tiny)
    per_class = np.where(mass >= 1 - 1e-12, 0.0, -np.log2(safe))
    return per_class[inverse]


def worst_off(prior: np.ndarray, class_id: np.ndarray) -> tuple[float, float]:
    leaks = pointwise_leak(prior, class_id)
    if leaks.size == 0:
        return 0.0, 0.0
    return float(leaks.max()), float(np.quantile(leaks, 0.99))


def expected_topk(prior: np.ndarray, class_id: np.ndarray, k: int) -> float:
    """Prior-weighted top-k rate. Ties count in expectation, as in policies.class_attack."""
    prior = _normalise(prior)
    class_id = np.asarray(class_id)
    _, inverse = np.unique(class_id, return_inverse=True)
    hit = np.empty(len(prior), dtype=np.float64)
    for class_index in range(int(inverse.max()) + 1):
        member = np.flatnonzero(inverse == class_index)
        order = np.argsort(prior[member], kind="mergesort")[::-1]
        ranked = prior[member[order]]
        change = np.flatnonzero(np.diff(ranked)) + 1
        starts = np.concatenate(([0], change))
        stops = np.concatenate((change, [len(ranked)]))
        for start, stop in zip(starts, stops):
            greater = start
            equal = float(stop - start)
            success = min(1.0, max(0.0, (float(k) - greater) / equal))
            hit[member[order][start:stop]] = success
    return float(np.sum(prior * hit))


def truth_in_rate(prior: np.ndarray, inside: np.ndarray) -> float:
    prior = _normalise(prior)
    inside = np.asarray(inside, dtype=bool)
    if bool(inside.all()):
        return 1.0
    return float(np.sum(prior[inside]))


def area_cost(prior: np.ndarray, published: np.ndarray, tight: np.ndarray) -> float:
    prior = _normalise(prior)
    ratio = np.asarray(published, dtype=np.float64) / np.asarray(tight, dtype=np.float64)
    return float(np.sum(prior * ratio))


def score_classes(prior, class_id, published_area, tight_area, inside=None) -> dict:
    prior = _normalise(prior)
    if inside is None:
        inside = np.ones(len(prior), dtype=bool)
    worst, p99 = worst_off(prior, class_id)
    return {
        "n": int(len(prior)),
        "bits": bits_leaked(prior, class_id),
        "top1": expected_topk(prior, class_id, 1),
        "top10": expected_topk(prior, class_id, 10),
        "truth_in": truth_in_rate(prior, inside),
        "worst_off": worst,
        "worst_off_p99": p99,
        "area_cost": area_cost(prior, published_area, tight_area),
    }


def clustered_mean_ci(values, clusters, seed: int, draws: int = 10000) -> tuple[float, float]:
    """Percentile interval from resampling clusters with replacement."""
    values = np.asarray(values, dtype=np.float64)
    clusters = np.asarray(clusters)
    groups = [values[clusters == label] for label in np.unique(clusters)]
    rng = np.random.Generator(np.random.PCG64(int(seed)))
    means = np.empty(int(draws), dtype=np.float64)
    n_groups = len(groups)
    for index in range(int(draws)):
        chosen = rng.integers(0, n_groups, size=n_groups)
        sample = np.concatenate([groups[item] for item in chosen])
        means[index] = float(sample.mean())
    low, high = np.quantile(means, [0.025, 0.975])
    return float(low), float(high)


def monte_carlo_bits(prior, sample_class, draws: int, seed: int) -> tuple[float, float]:
    """Mean mutual information over randomised observations, plus the Monte Carlo SE."""
    scores = np.empty(int(draws), dtype=np.float64)
    rng = np.random.Generator(np.random.PCG64(int(seed)))
    for index in range(int(draws)):
        scores[index] = bits_leaked(prior, sample_class(rng))
    mean = float(scores.mean())
    if draws < 2:
        return mean, 0.0
    se = float(scores.std(ddof=1) / np.sqrt(draws))
    return mean, se
