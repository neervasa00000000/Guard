"""Extra v3 checks. Aggregates only. Name strings are never written.

Span tables are recomputed from experiments/v3/fixes/spans_*.npz.
Unredact and PDF numbers are recomputed from the count arrays in this folder.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "fixes"))
import run_fixes
import v3lib as L
from e5_benchmark.baselines import fixed_published
from e5_benchmark.padme import padme_array
from e5_benchmark.width_class import field_width, published_width

SCRIPT = "experiments/v3/extra/run_extra.py"
LINE_WIDTH = 1024
HOLDOUT_SEED = 20261208
LISTS = ("census_2010", "ssa_given", "synthetic_full", "arezzo_surnames")
ALIGN_DEFENCES = ("exact", "C8", "C32", "C64", "p95", "field")
WORST_DEFENCES = ("exact", "C8", "C32", "C64", "padme", "p95", "field")
REDUCTION_DEFENCES = ("C8", "C32", "C64", "padme", "p95")
UNREDACT_DEFENCES = ("exact", "C8", "C64", "padme")
TOLERANCES = (0.5, 2.0)


def _snap(value):
    value = float(value)
    return 0.0 if abs(value) < 1e-9 else value


def _published(cell, defence):
    span = cell["span"]
    if defence == "exact":
        return np.asarray(span, dtype=np.int64)
    if defence == "C8":
        return published_width(span, 8)
    if defence == "C32":
        return published_width(span, 32)
    if defence == "C64":
        return published_width(span, 64)
    if defence == "padme":
        return np.asarray(padme_array(span), dtype=np.int64)
    if defence == "p95":
        return np.asarray(fixed_published(span, "p95"), dtype=np.int64)
    if defence == "field":
        return field_width(span)
    raise KeyError(defence)


def _score(key, prior):
    key = np.asarray(key)
    if key.ndim == 2:
        _unique, key = np.unique(key, axis=0, return_inverse=True)
    scored = L.channel(np.arange(prior.size), np.asarray(key).ravel(), np.ones(prior.size), prior, ks=(1, 5, 10))
    return scored


def _bits(key, prior):
    return _snap(float(_score(key, prior)["bits"]))


def _area(cell, width):
    published = np.asarray(width, dtype=np.float64) * float(cell["line_height"])
    prior = cell["prior"]
    return float((prior * published / cell["tight_area"]).sum())


def _mean(values):
    return float(np.mean(values))


def _weighted_quantile(values, weights, probs):
    order = np.argsort(values, kind="mergesort")
    ordered = np.asarray(values, dtype=np.float64)[order]
    cumulative = np.cumsum(np.asarray(weights, dtype=np.float64)[order])
    cumulative /= cumulative[-1]
    index = np.searchsorted(cumulative, np.asarray(probs, dtype=np.float64), side="left")
    index = np.clip(index, 0, ordered.size - 1)
    return ordered[index]


def _cell(cells, font, size):
    for cell in cells:
        if cell["font"] == font and int(cell["size"]) == size:
            return cell
    raise KeyError((font, size))


def _holdout(n, seed):
    rng = np.random.Generator(np.random.PCG64(int(seed)))
    chosen = rng.choice(n, size=n // 10, replace=False)
    chosen.sort()
    mask = np.zeros(n, dtype=bool)
    mask[chosen] = True
    return mask


def _alignment(groups):
    rows = []
    for list_id in LISTS:
        cells = groups[list_id]
        for defence in ALIGN_DEFENCES:
            buckets = {key: [] for key in ("start_width", "start_edge", "centre_width", "centre_edge")}
            for cell in cells:
                published = _published(cell, defence)
                start_edge = np.column_stack([np.zeros(published.size, dtype=np.int64), published])
                centre_edge = run_fixes._centred(cell, published)
                prior = cell["prior"]
                buckets["start_width"].append(_bits(published, prior))
                buckets["start_edge"].append(_bits(start_edge, prior))
                buckets["centre_width"].append(_bits(published, prior))
                buckets["centre_edge"].append(_bits(centre_edge, prior))
            item = {"list_id": list_id, "defence": defence}
            for key, values in buckets.items():
                item[key] = _mean(values)
            if abs(item["start_width"] - item["start_edge"]) > 1e-8:
                raise RuntimeError(f"start-aligned edges leaked more than the width for {list_id} {defence}")
            if abs(item["start_width"] - item["centre_width"]) > 1e-8:
                raise RuntimeError(f"width-only score depended on alignment for {list_id} {defence}")
            rows.append(item)
            print(f"alignment {list_id} {defence} {item['start_width']:.6f} {item['centre_edge']:.6f}", flush=True)
    census_c8 = next(row for row in rows if row["list_id"] == "census_2010" and row["defence"] == "C8")
    if abs(census_c8["centre_edge"] - 4.545556960200871) > 1e-8:
        raise RuntimeError(f"centred C=8 moved {census_c8['centre_edge']!r}")
    census_exact = next(row for row in rows if row["list_id"] == "census_2010" and row["defence"] == "exact")
    if abs(census_exact["start_width"] - run_fixes.WIDTH_GATE) > 1e-9:
        raise RuntimeError("width-only exact moved")
    return rows


def _worst(groups):
    rows = []
    for list_id in LISTS:
        cells = groups[list_id]
        for defence in WORST_DEFENCES:
            leaks = []
            weights = []
            top = {1: [], 5: [], 10: []}
            global_max = 0.0
            n_at_max = 0
            for cell in cells:
                scored = _score(_published(cell, defence), cell["prior"])
                per_name = np.asarray(scored["per_name"], dtype=np.float64)
                leaks.append(per_name)
                weights.append(cell["prior"] / len(cells))
                for k in top:
                    top[k].append(float(scored["top"][k]))
                cell_max = float(per_name.max()) if per_name.size else 0.0
                if cell_max > global_max + 1e-12:
                    global_max = cell_max
                    n_at_max = int(np.count_nonzero(np.abs(per_name - cell_max) <= 1e-12))
                elif abs(cell_max - global_max) <= 1e-12:
                    n_at_max += int(np.count_nonzero(np.abs(per_name - cell_max) <= 1e-12))
            values = np.concatenate(leaks)
            weight = np.concatenate(weights)
            mean = float((weight * values).sum() / weight.sum())
            median, p95, p99 = [float(item) for item in _weighted_quantile(values, weight, (0.5, 0.95, 0.99))]
            row = {
                "list_id": list_id,
                "defence": defence,
                "n_names": int(cells[0]["prior"].size),
                "n_cells": len(cells),
                "mean": _snap(mean),
                "median": _snap(median),
                "p95": _snap(p95),
                "p99": _snap(p99),
                "global_max": _snap(global_max),
                "n_at_global_max": n_at_max,
                "top1": _mean(top[1]),
                "top5": _mean(top[5]),
                "top10": _mean(top[10]),
            }
            rows.append(row)
            print(
                f"worst {list_id} {defence} mean={row['mean']:.4f} max={row['global_max']:.4f} top10={row['top10']:.4f}",
                flush=True,
            )
    return rows


def _baselines(groups):
    rows = []
    for list_id in LISTS:
        cells = groups[list_id]
        base_bits = _mean([_bits(cell["span"], cell["prior"]) for cell in cells])
        base_area = _mean([_area(cell, cell["span"]) for cell in cells])
        if list_id == "census_2010" and abs(base_bits - run_fixes.WIDTH_GATE) > 1e-9:
            raise RuntimeError(f"census width baseline moved {base_bits!r}")
        item = {
            "list_id": list_id,
            "defence": "exact",
            "bits": base_bits,
            "area_ratio": base_area,
            "baseline_bits": base_bits,
            "reduction_percent": 0.0,
        }
        rows.append(item)
        for defence in REDUCTION_DEFENCES:
            bits = _mean([_bits(_published(cell, defence), cell["prior"]) for cell in cells])
            area = _mean([_area(cell, _published(cell, defence)) for cell in cells])
            reduction = 100.0 * (base_bits - bits) / base_bits
            rows.append({
                "list_id": list_id,
                "defence": defence,
                "bits": _snap(bits),
                "area_ratio": area,
                "baseline_bits": base_bits,
                "reduction_percent": reduction,
            })
        print(f"baseline {list_id} {base_bits:.6f} area {base_area:.6f}", flush=True)
    return rows


def _widest(span, fraction):
    n = span.size
    keep = max(1, n // 10) if fraction == 0.1 else max(1, int(round(fraction * n)))
    order = np.argsort(span, kind="mergesort")
    held = np.zeros(n, dtype=bool)
    held[order[-keep:]] = True
    boundary = int(span[order[-keep]])
    held[span > boundary] = True
    held[span == boundary] = True
    train = ~held
    if not train.any():
        train[order[0]] = True
        held[order[0]] = False
    return held


def _overflow_one(cells, held_of, seed):
    n = int(cells[0]["prior"].size)
    exceed_sum = 0
    exceed_cells = 0
    min_exceed = None
    line_bits = []
    line_area = []
    next_bits = []
    next_area = []
    line_exposed = 0
    next_exposed = 0
    n_held = []
    for cell in cells:
        span = np.asarray(cell["span"], dtype=np.int64)
        if int(span.max()) >= LINE_WIDTH:
            raise RuntimeError(f"line width {LINE_WIDTH} does not cover a span of {int(span.max())}")
        held = held_of(span)
        field = int(span[~held].max())
        over = held & (span > field)
        count = int(over.sum())
        exceed_sum += count
        exceed_cells += int(count > 0)
        min_exceed = count if min_exceed is None else min(min_exceed, count)
        n_held.append(int(held.sum()))
        line = np.where(span <= field, field, LINE_WIDTH).astype(np.int64)
        rounded = ((np.maximum(span, field + 1) + 63) // 64) * 64
        nxt = np.where(span <= field, field, rounded).astype(np.int64)
        line_exposed += int(np.count_nonzero(line < span))
        next_exposed += int(np.count_nonzero(nxt < span))
        line_bits.append(_bits(line, cell["prior"]))
        next_bits.append(_bits(nxt, cell["prior"]))
        line_area.append(_area(cell, line))
        next_area.append(_area(cell, nxt))
    if line_exposed or next_exposed:
        raise RuntimeError("overflow rule exposed ink")
    return {
        "n_names": n,
        "n_held": int(np.mean(n_held)),
        "n_exceed_cell_sum": exceed_sum,
        "n_cells_with_exceed": exceed_cells,
        "min_exceed_in_cell": int(min_exceed),
        "line_width": LINE_WIDTH,
        "line_exposed": line_exposed,
        "line_bits": _mean(line_bits),
        "line_area_ratio": _mean(line_area),
        "next_class": 64,
        "next_exposed": next_exposed,
        "next_bits": _mean(next_bits),
        "next_area_ratio": _mean(next_area),
        "seed": seed,
    }


def _overflow(groups):
    rows = []
    for offset, list_id in enumerate(LISTS):
        cells = groups[list_id]
        n = int(cells[0]["prior"].size)
        random_held = _holdout(n, HOLDOUT_SEED + offset)
        protocols = (
            ("random10", lambda _span, held=random_held: held, HOLDOUT_SEED + offset),
            ("widest10", lambda span: _widest(span, 0.1), "span-order"),
        )
        for protocol, held_of, seed in protocols:
            row = _overflow_one(cells, held_of, seed)
            row["list_id"] = list_id
            row["protocol"] = protocol
            rows.append(row)
            print(
                f"overflow {list_id} {protocol} exceed_sum={row['n_exceed_cell_sum']} "
                f"line_bits={row['line_bits']:.4f} next_bits={row['next_bits']:.4f}",
                flush=True,
            )
    return rows


def _combine(cell_a, defence_a, cell_b, defence_b):
    left = _published(cell_a, defence_a)
    right = _published(cell_b, defence_b)
    prior = cell_a["prior"]
    bits_a = _bits(left, prior)
    bits_b = _bits(right, prior)
    both = _bits(np.column_stack([left, right]), prior)
    return bits_a, bits_b, both, _snap(both - max(bits_a, bits_b))


def _rerelease(groups):
    specs = (
        ("repeat_same_box", "DejaVuSans", 12, "C8", "DejaVuSans", 12, "C8"),
        ("coarser_class", "DejaVuSans", 12, "C8", "DejaVuSans", 12, "C32"),
        ("same_font_new_size", "DejaVuSans", 12, "C8", "DejaVuSans", 16, "C8"),
        ("new_font_and_size", "DejaVuSans", 12, "C8", "LiberationSans", 16, "C8"),
    )
    rows = []
    for list_id in LISTS:
        cells = groups[list_id]
        for name, font_a, size_a, def_a, font_b, size_b, def_b in specs:
            bits_a, bits_b, both, added = _combine(
                _cell(cells, font_a, size_a), def_a, _cell(cells, font_b, size_b), def_b,
            )
            rows.append({
                "list_id": list_id,
                "pair": name,
                "first": f"{font_a} {size_a} {def_a}",
                "second": f"{font_b} {size_b} {def_b}",
                "bits_first": bits_a,
                "bits_second": bits_b,
                "bits_combined": both,
                "bits_added": added,
            })
            print(f"rerelease {list_id} {name} added={added:.6f} combined={both:.6f}", flush=True)
    return rows


def _unredact():
    path = HERE / "unredact_counts.npz"
    if not path.is_file():
        raise FileNotFoundError(path)
    blob = np.load(path, allow_pickle=False)
    candidates = np.asarray(blob["candidates"], dtype=np.int64)
    rank = np.asarray(blob["rank"], dtype=np.int64)
    in_list = np.asarray(blob["in_list"], dtype=bool)
    prior = np.asarray(blob["prior"], dtype=np.float64)
    universe = int(blob["universe"])
    defences = [str(item) for item in blob["defences"].tolist()]
    tolerances = [float(item) for item in blob["tolerances"].tolist()]
    rows = []
    n_cells = candidates.shape[0]
    for d_index, defence in enumerate(defences):
        for t_index, tolerance in enumerate(tolerances):
            count = candidates[:, d_index, t_index]
            ranks = rank[:, d_index, t_index]
            medians = []
            top1 = []
            top10 = []
            in_window = []
            listed = []
            above = []
            maxima = []
            for cell in range(n_cells):
                weight = prior / prior.sum()
                medians.append(float(_weighted_quantile(count[cell], weight, (0.5,))[0]))
                top1.append(float((weight * (ranks[cell] == 1)).sum()))
                top10.append(float((weight * ((ranks[cell] >= 1) & (ranks[cell] <= 10))).sum()))
                in_window.append(float((weight * (ranks[cell] >= 1)).sum()))
                listed.append(float((weight * in_list[cell]).sum()))
                above.append(int(np.count_nonzero(count[cell] > 50000)))
                maxima.append(int(count[cell].max()))
            row = {
                "defence": defence,
                "tolerance_px": tolerance,
                "universe": universe,
                "median_candidates": _mean(medians),
                "max_candidates": max(maxima),
                "n_names_above_50000": int(sum(above)),
                "truth_in_list": _mean(listed),
                "truth_in_window": _mean(in_window),
                "top1": _mean(top1),
                "top10": _mean(top10),
            }
            rows.append(row)
            print(
                f"unredact {defence} ±{tolerance:g} median={row['median_candidates']:.1f} "
                f"max={row['max_candidates']} top10={row['top10']:.4f}",
                flush=True,
            )
    return rows


def _pdf():
    path = HERE / "pdf_widths.npz"
    if not path.is_file():
        raise FileNotFoundError(path)
    blob = np.load(path, allow_pickle=False)
    predicted_exact = np.asarray(blob["predicted_exact"], dtype=np.int64)
    predicted_c8 = np.asarray(blob["predicted_c8"], dtype=np.int64)
    prior = np.asarray(blob["prior"], dtype=np.float64)
    rows = []
    for producer in blob["producers"].tolist():
        producer = str(producer)
        group = blob["producer"].astype(str) == producer
        if int(group.sum()) < 200:
            raise RuntimeError(f"{producer} has {int(group.sum())} documents")
        index = np.asarray(blob["index"], dtype=np.int64)[group]
        text = np.asarray(blob["text_width"], dtype=np.float64)[group]
        exact = np.asarray(blob["redact_exact"], dtype=np.float64)[group]
        c8 = np.asarray(blob["redact_c8"], dtype=np.float64)[group]
        gone_exact = np.asarray(blob["text_gone_exact"], dtype=np.int64)[group]
        gone_c8 = np.asarray(blob["text_gone_c8"], dtype=np.int64)[group]
        asked_exact = np.asarray(blob["asked_exact"], dtype=np.float64)[group]
        asked_c8 = np.asarray(blob["asked_c8"], dtype=np.float64)[group]
        pred = predicted_exact[index]

        def pointwise(measured, predicted):
            leaks = []
            hits = []
            observed = np.rint(measured).astype(np.int64)
            values, inverse = np.unique(predicted, return_inverse=True)
            mass = np.bincount(inverse, weights=prior)
            for draw, truth in zip(observed, index):
                place = int(np.searchsorted(values, draw))
                if place >= values.size or values[place] != draw:
                    place = int(np.argmin(np.abs(values - draw)))
                leaks.append(float(-np.log2(mass[place])))
                hits.append(int(inverse[truth] == place))
            return float(np.mean(leaks)), float(np.mean(hits))

        exact_bits, exact_hit = pointwise(exact, predicted_exact)
        c8_bits, c8_hit = pointwise(c8, predicted_c8)
        text_err = np.abs(text - pred)
        exact_err = np.abs(exact - asked_exact)
        c8_err = np.abs(c8 - asked_c8)
        row = {
            "producer": producer,
            "n_docs": int(group.sum()),
            "text_removed_exact": float(gone_exact.mean()),
            "text_removed_c8": float(gone_c8.mean()),
            "mean_abs_text_error_px": float(text_err.mean()),
            "max_abs_text_error_px": float(text_err.max()),
            "mean_abs_exact_box_error_px": float(exact_err.mean()),
            "max_abs_exact_box_error_px": float(exact_err.max()),
            "mean_abs_c8_box_error_px": float(c8_err.mean()),
            "max_abs_c8_box_error_px": float(c8_err.max()),
            "exact_bits": exact_bits,
            "exact_truth_in_class": exact_hit,
            "c8_bits": c8_bits,
            "c8_truth_in_class": c8_hit,
        }
        rows.append(row)
        print(
            f"pdf {producer} n={row['n_docs']} text_err={row['mean_abs_text_error_px']:.3f} "
            f"exact_bits={exact_bits:.3f} c8_bits={c8_bits:.3f}",
            flush=True,
        )
    return rows


def _lock_from(rows, output, fields, seed_of):
    lock = []
    for row in rows:
        for field in fields:
            lock.append({
                "name": f"{row['list_id']}.{output}.{row.get('defence', row.get('pair', 'row'))}.{field}" if "list_id" in row else f"{output}.{row.get('defence', row.get('producer', 'row'))}.{field}",
                "value": repr(float(row[field])),
                "script": SCRIPT,
                "output_file": f"experiments/v3/extra/{output}.csv",
                "seed": seed_of(row),
            })
    return lock


def numbers(groups, external=True):
    alignment = _alignment(groups)
    worst = _worst(groups)
    baselines = _baselines(groups)
    overflow = _overflow(groups)
    rerelease = _rerelease(groups)
    tables = {
        "alignment": alignment,
        "worst_case": worst,
        "baselines": baselines,
        "overflow": overflow,
        "rerelease": rerelease,
    }
    lock = []
    for row in alignment:
        for field in ("start_width", "start_edge", "centre_width", "centre_edge"):
            lock.append({
                "name": f"{row['list_id']}.alignment.{row['defence']}.{field}",
                "value": repr(float(row[field])),
                "script": SCRIPT,
                "output_file": "experiments/v3/extra/alignment.csv",
                "seed": "none",
            })
    for row in worst:
        for field in ("mean", "median", "p95", "p99", "global_max", "n_at_global_max", "top1", "top5", "top10"):
            lock.append({
                "name": f"{row['list_id']}.worst.{row['defence']}.{field}",
                "value": repr(float(row[field])),
                "script": SCRIPT,
                "output_file": "experiments/v3/extra/worst_case.csv",
                "seed": "none",
            })
    for row in baselines:
        for field in ("bits", "area_ratio", "reduction_percent"):
            lock.append({
                "name": f"{row['list_id']}.baseline.{row['defence']}.{field}",
                "value": repr(float(row[field])),
                "script": SCRIPT,
                "output_file": "experiments/v3/extra/baselines.csv",
                "seed": "none",
            })
    for row in overflow:
        for field in (
            "n_held", "n_exceed_cell_sum", "n_cells_with_exceed", "min_exceed_in_cell",
            "line_exposed", "line_bits", "line_area_ratio", "next_exposed", "next_bits", "next_area_ratio",
        ):
            lock.append({
                "name": f"{row['list_id']}.overflow.{row['protocol']}.{field}",
                "value": repr(float(row[field])),
                "script": SCRIPT,
                "output_file": "experiments/v3/extra/overflow.csv",
                "seed": str(row["seed"]),
            })
    for row in rerelease:
        for field in ("bits_first", "bits_second", "bits_combined", "bits_added"):
            lock.append({
                "name": f"{row['list_id']}.rerelease.{row['pair']}.{field}",
                "value": repr(float(row[field])),
                "script": SCRIPT,
                "output_file": "experiments/v3/extra/rerelease.csv",
                "seed": "none",
            })
    if external:
        unredact = _unredact()
        pdf = _pdf()
        tables["unredact"] = unredact
        tables["pdf"] = pdf
        for row in unredact:
            for field in (
                "universe", "median_candidates", "max_candidates", "n_names_above_50000",
                "truth_in_list", "truth_in_window", "top1", "top10",
            ):
                lock.append({
                    "name": f"unredact.{row['defence']}.pm{row['tolerance_px']:g}.{field}",
                    "value": repr(float(row[field])),
                    "script": SCRIPT,
                    "output_file": "experiments/v3/extra/unredact.csv",
                    "seed": "196cc322d980666782e23a6e26aba9712ca4c6d1",
                })
        for row in pdf:
            for field in (
                "n_docs", "text_removed_exact", "text_removed_c8",
                "mean_abs_text_error_px", "max_abs_text_error_px",
                "mean_abs_exact_box_error_px", "max_abs_exact_box_error_px",
                "mean_abs_c8_box_error_px", "max_abs_c8_box_error_px",
                "exact_bits", "exact_truth_in_class", "c8_bits", "c8_truth_in_class",
            ):
                lock.append({
                    "name": f"pdf.{row['producer']}.{field}",
                    "value": repr(float(row[field])),
                    "script": SCRIPT,
                    "output_file": "experiments/v3/extra/pdf.csv",
                    "seed": "20261209",
                })
    return lock, tables


def _write(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    external = "--external" in sys.argv
    groups = run_fixes.groups_from_spans()
    run_fixes.gate_or_die(groups["census_2010"], groups["census_2010"][0]["prior"])
    lock, tables = numbers(groups, external=external)
    HERE.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        _write(HERE / f"{name}.csv", rows)
    print(f"wrote {len(lock)} extra numbers", flush=True)


if __name__ == "__main__":
    main()
