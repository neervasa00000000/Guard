#!/usr/bin/env python3
"""Run the random-padding and larger-text experiment. Stops at the first failed gate."""
import csv, json, os, platform, subprocess, sys, time
from pathlib import Path

import numpy as np

import bayes

SEED = 20270228
ROOT = Path(__file__).resolve().parents[1]
MAIN = Path("{repo}")
OUT = ROOT / "results_randpad_large"
FONT_DIR = Path(os.environ.get("E1_FONT_DIR", str(ROOT / "fonts") if (ROOT / "fonts").is_dir() else str(MAIN / "research/original_names/fonts")))
CENSUS = Path(os.environ.get("E1_CENSUS", str(ROOT / "census/Names_2010Census.csv") if (ROOT / "census/Names_2010Census.csv").is_file() else str(MAIN / "research/bland_compare/inputs/Names_2010Census.csv")))
GUARD1 = Path(os.environ.get("GUARD1_ROOT", str(ROOT / "vendor/Guard-1") if (ROOT / "vendor/Guard-1").is_dir() else str(MAIN / "Guard-1")))
KCLASS = ROOT / "results_kclass_summary.csv" if (ROOT / "results_kclass_summary.csv").is_file() else MAIN / "results_kclass/full_summary.csv"
TAIL = GUARD1 / "research/main_sweep/data/per_person/tail_summary.csv"

os.environ["E1_CENSUS"] = str(CENSUS)
os.environ["E1_FONT_DIR"] = str(FONT_DIR)
os.environ["E1_OUTPUT"] = str(OUT / "e1_cache")
sys.path.insert(0, str(ROOT / "research/main_sweep"))
sys.path.insert(0, str(GUARD1 / "research/main_sweep"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

BASE_SIZES = (12, 16, 24)
LARGE_SIZES = (32, 42, 48, 50)
OFFSET_SIZES = (32, 48, 50)
RADIUS = (16, 32, 64, 128)
RELEASES = (1, 2, 3, 5)
PADDING_C = (64, 128, 192, 256, 384, 512)
OFFSET_C = (128, 192, 256, 384, 512)
GRIDS = (16, 32, 64)
PILOT_FONTS = ("DejaVuSans", "LiberationSans")


def fail(gate, detail):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "GATE_FAILURE.md").write_text(f"Gate {gate} failed.\n\n{detail}\n")
    raise SystemExit(f"Gate {gate} failed.\n{detail}")


def load_libraries():
    import lib
    import policies
    lib.check_render_inputs()
    return e1lib, policies


def population(e1):
    data = e1.dict_surnames()
    prior = np.asarray(data["p"], dtype=np.float64)
    return data, prior, np.log2(prior), float(-(prior * np.log2(prior)).sum())


def geometry(e1, policies, names, font, size):
    cache = OUT / "cache" / f"{font}_{size}.npz"
    if cache.is_file():
        stored = np.load(cache)
        return {key: stored[key] for key in stored.files}
    face = e1.font(font, size)
    bounds = np.array([face.getbbox(word, anchor="ls") for word in names], dtype=np.int64)
    prep = policies.prepare(bounds, *face.getmetrics())
    right = bounds[:, 2] + 1
    left = bounds[:, 0] - 1
    xl = int(bounds[:, 0].min()) - 1
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez(cache, span=right - xl, tight=np.maximum(right - left, 1), xl=np.array([xl]),
             prep_left=prep["left"], prep_top=prep["top"], prep_right=prep["right"], prep_bottom=prep["bottom"],
             line_top=np.array([prep["line_top"]]), line_bottom=np.array([prep["line_bottom"]]),
             x_l=np.array([prep["x_l"]]), tight_area=prep["tight_area"])
    stored = np.load(cache)
    return {key: stored[key] for key in stored.files}


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("")
        return
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, restval="")
        writer.writeheader()
        writer.writerows(rows)


def archive_target():
    for row in csv.DictReader(TAIL.open()):
        if row["font"] == "LiberationSans" and row["size_px"] == "16" and row["policy"] == "start-aligned" and row["width_px"] == "128":
            return float(row["mean_bits"]), float(row["max_pointwise_bits"])
    fail("archive", f"No LiberationSans 16 px C=128 row in {TAIL}.")


def stage1_check_count():
    """Cells that call check_sample in Stage 1: one R1, R=64 check per pilot font and base size."""
    return len(PILOT_FONTS) * len(BASE_SIZES)


def bonferroni_gate():
    k = stage1_check_count()
    tail = 0.025 / k
    return k, 1.0 - 0.05 / k, (100.0 * tail, 100.0 * (1.0 - tail))


def ci_contains(values, target, rng, percentiles=(2.5, 97.5)):
    values = np.asarray(values, dtype=np.float64)
    draws = values[rng.integers(0, len(values), size=(20000, len(values)))].mean(axis=1)
    low, high = np.percentile(draws, list(percentiles))
    return float(low), float(high), bool(low - 1e-9 <= target <= high + 1e-9)


def stage0(e1, policies, names, prior, logp, h0):
    started = time.perf_counter()
    geom = geometry(e1, policies, names, "LiberationSans", 16)
    span, tight, xl = geom["span"], geom["tight"], int(geom["xl"][0])
    measured = bayes.padding(span, xl, tight, prior, logp, h0, 128)
    archived_bits, archived_point = archive_target()
    if abs(measured["bits"] - archived_bits) > 1e-8 or abs(measured["max_pointwise"] - archived_point) > 1e-6:
        fail("D-archive", f"LiberationSans 16 px, start-aligned, C=128. Measured bits {measured['bits']} pointwise {measured['max_pointwise']}; archive bits {archived_bits} pointwise {archived_point}.")
    rng = np.random.default_rng(SEED)
    picks = rng.choice(len(prior), size=200, replace=True, p=prior)
    draws = rng.integers(0, 65, size=200)
    worst = 0.0
    simulated = []
    for index, draw in zip(picks, draws):
        width = float(span[index] + draw)
        if width < span[index] or width > span[index] + 64:
            fail("range", f"Published width {width} left the interval for span {span[index]}.")
        mass = bayes.feasible_mass(span, prior, 64, int(index), int(draw))
        mask = (span <= width) & (width <= span + 64)
        direct = float(prior[mask].sum())
        worst = max(worst, abs(mass - direct))
        residual = 0.0 if direct <= 0 else np.log2(direct) - float((prior[mask] * logp[mask]).sum()) / direct
        simulated.append(0.0 if direct >= 1 - 1e-12 else h0 - residual)
    if worst > 1e-6:
        fail("brute", f"Largest mass difference between the vectorized slice and a direct count was {worst}.")
    exact = bayes.uniform_once(span, tight, prior, h0, 64)
    low, high, covered = ci_contains(exact["per_bits"][picks], exact["bits"], rng)
    (OUT / "stage0_gate.json").write_text(json.dumps({
        "archive_bits": archived_bits, "measured_bits": measured["bits"],
        "archive_pointwise": archived_point, "measured_pointwise": measured["max_pointwise"],
        "brute_mass_abs": worst, "sample_ci": [low, high], "exact_bits": exact["bits"], "ci_covers_exact": covered,
    }, indent=2))
    if not covered:
        fail("ci", f"LiberationSans 16 px, R1, R=64. Exact bits {exact['bits']} fell outside [{low}, {high}].")
    rows = []
    for releases in (1, 3):
        for name, result in (
            ("D", measured if releases == 1 else measured),
            ("R1", exact),
            ("R2", bayes.uniform_fresh(span, tight, prior, h0, 64, releases)),
        ):
            rows.append({"font": "LiberationSans", "size_px": 16, "policy": name, "R": 0 if name == "D" else 64,
                         "T": releases, **{key: result[key] for key in ("bits", "max_pointwise", "n_alone", "n_exposed", "median_area", "p90_area")}})
    write_csv(OUT / "stage0_rows.csv", rows)
    (OUT / "stage_hours.txt").write_text(f"stage 0\nhours {((time.perf_counter()-started)/3600):.6f}\n")
    print("stage 0 passed", flush=True)


def run_a2():
    script = GUARD1 / "research/main_sweep/scripts/anchor_offsets.py"
    if not script.is_file():
        fail("A2", f"Missing {script}.")
    dest = OUT / "a2"
    dest.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({"E1_CENSUS": str(CENSUS), "E1_FONT_DIR": str(FONT_DIR), "E1_OUTPUT": str(dest / "e1_cache")})
    run = subprocess.run([sys.executable, str(script), str(GUARD1)], cwd=dest, env=env, capture_output=True, text=True)
    (dest / "a2.log").write_text(run.stdout + "\n" + run.stderr)
    if run.returncode != 0 or "archive checks passed" not in run.stdout:
        fail("A2", f"anchor_offsets.py exited {run.returncode}. See a2/a2.log.")
    print(run.stdout.strip().splitlines()[-1], flush=True)


def part_a_cell(span, tight, prior, logp, h0, xl, releases, only=None):
    rows = []
    if only is None or "D" in only:
        rows.append(("D", 0, releases, bayes.padding(span, xl, tight, prior, logp, h0, 128)))
    for radius in RADIUS:
        if only is None or "R1" in only:
            rows.append(("R1", radius, releases, bayes.uniform_once(span, tight, prior, h0, radius)))
        if only is None or "R2" in only:
            rows.append(("R2", radius, releases, bayes.uniform_fresh(span, tight, prior, h0, radius, releases)))
    if only is None or "R3-once" in only:
        rows.append(("R3-once", 128, releases, bayes.random_class(span, tight, prior, logp, h0, releases, False)))
    if only is None or "R3-fresh" in only:
        rows.append(("R3-fresh", 128, releases, bayes.random_class(span, tight, prior, logp, h0, releases, True)))
    return rows


def record(rows, font, size, policy, radius, releases, result):
    rows.append({
        "font": font, "size_px": size, "policy": policy, "R": radius, "T": releases,
        "bits": result["bits"], "max_pointwise": result["max_pointwise"], "n_alone": result["n_alone"],
        "n_exposed": result["n_exposed"], "median_area": result["median_area"], "p90_area": result["p90_area"],
    })


def brute_once(span, prior, h0, radius):
    """The direct count in exp_randpad_large/debug/cell_check.py."""
    import importlib.util
    path = ROOT / "exp_randpad_large" / "debug" / "cell_check.py"
    spec = importlib.util.spec_from_file_location("randpad_cell_check", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.brute_once(span, prior, h0, radius)


def check_sample(span, prior, h0, result, font, size, font_index):
    if result["per_bits"] is None:
        fail("sample-ci", f"{font} {size} px, R1, R=64. The exact formula did not return a per-name value.")
    counted, per_name = brute_once(span, prior, h0, 64)
    gap = abs(counted - float(result["bits"]))
    per_gap = float(np.max(np.abs(per_name - result["per_bits"])))
    k, level, percentiles = bonferroni_gate()
    cell_rng = np.random.default_rng((SEED, int(font_index), int(size)))
    picks = cell_rng.choice(len(prior), size=2000, replace=True, p=prior)
    low, high, covered = ci_contains(result["per_bits"][picks], result["bits"], cell_rng, percentiles)
    row = {
        "font": font, "size_px": size, "font_index": int(font_index), "policy": "R1", "R": 64,
        "K": k, "level": level, "percentile_low": percentiles[0], "percentile_high": percentiles[1],
        "formula_bits": result["bits"], "brute_bits": counted, "abs_gap": gap, "max_per_name_gap": per_gap,
        "sample_lo": low, "sample_hi": high, "sample_covers": covered, "brute_within_1e-9": gap <= 1e-9 and per_gap <= 1e-9,
    }
    path = OUT / "sample_gates.csv"
    write_header = not path.exists()
    with path.open("a", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(row))
        if write_header:
            writer.writeheader()
        writer.writerow(row)
    if gap > 1e-9 or per_gap > 1e-9:
        fail("brute-formula", f"{font} {size} px, R1, R=64. Direct count {counted} versus formula {result['bits']}; largest per-name gap {per_gap}.")
    if not covered:
        fail("sample-ci", f"{font} {size} px, R1, R=64. Exact bits {result['bits']} fell outside [{low}, {high}]. K={k}, level={level}.")


def font_ci(fonts, values, rng):
    groups = {}
    for font, value in zip(fonts, values):
        groups.setdefault(font, []).append(float(value))
    names = list(groups)
    draws = np.empty(2000)
    for draw in range(2000):
        pick = rng.choice(names, size=len(names), replace=True)
        draws[draw] = float(np.mean([value for name in pick for value in groups[name]]))
    flat = [value for name in names for value in groups[name]]
    return float(np.mean(flat)), float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))


def aggregate(rows, keys):
    rng = np.random.default_rng(SEED)
    grouped = {}
    for row in rows:
        grouped.setdefault(tuple(row[key] for key in keys), []).append(row)
    out = []
    for key, items in grouped.items():
        estimate, low, high = font_ci([row["font"] for row in items], [row["bits"] for row in items], rng)
        target = np.array([row["bits"] for row in items], dtype=np.float64)
        draws = target[rng.integers(0, len(target), size=(2000, len(target)))].mean(axis=1)
        out.append({
            **{name: value for name, value in zip(keys, key)},
            "n_cells": len(items), "bits": estimate, "font_lo": low, "font_hi": high,
            "target_lo": float(np.percentile(draws, 2.5)), "target_hi": float(np.percentile(draws, 97.5)),
            "max_pointwise": float(np.max(points)) if (points := [row["max_pointwise"] for row in items if row["max_pointwise"] != ""]) else "",
            "n_exposed": float(np.mean(exposed)) if (exposed := [row["n_exposed"] for row in items if row["n_exposed"] != ""]) else "",
            "top10": float(np.mean([float(row["top10"]) for row in items if "top10" in row and row["top10"] != ""])) if any("top10" in row and row["top10"] != "" for row in items) else "",
            "median_area": float(np.median([row["median_area"] for row in items])),
            "p90_area": float(np.median([row["p90_area"] for row in items])),
        })
    return out


def sign_flip(left, right, rng):
    diff = np.asarray(left, dtype=np.float64) - np.asarray(right, dtype=np.float64)
    observed = float(diff.mean())
    draws = np.empty(2000)
    for draw in range(2000):
        signs = rng.choice(np.array([-1.0, 1.0]), size=len(diff))
        draws[draw] = float(np.mean(signs * diff))
    extreme = int(np.count_nonzero(np.abs(draws) >= abs(observed) - 1e-12))
    return observed, float((extreme + 1) / 2001)


def holm(pvalues):
    order = np.argsort(pvalues)
    adjusted = np.empty(len(pvalues))
    running = 0.0
    for rank, index in enumerate(order):
        running = max(running, min(1.0, pvalues[index] * (len(pvalues) - rank)))
        adjusted[index] = running
    return adjusted


def comparisons(rows, part_b=None):
    rng = np.random.default_rng(SEED)
    cells = {}
    for row in rows:
        if row["T"] != 1:
            continue
        cells.setdefault((row["policy"], row["R"], row["font"], row["size_px"]), row["bits"])
    records = []
    raw = []
    for radius in RADIUS:
        for policy in ("R1", "R2"):
            left, right = [], []
            for font in sorted({key[2] for key in cells}):
                for size in BASE_SIZES:
                    if ("D", 0, font, size) in cells and (policy, radius, font, size) in cells:
                        left.append(cells[("D", 0, font, size)])
                        right.append(cells[(policy, radius, font, size)])
            if not left:
                continue
            observed, pvalue = sign_flip(left, right, rng)
            records.append({"contrast": f"D-minus-{policy}", "R": radius, "n_cells": len(left), "mean_diff_bits": observed, "p": pvalue})
            raw.append(pvalue)
    large = {}
    for row in part_b or []:
        if row["policy"] in {"pad-8x", "exact", "field"}:
            large[(row["policy"], row["font"], int(row["size_px"]))] = float(row["bits"])
    for other, name in (("exact", "pad8x-minus-exact"), ("field", "pad8x-minus-field")):
        left, right = [], []
        for policy, font, size in large:
            if policy != "pad-8x":
                continue
            if (other, font, size) in large:
                left.append(large[("pad-8x", font, size)])
                right.append(large[(other, font, size)])
        if not left:
            continue
        observed, pvalue = sign_flip(left, right, rng)
        records.append({"contrast": name, "R": "", "n_cells": len(left), "mean_diff_bits": observed, "p": pvalue})
        raw.append(pvalue)
    adjusted = holm(raw) if raw else []
    for record, value in zip(records, adjusted):
        record["p_holm"] = float(value)
        record["alpha"] = 0.05
    return records


def equal_area(rows):
    """Linear interpolation of R1 bits to D's median area. No extrapolation."""
    out = []
    grouped = {}
    for row in rows:
        if row["T"] != 1 or row["policy"] not in {"D", "R1"}:
            continue
        grouped.setdefault((row["font"], row["size_px"], row["policy"], row["R"]), row)
    for font in sorted({key[0] for key in grouped}):
        for size in BASE_SIZES:
            base = grouped.get((font, size, "D", 0))
            if base is None:
                continue
            points = sorted((grouped[(font, size, "R1", radius)]["median_area"], grouped[(font, size, "R1", radius)]["bits"], radius) for radius in RADIUS)
            target = base["median_area"]
            inside = [point for point in points if point[0] <= target]
            above = [point for point in points if point[0] >= target]
            if not inside or not above:
                out.append({"font": font, "size_px": size, "status": "outside measured areas", "area": target, "bits": ""})
                continue
            left, right = inside[-1], above[0]
            if right[0] == left[0]:
                value = left[1]
            else:
                share = (target - left[0]) / (right[0] - left[0])
                value = left[1] + share * (right[1] - left[1])
            out.append({"font": font, "size_px": size, "status": "interpolated", "area": target, "bits": value,
                        "D_bits": base["bits"], "left_R": left[2], "right_R": right[2]})
    return out


def hit10_mean(policies, prior, key):
    """Prior-weighted top-10 rate from policies.class_attack."""
    _, hit10 = policies.class_attack(prior, key)
    return float(prior @ hit10)


def with_top10(policies, prior, key, result):
    result = dict(result)
    result["top10"] = hit10_mean(policies, prior, key)
    return result


def field_row(policies, span, tight, prior):
    ratio = float(span.max()) / tight
    return {"bits": 0.0, "max_pointwise": 0.0, "n_alone": 0, "n_exposed": 0,
            "median_area": bayes.quantile(ratio, prior, 0.5), "p90_area": bayes.quantile(ratio, prior, 0.9),
            "top10": hit10_mean(policies, prior, np.zeros(len(prior), dtype=np.int64))}


def exact_row(policies, tight, prior, logp, h0):
    _, inverse = np.unique(tight, return_inverse=True)
    mass = np.bincount(inverse, weights=prior)
    counts = np.bincount(inverse)
    point = -np.log2(np.maximum(mass, 1e-300))
    return {"bits": float((mass * point).sum()), "max_pointwise": float(point.max()),
            "n_alone": int(np.sum(counts == 1)), "n_exposed": int(np.sum(prior / mass[inverse] > 0.5)),
            "median_area": 1.0, "p90_area": 1.0, "top10": hit10_mean(policies, prior, tight)}


def square_row(policies, geom, prior, grid, rng):
    """2,000 prior-weighted targets. Pens use the study ranges. Seed is the caller's rng."""
    chosen = rng.choice(len(prior), size=2000, replace=True, p=prior)
    pen_x = rng.integers(64, 1024, size=2000)
    pen_y = rng.integers(64, 960, size=2000)
    prep = {
        "left": geom["prep_left"], "top": geom["prep_top"], "right": geom["prep_right"], "bottom": geom["prep_bottom"],
        "line_top": int(geom["line_top"][0]), "line_bottom": int(geom["line_bottom"][0]),
        "x_l": int(geom["x_l"][0]), "tight_area": geom["tight_area"],
    }
    code = (pen_x % grid).astype(np.int64) * int(grid) + (pen_y % grid).astype(np.int64)
    bits = np.empty(2000)
    hit10 = np.empty(2000)
    area = np.empty(2000)
    for value in np.unique(code):
        mask = code == value
        box = policies.square_grid(prep, int(grid), int(pen_x[mask][0] % grid), int(pen_y[mask][0] % grid))
        scored, hits = policies.class_attack(prior, np.column_stack(box))
        idx = chosen[mask]
        bits[mask] = scored[idx]
        hit10[mask] = hits[idx]
        left, top, right, bottom = box
        area[mask] = ((right - left) * (bottom - top) / prep["tight_area"])[idx]
    return {"bits": float(bits.mean()), "max_pointwise": "", "n_alone": "", "n_exposed": "",
            "median_area": float(np.percentile(area, 50)), "p90_area": float(np.percentile(area, 90)),
            "top10": float(hit10.mean())}


def offset_table(span, xl, prior, logp, h0, tight, font, size):
    rows = []
    for width in OFFSET_C:
        alone = []
        bits = []
        for shift in range(width):
            result = bayes.padding(span, xl, tight, prior, logp, h0, width, shift)
            alone.append(result["n_alone"])
            bits.append(result["bits"])
            rows.append({"font": font, "size_px": size, "C": width, "offset_px": shift,
                         "n_alone": result["n_alone"], "bits": result["bits"], "max_pointwise": result["max_pointwise"]})
        rows.append({"font": font, "size_px": size, "C": width, "offset_px": "mean",
                     "n_alone": float(np.mean(alone)), "bits": float(np.mean(bits)), "max_pointwise": ""})
    return rows


def figures(part_a, part_b):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {"D": "#0072B2", "R1": "#E69F00", "R2": "#009E73", "k-class": "#CC79A7"}
    figure, axis = plt.subplots(figsize=(7, 5))
    for policy in ("D", "R1", "R2"):
        items = [row for row in part_a if row["policy"] == policy and row["T"] == 1]
        axis.scatter([row["median_area"] for row in items], [row["bits"] for row in items], s=18, c=colors[policy], label=policy)
    if KCLASS.is_file():
        with KCLASS.open() as handle:
            for row in csv.DictReader(handle):
                if row["policy"] == "K-NAMES" and row["param"] in {"10", "100", "1000"}:
                    axis.scatter([float(row["median_area"])], [float(row["mean_bits"])], marker="x", c=colors["k-class"], label="k-class" if row["param"] == "10" else None)
    axis.set_xlabel("Median area relative to the exact box")
    axis.set_ylabel("Mean bits")
    axis.legend()
    figure.tight_layout()
    figure.savefig(OUT / "bits_vs_area.pdf")
    figure.savefig(OUT / "bits_vs_area.png")
    plt.close(figure)
    figure, axis = plt.subplots(figsize=(7, 5))
    for policy, color in (("exact", "#0072B2"), ("pad-8x", "#E69F00"), ("field", "#009E73")):
        items = [row for row in part_b if row["policy"] == policy]
        if not items:
            continue
        by_size = {}
        for row in items:
            by_size.setdefault(int(row["size_px"]), []).append(float(row["bits"]))
        sizes = sorted(by_size)
        axis.plot(sizes, [float(np.mean(by_size[size])) for size in sizes], marker="o", color=color, label=policy)
    axis.set_xlabel("Text size, px")
    axis.set_ylabel("Mean bits")
    axis.legend()
    figure.tight_layout()
    figure.savefig(OUT / "bits_vs_size.pdf")
    figure.savefig(OUT / "bits_vs_size.png")
    plt.close(figure)


def write_reports(hours):
    headline = list(csv.DictReader((OUT / "part_a_headline.csv").open()))
    lines = ["# Random padding and larger text", "",
             "Numbers below are copied from the CSV files written by `run_experiment.py`.", ""]
    lines.append("| Policy | R | T | Bits | Font interval | Median area |")
    lines.append("|---|---:|---:|---:|---|---:|")
    for row in headline:
        lines.append(f"| {row['policy']} | {row['R']} | {row['T']} | {row['bits']} | {row['font_lo']} to {row['font_hi']} | {row['median_area']} |")
    lines += ["", f"Stage hours are in `stage_hours.txt`. Latest full-stage line: {hours}.",
              "Price per hour: UNKNOWN. `{cloud-vm}` is a c2-standard-8.",
              "12 pt at 300 DPI is 12 * 300 / 72 = 50 px. 42 px has no archived surname cell.",
              "The CourtListener audit was not part of this experiment."]
    (OUT / "SUMMARY.md").write_text("\n".join(lines) + "\n")
    (OUT / "README.md").write_text(
        "\n".join([
            "# results_randpad_large",
            "",
            "Run `python exp_randpad/run_experiment.py --stage gates`, then `--stage 0`, `--stage 1`, and `--stage 2`.",
            "Census file: 2010 Census surnames, public-domain US government work, SHA-256 checked by lib.",
            "Seed 20270228. U is uniform on the integers 0 through R. The attacker knows that distribution.",
            "Bits for a deterministic class are H(K). Random policies use the posterior entropy of the prior times the likelihood.",
            "A person is exposed when that posterior probability exceeds 0.5.",
            "Pointwise leak is -log2 of the feasible prior mass, averaged over the random draw.",
            "The k-class marks on the figure are read from results_kclass/full_summary.csv and were not refit.",
            "Square-grid rows use 2,000 prior-weighted names and pen positions from the study ranges (x 64-1023, y 64-959), scored with policies.square_grid and policies.class_attack.",
            "Top-10 for exact, padding, width-grid, and field is the prior-weighted mean from policies.class_attack.",
            "",
            "## Deviation from the pre-registered plan",
            "",
            "The original sample gate was a 95% percentile interval on each cell. It failed on Liberation Sans at 24 px. The exact bits were 0.7734087976274363 and the interval was 0.7811243555164724 to 0.8236388741297656. Those figures are copied from results_randpad_large/debug/DIAGNOSIS.md. The same note shows that the exact formula matched a direct count within 1e-9, and that five fresh seeds and one 20,000-target draw all covered the exact value. A 95% check on every cell fails by chance once many cells are checked. That failure was a chance miss.",
            "",
            f"The replacement was set after that failure and before this rerun's Stage 1 results were inspected. K is {stage1_check_count()}, the number of Stage 1 cells that run the sample check: {len(PILOT_FONTS)} pilot fonts times {len(BASE_SIZES)} base sizes. The interval is a Bonferroni interval at level {1 - 0.05 / stage1_check_count()}, using percentiles {100 * 0.025 / stage1_check_count()} and {100 * (1 - 0.025 / stage1_check_count())}, with 20,000 bootstrap resamples and 2,000 targets. Each checked cell also requires the direct width-by-pad count to match the exact formula within 1e-9. Each cell draws its sample from its own generator, seeded with (20270228, font index, size). The main experiment's other random draws are unchanged.",
            "",
            "No reported leakage number depends on this gate. The bits in the tables come from the exact formula.",
        ]) + "\n")


def manifest():
    import PIL
    files = []
    for path in sorted(OUT.rglob("*")):
        if path.is_file() and path.name != "manifest.json" and "cache" not in path.parts and "e1_cache" not in path.parts:
            digest = __import__("hashlib").sha256(path.read_bytes()).hexdigest()
            files.append({"path": str(path.relative_to(OUT)), "sha256": digest})
    (OUT / "manifest.json").write_text(json.dumps({
        "seed": SEED, "git_commit": os.popen("git rev-parse HEAD").read().strip(),
        "python": platform.python_version(), "pillow": PIL.__version__, "numpy": np.__version__,
        "platform": platform.platform(), "machine": "{cloud-vm} c2-standard-8",
        "price_per_hour_usd": "UNKNOWN", "files": files,
    }, indent=2))


def main():
    stage = sys.argv[sys.argv.index("--stage") + 1]
    OUT.mkdir(parents=True, exist_ok=True)
    stale = OUT / "GATE_FAILURE.md"
    if stale.exists() and stage in {"0", "1", "2"}:
        stale.unlink()
    e1, policies = load_libraries()
    if stage == "gates":
        run_a2()
        return
    data, prior, logp, h0 = population(e1)
    names = data["strings"]
    if stage == "0":
        stage0(e1, policies, names, prior, logp, h0)
        return
    started = time.perf_counter()
    k, level, percentiles = bonferroni_gate()
    print(f"K {k} Bonferroni level {level} percentiles {percentiles[0]} {percentiles[1]}", flush=True)
    (OUT / "sample_gate.json").write_text(json.dumps({
        "K": k, "level": level, "percentile_low": percentiles[0], "percentile_high": percentiles[1],
        "bootstrap_resamples": 20000, "targets": 2000,
        "fonts": list(PILOT_FONTS), "sizes": list(BASE_SIZES),
    }, indent=2))
    if stage == "1" and (OUT / "sample_gates.csv").exists():
        (OUT / "sample_gates.csv").unlink()
    fonts = PILOT_FONTS if stage == "1" else tuple(e1.FONTS)
    sizes = BASE_SIZES
    releases = (1, 3) if stage == "1" else RELEASES
    rows = []
    rng = np.random.default_rng(SEED)
    for font in fonts:
        for size in sizes:
            geom = geometry(e1, policies, names, font, size)
            span, tight, xl = geom["span"], geom["tight"], int(geom["xl"][0])
            once = part_a_cell(span, tight, prior, logp, h0, xl, 1)
            for policy, radius, _, result in once:
                copies = releases if policy in {"D", "R1", "R3-once"} else (1,)
                for count in copies:
                    record(rows, font, size, policy, radius, count, result)
                if policy == "R1" and radius == 64:
                    check_sample(span, prior, h0, result, font, size, fonts.index(font))
            for count in releases:
                if count == 1:
                    continue
                for policy, radius, _, result in part_a_cell(span, tight, prior, logp, h0, xl, count, only={"R2", "R3-fresh"}):
                    if policy not in {"R2", "R3-fresh"}:
                        continue
                    record(rows, font, size, policy, radius, count, result)
            print(font, size, "part A", flush=True)
    part_b = []
    large_fonts = PILOT_FONTS if stage == "1" else tuple(e1.FONTS)
    large_sizes = (32, 48) if stage == "1" else LARGE_SIZES
    offset_rows = []
    for font in large_fonts:
        for size in large_sizes:
            geom = geometry(e1, policies, names, font, size)
            span, tight, xl = geom["span"], geom["tight"], int(geom["xl"][0])
            record_b = lambda policy, radius, result: part_b.append({
                "font": font, "size_px": size, "policy": policy, "C": radius,
                "bits": result["bits"], "max_pointwise": result["max_pointwise"], "top10": result.get("top10", ""),
                "n_alone": result["n_alone"], "n_exposed": result["n_exposed"],
                "median_area": result["median_area"], "p90_area": result["p90_area"]})
            record_b("exact", 0, exact_row(policies, tight, prior, logp, h0))
            record_b("field", 0, field_row(policies, span, tight, prior))
            eight = bayes.padding(span, xl, tight, prior, logp, h0, 8 * size)
            record_b("pad-8x", 8 * size, with_top10(policies, prior, bayes.class_key(span, xl, 8 * size), eight))
            for width in PADDING_C:
                padded = bayes.padding(span, xl, tight, prior, logp, h0, width)
                record_b("padding", width, with_top10(policies, prior, bayes.class_key(span, xl, width), padded))
            for grid in GRIDS:
                padded = bayes.padding(span, xl, tight, prior, logp, h0, grid)
                record_b("width-grid", grid, with_top10(policies, prior, bayes.class_key(span, xl, grid), padded))
            for grid in GRIDS:
                record_b("square", grid, square_row(policies, geom, prior, grid, rng))
            if stage == "2" and size in OFFSET_SIZES:
                offset_rows.extend(offset_table(span, xl, prior, logp, h0, tight, font, size))
            print(font, size, "part B", flush=True)
    write_csv(OUT / "part_a.csv", rows)
    write_csv(OUT / "part_a_headline.csv", aggregate(rows, ["policy", "R", "T"]))
    write_csv(OUT / "part_b.csv", part_b)
    write_csv(OUT / "part_b_headline.csv", aggregate(part_b, ["policy", "C"]))
    write_csv(OUT / "comparisons.csv", comparisons(rows, part_b))
    write_csv(OUT / "equal_area.csv", equal_area(rows))
    if offset_rows:
        write_csv(OUT / "singletons.csv", offset_rows)
    hours = (time.perf_counter() - started) / 3600
    with (OUT / "stage_hours.txt").open("a") as handle:
        handle.write(f"stage {stage}\nhours {hours:.6f}\n")
    if stage == "1":
        scale = (6 / 2) * (3 / 3)
        large_scale = (6 / 2) * (4 / 2)
        projected = hours * max(scale, large_scale)
        (OUT / "projection.txt").write_text(f"pilot_hours {hours:.6f}\nprojected_full_hours {projected:.6f}\n")
        print(f"projected full hours {projected:.6f}", flush=True)
        return
    figures(rows, part_b)
    write_reports(f"stage 2 hours {hours:.6f}")
    manifest()
    print(f"stage 2 finished in {hours:.6f} h", flush=True)


if __name__ == "__main__":
    main()
