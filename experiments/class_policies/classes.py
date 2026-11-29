"""Class keys for Experiment 2.

Fixed-width keys use the same expression as research/main_sweep/scripts/anchor_offsets.py.
Variable keys are greedy on that same span, narrow to wide.
"""
from __future__ import annotations

import importlib.util
import math
import os
from pathlib import Path

import numpy as np

SEED = 20270228
ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _module_path(name: str) -> Path:
    override = os.environ.get("GUARD1_ROOT")
    base = Path(override) if override else ROOT
    return base / "research" / "main_sweep" / name


def e1lib():
    os.environ.setdefault("E1_CENSUS", str(ROOT / "data" / "census" / "Names_2010Census.csv"))
    os.environ.setdefault("E1_OUTPUT", str(ROOT / "out" / "e1-rerun"))
    return _load("e1lib_kclass", _module_path("lib.py"))


def policies():
    return _load("policies_kclass", _module_path("policies.py"))


def spans_from_bbox(bboxes: np.ndarray):
    """right edge and shared start, copied from anchor_offsets.py."""
    right = bboxes[:, 2].astype(np.int64) + 1
    xl = int(bboxes[:, 0].min()) - 1
    return right, xl


def fixed_key(right: np.ndarray, xl: int, width: int, shift: int) -> np.ndarray:
    return -((xl - int(shift) - right) // int(width))


def _groups(order: np.ndarray, close) -> list[np.ndarray]:
    groups = []
    start = 0
    for i in range(len(order)):
        if close(i):
            groups.append(order[start:i + 1])
            start = i + 1
    if start < len(order):
        leftover = order[start:]
        if groups:
            groups[-1] = np.concatenate([groups[-1], leftover])
        else:
            groups.append(leftover)
    return groups


def keys_from_groups(n: int, groups: list[np.ndarray]) -> np.ndarray:
    key = np.empty(n, dtype=np.int64)
    for class_id, members in enumerate(groups):
        key[members] = class_id
    return key


def greedy_mass(order: np.ndarray, prior: np.ndarray, tau: float) -> np.ndarray:
    running = 0.0
    closes = []
    for i, idx in enumerate(order):
        running += float(prior[idx])
        if running >= tau:
            closes.append(i)
            running = 0.0
    close_at = set(closes)
    return keys_from_groups(len(prior), _groups(order, lambda i: i in close_at))


def greedy_count(order: np.ndarray, k: int) -> np.ndarray:
    """Close every k names. Merge a short tail into the previous class."""
    n = len(order)
    groups = []
    start = 0
    while start < n:
        stop = min(start + k, n)
        chunk = order[start:stop]
        if len(chunk) < k and groups:
            groups[-1] = np.concatenate([groups[-1], chunk])
        else:
            groups.append(chunk)
        start = stop
    return keys_from_groups(n, groups)


def order_narrow_to_wide(right: np.ndarray, xl: int, shift: int) -> tuple[np.ndarray, np.ndarray]:
    span = right - xl + int(shift)
    order = np.argsort(span, kind="mergesort")
    return order, span


def class_masses(prior: np.ndarray, key: np.ndarray):
    _, inverse = np.unique(key, return_inverse=True)
    mass = np.bincount(inverse, weights=np.asarray(prior, dtype=np.float64))
    counts = np.bincount(inverse)
    return inverse, mass, counts


def archive_bits(mass: np.ndarray) -> tuple[float, float]:
    """Same mean and max pointwise leak as anchor_offsets.py."""
    pointwise = np.where(mass >= 1 - 1e-12, 0.0, -np.log2(mass))
    return float((mass * pointwise).sum()), float(pointwise.max())


def summarize(prior, key, span, exact_area, line_height, strings, ranks, released_width=None):
    inverse, mass, counts = class_masses(prior, key)
    mean_bits, max_pointwise = archive_bits(mass)
    person_mass = mass[inverse]
    person_count = counts[inverse]
    single = person_count == 1
    if released_width is None:
        released_max = np.full(len(mass), -np.inf)
        np.maximum.at(released_max, inverse, np.asarray(span, dtype=np.float64))
        released = released_max[inverse]
    else:
        released = np.asarray(released_width, dtype=np.float64)
    ratio = released * float(line_height) / np.asarray(exact_area, dtype=np.float64)
    own = prior[single]
    narrow = int(span[single].min()) if single.any() else None
    wide_cut = float(np.median(span))
    rows = []
    for idx in np.flatnonzero(single):
        rows.append({
            "name": strings[idx],
            "rank": int(ranks[idx]),
            "mass": float(prior[idx]),
            "span": int(span[idx]),
            "end": "narrow" if span[idx] <= wide_cut else "wide",
            "letters": len(strings[idx]),
        })
    lt10 = person_count < 10
    lt100 = person_count < 100
    return {
        "n_classes": int(len(mass)),
        "mean_bits": mean_bits,
        "max_pointwise": max_pointwise,
        "min_class_mass": float(mass.min()),
        "n_singletons": int(single.sum()),
        "singleton_own_mean_mass": float(own.mean()) if own.size else None,
        "mass_lt_10": float(prior[lt10].sum()) if lt10.any() else 0.0,
        "mass_lt_100": float(prior[lt100].sum()) if lt100.any() else 0.0,
        "names_lt_10": int(lt10.sum()),
        "names_lt_100": int(lt100.sum()),
        "median_area": float(np.median(ratio)),
        "p90_area": float(np.percentile(ratio, 90)),
        "singleton_rows": rows,
        "inverse": inverse,
        "mass": mass,
        "counts": counts,
        "pointwise": -np.log2(np.maximum(person_mass, np.finfo(float).tiny)),
        "narrow_span": narrow,
    }


def entropy_reduction(prior: np.ndarray, inverse: np.ndarray, mass: np.ndarray) -> np.ndarray:
    """H(name) − H(name | class), the quantity in policies.class_attack."""
    prior = np.asarray(prior, dtype=np.float64)
    plogp = prior * np.log2(prior)
    h0 = float(-plogp.sum())
    sum_plogp = np.bincount(inverse, weights=plogp)
    residual = np.log2(mass) - sum_plogp / mass
    out = h0 - residual[inverse]
    out[np.bincount(inverse)[inverse] == len(prior)] = 0.0
    return out


def topk(prior: np.ndarray, inverse: np.ndarray, k: int) -> np.ndarray:
    """Tie-aware top-k. Same rule as lib.metrics: strictly more probable names count first."""
    prior = np.asarray(prior, dtype=np.float64)
    counts = np.bincount(inverse)
    order = np.lexsort((prior, inverse))
    ranked = prior[order]
    groups = inverse[order]
    change = np.empty(len(prior), dtype=bool)
    change[0] = True
    change[1:] = groups[1:] != groups[:-1]
    class_start = np.empty(len(counts), dtype=np.int64)
    class_start[groups[change]] = np.flatnonzero(change)
    position = np.arange(len(prior)) - class_start[groups]
    same = np.zeros(len(prior), dtype=bool)
    same[1:] = (groups[1:] == groups[:-1]) & (ranked[1:] == ranked[:-1])
    group_flag = ~same
    group_id = np.cumsum(group_flag) - 1
    cuts = np.flatnonzero(group_flag)
    first = np.minimum.reduceat(position, cuts)
    last = np.maximum.reduceat(position, cuts)
    equal = (last - first + 1)[group_id]
    greater = counts[groups] - last[group_id] - 1
    hits = (float(k) - greater) / equal
    np.clip(hits, 0.0, 1.0, out=hits)
    out = np.empty(len(prior), dtype=np.float64)
    out[order] = hits
    return out


def log2_tau(tau: float) -> float:
    return math.log2(1.0 / tau)
