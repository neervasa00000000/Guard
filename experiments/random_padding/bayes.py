"""Exact Bayes for integer random padding. See PREREG.md for the definitions."""
import numpy as np


def class_key(span, xl, width, shift=0):
    right = span + int(xl)
    return -((int(xl) - int(shift) - right) // int(width))


def _prefix(span, prior, logp):
    order = np.argsort(span, kind="mergesort")
    return span[order], np.cumsum(prior[order]), np.cumsum(prior[order] * logp[order])


def _slice(sorted_span, cp, cl, lo, hi):
    lo = np.asarray(lo)
    hi = np.asarray(hi)
    i0 = np.searchsorted(sorted_span, lo, side="left")
    i1 = np.searchsorted(sorted_span, hi, side="right")
    mass = cp[np.maximum(i1, 1) - 1] - np.where(i0 > 0, cp[i0 - 1], 0.0)
    plp = cl[np.maximum(i1, 1) - 1] - np.where(i0 > 0, cl[i0 - 1], 0.0)
    empty = i1 <= i0
    mass = np.where(empty, 0.0, mass)
    residual = np.zeros(np.shape(mass), dtype=np.float64)
    ok = mass > 0
    residual[ok] = np.log2(mass[ok]) - plp[ok] / mass[ok]
    return mass, residual


def _unique(span):
    order = np.argsort(span, kind="mergesort")
    edges = np.flatnonzero(np.diff(span[order])) + 1
    starts = np.concatenate(([0], edges))
    stops = np.concatenate((edges, [len(span)]))
    inverse = np.empty(len(span), dtype=np.int64)
    inverse[order] = np.repeat(np.arange(len(starts)), stops - starts)
    return span[order][starts], inverse


def quantile(values, weights, q):
    order = np.argsort(values, kind="mergesort")
    cumulative = np.cumsum(weights[order])
    index = min(int(np.searchsorted(cumulative, q * cumulative[-1], side="left")), len(values) - 1)
    return float(values[order[index]])


def padding(span, xl, tight, prior, logp, h0, width, shift=0):
    key = class_key(span, xl, width, shift)
    _, inverse = np.unique(key, return_inverse=True)
    counts = np.bincount(inverse)
    mass = np.bincount(inverse, weights=prior)
    point = -np.log2(np.maximum(mass, 1e-300))
    ratio = (key.astype(np.float64) * float(width)) / tight
    return {
        "bits": float((mass * point).sum()),
        "max_pointwise": float(point[mass > 0].max()) if np.any(mass > 0) else 0.0,
        "n_alone": int(np.sum(counts == 1)),
        "n_exposed": int(np.sum(prior / np.maximum(mass[inverse], 1e-300) > 0.5)),
        "median_area": quantile(ratio, prior, 0.5),
        "p90_area": quantile(ratio, prior, 0.9),
        "per_bits": _class_bits(prior, logp, h0, inverse, mass),
    }


def _class_bits(prior, logp, h0, inverse, mass):
    order = np.argsort(inverse, kind="mergesort")
    grouped = inverse[order]
    edges = np.flatnonzero(np.diff(grouped)) + 1
    starts = np.concatenate(([0], edges))
    plp = np.add.reduceat(prior[order] * logp[order], starts)
    entropy = np.log2(mass) - plp / np.maximum(mass, 1e-300)
    info = h0 - entropy
    info[mass >= 1 - 1e-12] = 0.0
    out = np.empty(len(prior))
    out[order] = np.repeat(info, np.diff(np.concatenate((starts, [len(order)]))))
    return out


def _pack(per_bits, per_point, exposed, ratio, prior):
    return {
        "bits": float((prior * per_bits).sum()),
        "max_pointwise": float(np.max(per_point)),
        "n_alone": 0,
        "n_exposed": float(np.sum(exposed)),
        "median_area": quantile(ratio, prior, 0.5),
        "p90_area": quantile(ratio, prior, 0.9),
        "per_bits": per_bits,
    }


def uniform_once(span, tight, prior, h0, radius):
    """One stored U, or one release. U is uniform on 0..R."""
    values, inverse = _unique(span)
    sorted_span, cp, cl = _prefix(span, prior, np.log2(prior))
    draws = radius + 1
    info = np.zeros(len(values))
    point = np.zeros(len(values))
    mass = np.zeros((len(values), draws))
    for draw in range(draws):
        one_mass, residual = _slice(sorted_span, cp, cl, values + draw - radius, values + draw)
        info += np.where(one_mass >= 1 - 1e-12, 0.0, h0 - residual)
        point += np.where(one_mass > 0, -np.log2(np.maximum(one_mass, 1e-300)), 0.0)
        mass[:, draw] = one_mass
    exposed = (prior[:, None] / np.maximum(mass[inverse], 1e-300) > 0.5).mean(axis=1)
    return _pack(info[inverse] / draws, point[inverse] / draws, exposed, (span + radius / 2) / tight, prior)


def _pair_weights(radius, releases):
    total = float(radius + 1) ** releases
    rows = []
    for low in range(radius + 1):
        for high in range(low, radius + 1):
            width = high - low + 1
            count = width ** releases
            if high > low:
                count -= 2 * (width - 1) ** releases
            if high > low + 1:
                count += (width - 2) ** releases
            if count:
                rows.append((low, high, count / total))
    return rows


def uniform_fresh(span, tight, prior, h0, radius, releases):
    """Independent U each release. Exact average over the minimum and maximum."""
    if releases == 1:
        return uniform_once(span, tight, prior, h0, radius)
    values, inverse = _unique(span)
    sorted_span, cp, cl = _prefix(span, prior, np.log2(prior))
    info = np.zeros(len(values))
    point = np.zeros(len(values))
    exposed = np.zeros(len(prior))
    for low, high, weight in _pair_weights(radius, releases):
        mass, residual = _slice(sorted_span, cp, cl, values + high - radius, values + low)
        info += weight * np.where(mass >= 1 - 1e-12, 0.0, h0 - residual)
        point += weight * np.where(mass > 0, -np.log2(np.maximum(mass, 1e-300)), 0.0)
        exposed += weight * (prior / np.maximum(mass[inverse], 1e-300) > 0.5)
    return _pack(info[inverse], point[inverse], exposed, (span + radius / 2) / tight, prior)


def shift_table(span, width=128):
    values, inverse = _unique(span)
    shifts = np.arange(width)
    key = np.ceil((values[:, None] + shifts[None, :]) / float(width)).astype(np.int64)
    levels = np.unique(key)
    table = np.zeros((len(values), len(levels)))
    for index, level in enumerate(levels):
        table[:, index] = np.mean(key == level, axis=1)
    return values, inverse, levels, table


def _mixture(table, inverse, prior, logp, h0, releases):
    n_levels = table.shape[1]
    if n_levels ** releases > 50000:
        raise RuntimeError(f"R3 has {n_levels}^{releases} observations, above the exact cap of 50000.")
    combos = np.stack(np.unravel_index(np.arange(n_levels ** releases), (n_levels,) * releases), axis=1)
    info_total = 0.0
    point = np.zeros(len(prior))
    exposed = np.zeros(len(prior))
    for combo in combos:
        like = np.ones(table.shape[0])
        for index in combo:
            like *= table[:, int(index)]
        likelihood = like[inverse]
        weight = prior * likelihood
        total = float(weight.sum())
        if total <= 0:
            continue
        positive = weight > 0
        entropy = np.log2(total) - float((weight[positive] * np.log2(weight[positive])).sum()) / total
        info = 0.0 if total >= 1 - 1e-12 else h0 - entropy
        info_total += total * info
        point += total * (-np.log2(total)) * (likelihood > 0)
        exposed += total * (weight / total > 0.5)
    return info_total, point, exposed


def random_class(span, tight, prior, logp, h0, releases, fresh):
    _, inverse, _, table = shift_table(span, 128)
    count = releases if fresh else 1
    info, _, exposed = _mixture(table, inverse, prior, logp, h0, count)
    point = np.zeros(len(span))
    alone = []
    areas = []
    weights = []
    for shift in range(128):
        key = class_key(span, 0, 128, shift)
        _, grouped = np.unique(key, return_inverse=True)
        counts = np.bincount(grouped)
        mass = np.bincount(grouped, weights=prior)
        point += -np.log2(np.maximum(mass[grouped], 1e-300))
        alone.append(int(np.sum(counts == 1)))
        areas.append((key.astype(np.float64) * 128) / tight)
        weights.append(prior / 128.0)
    return {
        "bits": float(info),
        "max_pointwise": float((point / 128.0).max()),
        "n_alone": float(np.mean(alone)),
        "n_exposed": float(exposed.sum()),
        "median_area": quantile(np.concatenate(areas), np.concatenate(weights), 0.5),
        "p90_area": quantile(np.concatenate(areas), np.concatenate(weights), 0.9),
        "per_bits": None,
    }


def feasible_mass(span, prior, radius, index, draw):
    width = float(span[index] + draw)
    return float(prior[(span <= width) & (width <= span + radius)].sum())
