"""Science measurements for the review. Writes only under results_science/."""
from __future__ import annotations

import csv
import json
import math
import os
import platform
import socket
import subprocess
import sys
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "exp_kclass"))
import classes  # noqa: E402
import kclass_fixed  # noqa: E402

OUT = ROOT / "results_science"
C = 128
N_VECTORS = 400
N_DRAWS = 10000
VECTOR_SEED = classes.SEED  # repeated-release generator in exp_kclass/run_experiment.py
DRAW_SEED = 20261128  # new: only the single-draw percentile resample
TAU = 0.01
CAP = math.log2(1.0 / TAU)


def refuse(path: Path) -> None:
    if path.exists():
        raise SystemExit(f"refusing to overwrite {path}")


def write_csv(path: Path, rows: list[dict]) -> None:
    refuse(path)
    keys = []
    for row in rows:
        for key in row:
            if key not in keys:
                keys.append(key)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def entropy_of(prior: np.ndarray, key: np.ndarray) -> tuple[float, float]:
    part = kclass_fixed.partition(prior, key)
    return part["entropy"], part["max_pointwise"]


def padding_keys(right: np.ndarray, xl: int) -> np.ndarray:
    shifts = np.arange(C, dtype=np.int64)
    base = np.int64(xl) - right.astype(np.int64)
    return (-((base[None, :] - shifts[:, None]) // C)).astype(np.int64)


def pack(rows: np.ndarray, base: int) -> np.ndarray:
    packed = rows[0].astype(np.int64)
    for row in rows[1:]:
        packed = packed * base + row
    return packed


def one_cell(cell: dict, vectors: np.ndarray) -> dict:
    right, xl = classes.spans_from_bbox(cell["bbox"])
    span = cell["span"]
    if not np.array_equal(right - np.int64(xl), span):
        raise SystemExit(f"span mismatch for {cell['font']} {cell['size']}")
    check = classes.fixed_key(right, xl, C, 3)
    keys = padding_keys(right, xl)
    if not np.array_equal(keys[3], check):
        raise SystemExit(f"padding key mismatch for {cell['font']} {cell['size']}")
    prior = cell["prior"]
    one = np.empty(C, dtype=np.float64)
    one_max = np.empty(C, dtype=np.float64)
    same = np.empty(C, dtype=np.float64)
    base = int(keys.max()) + 2
    for shift in range(C):
        bits, worst = entropy_of(prior, keys[shift])
        one[shift] = bits
        one_max[shift] = worst
        five = np.vstack([keys[shift]] * 5)
        same[shift], _ = entropy_of(prior, pack(five, base))
    five_bits = np.empty(N_VECTORS, dtype=np.float64)
    five_worst = np.empty(N_VECTORS, dtype=np.float64)
    for i, offsets in enumerate(vectors):
        chosen = keys[np.asarray(offsets, dtype=np.int64)]
        five_bits[i], five_worst[i] = entropy_of(prior, pack(chosen, base))
    # Corrected K-MASS. A uniform shift must be measured, not assumed.
    km_keys = []
    identical = 0
    base_key = kclass_fixed.corrected_classes(span, prior, TAU, True)
    for shift in range(C):
        shifted = kclass_fixed.corrected_classes(span + np.int64(shift), prior, TAU, True)
        km_keys.append(shifted)
        identical += int(np.array_equal(base_key, shifted))
    km_one = kclass_fixed.score_key(cell, base_key, "right-edge")
    km_same_bits, km_same_worst = entropy_of(prior, np.vstack([base_key] * 5)[0] * 0 + base_key)
    # five identical labels are a bijection of one label; measure the packed form too
    km_same_packed, km_same_worst = entropy_of(prior, pack(np.vstack([base_key] * 5), int(base_key.max()) + 2))
    km_new = np.empty(N_VECTORS, dtype=np.float64)
    km_new_worst = np.empty(N_VECTORS, dtype=np.float64)
    km_base_pack = int(max(item.max() for item in km_keys)) + 2
    for i, offsets in enumerate(vectors):
        chosen = np.vstack([km_keys[int(d)] for d in offsets])
        km_new[i], km_new_worst[i] = entropy_of(prior, pack(chosen, km_base_pack))
    return {
        "font": cell["font"],
        "size": int(cell["size"]),
        "one_mean": float(one.mean()),
        "one_max_pointwise": float(one_max.max()),
        "same_mean": float(same.mean()),
        "same_max_abs": float(np.max(np.abs(same - one))),
        "five": five_bits,
        "five_worst": five_worst,
        "km_identical_shifts": identical,
        "km_one": km_one["avg_bits_box"],
        "km_one_worst": km_one["max_pointwise_bits"],
        "km_same": km_same_packed,
        "km_same_check": km_same_bits,
        "km_new": km_new,
        "km_new_worst": km_new_worst,
    }


def mean_of(rows: list[dict], key: str) -> float:
    return float(np.mean([row[key] for row in rows]))


def area_rows(cells: list[dict]) -> list[dict]:
    rows = []
    specs = [
        ("width-only", lambda cell: cell["span"]),
        ("K-NAMES k=10", lambda cell: kclass_fixed.corrected_classes(cell["span"], cell["prior"], 10, False)),
        ("K-MASS tau=0.01", lambda cell: kclass_fixed.corrected_classes(cell["span"], cell["prior"], TAU, True)),
        ("K-MASS tau=0.001", lambda cell: kclass_fixed.corrected_classes(cell["span"], cell["prior"], 0.001, True)),
        ("field", lambda cell: np.zeros(len(cell["span"]), dtype=np.int64)),
    ]
    collected: dict[tuple[str, str], list[float]] = {}
    for cell in cells:
        for policy, make in specs:
            scored = kclass_fixed.score_key(cell, make(cell), "right-edge")
            published = kclass_fixed.box_key_from_class(cell["span"], make(cell)).astype(np.float64)
            line = published * float(cell["line_height"]) / cell["tight_area"]
            ink = published / cell["tight_width"]
            full = published / cell["span"].astype(np.float64)
            values = {
                "tight_4edge_line_height_median": float(np.median(line)),
                "tight_4edge_ink_height_median": float(np.median(ink)),
                "tight_4edge_line_height_mean": float(np.mean(line)),
                "full_line_median": float(np.median(full)),
                "full_line_mean": float(np.mean(full)),
            }
            # The score_key tight ratio is the line-height median. Keep it as a cross-check.
            values["score_key_tight_median"] = scored["area_ratio_tight_4edge"]
            values["score_key_full_line_median"] = scored["area_ratio_full_line"]
            for definition, value in values.items():
                rows.append({
                    "font": cell["font"],
                    "size_px": cell["size"],
                    "policy": policy,
                    "definition": definition,
                    "aggregate": "cell",
                    "value": f"{value:.10f}",
                })
                collected.setdefault((policy, definition), []).append(value)
    for (policy, definition), values in collected.items():
        rows.append({
            "font": "ALL",
            "size_px": "all",
            "policy": policy,
            "definition": definition,
            "aggregate": "unweighted_mean_of_18_cells",
            "value": f"{float(np.mean(values)):.10f}",
        })
    return rows


def singleton_report() -> str:
    path = ROOT / "results_kclass" / "c128_singleton_names.json"
    out = OUT / "singleton_check.md"
    refuse(out)
    if not path.is_file():
        text = "results_kclass/c128_singleton_names.json is missing.\n"
        out.write_text(text)
        return "MISSING"
    data = json.loads(path.read_text())
    names = data.get("distinct_names", [])
    listed = ", ".join(names)
    expected = ["Gomezhernandez", "Ii", "Ji"]
    match = names == expected
    text = "\n".join([
        "Source: results_kclass/c128_singleton_names.json (read only).",
        f"Distinct spellings in the file, in order: {listed}.",
        "The manuscript names the list-anchor Liberation Sans 18.60-bit singleton as Gomezhernandez.",
        "The manuscript names the all-offset 25 rows as Gomezhernandez, Ii and Ji.",
        f"Character-for-character match, including capitalisation: {'yes' if match else 'no'}.",
        "",
    ])
    out.write_text(text)
    return "PASS" if match else "FAIL"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    strings, prior, rank, cells = kclass_fixed.load_geometry()
    if len(cells) != 18 or len(strings) != 50000:
        raise SystemExit(f"unexpected geometry: {len(cells)} cells, {len(strings)} names")
    rng = np.random.default_rng(VECTOR_SEED)
    vectors = rng.integers(0, C, size=(18, N_VECTORS, 5), dtype=np.int64)
    from concurrent.futures import ProcessPoolExecutor

    workers = os.cpu_count() or 1
    with ProcessPoolExecutor(max_workers=workers) as pool:
        measured = list(pool.map(one_cell, cells, list(vectors)))
    order = {(cell["font"], int(cell["size"])): i for i, cell in enumerate(cells)}
    measured.sort(key=lambda row: order[(row["font"], row["size"])])

    one_release = mean_of(measured, "one_mean")
    if abs(one_release - 0.305) > 0.01:
        print(f"STOP: one-release all-offset mean is {one_release:.6f}, not within 0.01 of 0.305")
        # Still write the diagnostic rows so the miss can be inspected, then stop after run 1.
        stop_after_run1 = True
    else:
        stop_after_run1 = False

    run1_cells = []
    run1_vectors = []
    five_matrix = np.vstack([row["five"] for row in measured])
    for index, row in enumerate(measured):
        run1_cells.append({
            "font": row["font"],
            "size_px": row["size"],
            "one_release_all_offset_mean_bits": f"{row['one_mean']:.10f}",
            "five_release_mean_bits": f"{float(row['five'].mean()):.10f}",
            "five_release_min_bits": f"{float(row['five'].min()):.10f}",
            "five_release_max_bits": f"{float(row['five'].max()):.10f}",
            "same_anchor_mean_bits": f"{row['same_mean']:.10f}",
            "same_anchor_max_abs_diff": f"{row['same_max_abs']:.10e}",
        })
        for vector_id, offsets in enumerate(vectors[order[(row["font"], row["size"])]]):
            run1_vectors.append({
                "font": row["font"],
                "size_px": row["size"],
                "vector_id": vector_id,
                "d1": int(offsets[0]),
                "d2": int(offsets[1]),
                "d3": int(offsets[2]),
                "d4": int(offsets[3]),
                "d5": int(offsets[4]),
                "bits": f"{row['five'][vector_id]:.10f}",
            })
    five_expectation = float(five_matrix.mean())
    draw_rng = np.random.default_rng(DRAW_SEED)
    picks = draw_rng.integers(0, N_VECTORS, size=(N_DRAWS, 18))
    single = five_matrix[np.arange(18)[None, :], picks].mean(axis=1)
    lo, hi = np.percentile(single, [2.5, 97.5])
    run1_cells.append({
        "font": "ALL",
        "size_px": "all",
        "one_release_all_offset_mean_bits": f"{one_release:.10f}",
        "five_release_mean_bits": f"{five_expectation:.10f}",
        "five_release_min_bits": f"{float(five_matrix.min()):.10f}",
        "five_release_max_bits": f"{float(five_matrix.max()):.10f}",
        "same_anchor_mean_bits": f"{mean_of(measured, 'same_mean'):.10f}",
        "same_anchor_max_abs_diff": f"{max(row['same_max_abs'] for row in measured):.10e}",
        "single_draw_p2.5": f"{float(lo):.10f}",
        "single_draw_p97.5": f"{float(hi):.10f}",
    })
    write_csv(OUT / "run1_padding_five_release.csv", run1_cells)
    write_csv(OUT / "run1_vectors.csv", run1_vectors)
    if stop_after_run1:
        raise SystemExit(2)

    run2 = []
    for row in measured:
        designs = {
            "one_release": (row["km_one"], row["km_one_worst"]),
            "five_same_anchor": (row["km_same"], row["km_one_worst"]),
            "five_new_offset": (float(row["km_new"].mean()), float(row["km_new_worst"].max())),
        }
        for design, (bits, worst) in designs.items():
            run2.append({
                "font": row["font"],
                "size_px": row["size"],
                "policy": "K-MASS",
                "param": TAU,
                "design": design,
                "bits": f"{bits:.10f}",
                "worst_name_bits": f"{worst:.10f}",
                "identical_shifts": row["km_identical_shifts"],
            })
        run2.append({
            "font": row["font"],
            "size_px": row["size"],
            "policy": "padding",
            "param": C,
            "design": "one_release",
            "bits": f"{row['one_mean']:.10f}",
            "worst_name_bits": f"{row['one_max_pointwise']:.10f}",
            "identical_shifts": "",
        })
        run2.append({
            "font": row["font"],
            "size_px": row["size"],
            "policy": "padding",
            "param": C,
            "design": "five_same_anchor",
            "bits": f"{row['same_mean']:.10f}",
            "worst_name_bits": f"{row['one_max_pointwise']:.10f}",
            "identical_shifts": "",
        })
        run2.append({
            "font": row["font"],
            "size_px": row["size"],
            "policy": "padding",
            "param": C,
            "design": "five_new_offset",
            "bits": f"{float(row['five'].mean()):.10f}",
            "worst_name_bits": f"{float(row['five_worst'].max()):.10f}",
            "identical_shifts": "",
        })
    km_one = mean_of(measured, "km_one")
    km_same = mean_of(measured, "km_same")
    km_new = float(np.mean([row["km_new"].mean() for row in measured]))
    km_worst = max(float(row["km_new_worst"].max()) for row in measured)
    km_worst_cell = max(float(row["km_new"].mean()) for row in measured)
    pad_same = mean_of(measured, "same_mean")
    pad_worst_new = max(float(row["five_worst"].max()) for row in measured)
    for policy, design, bits, worst in (
        ("K-MASS", "one_release", km_one, max(row["km_one_worst"] for row in measured)),
        ("K-MASS", "five_same_anchor", km_same, max(row["km_one_worst"] for row in measured)),
        ("K-MASS", "five_new_offset", km_new, km_worst),
        ("padding", "one_release", one_release, max(row["one_max_pointwise"] for row in measured)),
        ("padding", "five_same_anchor", pad_same, max(row["one_max_pointwise"] for row in measured)),
        ("padding", "five_new_offset", five_expectation, pad_worst_new),
    ):
        run2.append({
            "font": "ALL",
            "size_px": "all",
            "policy": policy,
            "param": TAU if policy == "K-MASS" else C,
            "design": design,
            "bits": f"{bits:.10f}",
            "worst_name_bits": f"{worst:.10f}",
            "worst_cell_mean_bits": f"{km_worst_cell if policy == 'K-MASS' and design == 'five_new_offset' else '':}",
            "identical_shifts": "",
        })
    write_csv(OUT / "run2_kmass_padding_repeats.csv", run2)
    write_csv(OUT / "run4_area_ratios.csv", area_rows(cells))
    singleton = singleton_report()

    archived = ""
    repeated = ROOT / "results_kclass" / "repeated.csv"
    if repeated.is_file():
        with repeated.open(newline="") as handle:
            for record in csv.DictReader(handle):
                if record.get("policy") == "F" and record.get("param") in {"128", "128.0"} and record.get("T") == "5":
                    archived = record.get("mean_pointwise", "")
                    break
    meta = {
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "machine": "Mac",
        "n_workers": workers,
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "one_release": one_release,
        "five_expectation": five_expectation,
        "interval": [float(lo), float(hi)],
        "km_one": km_one,
        "km_same": km_same,
        "km_new": km_new,
        "km_worst_name_new": km_worst,
        "km_worst_cell_new": km_worst_cell,
        "pad_same": pad_same,
        "pad_worst_new": pad_worst_new,
        "km_identical_min": min(row["km_identical_shifts"] for row in measured),
        "same_anchor_max_abs": max(row["same_max_abs"] for row in measured),
        "km_same_vs_one_max_abs": max(abs(row["km_same"] - row["km_one"]) for row in measured),
        "padding_run2_vs_run1_max_abs": 0.0,
        "vector_seed": VECTOR_SEED,
        "draw_seed": DRAW_SEED,
        "n_vectors": N_VECTORS,
        "n_draws": N_DRAWS,
        "replacement": "each of the five offsets is drawn independently and uniformly from 0..127, repeats allowed",
        "archived_repeated_T5_field": archived,
        "singleton": singleton,
        "cap": CAP,
        "fonts": [(cell["font"], int(cell["size"])) for cell in cells],
    }
    refuse(OUT / "run_meta.json")
    (OUT / "run_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps({k: meta[k] for k in ("one_release", "five_expectation", "interval", "km_one", "km_same", "km_new", "km_worst_name_new", "singleton")}))


if __name__ == "__main__":
    main()
