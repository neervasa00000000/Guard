"""Attacker variants on the verified census geometry.

Noisy width: the attacker measures an integer published width plus an error
uniform on the integers inside the tolerance. A tolerance of 0.5 px admits
only the exact integer. Truncation changes who the attacker can rank; it does
not change the information in the box. Size unknown marginalises 12, 16 and
24 px inside one known font.
"""
import csv
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for candidate in (HERE.parent / "_import" / "scripts", HERE.parent / "scripts", Path("/opt/guard/v3/scripts")):
    if (candidate / "v3lib.py").is_file():
        sys.path.insert(0, str(candidate))
        break
import v3lib as L
from e5_benchmark.baselines import top10_from_index, top10_index

FOCUS = (
    "exact box",
    "width-class C=8",
    "width-class C=32",
    "width-class C=64",
    "Padme",
    "fixed p95",
    "field box",
)
TOLERANCES = (0.5, 1, 2)


def _width_of(cell, method):
    if method == "exact box":
        return cell["span"]
    key, _area = dict(L.det_defences(cell))[method]
    key = np.asarray(key)
    if key.ndim != 1:
        raise RuntimeError(f"{method} does not publish a scalar width")
    return key


def _errors(tolerance):
    if tolerance < 1:
        return (0,)
    radius = int(tolerance)
    return tuple(range(-radius, radius + 1))


def _noisy(widths, prior, tolerance):
    widths = np.asarray(widths, dtype=np.int64)
    errors = _errors(tolerance)
    radius = 0 if tolerance < 1 else int(tolerance)
    values, inverse = np.unique(widths, return_inverse=True)
    mass = np.bincount(inverse, weights=prior)
    cumulative = np.r_[0.0, np.cumsum(mass)]
    per_name = np.zeros(prior.size, dtype=np.float64)
    for error in errors:
        low = np.searchsorted(values, widths + error - radius, side="left")
        high = np.searchsorted(values, widths + error + radius, side="right")
        window = cumulative[high] - cumulative[low]
        per_name += -np.log2(window)
    per_name /= len(errors)
    index = top10_index(widths, prior)
    top10 = 0.0
    top1_index = top10_index(widths, prior)
    # top-1 uses the same windows with k=1 via a local clip of the top-10 routine's inputs
    top1 = 0.0
    for error in errors:
        low = widths + error - radius
        high = widths + error + radius
        top10 += top10_from_index(index, low, high)
        top1 += _top1(top1_index, low, high)
    scale = float(len(errors))
    return {
        "bits": float((prior * per_name).sum()),
        "worst_name": float(per_name.max()),
        "p99": float(np.quantile(per_name, 0.99)),
        "top1": top1 / scale,
        "top10": top10 / scale,
    }


def _top1(index, lo, hi):
    unique_span, rank, weight, prefix, values = index
    lo = np.asarray(lo, dtype=np.int64)
    hi = np.asarray(hi, dtype=np.int64)
    left = np.searchsorted(unique_span, lo, side="left")
    right = np.searchsorted(unique_span, hi, side="right")
    greater = prefix[right, rank] - prefix[left, rank]
    through = prefix[right, rank + 1] - prefix[left, rank + 1]
    equal = through - greater
    success = np.where(greater > 0, 0.0, 1.0 / equal.astype(np.float64))
    return float(np.sum(weight * success))


def _mean(rows, keys, fields):
    grouped = []
    out = []
    for row in rows:
        key = tuple(row[name] for name in keys)
        if key not in grouped:
            grouped.append(key)
    for key in grouped:
        members = [row for row in rows if tuple(row[name] for name in keys) == key]
        item = dict(zip(keys, key))
        item["n"] = len(members)
        for field in fields:
            item[field] = float(np.mean([row[field] for row in members]))
        out.append(item)
    return out


def noisy_cell(index):
    cells, prior = L.load_cells()
    cell = cells[index]
    rows = []
    for method in FOCUS:
        widths = _width_of(cell, method)
        for tolerance in TOLERANCES:
            row = _noisy(widths, prior, tolerance)
            row.update(cell=index, method=method, tolerance_px=tolerance)
            rows.append(row)
    return rows


def truncated_cell(index):
    cells, prior = L.load_cells()
    cell = cells[index]
    order = np.argsort(-prior)
    rows = []
    defence = dict(L.det_defences(cell))
    for keep in (1000, 10000):
        chosen = order[:keep]
        ranking = np.zeros(prior.size, dtype=np.float64)
        ranking[chosen] = prior[chosen]
        ranking /= ranking.sum()
        coverage = float(prior[chosen].sum())
        for method in FOCUS:
            scored = L.det_metrics(defence[method][0], prior, ranking)
            rows.append({
                "cell": index,
                "method": method,
                "keep": keep,
                "coverage": coverage,
                "channel_bits": scored["bits"],
                "top1": scored["top"][1],
                "top10": scored["top"][10],
            })
    return rows


def size_unknown_font(font):
    cells, prior = L.load_cells()
    group = [cell for cell in cells if cell["font"] == font]
    rows = []
    defences = [dict(L.det_defences(cell)) for cell in group]
    for method in FOCUS:
        stacked = []
        for defence in defences:
            key = np.asarray(defence[method][0])
            stacked.append(key if key.ndim == 2 else key[:, None])
        _unique, outcome = np.unique(np.concatenate(stacked, axis=0), axis=0, return_inverse=True)
        name = np.tile(np.arange(prior.size), len(group))
        weight = np.full(name.size, 1.0 / len(group))
        scored = L.channel(name, outcome.ravel(), weight, prior)
        rows.append({
            "font": font,
            "method": method,
            "r": 1,
            "bits": scored["bits"],
            "worst_name": float(scored["per_name"].max()),
            "p99": float(np.quantile(scored["per_name"], 0.99)),
            "top1": scored["top"][1],
            "top10": scored["top"][10],
        })
    for k in (8, 32):
        names, outcomes, weights = [], [], []
        for cell in group:
            for extra in range(k + 1):
                names.append(np.arange(prior.size))
                outcomes.append(cell["span"] + extra)
                weights.append(np.full(prior.size, 1.0 / (len(group) * (k + 1))))
        name = np.concatenate(names)
        outcome = np.concatenate(outcomes)
        weight = np.concatenate(weights)
        scored = L.channel(name, outcome, weight, prior)
        rows.append({
            "font": font,
            "method": f"uniform U(0,{k})",
            "r": 1,
            "bits": scored["bits"],
            "worst_name": float(scored["per_name"].max()),
            "p99": float(np.quantile(scored["per_name"], 0.99)),
            "top1": scored["top"][1],
            "top10": scored["top"][10],
        })
    return rows


def _write(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    workers = min(4, int(sys.argv[1]) if len(sys.argv) > 1 else 4)
    HERE.mkdir(parents=True, exist_ok=True)
    cells, _prior = L.load_cells()
    fonts = []
    for cell in cells:
        if cell["font"] not in fonts:
            fonts.append(cell["font"])
    with Pool(workers) as pool:
        noisy = [row for block in pool.map(noisy_cell, range(len(cells))) for row in block]
        truncated = [row for block in pool.map(truncated_cell, range(len(cells))) for row in block]
        unknown = [row for block in pool.map(size_unknown_font, fonts) for row in block]
    noisy_summary = _mean(noisy, ["method", "tolerance_px"], ["bits", "worst_name", "p99", "top1", "top10"])
    truncated_summary = _mean(truncated, ["method", "keep"], ["coverage", "channel_bits", "top1", "top10"])
    unknown_summary = _mean(unknown, ["method", "r"], ["bits", "worst_name", "p99", "top1", "top10"])
    _write(HERE / "noisy_summary.csv", noisy_summary)
    _write(HERE / "noisy_per_cell.csv", noisy)
    _write(HERE / "truncated_summary.csv", truncated_summary)
    _write(HERE / "truncated_per_cell.csv", truncated)
    _write(HERE / "size_unknown_summary.csv", unknown_summary)
    _write(HERE / "size_unknown_per_font.csv", unknown)
    # One results table for the report. Channel bits are omitted from the
    # truncated rows because truncation does not change them.
    combined = []
    for row in noisy_summary:
        combined.append({
            "attacker": "noisy_width",
            "method": row["method"],
            "setting": f"+/-{row['tolerance_px']:g} px",
            "bits": row["bits"],
            "worst_name": row["worst_name"],
            "p99": row["p99"],
            "top1": row["top1"],
            "top10": row["top10"],
            "coverage": 1.0,
        })
    for row in truncated_summary:
        combined.append({
            "attacker": "truncated_list",
            "method": row["method"],
            "setting": f"top {int(row['keep'])}",
            "bits": math.nan,
            "worst_name": math.nan,
            "p99": math.nan,
            "top1": row["top1"],
            "top10": row["top10"],
            "coverage": row["coverage"],
        })
    for row in unknown_summary:
        combined.append({
            "attacker": "size_unknown",
            "method": row["method"],
            "setting": f"r={int(row['r'])}",
            "bits": row["bits"],
            "worst_name": row["worst_name"],
            "p99": row["p99"],
            "top1": row["top1"],
            "top10": row["top10"],
            "coverage": 1.0,
        })
    _write(HERE / "results.csv", combined)
    for row in combined:
        print({key: (round(value, 4) if isinstance(value, float) else value) for key, value in row.items()}, flush=True)


if __name__ == "__main__":
    main()
