"""Score every built-in plugin on the 18 census cells.

Writes plugin_scores.csv. The exact plugin publishes the span, so its
mean must match the width-only gate (5.281303 bits) within 5 percent.
The four-edge box, 6.654311 bits, is not a width. Names are not written.
"""
import csv
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for candidate in (HERE.parent / "_import" / "scripts", HERE.parent / "scripts", Path("/opt/guard/v3/scripts")):
    if (candidate / "v3lib.py").is_file():
        sys.path.insert(0, str(candidate))
        break
sys.path.insert(0, str(HERE))
import v3lib as L
import plugins

PLUGINS = (
    {"defence": "exact"},
    {"defence": "width-class", "C": 8},
    {"defence": "width-class", "C": 32},
    {"defence": "width-class", "C": 64},
    {"defence": "padme"},
    {"defence": "fixed-p95"},
    {"defence": "field"},
)


def _label(params):
    if params["defence"] == "width-class":
        return f"width-class C={params['C']}"
    return params["defence"]


def main():
    cells, prior = L.load_cells()
    rows = []
    for params in PLUGINS:
        bits = []
        worst = []
        top10 = []
        area = []
        for cell in cells:
            width = plugins.publish_box(cell["span"], cell, params)
            scored = L.det_metrics(width, prior)
            point = L.summarise(scored, prior)
            bits.append(point["bits"])
            worst.append(point["worst_name"])
            top10.append(point["top10"])
            if params["defence"] == "exact":
                area.append(1.0)
            else:
                area.append(float((prior * np.asarray(width, dtype=np.float64) * cell["line_height"] / cell["tight_area"]).sum()))
        rows.append({
            "defence": _label(params),
            "bits": float(np.mean(bits)),
            "worst_name": float(np.mean(worst)),
            "top10": float(np.mean(top10)),
            "area_cost": float(np.mean(area)),
            "n_cells": len(cells),
        })
        print(rows[-1], flush=True)
    exact = rows[0]["bits"]
    if abs(exact - 5.281303) / 5.281303 > 0.05:
        raise SystemExit(f"exact width {exact} is outside 5 percent of 5.281303")
    with (HERE / "plugin_scores.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
