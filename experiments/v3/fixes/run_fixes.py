"""Corrected intervals, the two attacker tracks, and the stored-pad baseline.

The name interval in p1_ci/run_ci.py is the raw 2.5 and 97.5 percentiles of a
resampled plug-in. Resampling names with replacement drops classes. Class
entropy is concave, so those percentiles sit below the full-sample plug-in.
The point estimate is that full-sample plug-in. This script evaluates the same
plug-in on every resample and recenters the percentile interval on the
full-sample value, using e5_benchmark.baselines.recenter.

Names are not written. Gate values that differ from the 2010 run stop the job.
"""
import csv
import importlib.util
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for candidate in (ROOT / "_import" / "scripts", ROOT / "scripts", Path("/opt/guard/v3/scripts")):
    if (candidate / "v3lib.py").is_file():
        sys.path.insert(0, str(candidate))
        break
import v3lib as L
from e5_benchmark.baselines import fixed_published, recenter
from e5_benchmark.padme import padme_array
from e5_benchmark.width_class import field_width, published_width

DRAWS = 1000
SEED = 20261205
EXACT_GATE = 6.65431120912241
WIDTH_GATE = 5.281303013132832
FOCUS = (
    "exact box",
    "width-class C=8",
    "width-class C=32",
    "width-class C=64",
    "Padme",
    "fixed p95",
)
LIST_SEEDS = {
    "census_2010": SEED,
    "ssa_given": SEED + 11,
    "synthetic_full": SEED + 23,
    "arezzo_surnames": SEED + 37,
}
SCRIPT = "experiments/v3/fixes/run_fixes.py"
_CELLS = None

# Raw name intervals from p1_ci/results.csv and name_lists/results.csv.
# A matching raw replicate shows the recenter is applied to the same resamples.
OLD_NAME = {
    ("census_2010", "exact box"): (6.573484016563481, 6.606012623637879, 6.091179110298836, 7.13177112405545),
    ("census_2010", "width-class C=8"): (2.8287844996209657, 2.848782240293309, 2.671117861187991, 3.0207321890758254),
    ("census_2010", "width-class C=32"): (1.139812467727672, 1.1623520597623092, 0.9964519511687994, 1.306569213132077),
    ("census_2010", "width-class C=64"): (0.6349940493353178, 0.6541891550427499, 0.4891213964120963, 0.7774150340973837),
    ("census_2010", "Padme"): (3.3794626170358733, 3.4013767892464535, 3.2561890605081034, 3.524433364189298),
    ("census_2010", "fixed p95"): (0.20668344455156226, 0.22055167799829023, 0.18437352587559772, 0.23954862407540936),
    ("ssa_given", "exact box"): (6.263678274749669, 6.326346797396434, 5.911187785616122, 6.957661227919758),
    ("ssa_given", "width-class C=8"): (2.6072243197519915, 2.6468474708291825, 2.4714974775895135, 2.8149715221790275),
    ("ssa_given", "width-class C=32"): (1.0042047446389961, 1.0445062880292668, 0.8996541463973409, 1.1532586699696585),
    ("ssa_given", "width-class C=64"): (0.5109334645415425, 0.5435003905120354, 0.3667686230520823, 0.6854268117139574),
    ("ssa_given", "Padme"): (3.2227207913124643, 3.264053095263061, 3.1105057761802897, 3.386664229934548),
    ("ssa_given", "fixed p95"): (0.1753056443696637, 0.22021752903100414, 0.18084349578268324, 0.22525001261837974),
    ("synthetic_full", "exact box"): (7.222588033421596, 7.230934782273345, 6.5918296280371855, 7.862498024606658),
    ("synthetic_full", "width-class C=8"): (3.147021156838901, 3.153221215192507, 2.9704715052197517, 3.3412954904577643),
    ("synthetic_full", "width-class C=32"): (1.3860736341621023, 1.3922836013953217, 1.2195066655655826, 1.5466267755919239),
    ("synthetic_full", "width-class C=64"): (0.6759245021002629, 0.6818781743984368, 0.5228269634770768, 0.8373043531896107),
    ("synthetic_full", "Padme"): (2.8611735568038186, 2.8677579243619684, 2.8238457336914795, 2.9072871301397627),
    ("synthetic_full", "fixed p95"): (0.44103560780156165, 0.4521980852366584, 0.385407035514109, 0.4974378156661721),
    ("arezzo_surnames", "exact box"): (6.503499241155853, 6.540765628748898, 6.028930402460129, 7.0669202847320305),
    ("arezzo_surnames", "width-class C=8"): (3.079948252734653, 3.099578848851368, 2.9192013904752523, 3.2610441329866027),
    ("arezzo_surnames", "width-class C=32"): (1.3385751135325046, 1.3613235137255066, 1.1888619971361647, 1.5099357908794475),
    ("arezzo_surnames", "width-class C=64"): (0.8049948016576426, 0.8240906677818252, 0.6739809114796781, 0.9348307160578941),
    ("arezzo_surnames", "Padme"): (3.557597900095581, 3.5791218864688394, 3.449407554818038, 3.6905156612068977),
    ("arezzo_surnames", "fixed p95"): (0.15382848133832405, 0.16224894737689527, 0.14859192121134462, 0.1691159105750241),
}


def _lists_module():
    path = ROOT / "name_lists" / "run_lists.py"
    name = "guard_v3_name_lists"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def gate_values(cells=None, prior=None):
    if cells is None:
        cells, prior = L.load_cells()
    width = float(np.mean([L.det_metrics(cell["span"], prior)["bits"] for cell in cells]))
    exact = float(np.mean([L.det_metrics(L.four_edge(cell["bbox"]), prior)["bits"] for cell in cells]))
    return exact, width, int(prior.size), len(cells)


def gate_or_die(cells=None, prior=None):
    exact, width, n_names, n_cells = gate_values(cells, prior)
    print(f"gate exact {exact!r} width {width!r} n_names {n_names} n_cells {n_cells}", flush=True)
    if n_names != 50000 or n_cells != 18 or abs(exact - EXACT_GATE) > 1e-9 or abs(width - WIDTH_GATE) > 1e-9:
        print("GATE CHANGED", flush=True)
        raise SystemExit(2)
    return exact, width, n_names, n_cells


def _init_cells(cells):
    global _CELLS
    _CELLS = cells


def _resample(labels, prior, seed):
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


def _boot_one(job):
    index, seed = job
    cell = _CELLS[index]
    defences = L.det_defences(cell)
    labels = [defences[name][0] for name in FOCUS]
    points = [float(L.det_metrics(label, cell["prior"])["bits"]) for label in labels]
    draws = _resample(labels, cell["prior"], seed)
    return index, points, draws


def _area(prior, width, line_height, tight_area):
    published = np.asarray(width, dtype=np.float64) * float(line_height)
    return float((prior * published / tight_area).sum())


def _mean_area(cells, width_of):
    return float(np.mean([_area(cell["prior"], width_of(cell), cell["line_height"], cell["tight_area"]) for cell in cells]))


def _mean_bits(cells, key_of):
    return float(np.mean([L.det_metrics(key_of(cell), cell["prior"])["bits"] for cell in cells]))


def _snap(value):
    value = float(value)
    return 0.0 if abs(value) < 1e-9 else value


def _noise_bits(widths, prior, tolerance):
    """Same window average as attackers/run_attackers.py _noisy."""
    widths = np.asarray(widths, dtype=np.int64)
    if tolerance < 1:
        errors = (0,)
        radius = 0
    else:
        radius = int(tolerance)
        errors = tuple(range(-radius, radius + 1))
    values, inverse = np.unique(widths, return_inverse=True)
    mass = np.bincount(inverse, weights=prior)
    cumulative = np.r_[0.0, np.cumsum(mass)]
    per_name = np.zeros(prior.size, dtype=np.float64)
    for error in errors:
        low = np.searchsorted(values, widths + error - radius, side="left")
        high = np.searchsorted(values, widths + error + radius, side="right")
        window = cumulative[high] - cumulative[low]
        per_name += -np.log2(window)
    per_name /= float(len(errors))
    return float((prior * per_name).sum())


def _centred(cell, published):
    classes = L._mod("classes_fixes", L.REPO / "experiments/class_policies/classes.py")
    right, left_edge = classes.spans_from_bbox(cell["bbox"])
    if not np.array_equal(right - int(left_edge), cell["span"]):
        raise RuntimeError("span does not match the bbox")
    published = np.asarray(published, dtype=np.int64)
    ink_left = cell["bbox"][:, 0] - 1
    ink_width = (cell["bbox"][:, 2] + 1) - ink_left
    extra = published - ink_width
    if np.any(extra < 0):
        raise RuntimeError("published width is shorter than the ink")
    centre_left = ink_left - extra // 2
    return np.column_stack([centre_left, centre_left + published])


def _cell_interval(values, seed):
    values = np.asarray(values, dtype=np.float64)
    rng = np.random.Generator(np.random.PCG64(int(seed)))
    sampled = values[rng.integers(0, values.size, size=(DRAWS, values.size))].mean(axis=1)
    low, high = np.quantile(sampled, [0.025, 0.975])
    return float(low), float(high)


def intervals_for(list_id, cells, workers):
    list_seed = LIST_SEEDS[list_id]
    with Pool(workers, initializer=_init_cells, initargs=(cells,)) as pool:
        parts = pool.map(_boot_one, [(index, list_seed + index) for index in range(len(cells))])
    parts.sort(key=lambda item: item[0])
    rows = []
    for method_i, method in enumerate(FOCUS):
        points = np.array([part[1][method_i] for part in parts], dtype=np.float64)
        draws = np.stack([part[2][method_i] for part in parts], axis=0).mean(axis=0)
        point = float(points.mean())
        raw_lo, raw_hi = [float(item) for item in np.quantile(draws, [0.025, 0.975])]
        new_lo, new_hi = recenter(point, (raw_lo, raw_hi, float(draws.mean())))
        cell_lo, cell_hi = _cell_interval(points, list_seed + 10007 + method_i)
        if not (cell_lo - 1e-8 <= point <= cell_hi + 1e-8):
            raise RuntimeError(f"cell interval missed {list_id} {method}")
        old = OLD_NAME[(list_id, method)]
        if abs(raw_lo - old[0]) > 1e-8 or abs(raw_hi - old[1]) > 1e-8:
            print(f"RAW MISMATCH {list_id} {method} {raw_lo!r} {raw_hi!r} old {old[0]!r} {old[1]!r}", flush=True)
            raise SystemExit(3)
        rows.append({
            "list_id": list_id,
            "method": method,
            "bits": point,
            "name_raw_lo": raw_lo,
            "name_raw_hi": raw_hi,
            "name_lo": new_lo,
            "name_hi": new_hi,
            "cell_lo": cell_lo,
            "cell_hi": cell_hi,
            "old_name_lo": old[0],
            "old_name_hi": old[1],
            "old_cell_lo": old[2],
            "old_cell_hi": old[3],
            "draws": DRAWS,
            "seed": f"{list_seed}+cell",
            "cell_seed": f"{list_seed}+10007+{method_i}",
        })
        print(
            f"ci {list_id} {method} bits={point:.6f} raw={raw_lo:.6f}-{raw_hi:.6f} "
            f"new={new_lo:.6f}-{new_hi:.6f} cell={cell_lo:.6f}-{cell_hi:.6f}",
            flush=True,
        )
    return rows


def _save_cells(path, cells):
    np.savez_compressed(
        path,
        span=np.stack([cell["span"] for cell in cells]),
        bbox=np.stack([cell["bbox"] for cell in cells]),
        tight_area=np.stack([cell["tight_area"] for cell in cells]),
        prior=np.asarray(cells[0]["prior"], dtype=np.float64),
        line_height=np.array([cell["line_height"] for cell in cells], dtype=np.int64),
        size=np.array([cell["size"] for cell in cells], dtype=np.int64),
        font=np.array([cell["font"] for cell in cells]),
    )


def load_cells(path):
    blob = np.load(path, allow_pickle=False)
    prior = np.asarray(blob["prior"], dtype=np.float64)
    cells = []
    for index in range(blob["span"].shape[0]):
        cells.append({
            "font": str(blob["font"][index]),
            "size": int(blob["size"][index]),
            "span": np.asarray(blob["span"][index], dtype=np.int64),
            "bbox": np.asarray(blob["bbox"][index], dtype=np.int64),
            "tight_area": np.asarray(blob["tight_area"][index], dtype=np.float64),
            "prior": prior,
            "line_height": int(blob["line_height"][index]),
        })
    return cells


def _stored_draw_matches(cell, k, seed):
    rng = np.random.Generator(np.random.PCG64(int(seed)))
    extra = rng.integers(0, int(k) + 1, size=cell["span"].shape[0])
    published = cell["span"] + extra
    once = L.det_metrics(published, cell["prior"])["bits"]
    repeated = L.det_metrics(np.column_stack([published] * 8), cell["prior"])["bits"]
    if abs(once - repeated) > 1e-9:
        raise RuntimeError("a stored pad changed between 1 and 8 releases")


def build(groups, workers):
    census = groups["census_2010"]
    exact, width, n_names, n_cells = gate_or_die(census, census[0]["prior"])
    lock = []

    def add(name, value, output, seed):
        lock.append({
            "name": name,
            "value": repr(float(value)),
            "script": SCRIPT,
            "output_file": output,
            "seed": seed,
        })

    add("census.gate.exact_box", exact, "experiments/v3/fixes/gate.json", "none")
    add("census.gate.width_only", width, "experiments/v3/fixes/gate.json", "none")
    add("census.gate.n_names", n_names, "experiments/v3/fixes/gate.json", "none")
    add("census.gate.n_cells", n_cells, "experiments/v3/fixes/gate.json", "none")

    ci_rows = []
    for list_id, cells in groups.items():
        ci_rows.extend(intervals_for(list_id, cells, workers))
    for row in ci_rows:
        stem = f"{row['list_id']}.ci.{row['method']}"
        add(f"{stem}.bits", row["bits"], "experiments/v3/fixes/ci_compare.csv", row["seed"])
        add(f"{stem}.name_raw_lo", row["name_raw_lo"], "experiments/v3/fixes/ci_compare.csv", row["seed"])
        add(f"{stem}.name_raw_hi", row["name_raw_hi"], "experiments/v3/fixes/ci_compare.csv", row["seed"])
        add(f"{stem}.name_lo", row["name_lo"], "experiments/v3/fixes/ci_compare.csv", row["seed"])
        add(f"{stem}.name_hi", row["name_hi"], "experiments/v3/fixes/ci_compare.csv", row["seed"])
        add(f"{stem}.cell_lo", row["cell_lo"], "experiments/v3/fixes/ci_compare.csv", row["cell_seed"])
        add(f"{stem}.cell_hi", row["cell_hi"], "experiments/v3/fixes/ci_compare.csv", row["cell_seed"])

    c1_bits = _mean_bits(census, lambda cell: published_width(cell["span"], 1))
    c1_area = _mean_area(census, lambda cell: published_width(cell["span"], 1))
    if abs(c1_bits - WIDTH_GATE) > 1e-9 or abs(c1_area - 1.4996381541311201) > 1e-9:
        print(f"C1 MISMATCH bits {c1_bits!r} area {c1_area!r}", flush=True)
        raise SystemExit(4)
    add("census.area.C1.bits", c1_bits, "experiments/v3/fixes/area_c1.csv", "none")
    add("census.area.C1.ratio", c1_area, "experiments/v3/fixes/area_c1.csv", "none")

    def width_bits(method):
        if method == "width-only exact":
            return width
        if method == "field box":
            return _snap(_mean_bits(census, lambda cell: field_width(cell["span"])))
        if method == "Padme":
            return _mean_bits(census, lambda cell: padme_array(cell["span"]))
        if method == "fixed p95":
            return _mean_bits(census, lambda cell: fixed_published(cell["span"], "p95"))
        c = int(method.split("=")[1])
        return _mean_bits(census, lambda cell, c=c: published_width(cell["span"], c))

    def width_area(method, k=None):
        if k is not None:
            return _mean_area(census, lambda cell, k=k: cell["span"] + (k / 2.0))
        if method == "width-only exact":
            return c1_area
        if method == "field box":
            return _mean_area(census, lambda cell: field_width(cell["span"]))
        if method == "Padme":
            return _mean_area(census, lambda cell: padme_array(cell["span"]))
        if method == "fixed p95":
            return _mean_area(census, lambda cell: fixed_published(cell["span"], "p95"))
        c = int(method.split("=")[1])
        return _mean_area(census, lambda cell, c=c: published_width(cell["span"], c))

    fresh = {}
    for k in (8, 32):
        for release in (1, 8):
            fresh[(k, release)] = float(np.mean([
                L.uniform_metrics(cell["span"], cell["prior"], k, release)["bits"] for cell in census
            ]))
    expected_fresh = {
        (8, 1): 2.6836911939374373,
        (8, 8): 4.549371998233728,
        (32, 1): 1.1274046224304441,
        (32, 8): 3.157710531421446,
    }
    for key, expected in expected_fresh.items():
        if abs(fresh[key] - expected) > 1e-9:
            print(f"UNIFORM MISMATCH {key} {fresh[key]!r}", flush=True)
            raise SystemExit(4)

    track_rows = []

    def add_track(track, defence, releases, bits, area, baseline):
        reduction = 100.0 * (baseline - bits) / baseline
        row = {
            "track": track,
            "defence": defence,
            "releases": releases,
            "bits": bits,
            "baseline_bits": baseline,
            "reduction_percent": reduction,
            "area_ratio": area,
        }
        track_rows.append(row)
        stem = f"census.track.{track}.{defence}.r{releases}"
        add(f"{stem}.bits", bits, "experiments/v3/fixes/tracks.csv", "none")
        add(f"{stem}.reduction_percent", reduction, "experiments/v3/fixes/tracks.csv", "none")
        add(f"{stem}.area_ratio", area, "experiments/v3/fixes/tracks.csv", "none")

    for method, label in (
        ("width-only exact", "width-only exact"),
        ("C=8", "width-class C=8"),
        ("C=32", "width-class C=32"),
        ("C=64", "width-class C=64"),
        ("Padme", "Padme"),
        ("fixed p95", "fixed p95"),
        ("field box", "field box"),
    ):
        add_track("width", label, 1, width_bits(label if label != "width-only exact" else "width-only exact"), width_area(label if label != "width-only exact" else "width-only exact"), width)
    for k in (8, 32):
        area = width_area("uniform", k)
        for release in (1, 8):
            add_track("width", f"uniform U(0,{k}) fresh", release, fresh[(k, release)], area, width)
            add_track("width", f"uniform U(0,{k}) stored", release, fresh[(k, 1)], area, width)

    centred_expected = {
        "width-class C=8": 4.545556960200871,
        "width-class C=32": 4.490970333127781,
        "width-class C=64": 4.484121268896873,
        "fixed p95": 4.491326286752621,
        "field box": 4.4722161871615285,
    }

    def published_for(cell, method):
        if method == "field box":
            return field_width(cell["span"])
        if method == "fixed p95":
            return fixed_published(cell["span"], "p95")
        return published_width(cell["span"], int(method.split("=")[1]))

    add_track("edge", "exact box", 1, exact, 1.0, exact)
    for method, expected in centred_expected.items():
        bits = _snap(_mean_bits(census, lambda cell, method=method: _centred(cell, published_for(cell, method))))
        if abs(bits - expected) > 1e-8:
            print(f"CENTRE MISMATCH {method} {bits!r}", flush=True)
            raise SystemExit(4)
        area = _mean_area(census, lambda cell, method=method: published_for(cell, method))
        add_track("edge", f"centred {method}", 1, bits, area, exact)

    stored_rows = []
    for list_id, cells in groups.items():
        _stored_draw_matches(cells[0], 8, LIST_SEEDS[list_id])
        for k in (8, 32):
            bits = float(np.mean([
                L.uniform_metrics(cell["span"], cell["prior"], k, 1)["bits"] for cell in cells
            ]))
            area = _mean_area(cells, lambda cell, k=k: cell["span"] + (k / 2.0))
            for release in (1, 8):
                stored_rows.append({
                    "list_id": list_id,
                    "k": k,
                    "releases": release,
                    "bits": bits,
                    "area_ratio": area,
                    "seed": "exact expectation; one stored draw checked at the list seed",
                })
                add(f"{list_id}.stored.U{k}.r{release}.bits", bits, "experiments/v3/fixes/stored_padding.csv", "exact")
                add(f"{list_id}.stored.U{k}.r{release}.area_ratio", area, "experiments/v3/fixes/stored_padding.csv", "exact")

    noise_rows = []
    expected_noise = {0.5: 3.397888960042309, 1.0: 3.3693920407277886, 2.0: 3.1584754792847263}
    for tolerance, expected in expected_noise.items():
        bits = float(np.mean([
            _noise_bits(padme_array(cell["span"]), cell["prior"], tolerance) for cell in census
        ]))
        if abs(bits - expected) > 1e-8:
            print(f"NOISE MISMATCH {tolerance} {bits!r}", flush=True)
            raise SystemExit(4)
        noise_rows.append({"defence": "Padme", "tolerance_px": tolerance, "bits": bits})
        add(f"census.noise.padme.pm{tolerance:g}.bits", bits, "experiments/v3/fixes/noise_padme.csv", "none")

    font_expected = {
        "DejaVuSans": 2.9774301656919344,
        "DejaVuSerif": 2.988113251147775,
        "LiberationSans": 2.796172421572546,
        "LiberationSerif": 2.643304006211638,
        "NotoSans": 2.912938375882982,
        "LiberationMono": 2.742827480563161,
    }
    grouped = {}
    for cell in census:
        bits = L.det_metrics(published_width(cell["span"], 8), cell["prior"])["bits"]
        top10 = L.summarise(L.det_metrics(published_width(cell["span"], 8), cell["prior"]), cell["prior"])["top10"]
        area = _area(cell["prior"], published_width(cell["span"], 8), cell["line_height"], cell["tight_area"])
        grouped.setdefault(cell["font"], []).append((bits, top10, area))
    if set(grouped) != set(font_expected):
        print(f"FONT SET {sorted(grouped)}", flush=True)
        raise SystemExit(4)
    font_rows = []
    for font, expected in font_expected.items():
        bits, top10, area = [float(np.mean(column)) for column in zip(*grouped[font])]
        if abs(bits - expected) > 1e-9:
            print(f"FONT MISMATCH {font} {bits!r}", flush=True)
            raise SystemExit(4)
        font_rows.append({"font": font, "method": "width-class C=8", "n_sizes": len(grouped[font]), "bits": bits, "top10": top10, "area_ratio": area})
        add(f"census.font.{font}.C8.bits", bits, "experiments/v3/fixes/font_family_c8.csv", "none")
        add(f"census.font.{font}.C8.top10", top10, "experiments/v3/fixes/font_family_c8.csv", "none")
        add(f"census.font.{font}.C8.area_ratio", area, "experiments/v3/fixes/font_family_c8.csv", "none")

    tables = {
        "ci": ci_rows,
        "tracks": track_rows,
        "stored": stored_rows,
        "noise": noise_rows,
        "font": font_rows,
        "area": [{"method": "width-class C=1", "bits": c1_bits, "area_ratio": c1_area, "n_cells": 18}],
        "gate": {"exact_box_bits": exact, "width_only_bits": width, "n_names": n_names, "n_cells": n_cells, "pass": True},
    }
    return lock, tables


def _write(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_outputs(lock, tables):
    HERE.mkdir(parents=True, exist_ok=True)
    _write(HERE / "ci_compare.csv", tables["ci"])
    _write(HERE / "tracks.csv", tables["tracks"])
    _write(HERE / "stored_padding.csv", tables["stored"])
    _write(HERE / "noise_padme.csv", tables["noise"])
    _write(HERE / "font_family_c8.csv", tables["font"])
    _write(HERE / "area_c1.csv", tables["area"])
    _write(HERE / "results.csv", lock)
    _write(HERE / "NUMBERS_LOCK.csv", lock)
    _write(ROOT / "NUMBERS_LOCK.csv", lock)
    (HERE / "gate.json").write_text(json.dumps(tables["gate"], indent=2) + "\n")


def render_groups(workers):
    census, prior = L.load_cells()
    gate_or_die(census, prior)
    _save_cells(HERE / "spans_census_2010.npz", census)
    intervals_for("census_2010", census, workers)
    lists = _lists_module()
    groups = {"census_2010": census}
    given, given_prior, ssa_meta = lists.load_ssa()
    groups["ssa_given"] = lists._cells(given, given_prior, workers)
    print(f"ssa_given n={ssa_meta['n']} sha={ssa_meta['sha256']}", flush=True)
    synthetic, synthetic_prior, synthetic_meta = lists.load_synthetic(given, given_prior)
    del given, given_prior
    groups["synthetic_full"] = lists._cells(synthetic, synthetic_prior, workers)
    print(f"synthetic_full n={synthetic_meta['n']} entropy={synthetic_meta['prior_entropy_bits']:.6f}", flush=True)
    del synthetic, synthetic_prior
    arezzo, arezzo_prior, arezzo_meta = lists.load_arezzo()
    groups["arezzo_surnames"] = lists._cells(arezzo, arezzo_prior, workers)
    print(f"arezzo_surnames n={arezzo_meta['n']} sha={arezzo_meta['sha256']}", flush=True)
    del arezzo, arezzo_prior
    (HERE / "sources.json").write_text(json.dumps({
        "ssa_given": {key: value for key, value in ssa_meta.items() if key != "strings"},
        "synthetic_full": synthetic_meta,
        "arezzo_surnames": {key: value for key, value in arezzo_meta.items() if key != "strings"},
    }, indent=2) + "\n")
    for list_id, cells in groups.items():
        _save_cells(HERE / f"spans_{list_id}.npz", cells)
    return groups


def groups_from_spans():
    groups = {}
    for list_id in LIST_SEEDS:
        path = HERE / f"spans_{list_id}.npz"
        if not path.is_file():
            raise SystemExit(f"missing {path}")
        groups[list_id] = load_cells(path)
    return groups


def main():
    workers = min(4, int(sys.argv[1]) if len(sys.argv) > 1 else 4)
    groups = render_groups(workers)
    lock, tables = build(groups, workers)
    write_outputs(lock, tables)
    print(f"wrote {len(lock)} locked numbers", flush=True)


if __name__ == "__main__":
    main()
