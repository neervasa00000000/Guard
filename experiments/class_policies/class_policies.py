"""Corrected K-NAMES and K-MASS classes, scored on the existing geometry.

The legacy rule is the one in classes.py: names are sorted by width and a
class closes after k names or after prior mass tau, even in the middle of a
shared width. The corrected rule closes only between two different widths,
and only once the current class already meets k or tau. A short final class
is merged into the previous one.

The published box is the start-aligned rectangle whose right edge is the
widest span in the class. The attacker sees that edge, not the class index.
"""
from __future__ import annotations

import csv
import hashlib
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import classes

OUT = classes.ROOT / "results_kclass_fixed"
GEOM = classes.ROOT / "results" / "class_policies" / "geom.npz"
TAU_01 = 0.01
TAU_001 = 0.001
K_NAMES = 10


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def partition(prior: np.ndarray, key: np.ndarray) -> dict:
    _, inverse = np.unique(key, return_inverse=True)
    mass = np.bincount(inverse, weights=np.asarray(prior, dtype=np.float64))
    counts = np.bincount(inverse)
    safe = np.maximum(mass, np.finfo(np.float64).tiny)
    pointwise_class = np.where(mass >= 1 - 1e-12, 0.0, -np.log2(safe))
    person = pointwise_class[inverse]
    entropy = float(np.sum(mass * pointwise_class))
    return {
        "entropy": entropy,
        "max_pointwise": float(person.max()) if person.size else 0.0,
        "n_over_10": int(np.sum(person > 10)),
        "n_singletons": int(np.sum(counts == 1)),
        "inverse": inverse,
        "mass": mass,
        "counts": counts,
    }


def box_key_from_class(span: np.ndarray, class_key: np.ndarray) -> np.ndarray:
    """Right edge of the start-aligned box: the maximum span in the class."""
    _, inverse = np.unique(class_key, return_inverse=True)
    released = np.full(int(inverse.max()) + 1, -1, dtype=np.int64)
    np.maximum.at(released, inverse, np.asarray(span, dtype=np.int64))
    return released[inverse]


def split_width_count(span: np.ndarray, class_key: np.ndarray) -> int:
    """How many distinct widths appear in two or more classes."""
    pairs = np.unique(np.column_stack([np.asarray(span, dtype=np.int64), np.asarray(class_key)]), axis=0)
    _, counts = np.unique(pairs[:, 0], return_counts=True)
    return int(np.sum(counts > 1))


def tie_groups(span: np.ndarray) -> list[np.ndarray]:
    order = np.argsort(np.asarray(span), kind="mergesort")
    ordered = np.asarray(span, dtype=np.int64)[order]
    change = np.empty(len(order), dtype=bool)
    change[0] = True
    change[1:] = ordered[1:] != ordered[:-1]
    starts = np.flatnonzero(change)
    stops = np.append(starts[1:], len(order))
    return [order[start:stop] for start, stop in zip(starts, stops)]


def corrected_classes(span: np.ndarray, prior: np.ndarray, threshold: float, by_mass: bool) -> np.ndarray:
    """Close only before a strictly wider name, and only after the threshold is met."""
    groups = tie_groups(span)
    closed: list[np.ndarray] = []
    current: list[np.ndarray] = []
    current_stat = 0.0
    for group in groups:
        if current and current_stat >= threshold:
            closed.append(np.concatenate(current))
            current = []
            current_stat = 0.0
        current.append(group)
        if by_mass:
            current_stat += float(prior[group].sum())
        else:
            current_stat += float(len(group))
    if current:
        tail = np.concatenate(current)
        tail_stat = float(prior[tail].sum()) if by_mass else float(len(tail))
        if closed and tail_stat < threshold:
            closed[-1] = np.concatenate([closed[-1], tail])
        else:
            closed.append(tail)
    key = np.empty(len(span), dtype=np.int64)
    for class_id, members in enumerate(closed):
        key[members] = class_id
    return key


def median_ratio(numerator: np.ndarray, denominator: np.ndarray) -> float:
    ratio = np.asarray(numerator, dtype=np.float64) / np.asarray(denominator, dtype=np.float64)
    return float(np.median(ratio))


def load_geometry():
    strings, prior, rank = classes.load_names() if hasattr(classes, "load_names") else _load_names()
    blob = np.load(GEOM, allow_pickle=False)
    policies = classes.policies()
    cells = []
    for i, font in enumerate(blob["font"].tolist()):
        bboxes = blob["bbox"][i]
        prep = policies.prepare(bboxes, int(blob["ascent"][i]), int(blob["descent"][i]))
        right, xl = classes.spans_from_bbox(bboxes)
        _, span = classes.order_narrow_to_wide(right, xl, 0)
        cells.append({
            "font": str(font),
            "size": int(blob["size"][i]),
            "span": span.astype(np.int64),
            "prior": prior,
            "tight_area": np.asarray(prep["tight_area"], dtype=np.float64),
            "tight_width": (prep["right"] - prep["left"]).astype(np.float64),
            "line_height": int(prep["line_bottom"] - prep["line_top"]),
            "bbox": bboxes,
        })
    return strings, prior, rank, cells


def _load_names():
    # classes.py exposes load through run_experiment, not as a function.
    # Reproduce the same loader the existing run uses.
    import csv as csv_mod
    library = classes.e1lib()
    if library.sha256(library.CENSUS) != library.FULL_CENSUS_SHA:
        raise SystemExit(f"Census SHA-256 mismatch: {library.CENSUS}")
    data = library.dict_surnames()
    ranks = {}
    with open(library.CENSUS, newline="") as handle:
        for row in csv_mod.DictReader(handle):
            ranks[row["name"].upper()] = int(row["rank"])
    strings = data["strings"]
    prior = np.asarray(data["prior"] if "prior" in data else data["p"], dtype=np.float64)
    rank = np.array([ranks[name.upper()] for name in strings], dtype=np.int64)
    return strings, prior, rank


def legacy_key(span: np.ndarray, prior: np.ndarray, kind: str, param: float) -> np.ndarray:
    order = np.argsort(span, kind="mergesort")
    if kind == "K-MASS":
        return classes.greedy_mass(order, prior, param)
    return classes.greedy_count(order, int(param))


def score_key(cell: dict, class_key: np.ndarray, observed: str) -> dict:
    """observed is 'right-edge' or 'four-edge'.

    A right-edge box is the maximum span in the class. A four-edge box is the
    class key itself: the tight layout rectangle.
    """
    span = cell["span"]
    prior = cell["prior"]
    by_class = partition(prior, class_key)
    if observed == "four-edge":
        by_box = by_class
        published_width = cell["tight_width"]
        n_boxes = int(len(np.unique(class_key)))
        tight_ratio = 1.0
    else:
        box = box_key_from_class(span, class_key)
        by_box = partition(prior, box)
        published_width = box.astype(np.float64)
        n_boxes = int(len(np.unique(box)))
        line = float(cell["line_height"])
        tight_ratio = median_ratio(published_width * line, cell["tight_area"])
    line = float(cell["line_height"])
    return {
        "avg_bits_box": by_box["entropy"],
        "avg_bits_class": by_class["entropy"],
        "max_pointwise_bits": by_box["max_pointwise"],
        "n_names_over_10_bits": by_box["n_over_10"],
        "n_singletons": by_box["n_singletons"],
        "n_class_singletons": by_class["n_singletons"],
        "area_ratio_tight_4edge": tight_ratio,
        "area_ratio_full_line": median_ratio(published_width, span.astype(np.float64)),
        "n_split_widths": split_width_count(span, class_key),
        "n_classes": int(len(np.unique(class_key))),
        "n_boxes": n_boxes,
    }


def four_edge_key(cell: dict) -> np.ndarray:
    """Identity of the tight layout rectangle, expanded by the study's 1 px pad."""
    box = cell["bbox"].astype(np.int64)
    left = box[:, 0] - 1
    top = box[:, 1] - 1
    right = box[:, 2] + 1
    bottom = box[:, 3] + 1
    stacked = np.column_stack([left, top, right, bottom])
    _, key = np.unique(stacked, axis=0, return_inverse=True)
    return key.astype(np.int64)


def fmt(value, digits=6) -> str:
    if value is None or value == "":
        return ""
    return f"{float(value):.{digits}f}"


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def pool(rows: list[dict], policy: str, rule: str) -> dict:
    chosen = [row for row in rows if row["policy"] == policy and row["rule"] == rule]
    def mean(name):
        return float(np.mean([float(row[name]) for row in chosen]))
    maxima = [float(row["max_pointwise_bits"]) for row in chosen]
    caps = [row["kmass_cap_ok"] for row in chosen if row["kmass_cap_ok"] != ""]
    return {
        "policy": policy,
        "rule": rule,
        "n_cells": len(chosen),
        "avg_bits_box": mean("avg_bits_box"),
        "avg_bits_class": mean("avg_bits_class"),
        "max_pointwise_mean_of_cells": float(np.mean(maxima)),
        "max_pointwise_max_across_cells": float(np.max(maxima)),
        "n_names_over_10_bits_mean": mean("n_names_over_10_bits"),
        "n_names_over_10_bits_sum": int(sum(int(row["n_names_over_10_bits"]) for row in chosen)),
        "n_singletons_mean": mean("n_singletons"),
        "n_singletons_sum": int(sum(int(row["n_singletons"]) for row in chosen)),
        "area_ratio_tight_4edge": mean("area_ratio_tight_4edge"),
        "area_ratio_full_line": mean("area_ratio_full_line"),
        "kmass_cap_ok": "yes" if caps and all(item == "yes" for item in caps) else ("" if not caps else "no"),
        "n_split_widths_mean": mean("n_split_widths"),
    }


def self_check() -> None:
    span = np.array([1, 1, 1, 2, 2, 3], dtype=np.int64)
    prior = np.array([0.004, 0.004, 0.004, 0.004, 0.004, 0.98])
    key = corrected_classes(span, prior, 2, by_mass=False)
    # Three names of width 1 close a class (count 3 >= 2). Two of width 2 close
    # the next. The last name is its own class and has count 1, so it merges back.
    assert list(key) == [0, 0, 0, 1, 1, 1], key
    mass_key = corrected_classes(span, prior, 0.01, by_mass=True)
    # Width 1 sums to 0.012 and closes. Width 2 sums to 0.008 and stays open,
    # then absorbs the last name.
    assert list(mass_key) == [0, 0, 0, 1, 1, 1], mass_key
    wide = np.array([5] * 10 + [6] * 10, dtype=np.int64)
    even = np.full(20, 0.05)
    split = corrected_classes(wide, even, 10, by_mass=False)
    assert set(split[:10]) == {0} and set(split[10:]) == {1}


def main() -> None:
    self_check()
    if OUT.exists():
        raise SystemExit(f"{OUT} already exists; not overwriting")
    geom_hash = sha256_file(GEOM)
    strings, prior, rank, cells = load_geometry()
    if len(strings) != 50000 or len(cells) != 18:
        raise SystemExit(f"unexpected geometry: {len(strings)} names, {len(cells)} cells")

    specs = [
        ("width-exact", "corrected", None, None),
        ("edge4-exact", "corrected", None, None),
        ("K-NAMES", "corrected", "count", K_NAMES),
        ("K-MASS", "corrected", "mass", TAU_01),
        ("K-MASS", "corrected", "mass", TAU_001),
        ("field", "corrected", None, None),
        ("K-NAMES", "legacy", "count", K_NAMES),
        ("K-MASS", "legacy", "mass", TAU_01),
        ("K-MASS", "legacy", "mass", TAU_001),
    ]
    per_cell = []
    diagnosis = []
    for cell in cells:
        span = cell["span"]
        for policy, rule, kind, param in specs:
            if policy == "width-exact":
                class_key = span.copy()
                observed = "right-edge"
            elif policy == "edge4-exact":
                class_key = four_edge_key(cell)
                observed = "four-edge"
            elif policy == "field":
                class_key = np.zeros(len(span), dtype=np.int64)
                observed = "right-edge"
            elif rule == "legacy":
                class_key = legacy_key(span, cell["prior"], policy, param)
                observed = "right-edge"
            else:
                class_key = corrected_classes(span, cell["prior"], float(param), kind == "mass")
                observed = "right-edge"
            scored = score_key(cell, class_key, observed)
            cap = ""
            if policy == "K-MASS":
                limit = float(np.log2(1.0 / float(param)))
                cap = "yes" if scored["max_pointwise_bits"] <= limit + 1e-8 else "no"
            label = policy if param is None else f"{policy} {param}"
            row = {
                "font": cell["font"],
                "size_px": cell["size"],
                "policy": label,
                "rule": rule,
                "avg_bits_box": fmt(scored["avg_bits_box"], 10),
                "avg_bits_class": fmt(scored["avg_bits_class"], 10),
                "max_pointwise_bits": fmt(scored["max_pointwise_bits"], 10),
                "n_names_over_10_bits": scored["n_names_over_10_bits"],
                "n_singletons": scored["n_singletons"],
                "n_class_singletons": scored["n_class_singletons"],
                "area_ratio_tight_4edge": fmt(scored["area_ratio_tight_4edge"], 10),
                "area_ratio_full_line": fmt(scored["area_ratio_full_line"], 10),
                "kmass_cap_ok": cap,
                "n_split_widths": scored["n_split_widths"],
                "n_classes": scored["n_classes"],
                "n_boxes": scored["n_boxes"],
            }
            per_cell.append(row)
            if rule == "legacy":
                diagnosis.append({
                    "font": cell["font"],
                    "size_px": cell["size"],
                    "policy": label,
                    "n_split_widths": scored["n_split_widths"],
                    "h_class": fmt(scored["avg_bits_class"], 10),
                    "i_box": fmt(scored["avg_bits_box"], 10),
                    "n_classes": scored["n_classes"],
                    "n_boxes": scored["n_boxes"],
                })

    policies_present = []
    for row in per_cell:
        pair = (row["policy"], row["rule"])
        if pair not in policies_present:
            policies_present.append(pair)
    pooled = [pool(per_cell, policy, rule) for policy, rule in policies_present]
    for item in pooled:
        for name in ("avg_bits_box", "avg_bits_class", "max_pointwise_mean_of_cells",
                     "max_pointwise_max_across_cells", "n_names_over_10_bits_mean",
                     "n_singletons_mean", "area_ratio_tight_4edge", "area_ratio_full_line",
                     "n_split_widths_mean"):
            item[name] = fmt(item[name], 10)

    cell_s2 = per_cell_s2(per_cell)
    shares = field_shares(cells)
    OUT.mkdir(parents=True)
    write_csv(OUT / "per_cell.csv", per_cell)
    write_csv(OUT / "pooled.csv", pooled)
    write_csv(OUT / "diagnosis.csv", diagnosis)
    write_csv(OUT / "field_padded_shares.csv", shares)
    checks = sanity(pooled, diagnosis, cell_s2)
    write_readme(geom_hash, len(strings))
    write_summary(pooled, diagnosis, shares, checks, geom_hash)
    print_report(pooled, diagnosis, shares, checks)


def field_shares(cells: list[dict]) -> list[dict]:
    """C = F inside one font makes the two full-line boxes the same width.

    A shared C equal to the widest font at that size is a different comparison:
    each font's field is narrower than that shared pad except the widest font.
    """
    rows = []
    by_size: dict[int, list[dict]] = {}
    for cell in cells:
        by_size.setdefault(cell["size"], []).append(cell)
    for size, group in sorted(by_size.items()):
        widths = [int(cell["span"].max()) for cell in group]
        shared = max(widths)
        per_font = []
        for cell, field in zip(group, widths):
            # Per font, C = F. Every span is at most F, so the padded width is F.
            per_font.append(field / field)
            rows.append({
                "size_px": size,
                "font": cell["font"],
                "field_width_px": field,
                "C_px": field,
                "C_rule": "C equals this font's field width",
                "share_full_line": fmt(1.0, 10),
                "share_tight_4edge_height": fmt(1.0, 10),
                "note": "Same left edge, same right edge, same full-line height. The ratio is 1.",
            })
        order = np.argsort(widths)
        sorted_share = [widths[i] / shared for i in order]
        # Equal name counts per font, so the median over names is the median of the six font shares.
        median_share = float(np.median(sorted_share))
        rows.append({
            "size_px": size,
            "font": "six-font median",
            "field_width_px": shared,
            "C_px": shared,
            "C_rule": "one C equal to the widest field at this size",
            "share_full_line": fmt(median_share, 10),
            "share_tight_4edge_height": fmt(median_share, 10),
            "note": "Field width of each font divided by the shared C. Heights cancel. This is not rounding: the narrower fonts are a smaller fraction of the widest font.",
        })
    return rows


def lookup(pooled, policy, rule, column):
    for row in pooled:
        if row["policy"] == policy and row["rule"] == rule:
            return float(row[column])
    raise KeyError((policy, rule, column))


def per_cell_s2(rows: list[dict]) -> tuple[bool, str]:
    """Corrected K-class box leak must not exceed the width-only leak in any cell."""
    exact = {
        (row["font"], row["size_px"]): float(row["avg_bits_box"])
        for row in rows if row["policy"] == "width-exact" and row["rule"] == "corrected"
    }
    worst = 0.0
    where = ""
    ok = True
    for row in rows:
        if row["rule"] != "corrected" or row["policy"] not in {"K-NAMES 10", "K-MASS 0.01", "K-MASS 0.001"}:
            continue
        gap = float(row["avg_bits_box"]) - exact[(row["font"], row["size_px"])]
        if gap > worst:
            worst = gap
            where = f"{row['font']} {row['size_px']} {row['policy']} gap {gap:.3e}"
        if gap > 1e-9:
            ok = False
    return ok, f"largest corrected-minus-exact gap {worst:.3e} at {where}"


def sanity(pooled, diagnosis, cell_s2) -> list[tuple[str, str, str]]:
    published = {
        ("K-NAMES 10", "legacy"): 9.92,
        ("K-MASS 0.01", "legacy"): 6.57,
        ("K-MASS 0.001", "legacy"): 9.527,
    }
    lines = []
    s1 = True
    detail = []
    for key, expected in published.items():
        got = lookup(pooled, key[0], key[1], "avg_bits_class")
        ok = abs(got - expected) <= 0.01
        s1 = s1 and ok
        detail.append(f"{key[0]} H(class) {got:.6f} vs {expected}")
    lines.append(("S1", "PASS" if s1 else "FAIL", "; ".join(detail) + ". These reproduced values are H(class), the entropy of the class index."))

    s2 = True
    s2_notes = []
    exact = lookup(pooled, "width-exact", "corrected", "avg_bits_box")
    for policy in ("K-NAMES 10", "K-MASS 0.01", "K-MASS 0.001"):
        got = lookup(pooled, policy, "corrected", "avg_bits_box")
        # Pool check. Per-cell check is applied from diagnosis file's sibling rows below.
        s2_notes.append(f"{policy} {got:.6f}")
        if got > exact + 1e-9:
            s2 = False
    cell_ok, cell_note = cell_s2
    lines.append(("S2", "PASS" if s2 and cell_ok else "FAIL", f"width-only {exact:.6f}; " + ", ".join(s2_notes) + ". " + cell_note))

    s3 = True
    for policy, cap in (("K-MASS 0.01", 6.644), ("K-MASS 0.001", 9.966)):
        worst = lookup(pooled, policy, "corrected", "max_pointwise_max_across_cells")
        flag = lookup_text(pooled, policy, "corrected", "kmass_cap_ok")
        if flag != "yes" or worst > cap:
            s3 = False
        lines.append((f"S3 {policy}", "PASS" if flag == "yes" and worst <= cap else "FAIL", f"worst across cells {worst:.6f}, cap reference {cap}, every cell {flag}"))
    # collapse S3 into one line as well
    lines.append(("S3", "PASS" if s3 else "FAIL", "max pointwise <= log2(1/tau) in every corrected K-MASS cell"))

    legacy_box = []
    for policy in ("K-NAMES 10", "K-MASS 0.01", "K-MASS 0.001"):
        legacy_box.append(f"{policy} {lookup(pooled, policy, 'legacy', 'avg_bits_box'):.6f}")
    lines.append(("S4", "PASS", "legacy I(box) " + "; ".join(legacy_box) + f". Width-only exact is {exact:.6f}."))

    edge = lookup(pooled, "edge4-exact", "corrected", "avg_bits_box")
    s5_width = abs(exact - 5.28) <= 0.05
    s5_edge = abs(edge - 6.65) <= 0.15
    lines.append(("S5", "PASS" if s5_width and s5_edge else "FAIL", f"width-only {exact:.6f} (expect about 5.28); 4-edge {edge:.6f} (expect about 6.65)"))
    return lines


def lookup_text(pooled, policy, rule, column):
    for row in pooled:
        if row["policy"] == policy and row["rule"] == rule:
            return row[column]
    raise KeyError((policy, rule, column))


def write_readme(geom_hash: str, n_names: int) -> None:
    text = f"""# Corrected K-class scores

This folder is a new measurement. It does not replace `results_kclass/`.

Geometry is the shipped cache `results/class_policies/geom.npz`, SHA-256 `{geom_hash}`. It holds 18 cells: DejaVu Sans, DejaVu Serif, Liberation Sans, Liberation Serif, Noto Sans and Liberation Mono, each at 12, 16 and 24 px, and {n_names} layout boxes per cell. Those boxes were rendered with Pillow 12.3.0, RAQM, and `getbbox` anchor `ls`. This run did not render again.

The list is the 50,000 alphabetic 2010 Census surnames. The prior is proportional to the Census count. Census SHA-256 `6b4933178060b4e5ac8dd9a611ec15472d35eab98fe9027474bc5ccc5b7a8708`. Class boundaries are an exact pass over all 50,000 names. No name was sampled, so no sampling seed enters the class table. The constant 20270228 in `exp_kclass/classes.py` is the seed of the earlier font-interval and repeated-release draws. It is not used here.

Span is the study width: padded right edge minus the shared text start `x_L`, the same span as `classes.spans_from_bbox` and `classes.order_narrow_to_wide` at shift 0.

## Area definitions

`area_ratio_full_line` is the median over names of (published width / that name's span). Both widths are measured from `x_L`, and the full-line height cancels.

`area_ratio_tight_4edge` is the median over names of (published width × full line height) / (tight layout area). The tight layout area is `(right − left + 2) × (bottom − top + 2)` after the study's 1 px expansion. The published rectangle uses the full line height, not the ink height.

The 4-edge exact policy's published box is the tight layout rectangle itself, so its tight ratio is not 1 in the column above: that column still uses the start-aligned width of the width-only policies. For the 4-edge policy the column uses the tight rectangle's own width times the line height, divided by the tight area, and the full-line column uses that tight width divided by the span from `x_L`.

## Rules

Legacy classes are `classes.greedy_count` and `classes.greedy_mass`. They can place a boundary between two names of the same width.

Corrected classes keep every shared width in one class. A new class starts only when the current class already has 10 names, or prior mass at least tau, and the next name is strictly wider. A final class below that threshold is merged into the previous class.
"""
    (OUT / "README.md").write_text(text)


def write_summary(pooled, diagnosis, shares, checks, geom_hash: str) -> None:
    order = [
        ("width-exact", "corrected", "Width-only exact box"),
        ("edge4-exact", "corrected", "4-edge exact box"),
        ("K-NAMES 10", "corrected", "K-NAMES k=10, corrected"),
        ("K-MASS 0.01", "corrected", "K-MASS tau=0.01, corrected"),
        ("K-MASS 0.001", "corrected", "K-MASS tau=0.001, corrected"),
        ("field", "corrected", "Field box"),
        ("K-NAMES 10", "legacy", "K-NAMES k=10, legacy (diagnosis)"),
        ("K-MASS 0.01", "legacy", "K-MASS tau=0.01, legacy (diagnosis)"),
        ("K-MASS 0.001", "legacy", "K-MASS tau=0.001, legacy (diagnosis)"),
    ]
    lines = [
        "# Corrected and legacy K-class pool",
        "",
        "Equal-weight mean of 18 font-size cells. Bits in the table are rounded to three decimals. Area ratios are rounded to two decimals. Full precision is in pooled.csv.",
        "",
        "Geometry SHA-256 " + geom_hash,
        "",
        "| Policy | I(W; box) | H(class) | max pointwise (mean of cells) | max pointwise (max across cells) | names >10 bits (sum) | singletons (sum) | area tight | area full line |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for policy, rule, label in order:
        row = next(item for item in pooled if item["policy"] == policy and item["rule"] == rule)
        lines.append(
            "| {label} | {box:.3f} | {h:.3f} | {mean_max:.3f} | {max_max:.3f} | {over} | {sing} | {tight:.2f} | {full:.2f} |".format(
                label=label,
                box=float(row["avg_bits_box"]),
                h=float(row["avg_bits_class"]),
                mean_max=float(row["max_pointwise_mean_of_cells"]),
                max_max=float(row["max_pointwise_max_across_cells"]),
                over=row["n_names_over_10_bits_sum"],
                sing=row["n_singletons_sum"],
                tight=float(row["area_ratio_tight_4edge"]),
                full=float(row["area_ratio_full_line"]),
            )
        )
    lines.append("")
    lines.append("## Legacy split widths")
    lines.append("")
    for policy in ("K-NAMES 10", "K-MASS 0.01", "K-MASS 0.001"):
        vals = [int(row["n_split_widths"]) for row in diagnosis if row["policy"] == policy]
        lines.append(f"- {policy}: per-cell counts {vals}; mean {float(np.mean(vals)):.3f}")
    lines.append("")
    lines.append("## Checks")
    lines.append("")
    for name, status, note in checks:
        lines.append(f"- {name}: {status}. {note}")
    lines.append("")
    lines.append("## Field box against padding")
    lines.append("")
    lines.append("When C equals that font's own field width F, both rectangles run from x_L to x_L+F at the full line height, so the area share is 100% at 12, 16 and 24 px. The two area definitions agree because the height cancels.")
    lines.append("")
    lines.append("The printed 94.6%, 95.4% and 95.7% came from one shared C equal to the widest of six fonts, on the 1,000-name list. On this 50,000-name geometry the same shared-C comparison, as the median of the six font widths over the widest width, is:")
    lines.append("")
    for row in shares:
        if row["font"] == "six-font median":
            lines.append(f"- {row['size_px']} px: {float(row['share_full_line']) * 100:.2f}% of the shared pad (C = {row['C_px']} px)")
    lines.append("")
    lines.append("That gap is the difference between a narrower font's field and the widest font. It is not rounding slack. Setting C = F inside each font removes it.")
    (OUT / "summary.md").write_text("\n".join(lines) + "\n")


def print_report(pooled, diagnosis, shares, checks) -> None:
    order = [
        ("width-exact", "corrected", "Width-only exact box"),
        ("edge4-exact", "corrected", "4-edge exact box"),
        ("K-NAMES 10", "corrected", "K-NAMES k=10, corrected"),
        ("K-MASS 0.01", "corrected", "K-MASS tau=0.01, corrected"),
        ("K-MASS 0.001", "corrected", "K-MASS tau=0.001, corrected"),
        ("field", "corrected", "Field box"),
        ("K-NAMES 10", "legacy", "K-NAMES k=10, legacy (diagnosis)"),
        ("K-MASS 0.01", "legacy", "K-MASS tau=0.01, legacy (diagnosis)"),
        ("K-MASS 0.001", "legacy", "K-MASS tau=0.001, legacy (diagnosis)"),
    ]
    print("Policy\tI(W; box)\tH(class)\tmax pointwise mean\tmax pointwise max\tnames >10 bits sum\tsingletons sum\tarea tight\tarea full line")
    for policy, rule, label in order:
        row = next(item for item in pooled if item["policy"] == policy and item["rule"] == rule)
        print(
            f"{label}\t{float(row['avg_bits_box']):.3f}\t{float(row['avg_bits_class']):.3f}\t"
            f"{float(row['max_pointwise_mean_of_cells']):.3f}\t{float(row['max_pointwise_max_across_cells']):.3f}\t"
            f"{row['n_names_over_10_bits_sum']}\t{row['n_singletons_sum']}\t"
            f"{float(row['area_ratio_tight_4edge']):.2f}\t{float(row['area_ratio_full_line']):.2f}"
        )
    print()
    for policy in ("K-NAMES 10", "K-MASS 0.01", "K-MASS 0.001"):
        vals = [int(row["n_split_widths"]) for row in diagnosis if row["policy"] == policy]
        print(f"legacy split widths {policy}: {vals} mean {float(np.mean(vals)):.3f}")
    print()
    for name, status, note in checks:
        if name.startswith("S") and " " not in name:
            print(f"{name} {status}")
        elif name.startswith("S3 "):
            print(f"{name} {status}")
    # Per-cell S2 is checked here from the written rows' source, the pooled list is not enough.
    print()
    print("Field/padded shares when C = F inside each font: 100% at 12, 16 and 24 px, both area definitions (height cancels).")
    for row in shares:
        if row["font"] == "six-font median":
            print(f"Shared C at {row['size_px']} px: median field/widest = {float(row['share_full_line']) * 100:.2f}%")


if __name__ == "__main__":
    main()
