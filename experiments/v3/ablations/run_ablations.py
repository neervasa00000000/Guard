"""Ablations on the 2010 census surnames and the verified 18-cell geometry.

Class width, font size, and font family use that cache. Kerning off is a
second render with Pillow's BASIC layout; kerning on is RAQM and must match
the cache. Centred padding is scored from the box position. The extra pixels
are split evenly and any odd pixel stays on the right.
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
from e5_benchmark.baselines import fixed_published
from e5_benchmark.width_class import field_width, published_width

DRAWS = 1000
SEED = 20261205
CLASS_WIDTHS = (1, 2, 4, 8, 16, 32, 64, 128, 256)
FOCUS = (
    "exact box",
    "width-class C=8",
    "width-class C=32",
    "width-class C=64",
    "Padme",
    "fixed p95",
    "field box",
)
ALIGN_METHODS = ("width-class C=8", "width-class C=32", "width-class C=64", "fixed p95", "field box")
_STRINGS = None


def _init_strings(strings):
    global _STRINGS
    _STRINGS = strings


def _quant(samples):
    low, high = np.quantile(np.asarray(samples, dtype=np.float64), [0.025, 0.975])
    return float(low), float(high)


def _bits_draws(labels, prior, seed):
    weight_table = np.asarray(prior, dtype=np.float64)
    weight_table = weight_table / weight_table.sum()
    inverses = []
    for item in labels:
        _unique, inverse = np.unique(np.asarray(item), axis=0, return_inverse=True)
        inverses.append(inverse.astype(np.int64, copy=False))
    rng = np.random.Generator(np.random.PCG64(int(seed)))
    scores = np.empty((len(inverses), DRAWS), dtype=np.float64)
    n = int(weight_table.size)
    for draw in range(DRAWS):
        chosen = rng.integers(0, n, size=n)
        weight = weight_table[chosen]
        weight = weight / weight.sum()
        for method, inverse in enumerate(inverses):
            mass = np.bincount(inverse[chosen], weights=weight)
            kept = mass[mass > 0]
            value = float(-(kept * np.log2(kept)).sum()) if kept.size else 0.0
            scores[method, draw] = 0.0 if abs(value) < 1e-12 else value
    return scores


def _metrics(key, prior):
    scored = L.det_metrics(key, prior)
    point = L.summarise(scored, prior)
    return {
        "bits": point["bits"],
        "worst_name": point["worst_name"],
        "p99": float(np.quantile(scored["per_name"], 0.99)),
        "top10": point["top10"],
    }


def _cell_interval(values, rng):
    values = np.asarray(values, dtype=np.float64)
    sampled = values[rng.integers(0, values.size, size=(DRAWS, values.size))].mean(axis=1)
    return _quant(sampled)


def _finish(rows, draws_by_key, seed, ablation):
    rng = np.random.Generator(np.random.PCG64(seed))
    keys = []
    for row in rows:
        key = (row["method"], row["level"])
        if key not in keys:
            keys.append(key)
    out = []
    for method, level in keys:
        group = [row for row in rows if row["method"] == method and row["level"] == level]
        item = {"ablation": ablation, "method": method, "level": level, "n_cells": len(group), "draws": DRAWS}
        for field in ("bits", "worst_name", "p99", "top10"):
            values = [row[field] for row in group]
            item[field] = float(np.mean(values))
            low, high = _cell_interval(values, rng)
            item[f"{field}_cell_lo"] = low
            item[f"{field}_cell_hi"] = high
        series = draws_by_key.get((method, level))
        if series:
            item["bits_name_lo"], item["bits_name_hi"] = _quant(np.stack(series, axis=0).mean(axis=0))
        else:
            item["bits_name_lo"] = float("nan")
            item["bits_name_hi"] = float("nan")
        out.append(item)
        print(
            f"{ablation} {level} {method} bits={item['bits']:.4f} "
            f"worst={item['worst_name']:.3f} p99={item['p99']:.3f} top10={item['top10']:.4f}",
            flush=True,
        )
    return out


def _published(cell, method):
    if method == "fixed p95":
        return fixed_published(cell["span"], "p95")
    if method == "field box":
        return field_width(cell["span"])
    return published_width(cell["span"], int(method.split("=")[1]))


def _alignment_keys(cell, published):
    classes = L._mod("classes_ablate", L.REPO / "experiments/class_policies/classes.py")
    right, left_edge = classes.spans_from_bbox(cell["bbox"])
    if not np.array_equal(right - int(left_edge), cell["span"]):
        raise RuntimeError("span rebuilt from the bbox does not match the cell")
    published = np.asarray(published, dtype=np.int64)
    ink_left = cell["bbox"][:, 0] - 1
    ink_width = (cell["bbox"][:, 2] + 1) - ink_left
    extra = published - ink_width
    if np.any(extra < 0):
        raise RuntimeError("published width is shorter than the ink")
    start = np.column_stack([
        np.full(published.shape, int(left_edge), dtype=np.int64),
        int(left_edge) + published,
    ])
    centre_left = ink_left - extra // 2
    centre = np.column_stack([centre_left, centre_left + published])
    return start, centre


def cached_studies():
    cells, prior = L.load_cells()
    width_rows, align_rows, focus_rows = [], [], []
    width_draws, align_draws = {}, {}
    by_size, by_font = {}, {}
    for index, cell in enumerate(cells):
        labels, keys = [], []
        for width in CLASS_WIDTHS:
            key = published_width(cell["span"], width)
            row = _metrics(key, prior)
            row.update(method=f"width-class C={width}", level=str(width), cell=index)
            width_rows.append(row)
            labels.append(key)
            keys.append((row["method"], row["level"]))
        for method_i, key in enumerate(keys):
            width_draws.setdefault(key, [])
        draws = _bits_draws(labels, prior, SEED + index)
        for method_i, key in enumerate(keys):
            width_draws[key].append(draws[method_i])

        labels, names = [], []
        for name in FOCUS:
            key = dict(L.det_defences(cell))[name][0]
            row = _metrics(key, prior)
            row.update(method=name, cell=index, font=cell["font"], size=cell["size"])
            focus_rows.append(row)
            labels.append(key)
            names.append(name)
        draws = _bits_draws(labels, prior, SEED + 500 + index)
        by_size.setdefault(cell["size"], []).append((names, draws))
        by_font.setdefault(cell["font"], []).append((names, draws))

        labels, keys = [], []
        for method in ALIGN_METHODS:
            start, centre = _alignment_keys(cell, _published(cell, method))
            for level, key in (("start", start), ("centre", centre)):
                row = _metrics(key, prior)
                row.update(method=method, level=level, cell=index)
                align_rows.append(row)
                labels.append(key)
                keys.append((method, level))
        draws = _bits_draws(labels, prior, SEED + 800 + index)
        for method_i, key in enumerate(keys):
            align_draws.setdefault(key, []).append(draws[method_i])

    summary = _finish(width_rows, width_draws, SEED + 10007, "class_width")
    for ablation, grouped, seed in (("font_size", by_size, SEED + 11000), ("font_family", by_font, SEED + 12000)):
        rows, draws_by_key = [], {}
        for level, parts in grouped.items():
            names = parts[0][0]
            for names_i, draws in parts:
                if names_i != names:
                    raise RuntimeError("method order changed between cells")
                for method_i, name in enumerate(names):
                    draws_by_key.setdefault((name, str(level)), []).append(draws[method_i])
            for row in focus_rows:
                source = row["size"] if ablation == "font_size" else row["font"]
                if source != level:
                    continue
                item = {field: row[field] for field in ("method", "bits", "worst_name", "p99", "top10", "cell")}
                item["level"] = str(level)
                rows.append(item)
        summary.extend(_finish(rows, draws_by_key, seed, ablation))
    summary.extend(_finish(align_rows, align_draws, SEED + 13000, "alignment"))
    return summary, width_rows, focus_rows, align_rows


def _kern_one(spec):
    index, font_name, size, kerning = spec
    engine = L._mod("e1lib_kern", L.REPO / "research/main_sweep/lib.py")
    from PIL import ImageFont
    try:
        layout = ImageFont.Layout.RAQM if kerning else ImageFont.Layout.BASIC
        face = ImageFont.truetype(str(engine.checked_font_path(font_name)), size, layout_engine=layout)
        variation = engine.FONTS[font_name][2]
        if variation:
            face.set_variation_by_name(variation)
        boxes = np.array([face.getbbox(word, anchor="ls") for word in _STRINGS], dtype=np.int64)
        ascent, descent = face.getmetrics()
    except Exception as exc:
        return {"index": index, "font": font_name, "size": size, "kerning": int(kerning), "error": type(exc).__name__}
    return {
        "index": index, "font": font_name, "size": size, "kerning": int(kerning),
        "bbox": boxes, "ascent": int(ascent), "descent": int(descent),
    }


def kerning_study(workers):
    cells, prior = L.load_cells()
    strings = L._mod("e1lib_kern", L.REPO / "research/main_sweep/lib.py").dict_surnames()["strings"]
    policies = L._mod("pol_kern", L.REPO / "research/main_sweep/policies.py")
    classes = L._mod("classes_kern", L.REPO / "experiments/class_policies/classes.py")
    specs = [(index, cell["font"], cell["size"], kerning) for index, cell in enumerate(cells) for kerning in (True, False)]
    with Pool(workers, initializer=_init_strings, initargs=(strings,)) as pool:
        rendered = pool.map(_kern_one, specs)
    failures = [item for item in rendered if "error" in item]
    for item in failures:
        print(f"KERN_FAIL {item['font']} {item['size']} kerning={item['kerning']} {item['error']}", flush=True)
    failed_fonts = {item["font"] for item in failures}
    by_key = {(item["index"], item["kerning"]): item for item in rendered if "bbox" in item}
    differ = 0
    rows, draws_by_key = [], {}
    for index, cell in enumerate(cells):
        on = by_key.get((index, 1))
        if on is None:
            raise RuntimeError(f"kerning-on render failed for {cell['font']} {cell['size']}")
        differ += int((on["bbox"] != cell["bbox"]).any(axis=1).sum())
        if cell["font"] in failed_fonts:
            continue
        for kerning, level in ((1, "on"), (0, "off")):
            item = by_key.get((index, kerning))
            if item is None:
                continue
            prepared = policies.prepare(item["bbox"], item["ascent"], item["descent"])
            right, left = classes.spans_from_bbox(item["bbox"])
            _order, span = classes.order_narrow_to_wide(right, left, 0)
            built = dict(cell)
            built["span"] = span.astype(np.int64)
            built["bbox"] = item["bbox"]
            built["tight_area"] = np.asarray(prepared["tight_area"], dtype=np.float64)
            built["line_height"] = int(prepared["line_bottom"] - prepared["line_top"])
            labels = []
            defence = dict(L.det_defences(built))
            for name in FOCUS:
                key = defence[name][0]
                row = _metrics(key, prior)
                row.update(method=name, level=level, cell=index, font=cell["font"])
                rows.append(row)
                labels.append(key)
            draws = _bits_draws(labels, prior, SEED + 2000 + index + kerning)
            for method_i, name in enumerate(FOCUS):
                draws_by_key.setdefault((name, level), []).append(draws[method_i])
    print(f"kerning_on_bbox_mismatch_names {differ}", flush=True)
    if differ != 0:
        raise RuntimeError("RAQM render does not match the verified geometry cache")
    if not rows:
        raise RuntimeError("no font could be rendered with kerning off")
    return _finish(rows, draws_by_key, SEED + 14000, "kerning"), rows, failures


def _write(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    workers = min(4, int(sys.argv[1]) if len(sys.argv) > 1 else 4)
    HERE.mkdir(parents=True, exist_ok=True)
    summary, width_rows, focus_rows, align_rows = cached_studies()
    kern_summary, kern_rows, failures = kerning_study(workers)
    summary.extend(kern_summary)
    _write(HERE / "results.csv", summary)
    _write(HERE / "class_width_per_cell.csv", width_rows)
    _write(HERE / "focus_per_cell.csv", focus_rows)
    _write(HERE / "alignment_per_cell.csv", align_rows)
    _write(HERE / "kerning_per_cell.csv", kern_rows)
    if failures:
        _write(HERE / "kerning_failures.csv", failures)


if __name__ == "__main__":
    main()
