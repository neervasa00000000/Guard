"""P1b: why old sampled grid numbers (V1 main sweep) differ from the new benchmark grid numbers.
Old sweep: pen position drawn per target in x [64,1024), y [64,960); grid fixed to the page; attacker knows the pen.
New benchmark: pen at the origin for every name (grid phase 0). Area: old = median ratio over targets; new = prior-weighted mean."""
import sys, csv
from pathlib import Path
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); import v3lib as L
OUT = L.V3 / "results"

def wmedian(x, w):
    o = np.argsort(x); c = np.cumsum(w[o]); return float(x[o][np.searchsorted(c, c[-1] / 2)])

def cell_job(args):
    i, g = args
    cells, p = L.load_cells(); c = cells[i]; bb = c["bbox"]; tight = c["tight_area"]
    bits = []; BIN = 1e-3; hist = np.zeros(int(200 / BIN)); mean_acc = 0.0
    for px in range(g):
        for py in range(g):
            key, area = L.grid_key(bb, g, px, py)
            bits.append(L.det_metrics(key, p)["bits"])
            r = area / tight; mean_acc += float((p * r).sum()) / (g * g)
            hist += np.bincount(np.minimum((r / BIN).astype(np.int64), hist.size - 1), weights=p / (g * g), minlength=hist.size)
    cum = np.cumsum(hist); med_avg = (np.searchsorted(cum, cum[-1] / 2) + 0.5) * BIN
    key0, area0 = L.grid_key(bb, g, 0, 0)
    r0 = area0 / tight
    return dict(cell=i, G=g, bits_phase0=L.det_metrics(key0, p)["bits"], bits_phase_avg=float(np.mean(bits)),
                mean_area_phase0=float((p * r0).sum()), median_area_phase0=wmedian(r0, p),
                mean_area_phase_avg=mean_acc, median_area_phase_avg=float(med_avg),
                bits_phase_min=float(np.min(bits)), bits_phase_max=float(np.max(bits)))

if __name__ == "__main__":
    jobs = [(i, g) for g in (8, 16, 32, 64) for i in range(18)]
    jobs.sort(key=lambda j: -j[1])
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 6) as pool: rows = pool.map(cell_job, jobs, chunksize=1)
    rows.sort(key=lambda r: (r['G'], r['cell']))
    with open(OUT / "p1b_grid_per_cell.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    old = {8: (3.30, 1.60), 16: (2.19, 2.45), 32: (1.28, 4.38), 64: (0.67, 10.04)}
    summ = []
    for g in (8, 16, 32, 64):
        rr = [r for r in rows if r["G"] == g]
        d = dict(G=g, old_bits=old[g][0], old_median_area=old[g][1])
        for k in ("bits_phase0", "bits_phase_avg", "mean_area_phase0", "median_area_phase0", "mean_area_phase_avg", "median_area_phase_avg", "bits_phase_min", "bits_phase_max"):
            d[k] = float(np.mean([r[k] for r in rr]))
        summ.append(d); print({k: round(v, 3) if isinstance(v, float) else v for k, v in d.items()})
    with open(OUT / "p1b_grid_reconcile.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(summ[0])); w.writeheader(); w.writerows(summ)
