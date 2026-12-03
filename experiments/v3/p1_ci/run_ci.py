"""Confidence intervals and tail metrics for every P1 defence.

Name interval: 1000 resamples of the 50,000 names inside each cell, then the
quantile of the unweighted mean of the 18 cells. Cell interval: 1000 resamples
of those 18 cell means. Names are not written.
"""
import csv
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

DRAWS = 1000
SEED = 20261205
OUT = HERE


def _tails(per_name, prior):
    return {
        "worst_name": float(per_name.max()),
        "p99": float(np.quantile(per_name, 0.99)),
        "p999": float(np.quantile(per_name, 0.999)),
        "mass_over_8": float(prior[per_name > 8].sum()),
        "mass_over_10": float(prior[per_name > 10].sum()),
        "mass_over_12": float(prior[per_name > 12].sum()),
    }


def _bits_draws(labels, prior, draws, seed):
    weight_table = np.asarray(prior, dtype=np.float64)
    weight_table = weight_table / weight_table.sum()
    n = int(weight_table.size)
    inverses = []
    for item in labels:
        array = np.asarray(item)
        _, inverse = np.unique(array, axis=0, return_inverse=True)
        inverses.append(inverse.astype(np.int64, copy=False))
    rng = np.random.Generator(np.random.PCG64(int(seed)))
    scores = np.empty((len(inverses), draws), dtype=np.float64)
    for draw in range(draws):
        chosen = rng.integers(0, n, size=n)
        weight = weight_table[chosen]
        weight = weight / weight.sum()
        for method, inverse in enumerate(inverses):
            mass = np.bincount(inverse[chosen], weights=weight)
            kept = mass[mass > 0]
            value = float(-(kept * np.log2(kept)).sum()) if kept.size else 0.0
            scores[method, draw] = 0.0 if abs(value) < 1e-12 else value
    return scores


def _quant(samples):
    low, high = np.quantile(np.asarray(samples, dtype=np.float64), [0.025, 0.975])
    return float(low), float(high)


def cell_job(index):
    cells, prior = L.load_cells()
    cell = cells[index]
    rows = []
    labels = []
    names = []
    for name, (key, area) in L.det_defences(cell).items():
        scored = L.det_metrics(key, prior)
        point = L.summarise(scored, prior)
        point.update(_tails(scored["per_name"], prior))
        point["names_alone"] = scored["n_alone"]
        point["area_cost"] = float((prior * np.asarray(area, dtype=np.float64) / cell["tight_area"]).sum())
        rows.append({"method": name, "r": 1, "cell": index, **point})
        labels.append(key)
        names.append((name, 1))
    draws = _bits_draws(labels, prior, DRAWS, SEED + index)
    for row, series in zip(rows, draws):
        low, high = _quant(series)
        row["bits_name_lo"] = low
        row["bits_name_hi"] = high
    for k in L.UNIFORM_KS:
        for release in L.RELEASES:
            scored = L.uniform_metrics(cell["span"], prior, k, release)
            rows.append({
                "method": f"uniform U(0,{k})",
                "r": release,
                "cell": index,
                "bits": scored["bits"],
                "min_entropy": scored["min_entropy"],
                "worst_name": scored["worst_name"],
                "p99": float("nan"),
                "p999": float("nan"),
                "mass_over_8": float("nan"),
                "mass_over_10": scored["mass_over_10"],
                "mass_over_12": float("nan"),
                "names_alone": scored["singletons"],
                "top1": float("nan"),
                "top10": float("nan"),
                "area_cost": float((prior * (cell["span"] + k / 2.0) * cell["line_height"] / cell["tight_area"]).sum()),
                "bits_name_lo": float("nan"),
                "bits_name_hi": float("nan"),
            })
    return rows, draws, names


def main():
    workers = min(4, int(sys.argv[1]) if len(sys.argv) > 1 else 4)
    with Pool(workers) as pool:
        parts = pool.map(cell_job, range(18))
    rows = [row for block, _draws, _names in parts for row in block]
    names = parts[0][2]
    stacked = np.stack([draws for _rows, draws, _names in parts], axis=0)
    mean_draws = stacked.mean(axis=0)
    name_ci = {names[i]: _quant(mean_draws[i]) for i in range(len(names))}
    keys = []
    for row in rows:
        key = (row["method"], int(row["r"]))
        if key not in keys:
            keys.append(key)
    rng = np.random.Generator(np.random.PCG64(SEED + 10007))
    fields = ["bits", "min_entropy", "worst_name", "p99", "p999", "mass_over_8", "mass_over_10", "mass_over_12", "top1", "top10", "names_alone", "area_cost"]
    summary = []
    for method, release in keys:
        group = [row for row in rows if row["method"] == method and int(row["r"]) == release]
        out = {"method": method, "r": release, "n_cells": len(group), "draws": DRAWS}
        for field in fields:
            values = np.array([row[field] for row in group], dtype=np.float64)
            out[field] = float(np.nanmean(values))
            if np.isnan(values).any():
                out[f"{field}_cell_lo"] = float("nan")
                out[f"{field}_cell_hi"] = float("nan")
            else:
                sampled = values[rng.integers(0, values.size, size=(DRAWS, values.size))].mean(axis=1)
                low, high = _quant(sampled)
                out[f"{field}_cell_lo"] = low
                out[f"{field}_cell_hi"] = high
        if (method, release) in name_ci:
            out["bits_name_lo"], out["bits_name_hi"] = name_ci[(method, release)]
        else:
            out["bits_name_lo"] = float("nan")
            out["bits_name_hi"] = float("nan")
        summary.append(out)
    OUT.mkdir(exist_ok=True)
    with (OUT / "per_cell.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with (OUT / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    for row in summary:
        if row["r"] == 1 and row["method"] in ("exact box", "width-class C=8", "fixed p95", "field box"):
            print(row["method"], f"{row['bits']:.6f}", f"{row['bits_name_lo']:.6f}", f"{row['bits_name_hi']:.6f}", flush=True)


if __name__ == "__main__":
    main()
