"""Fixed-length padding and uniform integer padding.

Fixed length publishes one shared width, the p95 name width or the widest
name. Uniform padding adds an extra width U drawn from {0, 1, ..., k}.
Bits and top-10 for that randomised box are the posterior that knows the
distribution of U. A deterministic box is the special case where the
posterior is the prior on one class, so the bits reduce to H(class).
"""
from __future__ import annotations

import numpy as np

from common.metrics import area_cost, bits_leaked, expected_topk, pointwise_leak, score_classes, shannon
from common.seeds import BASE_SEEDS, unit_seed
from e5_benchmark.padme import class_count_bound
from e5_benchmark.width_class import field_width, published_width

FIXED_METHODS = ("fixed length p95", "fixed length max")
UNIFORM_KS = (8, 16, 32)
RELEASES = (1, 2, 4, 8)
WIDTH_COMPARE = (8, 16, 32)
N_REPS = 10

NOTE_PARAGRAPHS = (
    "Fixed-length padding uses the same 50,000 names and the same 18 cells. In a cell, the p95 width is the smallest span such that at least 95% of the names are no wider, with each name counted once. Names at or below that width publish it. Names above it publish their own span, which keeps the ink inside the box. Fixed length at the max publishes that cell's widest span for every name, so it is the field box.",
    "Uniform padding adds an integer extra width U drawn from {0, 1, ..., k}, for k = 8, 16 and 32. The published width is the true span plus U. Bits and the top-10 rate use the posterior that knows this distribution: after a published width w, the posterior is the census prior restricted to names whose span lies in [w - k, w]. Bits are the prior entropy minus the expected posterior entropy. For a deterministic box that quantity is H(class), the number in the other rows. Each uniform entry is the mean of 10 draws. The draw seeds are the unit seeds of base seed 20261205 with keys uniform|k|0 through uniform|k|9, and every cell uses those same ten extra-width arrays. The 95% CI is the 10,000-draw name resample from seed 20261205, recentered on the 10-draw mean. The note column gives the Monte Carlo standard error of the 10-draw mean.",
)


def p95_width(span: np.ndarray) -> int:
    """Smallest width that covers at least 95% of the names, one name one vote."""
    values = np.sort(np.asarray(span, dtype=np.int64))
    if values.size == 0:
        raise ValueError("span must not be empty")
    index = int(np.ceil(0.95 * values.size)) - 1
    index = min(max(index, 0), values.size - 1)
    return int(values[index])


def fixed_published(span: np.ndarray, kind: str) -> np.ndarray:
    """Published span for one fixed-length rule. Always covers the true span."""
    values = np.asarray(span, dtype=np.int64)
    if kind == "p95":
        published = np.maximum(values, p95_width(values))
    elif kind == "max":
        published = field_width(values)
    else:
        raise ValueError(f"unknown fixed-length rule {kind}")
    if np.any(published < values) or np.any(published > int(values.max())):
        raise RuntimeError("fixed-length padding left the span or passed the widest name")
    return published


def uniform_seed(k: int, rep: int) -> int:
    return unit_seed(BASE_SEEDS["e5"], f"uniform|{int(k)}|{int(rep)}")


def release_seed(k: int, rep: int, release: int) -> int:
    """Release 0 is the single-release uniform draw. Later releases are fresh."""
    if int(release) == 0:
        return uniform_seed(k, rep)
    return unit_seed(BASE_SEEDS["e5"], f"uniform|{int(k)}|{int(rep)}|release={int(release)}")


def _one_extra(n: int, k: int, rep: int, release: int) -> np.ndarray:
    rng = np.random.Generator(np.random.PCG64(release_seed(k, rep, release)))
    return rng.integers(0, int(k) + 1, size=n, dtype=np.int64)


def make_extras(n: int, k: int, reps: int = N_REPS) -> list[np.ndarray]:
    """Ten shared extra-width arrays. U is uniform on the integers 0 through k."""
    if k < 0:
        raise ValueError("k must be non-negative")
    return [_one_extra(n, k, rep, 0) for rep in range(reps)]


def _prior_mean(prior: np.ndarray, values: np.ndarray) -> float:
    weight = np.asarray(prior, dtype=np.float64)
    weight = weight / weight.sum()
    return float(np.sum(weight * np.asarray(values, dtype=np.float64)))


def _normalised(prior: np.ndarray) -> np.ndarray:
    weight = np.asarray(prior, dtype=np.float64)
    total = float(weight.sum())
    if total <= 0:
        raise ValueError("prior mass must be positive")
    return weight / total


def _prefix(unique: np.ndarray, inverse: np.ndarray, weight: np.ndarray):
    weight = _normalised(weight)
    log_term = np.zeros_like(weight)
    positive = weight > 0
    log_term[positive] = weight[positive] * np.log2(weight[positive])
    h0 = float(-log_term.sum())
    mass_u = np.bincount(inverse, weights=weight, minlength=unique.size).astype(np.float64, copy=False)
    plp_u = np.bincount(inverse, weights=log_term, minlength=unique.size).astype(np.float64, copy=False)
    cpad = np.concatenate(([0.0], np.cumsum(mass_u)))
    lpad = np.concatenate(([0.0], np.cumsum(plp_u)))
    return h0, mass_u, cpad, lpad


def _window_mass(unique, cpad, lpad, lo, hi):
    left = np.searchsorted(unique, lo, side="left")
    right = np.searchsorted(unique, hi, side="right")
    mass = cpad[right] - cpad[left]
    plp = lpad[right] - lpad[left]
    if np.any(mass <= 0):
        raise RuntimeError("published width excluded its own span")
    return mass, plp


def information_bounds(unique, inverse, weight, lo, hi) -> float:
    """Prior-weighted mean of H(prior) - H(posterior) for one feasible interval per name."""
    h0, _mass_u, cpad, lpad = _prefix(unique, inverse, weight)
    mass, plp = _window_mass(unique, cpad, lpad, lo, hi)
    info = h0 - (np.log2(mass) - plp / mass)
    info = np.where(mass >= 1.0 - 1e-12, 0.0, info)
    return float(np.sum(_normalised(weight) * info))


def information_draw(unique, inverse, weight, span, extra, k: int) -> float:
    """Prior-weighted mean of H(prior) - H(posterior | span + U) for one draw of U."""
    published = np.asarray(span, dtype=np.int64) + np.asarray(extra, dtype=np.int64)
    return information_bounds(unique, inverse, weight, published - int(k), published)


def exact_information(unique, inverse, weight, k: int) -> float:
    """Expectation of the draw score when every name draws U independently."""
    h0, mass_u, cpad, lpad = _prefix(unique, inverse, weight)
    active = np.flatnonzero(mass_u > 0)
    if active.size == 0:
        raise RuntimeError("prior mass must be positive")
    draws = np.arange(k + 1, dtype=np.int64)
    chosen = unique[active]
    lo = chosen[:, None] + draws[None, :] - int(k)
    hi = chosen[:, None] + draws[None, :]
    mass, plp = _window_mass(unique, cpad, lpad, lo, hi)
    info = h0 - (np.log2(mass) - plp / mass)
    info = np.where(mass >= 1.0 - 1e-12, 0.0, info)
    per_span = np.zeros(unique.shape[0], dtype=np.float64)
    per_span[active] = info.mean(axis=1)
    return float(np.sum(mass_u * per_span))


def top10_index(span, prior):
    """Span-by-rank counts. Rank 0 is the largest normalised prior, matching expected_topk ties."""
    weight = _normalised(prior)
    values = np.asarray(span, dtype=np.int64)
    unique_span = np.unique(values)
    span_index = np.searchsorted(unique_span, values)
    unique_weight = np.unique(weight)
    rank = unique_weight.size - 1 - np.searchsorted(unique_weight, weight)
    counts = np.zeros((unique_span.size, unique_weight.size), dtype=np.int64)
    np.add.at(counts, (span_index, rank), 1)
    prefix = np.zeros((unique_span.size + 1, unique_weight.size + 1), dtype=np.int64)
    prefix[1:, 1:] = np.cumsum(np.cumsum(counts, axis=0), axis=1)
    return unique_span, rank, weight, prefix, values


def top10_from_index(index, lo, hi) -> float:
    """Prior-weighted top-10 rate. Each name may have its own feasible span interval."""
    unique_span, rank, weight, prefix, values = index
    lo = np.asarray(lo, dtype=np.int64)
    hi = np.asarray(hi, dtype=np.int64)
    if np.any(lo > values) or np.any(hi < values):
        raise RuntimeError("true span fell outside the candidate set")
    left = np.searchsorted(unique_span, lo, side="left")
    right = np.searchsorted(unique_span, hi, side="right")
    greater = prefix[right, rank] - prefix[left, rank]
    through = prefix[right, rank + 1] - prefix[left, rank + 1]
    equal = through - greater
    if np.any(equal <= 0):
        raise RuntimeError("candidate window dropped its own name")
    success = np.clip((10.0 - greater) / equal.astype(np.float64), 0.0, 1.0)
    return float(np.sum(weight * success))


def top10_bounds(span, prior, lo, hi, order_span, sorted_span) -> float:
    """Prior-weighted top-10 rate when each name has its own feasible span interval."""
    if order_span.shape != np.asarray(span).shape or sorted_span.shape != np.asarray(span).shape:
        raise RuntimeError("span order does not match")
    return top10_from_index(top10_index(span, prior), lo, hi)


def top10_draw(span, prior, extra, k: int, order_span, sorted_span) -> float:
    """Prior-weighted top-10 rate under the posterior of each name's published width."""
    published = np.asarray(span, dtype=np.int64) + np.asarray(extra, dtype=np.int64)
    return top10_bounds(span, prior, published - int(k), published, order_span, sorted_span)


def _span_order(span: np.ndarray):
    order = np.argsort(np.asarray(span, dtype=np.int64), kind="mergesort")
    return order, np.asarray(span, dtype=np.int64)[order]


def score_fixed_cell(cell: dict) -> dict[str, dict]:
    span = cell["span"]
    prior = cell["prior"]
    line = float(cell["line_height"])
    tight = cell["tight_area"]
    field = field_width(span)
    field_extra = _prior_mean(prior, (field - span) * line)
    rows = {}
    for kind, method in (("p95", "fixed length p95"), ("max", "fixed length max")):
        published = fixed_published(span, kind)
        area = published.astype(np.float64) * line
        scored = score_classes(prior, published, area, tight)
        n_classes = int(np.unique(published).size)
        bound = class_count_bound(n_classes)
        if scored["bits"] > bound + 1e-6:
            raise RuntimeError(f"{method} exceeded log2(number of classes)")
        rows[method] = {
            "bits": scored["bits"],
            "top10": scored["top10"],
            "area_cost": scored["area_cost"],
            "extra_black_px2": _prior_mean(prior, (published - span) * line),
            "field_extra_px2": field_extra,
            "n": scored["n"],
            "p95_width": p95_width(span) if kind == "p95" else int(span.max()),
        }
    return rows


def score_uniform_cell(cell: dict, extras: dict[int, list[np.ndarray]]) -> dict[int, dict]:
    span = np.asarray(cell["span"], dtype=np.int64)
    prior = cell["prior"]
    line = float(cell["line_height"])
    tight = cell["tight_area"]
    unique, inverse = np.unique(span, return_inverse=True)
    order_span, sorted_span = _span_order(span)
    field_extra = _prior_mean(prior, (field_width(span) - span) * line)
    width_only = bits_leaked(prior, span)
    out = {}
    for k, draws in extras.items():
        bits = []
        top10 = []
        area = []
        extra_black = []
        for extra in draws:
            bits.append(information_draw(unique, inverse, prior, span, extra, k))
            top10.append(top10_draw(span, prior, extra, k, order_span, sorted_span))
            published = (span.astype(np.float64) + extra) * line
            area.append(area_cost(prior, published, tight))
            extra_black.append(_prior_mean(prior, extra.astype(np.float64) * line))
        exact = exact_information(unique, inverse, prior, k)
        if exact > width_only + 1e-6:
            raise RuntimeError(f"uniform k={k} exact bits {exact} exceeded the width-only bits")
        out[k] = {
            "bits": bits,
            "top10": top10,
            "area_cost": area,
            "extra_black_px2": extra_black,
            "field_extra_px2": field_extra,
            "exact_bits": exact,
            "n": int(span.size),
        }
    return out


def _mean(rows: list[dict], name: str) -> float:
    return float(np.mean([row[name] for row in rows]))


def pool_fixed(per_cell: list[dict[str, dict]]) -> list[dict]:
    pooled = []
    for method in FIXED_METHODS:
        rows = [item[method] for item in per_cell]
        extra = _mean(rows, "extra_black_px2")
        field_extra = _mean(rows, "field_extra_px2")
        pooled.append({
            "method": method,
            "bits": _mean(rows, "bits"),
            "top10": _mean(rows, "top10"),
            "area_cost": _mean(rows, "area_cost"),
            "extra_black_px2": extra,
            "extra_vs_field": (extra / field_extra) if field_extra > 0 else 0.0,
            "n": int(rows[0]["n"]),
            "n_cells": len(rows),
            "mean_p95_width": float(np.mean([row["p95_width"] for row in rows])),
        })
    return pooled


def pool_uniform(per_cell: list[dict[int, dict]]) -> list[dict]:
    pooled = []
    for k in UNIFORM_KS:
        bits_by_rep = []
        top_by_rep = []
        area_by_rep = []
        extra_by_rep = []
        n_reps = len(per_cell[0][k]["bits"])
        for rep in range(n_reps):
            bits_by_rep.append(float(np.mean([item[k]["bits"][rep] for item in per_cell])))
            top_by_rep.append(float(np.mean([item[k]["top10"][rep] for item in per_cell])))
            area_by_rep.append(float(np.mean([item[k]["area_cost"][rep] for item in per_cell])))
            extra_by_rep.append(float(np.mean([item[k]["extra_black_px2"][rep] for item in per_cell])))
        field_extra = float(np.mean([item[k]["field_extra_px2"] for item in per_cell]))
        extra = float(np.mean(extra_by_rep))
        se = float(np.std(bits_by_rep, ddof=1) / np.sqrt(n_reps)) if n_reps > 1 else 0.0
        pooled.append({
            "method": f"uniform U(0, {k})",
            "k": k,
            "bits": float(np.mean(bits_by_rep)),
            "top10": float(np.mean(top_by_rep)),
            "area_cost": float(np.mean(area_by_rep)),
            "extra_black_px2": extra,
            "extra_vs_field": (extra / field_extra) if field_extra > 0 else 0.0,
            "monte_carlo_se": se,
            "exact_bits": float(np.mean([item[k]["exact_bits"] for item in per_cell])),
            "n": int(per_cell[0][k]["n"]),
            "n_cells": len(per_cell),
        })
    return pooled


def _uniform_bootstrap_cell(payload):
    span, prior, ks, draws, seed = payload
    span = np.asarray(span, dtype=np.int64)
    weight_table = _normalised(prior)
    unique, inverse = np.unique(span, return_inverse=True)
    rng = np.random.Generator(np.random.PCG64(int(seed)))
    scores = {int(k): np.empty(int(draws), dtype=np.float64) for k in ks}
    n = weight_table.shape[0]
    for draw in range(int(draws)):
        chosen = rng.integers(0, n, size=n)
        slot = weight_table[chosen]
        slot = slot / slot.sum()
        weight = np.bincount(chosen, weights=slot, minlength=n)
        for k in ks:
            scores[int(k)][draw] = exact_information(unique, inverse, weight, int(k))
    return scores


def bootstrap_uniform(cells, seed: int, draws: int) -> dict[int, tuple[float, float, float]]:
    """Name-resample interval of the exact uniform bits, same seeds as the other rows."""
    import os
    from concurrent.futures import ProcessPoolExecutor

    jobs = []
    for index, cell in enumerate(cells):
        jobs.append((cell["span"], cell["prior"], UNIFORM_KS, int(draws), int(seed) + index))
    workers = min(8, os.cpu_count() or 1, len(jobs))
    if workers <= 1:
        parts = [_uniform_bootstrap_cell(job) for job in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            parts = list(pool.map(_uniform_bootstrap_cell, jobs))
    out = {}
    for k in UNIFORM_KS:
        stacked = np.stack([part[k] for part in parts], axis=0)
        total = stacked.mean(axis=0)
        low, high = np.quantile(total, [0.025, 0.975])
        out[k] = (float(low), float(high), float(total.mean()))
    return out


def intersection_bounds(span: np.ndarray, extras: list[np.ndarray], k: int) -> tuple[np.ndarray, np.ndarray]:
    """Feasible span interval after intersecting one candidate set per release.

    Release t publishes w = span + U_t with U_t in {0, ..., k}. A name stays
    possible for that release when its span lies in [w - k, w]. The intersection
    over the releases is [span + max U - k, span + min U].
    """
    if not extras:
        raise ValueError("at least one release is required")
    stacked = np.stack([np.asarray(extra, dtype=np.int64) for extra in extras], axis=0)
    if np.any(stacked < 0) or np.any(stacked > int(k)):
        raise ValueError("extra width must lie in 0..k")
    min_u = stacked.min(axis=0)
    max_u = stacked.max(axis=0)
    values = np.asarray(span, dtype=np.int64)
    lo = values + max_u - int(k)
    hi = values + min_u
    if np.any(lo > values) or np.any(hi < values) or np.any(lo > hi):
        raise RuntimeError("intersection dropped the true span")
    return lo, hi


def p95_tail(span: np.ndarray, prior: np.ndarray) -> dict:
    """Leak of the widest names when fixed p95 leaves them at their own span."""
    values = np.asarray(span, dtype=np.int64)
    threshold = p95_width(values)
    published = fixed_published(values, "p95")
    leak = pointwise_leak(prior, published)
    weight = _normalised(prior)
    overflow = values > threshold
    order = np.argsort(values, kind="mergesort")
    widest = np.zeros(values.shape[0], dtype=bool)
    widest[order[int(np.floor(0.95 * values.size)) :]] = True

    def _group(mask: np.ndarray) -> dict:
        if not np.any(mask):
            return {"n": 0, "name_fraction": 0.0, "prior_mass": 0.0, "pointwise": 0.0, "pointwise_max": 0.0}
        group_weight = weight[mask]
        group_weight = group_weight / group_weight.sum()
        group_leak = leak[mask]
        return {
            "n": int(mask.sum()),
            "name_fraction": float(mask.mean()),
            "prior_mass": float(weight[mask].sum()),
            "pointwise": float(np.sum(group_weight * group_leak)),
            "pointwise_max": float(group_leak.max()),
        }

    if abs(float(np.sum(weight * leak)) - bits_leaked(prior, published)) > 1e-8:
        raise RuntimeError("pointwise leak does not average to the class bits")
    return {"p95_width": threshold, "overflow": _group(overflow), "widest5": _group(widest)}


def score_release_cell(cell: dict) -> dict:
    """One cell of the repeated-release comparison. Release 1 reuses the box-table draw."""
    span = np.asarray(cell["span"], dtype=np.int64)
    prior = cell["prior"]
    unique, inverse = np.unique(span, return_inverse=True)
    ranked = top10_index(span, prior)
    width = {}
    for class_width in WIDTH_COMPARE:
        published = published_width(span, class_width)
        width[class_width] = {
            "bits": bits_leaked(prior, published),
            "top10": expected_topk(prior, published, 10),
        }
    uniform = {}
    for k in UNIFORM_KS:
        per_r = {int(r): {"bits": [], "top10": []} for r in RELEASES}
        for rep in range(N_REPS):
            draws = [_one_extra(span.size, k, rep, release) for release in range(max(RELEASES))]
            for r in RELEASES:
                lo, hi = intersection_bounds(span, draws[: int(r)], k)
                per_r[int(r)]["bits"].append(information_bounds(unique, inverse, prior, lo, hi))
                per_r[int(r)]["top10"].append(top10_from_index(ranked, lo, hi))
            single = information_draw(unique, inverse, prior, span, draws[0], k)
            if abs(per_r[1]["bits"][-1] - single) > 1e-8:
                raise RuntimeError("one release does not match the single-draw bits")
        uniform[int(k)] = per_r
    return {"width": width, "uniform": uniform, "tail": p95_tail(span, prior)}


def recenter(point: float, interval: tuple[float, float, float]) -> tuple[float, float]:
    low, high, boot_mean = interval
    shift = float(point) - float(boot_mean)
    left = low + shift
    right = high + shift
    if left > right:
        raise RuntimeError("bootstrap interval is reversed")
    if not (left - 1e-8 <= float(point) <= right + 1e-8):
        raise RuntimeError("bootstrap interval missed the reported bits")
    return left, right


def self_check() -> None:
    span = np.array([1, 1, 2, 4, 4, 7, 9], dtype=np.int64)
    prior = np.array([4, 1, 3, 2, 2, 1, 1], dtype=np.float64)
    assert p95_width(np.arange(1, 101)) == 95
    published = fixed_published(span, "p95")
    assert np.all(published >= span)
    assert int(np.unique(fixed_published(span, "max")).size) == 1
    extra0 = np.zeros(span.shape[0], dtype=np.int64)
    unique, inverse = np.unique(span, return_inverse=True)
    got = information_draw(unique, inverse, prior, span, extra0, 0)
    expect = bits_leaked(prior, span)
    if abs(got - expect) > 1e-9:
        raise RuntimeError(f"k=0 draw bits {got} != H(span) {expect}")
    if abs(exact_information(unique, inverse, prior, 0) - expect) > 1e-9:
        raise RuntimeError("k=0 exact bits are not H(span)")
    order_span, sorted_span = _span_order(span)
    got10 = top10_draw(span, prior, extra0, 0, order_span, sorted_span)
    expect10 = expected_topk(prior, span, 10)
    if abs(got10 - expect10) > 1e-9:
        raise RuntimeError(f"k=0 top-10 {got10} != {expect10}")
    wide = np.array([1] * 20 + [2] * 20 + [5] * 20, dtype=np.int64)
    wide_prior = np.arange(1, 61, dtype=np.float64)
    wide_unique, wide_inverse = np.unique(wide, return_inverse=True)
    wide_zero = np.zeros(wide.shape[0], dtype=np.int64)
    if abs(information_draw(wide_unique, wide_inverse, wide_prior, wide, wide_zero, 0) - bits_leaked(wide_prior, wide)) > 1e-9:
        raise RuntimeError("wide k=0 bits are not H(span)")
    wide_order, wide_sorted = _span_order(wide)
    if abs(top10_draw(wide, wide_prior, wide_zero, 0, wide_order, wide_sorted) - expected_topk(wide_prior, wide, 10)) > 1e-9:
        raise RuntimeError("wide k=0 top-10 does not match the class score")
    rng = np.random.Generator(np.random.PCG64(7))
    extra = rng.integers(0, 3, size=span.shape[0], dtype=np.int64)
    got = information_draw(unique, inverse, prior, span, extra, 2)
    weight = _normalised(prior)
    h0 = shannon(weight)
    manual = 0.0
    for index, width in enumerate(span + extra):
        member = (span >= int(width) - 2) & (span <= int(width))
        manual += float(weight[index]) * (h0 - shannon(weight[member]))
    if abs(got - manual) > 1e-9:
        raise RuntimeError(f"draw bits {got} != direct posterior {manual}")
    manual10 = 0.0
    for index, width in enumerate(span + extra):
        member = np.flatnonzero((span >= int(width) - 2) & (span <= int(width)))
        mine = weight[index]
        greater = int(np.sum(weight[member] > mine))
        equal = int(np.sum(weight[member] == mine))
        manual10 += float(weight[index]) * min(1.0, max(0.0, (10.0 - greater) / equal))
    got10 = top10_draw(span, prior, extra, 2, order_span, sorted_span)
    if abs(got10 - manual10) > 1e-9:
        raise RuntimeError(f"draw top-10 {got10} != direct posterior {manual10}")
    # One shared U per span-group is not required; the exact average matches
    # an explicit average over the k + 1 offsets.
    total = 0.0
    for offset in range(3):
        total += information_draw(unique, inverse, prior, span, np.full(span.shape, offset, dtype=np.int64), 2)
    if abs(exact_information(unique, inverse, prior, 2) - total / 3.0) > 1e-9:
        raise RuntimeError("exact uniform bits are not the mean over U")
    extra_wide = rng.integers(0, 5, size=wide.shape[0], dtype=np.int64)
    weight = _normalised(wide_prior)
    manual10 = 0.0
    for index, width in enumerate(wide + extra_wide):
        member = np.flatnonzero((wide >= int(width) - 4) & (wide <= int(width)))
        mine = weight[index]
        greater = int(np.sum(weight[member] > mine))
        equal = int(np.sum(weight[member] == mine))
        manual10 += float(weight[index]) * min(1.0, max(0.0, (10.0 - greater) / equal))
    got10 = top10_draw(wide, wide_prior, extra_wide, 4, wide_order, wide_sorted)
    if abs(got10 - manual10) > 1e-9:
        raise RuntimeError(f"wide draw top-10 {got10} != direct posterior {manual10}")
