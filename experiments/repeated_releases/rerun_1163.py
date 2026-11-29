"""Rerun the five-release padding figure. Writes only under results_science_rerun/."""
from __future__ import annotations

import csv
import json
import os
import platform
import socket
import sys
import time
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results_science_rerun"
os.environ["E1_OUTPUT"] = str(OUT / "e1_cache")
os.environ["E1_CENSUS"] = str(ROOT / "research/bland_compare/inputs/Names_2010Census.csv")

import numpy as np

sys.path.insert(0, str(ROOT / "exp_kclass"))
import classes  # noqa: E402
import kclass_fixed  # noqa: E402

C = 128
N = 10000
N_A = 400
N_DRAW = 10000
N_KM = 400
OLD_SEED = classes.SEED
NEW_SEED = 20261129
OLD_MEAN = 1.1629968378549784
SAMPLE_MEAN = 1.1619543385038549
ONE_RELEASE_TARGET = 0.30491209172523726
PREFIXES = (400, 1000, 2000, 5000, 10000)


def refuse(path: Path) -> None:
    if path.exists():
        raise SystemExit(f"refusing to overwrite {path}")


def write_csv(path: Path, rows: list[dict]) -> None:
    refuse(path)
    keys: list[str] = []
    for row in rows:
        for key in row:
            if key not in keys:
                keys.append(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def raqm_gate() -> dict:
    import PIL
    from PIL import ImageFont, features

    if PIL.__version__ != "12.3.0" or not features.check("raqm"):
        raise SystemExit(
            f"RAQM gate failed: Pillow {PIL.__version__}, raqm={features.check('raqm')}"
        )
    font = ROOT / "fonts" / "LiberationSans-Regular.ttf"
    if not font.is_file():
        raise SystemExit(f"RAQM gate failed: probe font missing at {font}")
    face = ImageFont.truetype(str(font), 16, layout_engine=ImageFont.Layout.RAQM)
    box = face.getbbox("Smith", anchor="ls")
    if len(box) != 4:
        raise SystemExit(f"RAQM gate failed: getbbox returned {box}")
    return {
        "python": sys.version.split()[0],
        "pillow": PIL.__version__,
        "raqm": features.version("raqm"),
        "harfbuzz": features.version("harfbuzz"),
        "fribidi": features.version("fribidi"),
        "freetype2": features.version("freetype2"),
        "probe_bbox": list(box),
    }


def padding_keys(bbox: np.ndarray) -> tuple[np.ndarray, int]:
    right, xl = classes.spans_from_bbox(bbox)
    shifts = np.arange(C, dtype=np.int64)
    base = np.int64(xl) - right.astype(np.int64)
    keys = (-((base[None, :] - shifts[:, None]) // C)).astype(np.int16)
    check = classes.fixed_key(right, xl, C, 3)
    if not np.array_equal(keys[3], check):
        raise SystemExit("padding key mismatch")
    return keys, int(keys.max()) + 1


def score_vectors(keys: np.ndarray, vecs: np.ndarray, prior: np.ndarray, radix: int) -> np.ndarray:
    bits = np.empty(len(vecs), dtype=np.float64)
    limit = radix ** 5
    for start in range(0, len(vecs), 250):
        batch = np.asarray(vecs[start:start + 250], dtype=np.int64)
        chosen = keys[batch]
        packed = chosen[:, 0].astype(np.int32)
        for column in range(1, 5):
            packed = packed * radix + chosen[:, column]
        for row_index, row in enumerate(packed):
            mass = np.bincount(row, weights=prior, minlength=limit)
            mass = mass[mass > 0]
            bits[start + row_index] = float(-np.dot(mass, np.log2(mass)))
    return bits


def one_release(keys: np.ndarray, prior: np.ndarray, radix: int) -> tuple[float, float, float]:
    offsets = np.arange(C, dtype=np.int64).reshape(C, 1)
    repeated = np.repeat(offsets, 5, axis=1)
    same = score_vectors(keys, repeated, prior, radix)
    direct = np.empty(C, dtype=np.float64)
    for shift in range(C):
        mass = np.bincount(keys[shift].astype(np.int32), weights=prior)
        mass = mass[mass > 0]
        direct[shift] = float(-np.dot(mass, np.log2(mass)))
    if float(np.max(np.abs(same - direct))) > 1e-9:
        raise SystemExit("same-anchor five-release disagreed with one release")
    return float(direct.mean()), float(same.mean()), float(np.max(np.abs(same - direct)))


def child_rng(index: int):
    sequence = np.random.SeedSequence(NEW_SEED)
    return np.random.default_rng(sequence.spawn(64)[index])


def draw_wr(index: int, count: int) -> np.ndarray:
    return child_rng(index).integers(0, C, size=(count, 5), dtype=np.int64)


def draw_wor(index: int, count: int) -> np.ndarray:
    noise = child_rng(index).random((count, C))
    picked = np.argpartition(noise, 5, axis=1)[:, :5]
    picked.sort(axis=1)
    return picked.astype(np.int64)


def work(job):
    cell, cell_index, step_a = job
    keys, radix = padding_keys(cell["bbox"])
    prior = cell["prior"]
    one_mean, same_mean, same_gap = one_release(keys, prior, radix)
    step_bits = score_vectors(keys, step_a, prior, radix)
    wr = draw_wr(cell_index, N)
    wor = draw_wor(18 + cell_index, N)
    # Confirm the packed bincount against the class partition on one vector.
    probe = step_a[0]
    chosen = keys[probe]
    packed = chosen[0].astype(np.int64)
    for column in chosen[1:]:
        packed = packed * radix + column
    reference = kclass_fixed.partition(prior, packed)["entropy"]
    if abs(float(step_bits[0]) - reference) > 1e-9:
        raise SystemExit(f"bincount mismatch in {cell['font']} {cell['size']}")
    return {
        "font": cell["font"],
        "size": int(cell["size"]),
        "one": one_mean,
        "same": same_mean,
        "same_gap": same_gap,
        "step_a": step_bits,
        "wr": score_vectors(keys, wr, prior, radix),
        "wor": score_vectors(keys, wor, prior, radix),
    }


def mc_se(samples: np.ndarray) -> float:
    variance = samples.var(axis=1, ddof=1)
    return float(np.sqrt((variance / samples.shape[1]).sum()) / samples.shape[0])


def single_draw_interval(samples: np.ndarray, seed_index: int) -> tuple[float, float]:
    picks = child_rng(seed_index).integers(0, samples.shape[1], size=(N_DRAW, samples.shape[0]))
    means = samples[np.arange(samples.shape[0])[None, :], picks].mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return float(low), float(high)


def font_interval(cell_means: np.ndarray, seed_index: int) -> dict:
    font_means = cell_means.reshape(6, 3).mean(axis=1)
    draws = child_rng(seed_index).integers(0, 6, size=(N_DRAW, 6))
    boot = font_means[draws].mean(axis=1)
    low, high = np.percentile(boot, [2.5, 97.5])
    distinct = int(len(np.unique(np.sort(draws, axis=1), axis=0)))
    return {
        "lo": float(low),
        "hi": float(high),
        "distinct_in_draws": distinct,
        "distinct_possible": 462,
        "font_means": [float(value) for value in font_means],
        "font_min": float(font_means.min()),
        "font_max": float(font_means.max()),
    }


def topk(prior: np.ndarray, key: np.ndarray, k: int) -> float:
    order = np.argsort(key, kind="mergesort")
    ordered = key[order]
    change = np.flatnonzero(np.r_[True, ordered[1:] != ordered[:-1], True])
    included = np.zeros(len(prior), dtype=np.float64)
    for start, stop in zip(change[:-1], change[1:]):
        members = order[start:stop]
        weights = prior[members]
        rank = np.argsort(-weights, kind="mergesort")
        members = members[rank]
        weights = weights[rank]
        remaining = k
        cursor = 0
        while cursor < len(weights) and remaining > 0:
            nxt = cursor + 1
            while nxt < len(weights) and weights[nxt] == weights[cursor]:
                nxt += 1
            width = nxt - cursor
            take = min(remaining, width)
            included[members[cursor:nxt]] = take / width
            remaining -= take
            cursor = nxt
    return float(np.dot(prior, included))


def box_stats(cell: dict, key: np.ndarray, right_edge: bool = True) -> dict:
    observed = kclass_fixed.box_key_from_class(cell["span"], key) if right_edge else key
    part = kclass_fixed.partition(cell["prior"], observed)
    return {
        "top1": topk(cell["prior"], observed, 1),
        "top10": topk(cell["prior"], observed, 10),
        "bits": part["entropy"],
        "singletons": part["n_singletons"],
        "worst": part["max_pointwise"],
    }


def median(values: np.ndarray) -> float:
    return float(np.median(values))


def ratio_block(name: str, words: str, per_cell: list[np.ndarray]) -> dict:
    cell_medians = np.array([median(values) for values in per_cell])
    pooled = np.concatenate(per_cell)
    return {
        "ratio_id": name,
        "definition": words,
        "mean_of_cell_medians": f"{float(cell_medians.mean()):.10f}",
        "pooled_median": f"{float(np.median(pooled)):.10f}",
        "min_cell_median": f"{float(cell_medians.min()):.10f}",
        "cell_medians": cell_medians,
    }


def main() -> None:
    started = time.perf_counter()
    if OUT.exists():
        raise SystemExit(f"refusing to overwrite {OUT}")
    import hashlib
    digest = hashlib.sha256((ROOT / "results_kclass" / "cache" / "geom.npz").read_bytes()).hexdigest()
    if not digest.startswith("bc64f3c4"):
        raise SystemExit(f"geom.npz hash {digest}")
    versions = raqm_gate()
    strings, prior, rank, cells = kclass_fixed.load_geometry()
    if len(cells) != 18 or len(strings) != 50000:
        raise SystemExit(f"unexpected geometry: {len(cells)} cells, {len(strings)} names")
    step_a = np.random.default_rng(OLD_SEED).integers(0, C, size=(18, N_A, 5), dtype=np.int64)
    from concurrent.futures import ProcessPoolExecutor

    workers = os.cpu_count() or 1
    jobs = [(cell, index, step_a[index]) for index, cell in enumerate(cells)]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        measured = list(pool.map(work, jobs))
    order = {(cell["font"], int(cell["size"])): index for index, cell in enumerate(cells)}
    measured.sort(key=lambda row: order[(row["font"], row["size"])])
    step_mean = float(np.mean([row["step_a"].mean() for row in measured]))
    if abs(step_mean - OLD_MEAN) > 1e-5:
        print(f"STOP step A: got {step_mean:.12f}, previous run {OLD_MEAN:.12f}")
        raise SystemExit(2)
    one = float(np.mean([row["one"] for row in measured]))
    same = float(np.mean([row["same"] for row in measured]))
    wr = np.vstack([row["wr"] for row in measured])
    wor = np.vstack([row["wor"] for row in measured])
    schemes = {"WR": wr, "WOR": wor}
    intervals = {}
    fonts = {}
    for name, samples in schemes.items():
        seed_index = 36 if name == "WR" else 37
        font_index = 38 if name == "WR" else 39
        intervals[name] = single_draw_interval(samples, seed_index)
        fonts[name] = font_interval(samples.mean(axis=1), font_index)
    cell_rows = []
    summary_rows = []
    convergence = []
    for name, samples in schemes.items():
        for index, row in enumerate(measured):
            values = samples[index]
            cell_rows.append({
                "scheme": name,
                "font": row["font"],
                "size_px": row["size"],
                "N": N,
                "mean": f"{float(values.mean()):.10f}",
                "sd": f"{float(values.std(ddof=1)):.10f}",
                "min": f"{float(values.min()):.10f}",
                "max": f"{float(values.max()):.10f}",
            })
        low, high = intervals[name]
        font = fonts[name]
        summary_rows.append({
            "scheme": name,
            "N": N,
            "mean": f"{float(samples.mean()):.10f}",
            "se": f"{mc_se(samples):.10e}",
            "single_draw_lo": f"{low:.10f}",
            "single_draw_hi": f"{high:.10f}",
            "fontboot_lo": f"{font['lo']:.10f}",
            "fontboot_hi": f"{font['hi']:.10f}",
            "n_distinct_font_resamples": font["distinct_in_draws"],
            "n_font_resamples_possible": font["distinct_possible"],
            "font_mean_min": f"{font['font_min']:.10f}",
            "font_mean_max": f"{font['font_max']:.10f}",
        })
        for prefix in PREFIXES:
            part = samples[:, :prefix]
            convergence.append({
                "scheme": name,
                "N": prefix,
                "mean": f"{float(part.mean()):.10f}",
                "se": f"{mc_se(part):.10e}",
            })
    # K-MASS. A uniform shift is checked on every cell at the ends and the middle.
    km_rows = []
    km_bits = []
    km_worst = []
    km_match = []
    for index, cell in enumerate(cells):
        base = kclass_fixed.corrected_classes(cell["span"], cell["prior"], 0.01, True)
        matches = 0
        checked = 0
        for shift in (0, 1, 64, 127):
            shifted = kclass_fixed.corrected_classes(cell["span"] + shift, cell["prior"], 0.01, True)
            matches += int(np.array_equal(base, shifted))
            checked += 1
        vectors = draw_wr(40 + index, N_KM)
        # The published edge partition is the class partition when every shift shares it.
        scored = kclass_fixed.score_key(cell, base, "right-edge")
        if matches == checked:
            new_bits = np.full(N_KM, scored["avg_bits_box"])
            new_worst = np.full(N_KM, scored["max_pointwise_bits"])
        else:
            new_bits = np.empty(N_KM)
            new_worst = np.empty(N_KM)
            for vector_index, offsets in enumerate(vectors):
                pieces = [
                    kclass_fixed.corrected_classes(cell["span"] + int(offset), cell["prior"], 0.01, True)
                    for offset in offsets
                ]
                packed = pieces[0].astype(np.int64)
                radix = int(max(piece.max() for piece in pieces)) + 2
                for piece in pieces[1:]:
                    packed = packed * radix + piece
                part = kclass_fixed.partition(cell["prior"], packed)
                new_bits[vector_index] = part["entropy"]
                new_worst[vector_index] = part["max_pointwise"]
        km_rows.append({
            "font": cell["font"],
            "size_px": cell["size"],
            "N": N_KM,
            "shifts_checked": checked,
            "shifts_identical": matches,
            "one_release_bits": f"{scored['avg_bits_box']:.10f}",
            "five_release_mean_bits": f"{float(new_bits.mean()):.10f}",
            "worst_name_bits": f"{float(new_worst.max()):.10f}",
        })
        km_bits.append(float(new_bits.mean()))
        km_worst.append(float(new_worst.max()))
        km_match.append(matches == checked)
    km_rows.append({
        "font": "ALL",
        "size_px": "all",
        "N": N_KM,
        "shifts_checked": 4,
        "shifts_identical": int(all(km_match)),
        "one_release_bits": f"{float(np.mean([float(row['one_release_bits']) for row in km_rows])):.10f}",
        "five_release_mean_bits": f"{float(np.mean(km_bits)):.10f}",
        "worst_name_bits": f"{float(np.max(km_worst)):.10f}",
    })
    policies = []
    for cell in cells:
        span_key = cell["span"]
        policies.append({
            "no box": box_stats(cell, np.zeros(len(span_key), dtype=np.int64)),
            "width-only exact": box_stats(cell, span_key),
            "K-NAMES k=10": box_stats(cell, kclass_fixed.corrected_classes(span_key, cell["prior"], 10, False)),
            "K-MASS tau=0.01": box_stats(cell, kclass_fixed.corrected_classes(span_key, cell["prior"], 0.01, True)),
            "K-MASS tau=0.001": box_stats(cell, kclass_fixed.corrected_classes(span_key, cell["prior"], 0.001, True)),
            "four-edge exact": box_stats(cell, kclass_fixed.four_edge_key(cell), right_edge=False),
        })
    policy_names = list(policies[0])
    top_rows = []
    top_cells = []
    for name in policy_names:
        block = [item[name] for item in policies]
        top_rows.append({
            "policy": name,
            "top1": f"{float(np.mean([item['top1'] for item in block])):.10f}",
            "top10": f"{float(np.mean([item['top10'] for item in block])):.10f}",
            "bits": f"{float(np.mean([item['bits'] for item in block])):.10f}",
            "singletons": f"{float(np.mean([item['singletons'] for item in block])):.10f}",
            "singleton_sum": int(sum(item["singletons"] for item in block)),
            "worst_name_bits_mean": f"{float(np.mean([item['worst'] for item in block])):.10f}",
            "worst_name_bits_max": f"{float(np.max([item['worst'] for item in block])):.10f}",
        })
        for cell, item in zip(cells, block):
            top_cells.append({
                "policy": name,
                "font": cell["font"],
                "size_px": cell["size"],
                "top1": f"{item['top1']:.10f}",
                "top10": f"{item['top10']:.10f}",
                "bits": f"{item['bits']:.10f}",
                "singletons": item["singletons"],
                "worst_name_bits": f"{item['worst']:.10f}",
            })
    blob = np.load(ROOT / "results_kclass" / "cache" / "geom.npz", allow_pickle=False)
    ratio_values = {key: [] for key in ("R1", "R2", "R3", "R3pad", "R4", "R4raw", "R5", "R6", "R6nopad", "R6heightpad", "R6ink", "R7tight", "R7full")}
    for index, cell in enumerate(cells):
        bbox = cell["bbox"].astype(np.int64)
        ink_h = (bbox[:, 3] - bbox[:, 1]).astype(np.float64)
        ink_w = (bbox[:, 2] - bbox[:, 0]).astype(np.float64)
        raw_line = float(bbox[:, 3].max() - bbox[:, 1].min())
        face_line = float(blob["ascent"][index] + blob["descent"][index])
        span = cell["span"].astype(np.float64)
        tight_w = cell["tight_width"]
        tight_a = cell["tight_area"]
        line = float(cell["line_height"])
        raw_area = ink_w * ink_h
        km_key = kclass_fixed.corrected_classes(cell["span"], cell["prior"], 0.01, True)
        km_width = kclass_fixed.box_key_from_class(cell["span"], km_key).astype(np.float64)
        field = np.full(len(span), span.max())
        ratio_values["R1"].append(raw_line / ink_h)
        ratio_values["R2"].append((raw_line + 2) / ink_h)
        ratio_values["R3"].append(face_line / ink_h)
        ratio_values["R3pad"].append((face_line + 2) / ink_h)
        ratio_values["R4"].append(span / tight_w)
        ratio_values["R4raw"].append(span / ink_w)
        ratio_values["R5"].append(km_width / tight_w)
        ratio_values["R6"].append(span * line / tight_a)
        ratio_values["R6nopad"].append(span * raw_line / raw_area)
        ratio_values["R6heightpad"].append(span * (raw_line + 2) / raw_area)
        ratio_values["R6ink"].append(span / tight_w)
        ratio_values["R7tight"].append(field * line / tight_a)
        ratio_values["R7full"].append(field / span)
    words = {
        "R1": "List-wide raw ink line (lowest ink bottom minus highest ink top, no pad) / per-name raw ink height",
        "R2": "That list-wide line plus 2 px / per-name raw ink height",
        "R3": "Font ascent plus descent, no pad / per-name raw ink height",
        "R3pad": "Font ascent plus descent plus 2 px / per-name raw ink height",
        "R4": "Width-only published span / tight ink width. The span and the tight width both use the code's 1 px pad",
        "R4raw": "Width-only published span / raw ink width, with no pad on the denominator",
        "R5": "K-MASS tau=0.01 class widest span / tight ink width, with the code's 1 px pad",
        "R6": "Width-only span times the code line height / tight four-edge area. This is kclass_fixed score_key",
        "R6nopad": "Width-only span times the raw list line / raw ink area, no pad",
        "R6heightpad": "Width-only span times (raw list line + 2) / raw ink area",
        "R6ink": "Width-only span / tight ink width. Ink height cancels, so this is the ink-height area ratio",
        "R7tight": "Field width (widest span) times the code line height / tight four-edge area",
        "R7full": "Field width / exact span. Both boxes use the line height, so the height cancels",
    }
    ratio_rows = []
    ratio_cells = []
    for key, values in ratio_values.items():
        block = ratio_block(key, words[key], values)
        ratio_rows.append({item: block[item] for item in ("ratio_id", "definition", "mean_of_cell_medians", "pooled_median", "min_cell_median")})
        for cell, value in zip(cells, block["cell_medians"]):
            ratio_cells.append({
                "ratio_id": key,
                "font": cell["font"],
                "size_px": cell["size"],
                "median": f"{float(value):.10f}",
            })
    OUT.mkdir(parents=True, exist_ok=True)
    write_csv(OUT / "rerun_five_release_cells.csv", cell_rows)
    write_csv(OUT / "rerun_five_release_summary.csv", summary_rows)
    write_csv(OUT / "rerun_convergence.csv", convergence)
    write_csv(OUT / "rerun_kmass_new_offset.csv", km_rows)
    write_csv(OUT / "rerun_class_top1_top10.csv", top_rows)
    write_csv(OUT / "rerun_class_top1_top10_cells.csv", top_cells)
    write_csv(OUT / "rerun_ratios.csv", ratio_rows)
    write_csv(OUT / "rerun_ratios_cells.csv", ratio_cells)
    payload = {
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "n_workers": workers,
        "versions": versions,
        "step_a": step_mean,
        "one": one,
        "same": same,
        "same_gap": max(row["same_gap"] for row in measured),
        "wr_mean": float(wr.mean()),
        "wor_mean": float(wor.mean()),
        "wr_se": mc_se(wr),
        "wor_se": mc_se(wor),
        "intervals": intervals,
        "fonts": fonts,
        "km_one": float(km_rows[-1]["one_release_bits"]),
        "km_five": float(km_rows[-1]["five_release_mean_bits"]),
        "km_worst": float(km_rows[-1]["worst_name_bits"]),
        "km_match": bool(all(km_match)),
        "top": top_rows,
        "ratios": ratio_rows,
        "seconds": time.perf_counter() - started,
        "geom": "bc64f3c4cd1a1cf5e4da942a83eb9cf7c3ef0ab7642a708b526b520c48608451",
    }
    refuse(OUT / "rerun_payload.json")
    (OUT / "rerun_payload.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps({
        "step_a": step_mean,
        "one": one,
        "wr": payload["wr_mean"],
        "wor": payload["wor_mean"],
        "seconds": payload["seconds"],
    }))


if __name__ == "__main__":
    main()
