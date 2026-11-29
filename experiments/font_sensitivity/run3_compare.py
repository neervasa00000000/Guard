"""Compare baseline geometry with the alternate Liberation render."""
from __future__ import annotations

import csv
import json
import os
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
ALT_FONTS = {"LiberationSans", "LiberationMono"}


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


def padding_mean(bbox: np.ndarray, prior: np.ndarray) -> float:
    right, xl = classes.spans_from_bbox(bbox)
    shifts = np.arange(C, dtype=np.int64)
    base = np.int64(xl) - right.astype(np.int64)
    keys = (-((base[None, :] - shifts[:, None]) // C)).astype(np.int64)
    total = 0.0
    for shift in range(C):
        total += kclass_fixed.partition(prior, keys[shift])["entropy"]
    return total / C


def width_bits(bbox: np.ndarray, prior: np.ndarray) -> tuple[float, float, int]:
    right, xl = classes.spans_from_bbox(bbox)
    span = right - np.int64(xl)
    part = kclass_fixed.partition(prior, span)
    return part["entropy"], part["max_pointwise"], part["n_singletons"]


def four_bits(bbox: np.ndarray, prior: np.ndarray) -> tuple[float, float, int]:
    box = bbox.astype(np.int64)
    stacked = np.column_stack([box[:, 0] - 1, box[:, 1] - 1, box[:, 2] + 1, box[:, 3] + 1])
    _, key = np.unique(stacked, axis=0, return_inverse=True)
    part = kclass_fixed.partition(prior, key)
    return part["entropy"], part["max_pointwise"], part["n_singletons"]


def main() -> None:
    alt_path = OUT / "cache" / "geom_alt_liberation.npz"
    if not alt_path.is_file():
        raise SystemExit(f"missing {alt_path}")
    strings, prior, rank, cells = kclass_fixed.load_geometry()
    alt = np.load(alt_path, allow_pickle=False)
    alt_index = {
        (str(font), int(size)): i
        for i, (font, size) in enumerate(zip(alt["font"].tolist(), alt["size"].tolist()))
    }
    build_rows = []
    edge_rows = []
    for cell in cells:
        font, size = cell["font"], int(cell["size"])
        base_box = cell["bbox"]
        if font in ALT_FONTS:
            alt_box = alt["bbox"][alt_index[(font, size)]]
            changed = base_box != alt_box
            edge_rows.append({
                "font": font,
                "size_px": size,
                "n_left": int(changed[:, 0].sum()),
                "n_top": int(changed[:, 1].sum()),
                "n_right": int(changed[:, 2].sum()),
                "n_bottom": int(changed[:, 3].sum()),
                "n_any_edge": int(changed.any(axis=1).sum()),
                "n_ink_width": int(((base_box[:, 2] - base_box[:, 0]) != (alt_box[:, 2] - alt_box[:, 0])).sum()),
            })
            used = alt_box
        else:
            edge_rows.append({
                "font": font,
                "size_px": size,
                "n_left": 0,
                "n_top": 0,
                "n_right": 0,
                "n_bottom": 0,
                "n_any_edge": 0,
                "n_ink_width": 0,
            })
            used = base_box
        for label, box in (("baseline", base_box), ("alternate", used)):
            four, four_max, four_sing = four_bits(box, prior)
            width, width_max, width_sing = width_bits(box, prior)
            pad = padding_mean(box, prior)
            build_rows.append({
                "font": font,
                "size_px": size,
                "build": label,
                "four_edge_bits": f"{four:.10f}",
                "four_edge_max_pointwise": f"{four_max:.10f}",
                "four_edge_singletons": four_sing,
                "width_only_bits": f"{width:.10f}",
                "width_only_max_pointwise": f"{width_max:.10f}",
                "width_only_singletons": width_sing,
                "padding_c128_all_offset_bits": f"{pad:.10f}",
            })
    def mean_of(build, column):
        vals = [float(row[column]) for row in build_rows if row["build"] == build]
        return float(np.mean(vals))

    def sing_of(build):
        return int(sum(int(row["four_edge_singletons"]) for row in build_rows if row["build"] == build))

    for build in ("baseline", "alternate"):
        build_rows.append({
            "font": "ALL",
            "size_px": "all",
            "build": build,
            "four_edge_bits": f"{mean_of(build, 'four_edge_bits'):.10f}",
            "four_edge_max_pointwise": "",
            "four_edge_singletons": sing_of(build),
            "width_only_bits": f"{mean_of(build, 'width_only_bits'):.10f}",
            "width_only_max_pointwise": "",
            "width_only_singletons": "",
            "padding_c128_all_offset_bits": f"{mean_of(build, 'padding_c128_all_offset_bits'):.10f}",
        })
    write_csv(OUT / "run3_font_builds.csv", build_rows)
    write_csv(OUT / "run3_edge_changes.csv", edge_rows)
    meta_path = OUT / "cache" / "geom_alt_liberation.npz.json"
    hashes = json.loads(meta_path.read_text())["hashes"] if meta_path.is_file() else []
    hash_rows = []
    for item in hashes:
        hash_rows.append({
            "role": item["role"],
            "font": item["font"],
            "path": item["path"],
            "sha256": item["sha256"],
        })
    # Local copies of the alternate files, so the hash is tied to the bytes that were copied.
    local_alt = {
        "LiberationSans": ROOT / "research/original_names/fonts/context/fonts-liberation-1/LiberationSans-Regular.ttf",
        "LiberationMono": ROOT / "research/original_names/fonts/context/fonts-liberation-1/LiberationMono-Regular.ttf",
    }
    import hashlib
    for font, path in local_alt.items():
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        hash_rows.append({"role": "alternate_local_copy", "font": font, "path": str(path), "sha256": digest})
    write_csv(OUT / "run3_font_hashes.csv", hash_rows)
    sans16 = [
        row for row in build_rows
        if row["font"] == "LiberationSans" and str(row["size_px"]) == "16"
    ]
    top16 = next(row for row in edge_rows if row["font"] == "LiberationSans" and row["size_px"] == 16)
    summary = {
        "four_baseline": mean_of("baseline", "four_edge_bits"),
        "four_alternate": mean_of("alternate", "four_edge_bits"),
        "width_baseline": mean_of("baseline", "width_only_bits"),
        "width_alternate": mean_of("alternate", "width_only_bits"),
        "pad_baseline": mean_of("baseline", "padding_c128_all_offset_bits"),
        "pad_alternate": mean_of("alternate", "padding_c128_all_offset_bits"),
        "sing_baseline": sing_of("baseline"),
        "sing_alternate": sing_of("alternate"),
        "sans16": {row["build"]: row for row in sans16},
        "top16": top16,
        "width_changes": int(sum(row["n_ink_width"] for row in edge_rows)),
    }
    refuse(OUT / "run3_summary.json")
    (OUT / "run3_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({
        "four": [summary["four_baseline"], summary["four_alternate"]],
        "width": [summary["width_baseline"], summary["width_alternate"]],
        "pad": [summary["pad_baseline"], summary["pad_alternate"]],
        "sing": [summary["sing_baseline"], summary["sing_alternate"]],
        "sans16_top": top16["n_top"],
        "width_changes": summary["width_changes"],
    }))


if __name__ == "__main__":
    main()
