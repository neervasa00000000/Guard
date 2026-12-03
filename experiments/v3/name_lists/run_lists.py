"""Other name lists, same 18 cells and the same defence subset.

Lists
  ssa_given        top 50,000 US given names, all years and both sexes pooled
  synthetic_full   50,000 highest products of a public given-name prior and the
                   2010 census surname prior
  arezzo_surnames  surnames counted in the municipality of Arezzo, Italy

No name string is written. Official SSA is tried first. If that host refuses
the connection, the job uses the SSA names.zip stored beside the SSA readme in
a public mirror and records that fallback.
"""
import csv
import hashlib
import io
import json
import sys
import time
import urllib.request
import zipfile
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

DRAWS = 1000
SEED = 20261205
UA = "guard-v3-name-lists/1.0 (academic redaction benchmark; public frequency files; no documents)"
DET = (
    "exact box",
    "width-class C=8",
    "width-class C=32",
    "width-class C=64",
    "Padme",
    "fixed p95",
    "field box",
)
UNIFORMS = ((8, 1), (8, 8), (32, 1), (32, 8))
SSA_OFFICIAL = "https://www.ssa.gov/oact/babynames/names.zip"
SSA_MIRROR = "https://raw.githubusercontent.com/hackerb9/ssa-baby-names/main/raw-data/names.zip"
AREZZO_URL = "https://sit.comune.arezzo.it/metarepo2/api/datasets/statcognomi/resources/247/DATA"

_STRINGS = None


def _init_strings(strings):
    global _STRINGS
    _STRINGS = strings


def _fetch(url, timeout=180):
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        status = getattr(response, "status", 200)
        payload = response.read()
    if status != 200:
        raise RuntimeError(f"HTTP {status}")
    return payload


def _sha(payload):
    return hashlib.sha256(payload).hexdigest()


def _title_counts(pairs):
    """Merge counts after case-folding. The render string is title case."""
    totals = {}
    for name, count in pairs:
        key = name.casefold()
        totals[key] = totals.get(key, 0) + int(count)
    ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    strings = [name.title() for name, _count in ranked]
    counts = np.array([count for _name, count in ranked], dtype=np.float64)
    return strings, counts


def _prior(counts):
    total = float(counts.sum())
    if total <= 0:
        raise RuntimeError("prior total is zero")
    return counts / total


def _entropy(prior):
    kept = prior[prior > 0]
    return float(-(kept * np.log2(kept)).sum())


def load_ssa():
    used = SSA_OFFICIAL
    fallback = None
    try:
        payload = _fetch(SSA_OFFICIAL)
        if not payload.startswith(b"PK"):
            raise RuntimeError("official response was not a zip")
    except Exception as exc:
        fallback = f"{type(exc).__name__}"
        used = SSA_MIRROR
        payload = _fetch(SSA_MIRROR)
        if not payload.startswith(b"PK"):
            raise RuntimeError("mirror response was not a zip")
    archive = zipfile.ZipFile(io.BytesIO(payload))
    totals = {}
    files = [name for name in archive.namelist() if Path(name).name.lower().startswith("yob") and name.lower().endswith(".txt")]
    if len(files) < 50:
        raise RuntimeError(f"expected yearly SSA files, found {len(files)}")
    for name in files:
        for line in archive.read(name).decode("ascii").splitlines():
            if not line.strip():
                continue
            given, _sex, count = line.split(",")[:3]
            if not given.isalpha():
                continue
            key = given.casefold()
            totals[key] = totals.get(key, 0) + int(count)
    ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0]))[:50000]
    strings = [name.title() for name, _count in ranked]
    prior = _prior(np.array([count for _name, count in ranked], dtype=np.float64))
    meta = {
        "list_id": "ssa_given",
        "kind": "given names",
        "url": used,
        "official_url": SSA_OFFICIAL,
        "fallback": fallback,
        "licence": "Work of the US Social Security Administration. A United States government work is not subject to copyright under 17 USC 105.",
        "sha256": _sha(payload),
        "yearly_files": len(files),
        "n": len(strings),
        "prior": "sum of national counts across every yobYYYY.txt file and both sexes; alphabetic names; top 50000; title case",
        "prior_entropy_bits": _entropy(prior),
        "mirror_note": "The mirror file is the names.zip published next to the SSA NationalReadMe in hackerb9/ssa-baby-names. The repository code is LGPL-2.1. This job downloads only that zip.",
    }
    return strings, prior, meta


def load_arezzo():
    payload = _fetch(AREZZO_URL)
    if not payload.startswith(b"PK"):
        raise RuntimeError("Arezzo response was not a zip")
    archive = zipfile.ZipFile(io.BytesIO(payload))
    licence_files = [name for name in archive.namelist() if "CCBY" in Path(name).name.upper() or "LICEN" in Path(name).name.upper()]
    if not licence_files:
        raise RuntimeError("Arezzo zip has no bundled licence file")
    csv_names = [name for name in archive.namelist() if name.endswith("StatisticaCognomi2017.csv") and "RISORSE" in name]
    if not csv_names:
        raise RuntimeError("Arezzo zip has no surname table")
    csv_name = csv_names[0]
    text = archive.read(csv_name)
    try:
        decoded = text.decode("utf-8")
    except UnicodeDecodeError:
        decoded = text.decode("latin-1")
    totals = {}
    rows = 0
    for line in decoded.splitlines():
        if not line.strip():
            continue
        parts = line.split(";")
        if len(parts) < 3:
            continue
        raw_name = parts[0].strip()
        if not raw_name or not all(ch.isalpha() or ch in " '-" for ch in raw_name):
            continue
        count = int(parts[2].strip().replace(".", "").split(",")[0])
        if count <= 0:
            continue
        key = raw_name.casefold()
        totals[key] = totals.get(key, 0) + count
        rows += 1
    strings, counts = _title_counts(totals.items())
    prior = _prior(counts)
    meta = {
        "list_id": "arezzo_surnames",
        "kind": "surnames",
        "url": AREZZO_URL,
        "catalog_id": "c_a390-statcognomi-1",
        "publisher": "Comune di Arezzo",
        "title": "Statistica sulla frequenza dei cognomi censiti nel Comune di Arezzo al 31/12/2017",
        "modified": "2018-07-03",
        "licence_in_bundle": "Creative Commons Attribution 2.0 Italy (CC BY 2.0 IT), file bundled in the zip",
        "licence_portal": "The data.europa.eu distribution is labelled CC BY 4.0",
        "attribution": "Comune di Arezzo, Statistica sulla frequenza dei cognomi censiti nel Comune di Arezzo al 31/12/2017, modified 2018-07-03.",
        "population": "One Italian municipality, not a national surname list. A national bulk file with a clear licence was not available: the INE site states CC BY 4.0 for its own statistics, and the old bulk surname URLs returned 404.",
        "sha256": _sha(payload),
        "source_rows": rows,
        "n": len(strings),
        "prior": "sum of the count field over repeated spellings; the middle flag is ignored; title case",
        "prior_entropy_bits": _entropy(prior),
        "licence_files": [Path(name).name for name in licence_files],
    }
    return strings, prior, meta


def load_synthetic(given, given_prior):
    census = L._mod("e1lib_names", L.REPO / "research/main_sweep/lib.py").dict_surnames()
    surnames = list(census["strings"])
    surname_prior = np.asarray(census["p"], dtype=np.float64)
    surname_prior = surname_prior / surname_prior.sum()
    order_g = np.argsort(-np.asarray(given_prior))
    order_s = np.argsort(-surname_prior)
    n_given, n_sur, keep = 1000, 5000, 50000
    pg = np.asarray(given_prior, dtype=np.float64)[order_g[:n_given]]
    ps = surname_prior[order_s[:n_sur]]
    given_s = [given[int(i)] for i in order_g[:n_given]]
    sur_s = [surnames[int(i)] for i in order_s[:n_sur]]
    best_score = best_i = best_j = None
    step = 25
    for start in range(0, pg.size, step):
        block = pg[start:start + step, None] * ps[None, :]
        flat = np.ascontiguousarray(block).reshape(-1)
        if best_score is None:
            sel = np.argpartition(flat, -keep)[-keep:]
            best_score = flat[sel]
            best_i = sel // ps.size + start
            best_j = sel % ps.size
            continue
        merged = np.concatenate([best_score, flat])
        sel = np.argpartition(merged, -keep)[-keep:]
        n_old = best_score.size
        chosen_i = np.empty(keep, dtype=np.int64)
        chosen_j = np.empty(keep, dtype=np.int64)
        old = sel < n_old
        chosen_i[old] = best_i[sel[old]]
        chosen_j[old] = best_j[sel[old]]
        local = sel[~old] - n_old
        chosen_i[~old] = local // ps.size + start
        chosen_j[~old] = local % ps.size
        best_score = merged[sel]
        best_i, best_j = chosen_i, chosen_j
    strings = [f"{given_s[int(i)]} {sur_s[int(j)]}" for i, j in zip(best_i, best_j)]
    prior = best_score / best_score.sum()
    meta = {
        "list_id": "synthetic_full",
        "kind": "synthetic full names",
        "n": len(strings),
        "construction": "Independent product of the top 1000 SSA given-name priors and the top 5000 of the census top-50000 surname priors. The 50000 largest products are kept and renormalized. This is the head of the product, not a draw from it.",
        "licence": "SSA given names: US government work, 17 USC 105. Surnames: US Census Bureau 2010 surnames, US government work.",
        "census_sha256": L._mod("e1lib_names", L.REPO / "research/main_sweep/lib.py").sha256(
            L._mod("e1lib_names", L.REPO / "research/main_sweep/lib.py").CENSUS
        ),
        "prior_entropy_bits": _entropy(prior),
    }
    return strings, prior, meta


def _specs():
    blob = np.load(L.REPO / "results/class_policies/geom_shipped.npz")
    return [(str(font), int(size)) for font, size in zip(blob["font"].tolist(), blob["size"])]


def _render_one(spec):
    font_name, size = spec
    engine = L._mod("e1lib_render", L.REPO / "research/main_sweep/lib.py")
    face = engine.font(font_name, size)
    try:
        boxes = np.array([face.getbbox(word, anchor="ls") for word in _STRINGS], dtype=np.int32)
    except Exception as exc:
        raise RuntimeError(f"render failed for {font_name} {size}: {type(exc).__name__}") from None
    ascent, descent = face.getmetrics()
    return font_name, size, boxes, int(ascent), int(descent)


def _cells(strings, prior, workers):
    policies = L._mod("pol_names", L.REPO / "research/main_sweep/policies.py")
    classes = L._mod("classes_names", L.REPO / "experiments/class_policies/classes.py")
    specs = _specs()
    with Pool(workers, initializer=_init_strings, initargs=(strings,)) as pool:
        rendered = pool.map(_render_one, specs)
    cells = []
    for font_name, size, boxes, ascent, descent in rendered:
        prepared = policies.prepare(boxes, ascent, descent)
        right, left = classes.spans_from_bbox(boxes)
        _order, span = classes.order_narrow_to_wide(right, left, 0)
        cells.append({
            "font": font_name,
            "size": size,
            "span": span.astype(np.int64),
            "prior": prior,
            "bbox": boxes.astype(np.int64),
            "tight_area": np.asarray(prepared["tight_area"], dtype=np.float64),
            "line_height": int(prepared["line_bottom"] - prepared["line_top"]),
        })
    return cells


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


def _quant(samples):
    low, high = np.quantile(np.asarray(samples, dtype=np.float64), [0.025, 0.975])
    return float(low), float(high)


def _uniform_top10(span, prior, k, release):
    index = top10_index(span, prior)
    total = 0.0
    weight_sum = 0.0
    denom = float((k + 1) ** release)
    for lo in range(k + 1):
        for hi in range(lo, k + 1):
            weight = L.nmin(hi - lo, release) / denom
            total += weight * top10_from_index(index, span + hi - k, span + lo)
            weight_sum += weight
    if abs(weight_sum - 1.0) > 1e-6:
        raise RuntimeError("uniform release weights do not sum to 1")
    return float(total)


def _score_cell(cell, seed):
    prior = cell["prior"]
    rows = []
    labels = []
    chosen = {name: pair for name, pair in L.det_defences(cell).items() if name in DET}
    for name in DET:
        key, _area = chosen[name]
        scored = L.det_metrics(key, prior)
        point = L.summarise(scored, prior)
        rows.append({
            "font": cell["font"],
            "size": cell["size"],
            "method": name,
            "r": 1,
            "bits": point["bits"],
            "worst_name": point["worst_name"],
            "p99": float(np.quantile(scored["per_name"], 0.99)),
            "top10": point["top10"],
        })
        labels.append(key)
    draws = _bits_draws(labels, prior, seed)
    for k, release in UNIFORMS:
        scored = L.uniform_metrics(cell["span"], prior, k, release)
        rows.append({
            "font": cell["font"],
            "size": cell["size"],
            "method": f"uniform U(0,{k})",
            "r": release,
            "bits": scored["bits"],
            "worst_name": scored["worst_name"],
            "p99": float(np.quantile(scored["per_name"], 0.99)),
            "top10": _uniform_top10(cell["span"], prior, k, release),
        })
    return rows, draws


_CELLS = None
_LIST_SEED = None


def _init_cells(cells, seed):
    global _CELLS, _LIST_SEED
    _CELLS = cells
    _LIST_SEED = seed


def _cell_job(index):
    rows, draws = _score_cell(_CELLS[index], _LIST_SEED + index)
    for row in rows:
        row["cell"] = index
    return rows, draws


def _cell_interval(values, rng):
    values = np.asarray(values, dtype=np.float64)
    if np.isnan(values).any():
        return float("nan"), float("nan")
    sampled = values[rng.integers(0, values.size, size=(DRAWS, values.size))].mean(axis=1)
    return _quant(sampled)


def score_list(list_id, strings, prior, workers, seed):
    started = time.perf_counter()
    cells = _cells(strings, prior, workers)
    print(f"{list_id} rendered {len(cells)} cells in {time.perf_counter() - started:.1f}s", flush=True)
    started = time.perf_counter()
    with Pool(workers, initializer=_init_cells, initargs=(cells, seed)) as pool:
        parts = pool.map(_cell_job, range(len(cells)))
    print(f"{list_id} scored in {time.perf_counter() - started:.1f}s", flush=True)
    rows = []
    for index, (block, _draws) in enumerate(parts):
        for row in block:
            row["list_id"] = list_id
            row["n_names"] = int(prior.size)
            rows.append(row)
    det_names = [name for name in DET]
    stacked = np.stack([draws for _rows, draws in parts], axis=0).mean(axis=0)
    name_ci = {det_names[i]: _quant(stacked[i]) for i in range(len(det_names))}
    keys = []
    for row in rows:
        key = (row["method"], int(row["r"]))
        if key not in keys:
            keys.append(key)
    rng = np.random.Generator(np.random.PCG64(seed + 10007))
    summary = []
    for method, release in keys:
        group = [row for row in rows if row["method"] == method and int(row["r"]) == release]
        out = {
            "list_id": list_id,
            "method": method,
            "r": release,
            "n_names": int(prior.size),
            "n_cells": len(group),
            "draws": DRAWS,
        }
        for field in ("bits", "worst_name", "p99", "top10"):
            values = [row[field] for row in group]
            out[field] = float(np.mean(values))
            low, high = _cell_interval(values, rng)
            out[f"{field}_cell_lo"] = low
            out[f"{field}_cell_hi"] = high
        if release == 1 and method in name_ci:
            out["bits_name_lo"], out["bits_name_hi"] = name_ci[method]
        else:
            out["bits_name_lo"] = float("nan")
            out["bits_name_hi"] = float("nan")
        summary.append(out)
        print(
            f"{list_id} {method} r={release} bits={out['bits']:.4f} "
            f"worst={out['worst_name']:.3f} p99={out['p99']:.3f} top10={out['top10']:.4f}",
            flush=True,
        )
    return rows, summary


def _write(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    workers = min(4, int(sys.argv[1]) if len(sys.argv) > 1 else 4)
    HERE.mkdir(parents=True, exist_ok=True)
    sources = []
    per_cell = []
    summary = []
    try:
        given, given_prior, ssa_meta = load_ssa()
    except Exception as exc:
        sources.append({"list_id": "ssa_given", "skipped": type(exc).__name__})
        given = None
        print(f"SKIP ssa_given {type(exc).__name__}", flush=True)
    else:
        sources.append(ssa_meta)
        rows, summed = score_list("ssa_given", given, given_prior, workers, SEED + 11)
        per_cell.extend(rows)
        summary.extend(summed)
        try:
            strings, prior, meta = load_synthetic(given, given_prior)
            sources.append(meta)
            rows, summed = score_list("synthetic_full", strings, prior, workers, SEED + 23)
            per_cell.extend(rows)
            summary.extend(summed)
        except Exception as exc:
            sources.append({"list_id": "synthetic_full", "skipped": type(exc).__name__})
            print(f"SKIP synthetic_full {type(exc).__name__}", flush=True)
    try:
        strings, prior, meta = load_arezzo()
        sources.append(meta)
        rows, summed = score_list("arezzo_surnames", strings, prior, workers, SEED + 37)
        per_cell.extend(rows)
        summary.extend(summed)
    except Exception as exc:
        sources.append({"list_id": "arezzo_surnames", "skipped": type(exc).__name__})
        print(f"SKIP arezzo_surnames {type(exc).__name__}", flush=True)
    (HERE / "sources.json").write_text(json.dumps(sources, indent=2) + "\n")
    if not summary:
        raise SystemExit("every name list failed")
    _write(HERE / "per_cell.csv", per_cell)
    _write(HERE / "results.csv", summary)


if __name__ == "__main__":
    main()
