"""External-review recomputes. Aggregates only; name strings are not written.

The 2010 gate is checked first. A changed gate stops the job.
"""
import csv
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "fixes"))
import run_fixes
import v3lib as L
from e5_benchmark.padme import padme_array
from e5_benchmark.width_class import field_width, published_width

SCRIPT = "experiments/v3/review2/run_review2.py"
LISTS = ("census_2010", "ssa_given", "synthetic_full", "arezzo_surnames")
DRAWS = 1000
LN2 = math.log(2)


def _snap(value):
    value = float(value)
    return 0.0 if abs(value) < 1e-9 else value


def _mean(values):
    return float(np.mean(np.asarray(values, dtype=np.float64)))


def _bits(key, prior):
    return _snap(float(L.det_metrics(key, prior)["bits"]))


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
        from e5_benchmark.baselines import fixed_published
        return fixed_published(span, "p95")
    if defence == "p95_prior":
        return _p95_prior_published(span, cell["prior"])
    if defence == "field":
        return field_width(span)
    raise KeyError(defence)


def _p95_prior_published(span, prior):
    """Smallest span that covers 95% of the prior. Wider names keep their span."""
    span = np.asarray(span, dtype=np.int64)
    weight = np.asarray(prior, dtype=np.float64)
    weight = weight / weight.sum()
    order = np.argsort(span, kind="mergesort")
    cumulative = np.cumsum(weight[order])
    place = int(np.searchsorted(cumulative, 0.95, side="left"))
    place = min(place, order.size - 1)
    cutoff = int(span[order[place]])
    published = np.maximum(span, cutoff)
    if np.any(published < span):
        raise RuntimeError("prior-weighted p95 exposed ink")
    return published


def _tight_horizontal(cell):
    return np.column_stack([cell["bbox"][:, 0] - 1, cell["bbox"][:, 2] + 1])


def _tight_four(cell):
    return L.four_edge(cell["bbox"])


def _vertical(cell):
    return cell["bbox"][:, 1] - 1, cell["bbox"][:, 3] + 1


def _start_key(cell, published, edges):
    published = np.asarray(published, dtype=np.int64)
    classes = L._mod("classes_review", L.REPO / "experiments/class_policies/classes.py")
    right, left_edge = classes.spans_from_bbox(cell["bbox"])
    if not np.array_equal(right - int(left_edge), cell["span"]):
        raise RuntimeError("span does not match the bbox")
    left = np.full(published.shape[0], int(left_edge), dtype=np.int64)
    horizontal = np.column_stack([left, left + published])
    if edges == "horizontal":
        return horizontal
    top, bottom = _vertical(cell)
    return np.column_stack([horizontal[:, 0], top, horizontal[:, 1], bottom])


def _centre_key(cell, published, edges):
    horizontal = run_fixes._centred(cell, published)
    if edges == "horizontal":
        return horizontal
    top, bottom = _vertical(cell)
    return np.column_stack([horizontal[:, 0], top, horizontal[:, 1], bottom])


def _alignment(groups):
    defences = ("exact", "C8", "C32", "C64", "p95", "field")
    rows = []
    for list_id in LISTS:
        cells = groups[list_id]
        for edges, exact_of in (("horizontal", _tight_horizontal), ("four", _tight_four)):
            baseline = _mean([_bits(exact_of(cell), cell["prior"]) for cell in cells])
            if list_id == "census_2010" and edges == "four" and abs(baseline - run_fixes.EXACT_GATE) > 1e-9:
                raise RuntimeError(f"four-edge exact moved {baseline!r}")
            if list_id == "census_2010" and edges == "horizontal":
                start_exact = _mean([
                    _bits(_start_key(cell, cell["span"], "horizontal"), cell["prior"]) for cell in cells
                ])
                if abs(start_exact - run_fixes.WIDTH_GATE) > 1e-9:
                    raise RuntimeError(f"start-aligned width moved {start_exact!r}")
            for placement in ("start", "centre"):
                for defence in defences:
                    bits = []
                    for cell in cells:
                        published = _published(cell, defence)
                        if placement == "start":
                            key = _start_key(cell, published, edges)
                        else:
                            key = _centre_key(cell, published, edges)
                        bits.append(_bits(key, cell["prior"]))
                    value = _mean(bits)
                    reduction = 100.0 * (baseline - value) / baseline
                    rows.append({
                        "list_id": list_id,
                        "edges": edges,
                        "placement": placement,
                        "defence": defence,
                        "bits": value,
                        "baseline_bits": baseline,
                        "reduction_percent": reduction,
                    })
            rows.append({
                "list_id": list_id,
                "edges": edges,
                "placement": "tight",
                "defence": "exact",
                "bits": baseline,
                "baseline_bits": baseline,
                "reduction_percent": 0.0,
            })
        print(f"alignment {list_id}", flush=True)
    census_centre = next(
        row for row in rows
        if row["list_id"] == "census_2010" and row["edges"] == "horizontal"
        and row["placement"] == "centre" and row["defence"] == "C8"
    )
    if abs(census_centre["bits"] - 4.545556960200871) > 1e-8:
        raise RuntimeError(f"centred C8 moved {census_centre['bits']!r}")
    return rows


def _population_bits(cells, defence):
    return np.array([_bits(_published(cell, defence), cell["prior"]) for cell in cells], dtype=np.float64)


def _class_inverse(cell, defence):
    key = _tight_four(cell) if defence == "four" else _published(cell, defence)
    _unique, inverse = np.unique(np.asarray(key), axis=0, return_inverse=True)
    return inverse.astype(np.int32, copy=False)


def _sample_entropy(inverse, chosen, n):
    counts = np.bincount(inverse[chosen])
    kept = counts[counts > 0]
    probs = kept / float(n)
    plugin = float(-(probs * np.log2(probs)).sum())
    correction = (kept.size - 1) / (2.0 * n * LN2)
    return plugin, plugin + correction


def _bootstrap(groups):
    defences = ("exact", "C8", "C32", "C64", "padme", "p95", "p95_prior", "field", "four")
    rows = []
    for list_id in LISTS:
        cells = groups[list_id]
        prior = np.asarray(cells[0]["prior"], dtype=np.float64)
        prior = prior / prior.sum()
        n = int(prior.size)
        seed = run_fixes.LIST_SEEDS[list_id] + 5000
        rng = np.random.Generator(np.random.PCG64(seed))
        inverses = {defence: [_class_inverse(cell, defence) for cell in cells] for defence in defences}
        plugin = np.empty((DRAWS, len(defences)), dtype=np.float64)
        corrected = np.empty_like(plugin)
        for draw in range(DRAWS):
            chosen = rng.choice(n, size=n, replace=True, p=prior)
            for index, defence in enumerate(defences):
                plugins = []
                fixes = []
                for inverse in inverses[defence]:
                    raw, fixed = _sample_entropy(inverse, chosen, n)
                    plugins.append(raw)
                    fixes.append(fixed)
                plugin[draw, index] = np.mean(plugins)
                corrected[draw, index] = np.mean(fixes)
            if draw == 0 or draw + 1 == DRAWS or (draw + 1) % 250 == 0:
                print(f"bootstrap {list_id} {draw + 1}", flush=True)
        for index, defence in enumerate(defences):
            if defence == "four":
                point = _mean([_bits(_tight_four(cell), cell["prior"]) for cell in cells])
            else:
                point = _mean(_population_bits(cells, defence))
            raw_lo, raw_hi = [float(item) for item in np.quantile(plugin[:, index], [0.025, 0.975])]
            mm_lo, mm_hi = [float(item) for item in np.quantile(corrected[:, index], [0.025, 0.975])]
            spread_seed = run_fixes.LIST_SEEDS[list_id] + 10007 + index
            if defence == "four":
                cell_bits = np.array([_bits(_tight_four(cell), cell["prior"]) for cell in cells])
            else:
                cell_bits = _population_bits(cells, defence)
            spread_lo, spread_hi = run_fixes._cell_interval(cell_bits, spread_seed)
            rows.append({
                "list_id": list_id,
                "defence": defence,
                "bits": point,
                "raw_lo": raw_lo,
                "raw_hi": raw_hi,
                "boot_mean": float(plugin[:, index].mean()),
                "mm_point": float(corrected[:, index].mean()),
                "mm_lo": mm_lo,
                "mm_hi": mm_hi,
                "spread_lo": spread_lo,
                "spread_hi": spread_hi,
                "draws": DRAWS,
                "seed": str(seed),
                "spread_label": "spread across the 18 font-size settings",
            })
        print(f"bootstrap done {list_id}", flush=True)
    return rows


def _mix(cells, outcomes, prior):
    n = prior.size
    share = 1.0 / len(outcomes)
    name = np.tile(np.arange(n, dtype=np.int64), len(outcomes))
    outcome = np.concatenate([np.asarray(item, dtype=np.int64).ravel() for item in outcomes])
    weight = np.full(name.size, share, dtype=np.float64)
    scored = L.channel(name, outcome, weight, prior)
    return _snap(float(scored["bits"]))


def _uniform_outcomes(cells, k):
    outcomes = []
    for cell in cells:
        span = np.asarray(cell["span"], dtype=np.int64)
        for extra in range(int(k) + 1):
            outcomes.append(span + extra)
    return outcomes


def _attackers(groups):
    defences = ("exact", "C8", "C32", "C64", "padme", "p95", "U8", "U32")
    rows = []
    for list_id in LISTS:
        cells = groups[list_id]
        prior = cells[0]["prior"]
        by_size = {}
        by_font = {}
        for cell in cells:
            by_size.setdefault(cell["size"], []).append(cell)
            by_font.setdefault(cell["font"], []).append(cell)
        for defence in defences:
            font_bits = []
            for size, group in sorted(by_size.items()):
                if defence == "U8":
                    outcomes = _uniform_outcomes(group, 8)
                elif defence == "U32":
                    outcomes = _uniform_outcomes(group, 32)
                else:
                    outcomes = [_published(cell, defence) for cell in group]
                font_bits.append(_mix(group, outcomes, prior))
            size_bits = []
            for font, group in sorted(by_font.items()):
                if defence == "U8":
                    outcomes = _uniform_outcomes(group, 8)
                elif defence == "U32":
                    outcomes = _uniform_outcomes(group, 32)
                else:
                    outcomes = [_published(cell, defence) for cell in group]
                size_bits.append(_mix(group, outcomes, prior))
            rows.append({
                "list_id": list_id,
                "variant": "font_unknown",
                "defence": defence,
                "bits": _mean(font_bits),
                "sees": "published width only; height is not observed",
                "marginalises": "6 fonts, uniform, size known; mean over the 3 sizes",
            })
            rows.append({
                "list_id": list_id,
                "variant": "size_unknown",
                "defence": defence,
                "bits": _mean(size_bits),
                "sees": "published width only; height is not observed",
                "marginalises": "sizes 12, 16 and 24, uniform, font known; mean over the 6 fonts",
            })
        print(f"attackers {list_id}", flush=True)
    return rows


def _truncated(groups):
    defences = ("exact", "C8", "C64", "padme")
    rows = []
    for list_id in LISTS:
        cells = groups[list_id]
        prior = np.asarray(cells[0]["prior"], dtype=np.float64)
        prior = prior / prior.sum()
        order = np.argsort(-prior, kind="mergesort")
        for keep in (1000, 10000):
            if keep > prior.size:
                continue
            chosen = order[:keep]
            ranking = np.zeros(prior.size, dtype=np.float64)
            ranking[chosen] = prior[chosen]
            ranking /= ranking.sum()
            outside = float(1.0 - prior[chosen].sum())
            for defence in defences:
                bits = []
                top10 = []
                for cell in cells:
                    scored = L.det_metrics(_published(cell, defence), prior, ranking)
                    bits.append(scored["bits"])
                    top10.append(scored["top"][10])
                rows.append({
                    "list_id": list_id,
                    "defence": defence,
                    "keep": keep,
                    "bits": _mean(bits),
                    "top10": _mean(top10),
                    "truth_outside": outside,
                })
        print(f"truncated {list_id}", flush=True)
    return rows


def _cross(groups):
    rows = []
    for list_id in ("census_2010", "synthetic_full"):
        cells = groups[list_id]
        for label, kind, width in (
            ("exact", "deterministic", 0),
            ("C8", "deterministic", 8),
            ("C32", "deterministic", 32),
            ("C64", "deterministic", 64),
            ("U8", "uniform", 8),
            ("U32", "uniform", 32),
        ):
            for releases in (1, 2, 4, 8):
                if kind == "deterministic":
                    bits = []
                    for cell in cells:
                        published = cell["span"] if width == 0 else published_width(cell["span"], width)
                        once = _bits(published, cell["prior"])
                        repeated = _bits(np.column_stack([published] * releases), cell["prior"])
                        if abs(once - repeated) > 1e-9:
                            raise RuntimeError(f"deterministic re-release changed {list_id} {label}")
                        bits.append(once)
                    value = _mean(bits)
                else:
                    value = _mean([
                        L.uniform_metrics(cell["span"], cell["prior"], width, releases)["bits"] for cell in cells
                    ])
                rows.append({
                    "list_id": list_id,
                    "defence": label,
                    "releases": releases,
                    "bits": _snap(value),
                    "padding": kind,
                })
        print(f"cross {list_id}", flush=True)
    return rows


def _small(groups):
    rows = []
    for list_id in LISTS:
        cells = groups[list_id]
        prior = cells[0]["prior"]
        leaks = []
        top10 = []
        for cell in cells:
            scored = L.det_metrics(cell["span"], prior)
            leaks.append(scored["per_name"])
            top10.append(scored["top"][10])
        stacked = np.concatenate(leaks)
        rows.append({
            "list_id": list_id,
            "item": "width_exact_worst",
            "value": float(stacked.max()),
        })
        rows.append({
            "list_id": list_id,
            "item": "width_exact_top10",
            "value": _mean(top10),
        })
        unweighted = _mean([_bits(_published(cell, "p95"), cell["prior"]) for cell in cells])
        weighted = _mean([_bits(_published(cell, "p95_prior"), cell["prior"]) for cell in cells])
        rows.append({"list_id": list_id, "item": "p95_unweighted_bits", "value": unweighted})
        rows.append({"list_id": list_id, "item": "p95_prior_bits", "value": weighted})
    unredact = _unredact_medians()
    for row in unredact:
        rows.append(row)
    rows.append({"list_id": "ssa_given", "item": "yearly_files", "value": 141})
    rows.append({"list_id": "ssa_given", "item": "year_start", "value": 1880})
    rows.append({"list_id": "ssa_given", "item": "year_end", "value": 2020})
    print("small fixes", flush=True)
    return rows


def _weighted_median(values, weight):
    order = np.argsort(values, kind="mergesort")
    cumulative = np.cumsum(weight[order])
    place = int(np.searchsorted(cumulative, 0.5 * cumulative[-1], side="left"))
    place = min(place, order.size - 1)
    return float(values[order[place]])


def _unredact_medians():
    path = ROOT / "extra" / "unredact_counts.npz"
    if not path.is_file():
        raise FileNotFoundError(path)
    blob = np.load(path, allow_pickle=False)
    candidates = np.asarray(blob["candidates"], dtype=np.int64)
    prior = np.asarray(blob["prior"], dtype=np.float64)
    prior = prior / prior.sum()
    defences = [str(item) for item in blob["defences"].tolist()]
    tolerances = [float(item) for item in blob["tolerances"].tolist()]
    rows = []
    for d_index, defence in enumerate(defences):
        for t_index, tolerance in enumerate(tolerances):
            medians = [
                _weighted_median(candidates[cell, d_index, t_index], prior)
                for cell in range(candidates.shape[0])
            ]
            rows.append({
                "list_id": "census_2010",
                "item": f"unredact_{defence}_pm{tolerance:g}_median_of_medians",
                "value": float(np.median(medians)),
            })
            rows.append({
                "list_id": "census_2010",
                "item": f"unredact_{defence}_pm{tolerance:g}_mean_of_medians",
                "value": _mean(medians),
            })
    return rows


def _mean_key_bits(widths, prior):
    widths = np.asarray(widths)
    return _mean([_bits(widths[index], prior) for index in range(widths.shape[0])])


def _render(path):
    if not path.is_file():
        raise FileNotFoundError(path)
    census = run_fixes.load_cells(ROOT / "fixes" / "spans_census_2010.npz")
    prior = census[0]["prior"]
    saved = np.stack([cell["span"] for cell in census])
    blob = np.load(path, allow_pickle=False)
    if not np.array_equal(blob["kern_on_span"], saved):
        raise RuntimeError("kerning-on spans do not match the saved census geometry")
    rows = []
    for key in blob.files:
        if key in ("kern_on_span", "kern_off_span"):
            continue
        if key.endswith("_abs"):
            rows.append({"procedure": key, "bits": float(np.mean(blob[key]))})
            continue
        rows.append({"procedure": key, "bits": _mean_key_bits(blob[key], prior)})
    on_exact = _mean_key_bits(blob["kern_on_span"], prior)
    off_exact = _mean_key_bits(blob["kern_off_span"], prior)
    if abs(on_exact - run_fixes.WIDTH_GATE) > 1e-6:
        raise RuntimeError(f"kerning-on exact width moved {on_exact!r}")
    rows.append({"procedure": "kern_on_exact", "bits": on_exact})
    rows.append({"procedure": "kern_off_exact", "bits": off_exact})
    by_name = {row["procedure"]: row["bits"] for row in rows}
    if abs(by_name["kern_on_C8"] - 2.843464283511673) > 1e-6:
        raise RuntimeError(f"kerning-on C8 moved {by_name['kern_on_C8']!r}")
    return rows


def _lock_from(rows, output, fields, name_of, seed):
    lock = []
    for row in rows:
        for field in fields:
            lock.append({
                "name": name_of(row, field),
                "value": repr(float(row[field])),
                "script": SCRIPT,
                "output_file": output,
                "seed": seed(row) if callable(seed) else seed,
            })
    return lock


def numbers(groups, external=True):
    alignment = _alignment(groups)
    bootstrap = _bootstrap(groups)
    attackers = _attackers(groups)
    truncated = _truncated(groups)
    cross = _cross(groups)
    small = _small(groups)
    tables = {
        "alignment_edges": alignment,
        "bootstrap": bootstrap,
        "attackers": attackers,
        "truncated": truncated,
        "cross_document": cross,
        "small_fixes": small,
    }
    lock = []
    lock += _lock_from(
        alignment, "experiments/v3/review2/alignment_edges.csv",
        ("bits", "reduction_percent"),
        lambda row, field: f"review2.align.{row['list_id']}.{row['edges']}.{row['placement']}.{row['defence']}.{field}",
        "none",
    )
    lock += _lock_from(
        bootstrap, "experiments/v3/review2/bootstrap.csv",
        ("bits", "raw_lo", "raw_hi", "boot_mean", "mm_point", "mm_lo", "mm_hi", "spread_lo", "spread_hi"),
        lambda row, field: f"review2.boot.{row['list_id']}.{row['defence']}.{field}",
        lambda row: row["seed"],
    )
    lock += _lock_from(
        attackers, "experiments/v3/review2/attackers.csv",
        ("bits",),
        lambda row, field: f"review2.attacker.{row['list_id']}.{row['variant']}.{row['defence']}.{field}",
        "none",
    )
    lock += _lock_from(
        truncated, "experiments/v3/review2/truncated.csv",
        ("bits", "top10", "truth_outside"),
        lambda row, field: f"review2.truncated.{row['list_id']}.{row['defence']}.k{row['keep']}.{field}",
        "none",
    )
    lock += _lock_from(
        cross, "experiments/v3/review2/cross_document.csv",
        ("bits",),
        lambda row, field: f"review2.cross.{row['list_id']}.{row['defence']}.r{row['releases']}.{field}",
        "exact" ,
    )
    lock += _lock_from(
        small, "experiments/v3/review2/small_fixes.csv",
        ("value",),
        lambda row, field: f"review2.small.{row['list_id']}.{row['item']}",
        "none",
    )
    if external:
        rendered = _render(HERE / "render_bits.npz")
        tables["render"] = rendered
        lock += _lock_from(
            rendered, "experiments/v3/review2/render.csv",
            ("bits",),
            lambda row, field: f"review2.render.{row['procedure']}.{field}",
            "none",
        )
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
    print(f"wrote {len(lock)} review2 numbers", flush=True)


if __name__ == "__main__":
    main()
