"""P1a: average, min-entropy, worst-name, tail-mass and singleton metrics for every defence (18 cells x 50,000 names)."""
import sys, csv, json
from pathlib import Path
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); import v3lib as L
OUT = L.V3 / "results"; OUT.mkdir(exist_ok=True)
FIELDS = ["bits", "min_entropy", "worst_name", "mass_over_10", "names_over_10", "singletons", "top1", "top10", "area_cost"]

def cell_rows(i):
    cells, p = L.load_cells(); c = cells[i]; rows = []
    for name, (key, area) in L.det_defences(c).items():
        s = L.summarise(L.det_metrics(key, p), p)
        s["area_cost"] = float((p * area / c["tight_area"]).sum())
        rows.append(dict(method=name, r=1, cell=i, **s))
    for k in L.UNIFORM_KS:
        for r in L.RELEASES:
            s = L.uniform_metrics(c["span"], p, k, r)
            s["top10"] = float("nan"); s["top1"] = float("nan")
            s["area_cost"] = float((p * (c["span"] + k / 2) * c["line_height"] / c["tight_area"]).sum())
            rows.append(dict(method=f"uniform U(0,{k})", r=r, cell=i, **{f: s[f] for f in FIELDS}))
    return rows

if __name__ == "__main__":
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 6) as pool: allrows = sum(pool.map(cell_rows, range(18)), [])
    with open(OUT / "p1_per_cell.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=["method", "r", "cell"] + FIELDS); w.writeheader(); w.writerows(allrows)
    keys = []
    for row in allrows:
        if (row["method"], row["r"]) not in keys: keys.append((row["method"], row["r"]))
    summary = []
    for m, r in keys:
        g = [x for x in allrows if x["method"] == m and x["r"] == r]
        d = dict(method=m, r=r)
        for f in FIELDS: d[f] = float(np.mean([x[f] for x in g]))
        d["worst_name_max_cell"] = float(max(x["worst_name"] for x in g))
        d["singletons_total"] = int(sum(x["singletons"] for x in g))
        summary.append(d)
    with open(OUT / "p1_summary.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(summary[0].keys())); w.writeheader(); w.writerows(summary)
    for d in summary: print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items()})
