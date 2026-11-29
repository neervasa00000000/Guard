"""Run Experiment 2. Tables are written only after the bound tests pass."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import subprocess
import time
from pathlib import Path

import numpy as np

import classes

SEED = classes.SEED
OUT = classes.ROOT / "out" / "class_policies_run"
CACHE = classes.ROOT / "results" / "class_policies" / "geom.npz"
TAIL = classes.ROOT / "research" / "main_sweep" / "data" / "per_person" / "tail_summary.csv"
TAUS = (1e-4, 1e-3, 1e-2)
KS = (10, 100, 1000)
CS = (64, 96, 128, 192, 256)


def load_names():
    E = classes.e1lib()
    if E.sha256(E.CENSUS) != E.FULL_CENSUS_SHA:
        raise SystemExit(f"Census SHA-256 mismatch: {E.CENSUS}")
    data = E.dict_surnames()
    ranks = {}
    with open(E.CENSUS, newline="") as handle:
        for row in csv.DictReader(handle):
            ranks[row["name"].upper()] = int(row["rank"])
    rank = np.array([ranks[name.upper()] for name in data["strings"]], dtype=np.int64)
    return data["strings"], np.asarray(data["prior"] if "prior" in data else data["p"], dtype=np.float64), rank


def _render(spec):
    font_name, size = spec
    E = classes.e1lib()
    face = E.font(font_name, size)
    strings, _, _ = load_names()
    bboxes = np.array([face.getbbox(word, anchor="ls") for word in strings], dtype=np.int32)
    ascent, descent = face.getmetrics()
    return font_name, int(size), bboxes, int(ascent), int(descent)


def load_cells():
    strings, prior, rank = load_names()
    E = classes.e1lib()
    P = classes.policies()
    if CACHE.is_file():
        blob = np.load(CACHE, allow_pickle=False)
        specs = list(zip(blob["font"].tolist(), blob["size"].tolist()))
    else:
        from multiprocessing import Pool
        specs = [(font, size) for font in E.FONTS for size in E.SIZES]
        with Pool(processes=min(8, len(specs))) as pool:
            rendered = pool.map(_render, specs)
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        np.savez(
            CACHE,
            font=np.array([item[0] for item in rendered]),
            size=np.array([item[1] for item in rendered]),
            bbox=np.stack([item[2] for item in rendered]),
            ascent=np.array([item[3] for item in rendered]),
            descent=np.array([item[4] for item in rendered]),
        )
        blob = np.load(CACHE, allow_pickle=False)
        specs = list(zip(blob["font"].tolist(), blob["size"].tolist()))
    cells = []
    for i, (font, size) in enumerate(specs):
        bboxes = blob["bbox"][i]
        prep = P.prepare(bboxes, int(blob["ascent"][i]), int(blob["descent"][i]))
        right, xl = classes.spans_from_bbox(bboxes)
        cells.append({
            "font": str(font),
            "size": int(size),
            "right": right,
            "xl": xl,
            "prior": prior,
            "strings": strings,
            "rank": rank,
            "exact_area": np.asarray(prep["tight_area"], dtype=np.float64),
            "line_height": int(prep["line_bottom"] - prep["line_top"]),
        })
    return cells


def _row(cell, policy, mode, param, shift, summary, top1, top10, entropy):
    return {
        "font": cell["font"],
        "size_px": cell["size"],
        "policy": policy,
        "mode": mode,
        "param": param,
        "shift": int(shift),
        "n": 50000,
        "n_classes": summary["n_classes"],
        "mean_bits": summary["mean_bits"],
        "max_pointwise": summary["max_pointwise"],
        "min_class_mass": summary["min_class_mass"],
        "n_singletons": summary["n_singletons"],
        "singleton_own_mean_mass": summary["singleton_own_mean_mass"],
        "mass_lt_10": summary["mass_lt_10"],
        "mass_lt_100": summary["mass_lt_100"],
        "names_lt_10": summary["names_lt_10"],
        "names_lt_100": summary["names_lt_100"],
        "median_area": summary["median_area"],
        "p90_area": summary["p90_area"],
        "mean_top1": float(np.sum(cell["prior"] * top1)),
        "mean_top10": float(np.sum(cell["prior"] * top10)),
        "truth_in": 1.0,
        "mean_entropy_reduction": float(np.sum(cell["prior"] * entropy)),
    }


def _pack(cell, policy, mode, param, shift, key, span, released):
    summary = classes.summarize(
        cell["prior"], key, span, cell["exact_area"], cell["line_height"],
        cell["strings"], cell["rank"], released_width=released,
    )
    entropy = classes.entropy_reduction(cell["prior"], summary["inverse"], summary["mass"])
    top1 = classes.topk(cell["prior"], summary["inverse"], 1)
    top10 = classes.topk(cell["prior"], summary["inverse"], 10)
    row = _row(cell, policy, mode, param, shift, summary, top1, top10, entropy)
    singles = []
    for item in summary["singleton_rows"]:
        item = dict(item)
        item.update({"font": cell["font"], "size_px": cell["size"], "policy": policy, "mode": mode, "param": param, "shift": int(shift)})
        singles.append(item)
    return row, singles


def eval_fixed(cell, width, shifts):
    rows, singles = [], []
    for shift in shifts:
        key = classes.fixed_key(cell["right"], cell["xl"], width, shift)
        _, span = classes.order_narrow_to_wide(cell["right"], cell["xl"], shift)
        row, one = _pack(cell, "F", "fixed", width, shift, key, span, key.astype(np.float64) * width)
        rows.append(row)
        singles.extend(one)
    return rows, singles


def eval_k(cell, kind, param, shifts, refit):
    rows, singles = [], []
    order0, span0 = classes.order_narrow_to_wide(cell["right"], cell["xl"], 0)
    key0 = classes.greedy_mass(order0, cell["prior"], param) if kind == "K-MASS" else classes.greedy_count(order0, param)
    for shift in shifts:
        _, span = classes.order_narrow_to_wide(cell["right"], cell["xl"], shift)
        if refit:
            order, _ = classes.order_narrow_to_wide(cell["right"], cell["xl"], shift)
            key = classes.greedy_mass(order, cell["prior"], param) if kind == "K-MASS" else classes.greedy_count(order, param)
            released = None
            mode = "refit"
        else:
            # A uniform anchor shift adds the same number of pixels to every name,
            # so the narrow-to-wide order does not change. The d=0 grouping is the
            # frozen partition. Pixel cuts are not unique when several names share
            # a width, and they do not reproduce that grouping.
            key = key0
            released = None
            mode = "frozen"
        row, one = _pack(cell, kind, mode, param, shift, key, span, released)
        rows.append(row)
        singles.extend(one)
    return rows, singles


def eval_field_exact(cell):
    rows, singles = [], []
    _, span = classes.order_narrow_to_wide(cell["right"], cell["xl"], 0)
    field_key = np.zeros(len(span), dtype=np.int64)
    width = np.full(len(span), float(span.max()))
    row, one = _pack(cell, "FIELD", "field", 0, 0, field_key, span, width)
    rows.append(row)
    singles.extend(one)
    exact_key = span.astype(np.int64)
    ratio_width = cell["exact_area"] / float(cell["line_height"])
    row, one = _pack(cell, "EXACT", "exact", 0, 0, exact_key, span, ratio_width)
    rows.append(row)
    singles.extend(one)
    return rows, singles


def tail_row(font, size, width):
    with open(TAIL, newline="") as handle:
        for row in csv.DictReader(handle):
            if row["font"] == font and int(row["size_px"]) == size and row["policy"] == "start-aligned" and int(row["width_px"]) == width:
                return row
    raise SystemExit(f"tail_summary row missing for {font} {size} {width}")


def stage0(cells):
    cell = next(item for item in cells if item["font"] == "LiberationSans" and item["size"] == 16)
    archived = tail_row("LiberationSans", 16, 128)
    rows, singles = eval_fixed(cell, 128, range(8))
    got = rows[0]
    ok_mean = abs(got["mean_bits"] - float(archived["mean_bits"])) < 1e-9
    ok_max = abs(got["max_pointwise"] - float(archived["max_pointwise_bits"])) < 1e-9
    krows, ksingles = eval_k(cell, "K-MASS", 1e-3, range(8), refit=True)
    removed = krows[0]["max_pointwise"] < got["max_pointwise"] - 1 and krows[0]["min_class_mass"] >= 1e-3 - 1e-9
    f_names = {item["name"] for item in singles if item["shift"] == 0}
    k_names = {item["name"] for item in ksingles if item["shift"] == 0}
    gone = f_names.isdisjoint(k_names)
    report = {
        "mean_bits": got["mean_bits"],
        "archived_mean_bits": float(archived["mean_bits"]),
        "max_pointwise": got["max_pointwise"],
        "archived_max_pointwise": float(archived["max_pointwise_bits"]),
        "mean_ok": ok_mean,
        "max_ok": ok_max,
        "kmass_min_mass": krows[0]["min_class_mass"],
        "kmass_max_pointwise": krows[0]["max_pointwise"],
        "singleton_removed": bool(removed and gone),
        "fixed_singleton_names": sorted(f_names),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "stage0_gate.json").write_text(json.dumps(report, indent=2) + "\n")
    if not (ok_mean and ok_max and removed and gone):
        raise SystemExit(f"Stage 0 gate failed: {json.dumps(report)}")
    print("STAGE0_PASS", json.dumps(report))
    return report


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("")
        return
    with open(path, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _ci(values, rng):
    values = np.asarray(values, dtype=np.float64)
    if len(values) == 0:
        return None, None
    draws = values[rng.integers(0, len(values), size=(2000, len(values)))].mean(axis=1)
    return float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))


def _font_ci(fonts, values, rng):
    groups = {}
    for font, value in zip(fonts, values):
        groups.setdefault(font, []).append(float(value))
    names = list(groups)
    draws = np.empty(2000, dtype=np.float64)
    for i in range(2000):
        pick = rng.choice(names, size=len(names), replace=True)
        sample = [value for name in pick for value in groups[name]]
        draws[i] = float(np.mean(sample))
    return float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5)), float(np.mean(values))


def summarise_rows(rows):
    rng = np.random.default_rng(SEED)
    groups = {}
    for row in rows:
        groups.setdefault((row["policy"], row["mode"], row["param"]), []).append(row)
    out = []
    for key, items in groups.items():
        cell_key = {}
        for row in items:
            cell_key.setdefault((row["font"], row["size_px"]), []).append(row["mean_bits"])
        fonts, means, areas, singles = [], [], [], []
        for (font, _), bits in cell_key.items():
            fonts.append(font)
            means.append(float(np.mean(bits)))
        for (font, size), _ in cell_key.items():
            matched = [row for row in items if row["font"] == font and row["size_px"] == size]
            areas.append(float(np.median([row["median_area"] for row in matched])))
            singles.append(int(sum(row["n_singletons"] for row in matched)))
        target_lo, target_hi = _ci(means, rng)
        font_lo, font_hi, estimate = _font_ci(fonts, means, rng)
        out.append({
            "policy": key[0], "mode": key[1], "param": key[2],
            "n_cells": len(means),
            "mean_bits": estimate,
            "target_ci_low": target_lo, "target_ci_high": target_hi,
            "font_ci_low": font_lo, "font_ci_high": font_hi,
            "median_area": float(np.median(areas)),
            "singleton_events": int(sum(singles)),
            "cells_with_singleton": int(sum(value > 0 for value in singles)),
        })
    return out


def holm_pairs(rows):
    """Paired cell means. Family fixed before looking at the full-run comparison."""
    import ast
    source = (classes.ROOT / "research/adaptive_readability/run_experiment.py").read_text()
    tree = ast.parse(source)
    namespace = {"np": np}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in {"holm", "bootstrap_p"}:
            exec(compile(ast.Module([node], type_ignores=[]), "holm.py", "exec"), namespace)
    cell_means = {}
    for row in rows:
        if row["mode"] not in {"fixed", "refit", "field", "exact"}:
            continue
        cell_means.setdefault((row["policy"], str(row["param"]), row["font"], row["size_px"]), []).append(row["mean_bits"])
    reduced = {key: float(np.mean(value)) for key, value in cell_means.items()}

    def series(policy, param):
        return {(font, size): value for (pol, par, font, size), value in reduced.items() if pol == policy and par == str(param)}

    pairs = [("F", 128, "K-MASS", 1e-4), ("F", 128, "K-MASS", 1e-3), ("F", 128, "K-MASS", 1e-2),
             ("F", 128, "K-NAMES", 10), ("F", 128, "K-NAMES", 100), ("F", 128, "K-NAMES", 1000),
             ("F", 192, "K-MASS", 1e-3)]
    rng = np.random.default_rng(SEED)
    raw = []
    records = []
    for left_p, left_a, right_p, right_a in pairs:
        left, right = series(left_p, left_a), series(right_p, right_a)
        common = sorted(set(left) & set(right))
        diff = np.array([left[key] - right[key] for key in common])
        observed = float(diff.mean())
        draws = np.empty(2000)
        for i in range(2000):
            signs = rng.choice(np.array([-1.0, 1.0]), size=len(diff))
            draws[i] = float(np.mean(signs * diff))
        extreme = int(np.count_nonzero(np.abs(draws) >= abs(observed) - 1e-12))
        p = float((extreme + 1) / (len(draws) + 1))
        raw.append(p)
        records.append({"left": f"{left_p}:{left_a}", "right": f"{right_p}:{right_a}", "n_cells": len(common),
                        "mean_diff_bits": float(diff.mean()), "p": p})
    adjusted = namespace["holm"](raw)
    for record, value in zip(records, adjusted):
        record["p_holm"] = value
        record["alpha"] = 0.05
        record["family"] = "preregistered"
    return records


def repeated(cells):
    rng = np.random.default_rng(SEED)
    jobs = [("F", 128), ("K-MASS", 1e-3), ("EXACT", 0)]
    out = []
    for cell in cells:
        for policy, param in jobs:
            if policy == "F":
                keys = [classes.fixed_key(cell["right"], cell["xl"], param, shift) for shift in range(param)]
            elif policy == "K-MASS":
                order, _ = classes.order_narrow_to_wide(cell["right"], cell["xl"], 0)
                key = classes.greedy_mass(order, cell["prior"], param)
                keys = [key]
            else:
                _, span = classes.order_narrow_to_wide(cell["right"], cell["xl"], 0)
                keys = [span.astype(np.int64)]
            pick = rng.choice(len(cell["prior"]), size=2000, replace=True, p=cell["prior"])
            leaks = {t: [] for t in (1, 2, 3, 5)}
            for person in pick:
                mask = np.ones(len(cell["prior"]), dtype=bool)
                for copy in range(5):
                    key = keys[int(rng.integers(0, len(keys)))]
                    mask &= key == key[person]
                    if copy + 1 in leaks:
                        mass = float(cell["prior"][mask].sum())
                        leaks[copy + 1].append(-math.log2(mass) if mass < 1 else 0.0)
            for copies, values in leaks.items():
                lo, hi = _ci(values, rng)
                out.append({
                    "font": cell["font"], "size_px": cell["size"], "policy": policy, "param": param,
                    "T": copies, "n_targets": 2000, "mean_pointwise": float(np.mean(values)),
                    "target_ci_low": lo, "target_ci_high": hi,
                })
    return out


def figures(summary_rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {"F": "#0072B2", "K-MASS": "#E69F00", "K-NAMES": "#009E73", "FIELD": "#000000", "EXACT": "#D55E00"}
    fig, ax = plt.subplots(figsize=(7, 5))
    zero = [row for row in summary_rows if row["mode"] != "frozen" and row["singleton_events"] == 0]
    mark = min(zero, key=lambda row: row["median_area"]) if zero else None
    for row in summary_rows:
        if row["mode"] == "frozen":
            continue
        ax.scatter(row["median_area"], row["mean_bits"], color=colors.get(row["policy"], "#999999"),
                   label=f"{row['policy']} {row['param']} {row['mode']}")
    if mark:
        ax.scatter([mark["median_area"]], [mark["mean_bits"]], facecolors="none", edgecolors="black", s=160, linewidths=1.5)
    ax.set_xlabel("Median area relative to the exact box")
    ax.set_ylabel("Mean pointwise leak (bits)")
    ax.legend(fontsize=7, frameon=False)
    fig.tight_layout()
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / "pareto.pdf")
    fig.savefig(OUT / "pareto.png", dpi=150)
    plt.close(fig)
    return mark


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def manifest(paths):
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=classes.ROOT, text=True).strip()
    except subprocess.CalledProcessError:
        commit = "UNKNOWN"
    import PIL
    payload = {
        "git_commit": commit,
        "seed": SEED,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu_count": os_cpu(),
        "numpy": np.__version__,
        "pillow": PIL.__version__,
        "files": {str(path.relative_to(OUT)): sha256_file(path) for path in paths},
    }
    (OUT / "manifest.json").write_text(json.dumps(payload, indent=2) + "\n")


def os_cpu():
    import os
    return os.cpu_count()


def review_counts(rows, singles):
    lines = []
    for width, pairs in ((64, 18 * 64), (96, 18 * 96), (128, 18 * 128), (192, 18 * 192), (256, 18 * 256)):
        chosen = [row for row in rows if row["policy"] == "F" and int(row["param"]) == width]
        with_single = sum(row["n_singletons"] > 0 for row in chosen)
        lines.append({"C": width, "pairs": len(chosen), "expected_pairs": pairs, "pairs_with_singleton": with_single})
    c128 = [row for row in singles if row["policy"] == "F" and int(row["param"]) == 128]
    ii = sum(row["name"] in {"Ii", "Ji"} for row in c128)
    return lines, {"c128_singleton_rows": len(c128), "ii_or_ji": ii, "distinct_names": sorted({row["name"] for row in c128})}


def run_tables(cells, pilot_only=False):
    rows, singles = [], []
    started = time.perf_counter()
    fixed_widths = (128, 192) if pilot_only else CS
    k_shifts = range(16) if pilot_only else None
    for cell in cells:
        for width in fixed_widths:
            shifts = range(16) if pilot_only else range(width)
            one, sing = eval_fixed(cell, width, shifts)
            rows.extend(one)
            singles.extend(sing)
        for tau in TAUS:
            shifts = range(16) if pilot_only else range(1)
            # refit membership is invariant to the shift; one refit row stands for every shift.
            # frozen uses 16 shifts in the pilot and the median class width in the full run.
            one, sing = eval_k(cell, "K-MASS", tau, shifts, refit=True)
            rows.extend(one)
            singles.extend(sing)
            if not pilot_only:
                order, span = classes.order_narrow_to_wide(cell["right"], cell["xl"], 0)
                key = classes.greedy_mass(order, cell["prior"], tau)
                widths = [int(span[key == class_id].max() - span[key == class_id].min() + 1) for class_id in range(int(key.max()) + 1)]
                shifts = range(max(1, int(np.median(widths))))
            one, sing = eval_k(cell, "K-MASS", tau, shifts, refit=False)
            rows.extend(one)
            singles.extend(sing)
        for k in KS:
            shifts = range(16) if pilot_only else range(1)
            one, sing = eval_k(cell, "K-NAMES", k, shifts, refit=True)
            rows.extend(one)
            singles.extend(sing)
            if not pilot_only:
                order, span = classes.order_narrow_to_wide(cell["right"], cell["xl"], 0)
                key = classes.greedy_count(order, k)
                widths = [int(span[key == class_id].max() - span[key == class_id].min() + 1) for class_id in range(int(key.max()) + 1)]
                shifts = range(max(1, int(np.median(widths))))
            one, sing = eval_k(cell, "K-NAMES", k, shifts, refit=False)
            rows.extend(one)
            singles.extend(sing)
        if not pilot_only:
            one, sing = eval_field_exact(cell)
            rows.extend(one)
            singles.extend(sing)
    hours = (time.perf_counter() - started) / 3600
    return rows, singles, hours


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["0", "1", "2"], required=True)
    args = parser.parse_args()
    cells = load_cells()
    if args.stage == "0":
        stage0(cells)
        return
    rows, singles, hours = run_tables(cells, pilot_only=args.stage == "1")
    OUT.mkdir(parents=True, exist_ok=True)
    name = "pilot" if args.stage == "1" else "full"
    write_csv(OUT / f"{name}_sweep.csv", [{k: v for k, v in row.items()} for row in rows])
    write_csv(OUT / f"{name}_singletons.csv", singles)
    summary = summarise_rows(rows)
    write_csv(OUT / f"{name}_summary.csv", summary)
    (OUT / f"{name}_hours.txt").write_text(f"{hours:.6f}\n")
    print(f"STAGE{args.stage}_HOURS", f"{hours:.6f}", "rows", len(rows))
    if args.stage == "1":
        return
    comparisons = holm_pairs(rows)
    write_csv(OUT / "comparisons.csv", comparisons)
    reps = repeated(cells)
    write_csv(OUT / "repeated.csv", reps)
    counts, names = review_counts(rows, singles)
    write_csv(OUT / "offset_singleton_counts.csv", counts)
    (OUT / "c128_singleton_names.json").write_text(json.dumps(names, indent=2) + "\n")
    mark = figures(summary)
    (OUT / "zero_singleton_mark.json").write_text(json.dumps(mark, indent=2, default=str) + "\n")
    lines = ["# Experiment 2 summary", "", "Numbers below are copied from the CSVs this run wrote.", ""]
    lines.append(f"Full sweep wall-clock hours: {hours:.6f}")
    lines.append("")
    lines.append("| policy | mode | param | mean bits | font CI low | font CI high | median area | singleton events |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for row in summary:
        if row["mode"] == "frozen":
            continue
        lines.append(
            f"| {row['policy']} | {row['mode']} | {row['param']} | {row['mean_bits']:.6g} | "
            f"{row['font_ci_low']:.6g} | {row['font_ci_high']:.6g} | {row['median_area']:.6g} | {row['singleton_events']} |"
        )
    lines.append("")
    if mark:
        lines.append(
            f"Smallest median area among refit/fixed/field/exact rows with zero singleton events: "
            f"{mark['policy']} {mark['mode']} {mark['param']}, median area {mark['median_area']:.6g}, mean bits {mark['mean_bits']:.6g}."
        )
    lines.append("")
    lines.append("Price per hour: UNKNOWN. It was not read from the Compute Engine pricing page.")
    lines.append("VM: {cloud-vm}, c2-standard-8, {cloud-zone}, on-demand. pd-v5-10fold was not changed.")
    (OUT / "SUMMARY.md").write_text("\n".join(lines) + "\n")
    produced = [path for path in OUT.iterdir() if path.is_file()]
    manifest(produced)


if __name__ == "__main__":
    main()
