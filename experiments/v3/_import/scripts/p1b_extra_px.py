"""P1b add-on: extra black area in px^2 (published area minus tight box area, prior-weighted, 18-cell mean),
grids at phase 0 and averaged over all G*G phases, against width-class/Padme at the leak measured in P1a/P1b."""
import sys, csv
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); import v3lib as L
cells, p = L.load_cells(); res = {}
for g in (8, 16, 32, 64):
    e0 = []; ea = []
    for c in cells:
        t = c["tight_area"]
        _, a0 = L.grid_key(c["bbox"], g, 0, 0); e0.append(float((p * (a0 - t)).sum()))
        acc = 0.0
        for px in range(g):
            for py in range(g):
                _, a = L.grid_key(c["bbox"], g, px, py); acc += float((p * (a - t)).sum())
        ea.append(acc / (g * g))
    res[f"G={g}"] = (np.mean(e0), np.mean(ea))
det = {}
for c in cells:
    for m, (_k, a) in L.det_defences(c).items():
        det.setdefault(m, []).append(float((p * (a - c["tight_area"])).sum()))
P1 = {r["method"]: float(r["bits"]) for r in csv.DictReader(open(L.V3 / "results/p1_summary.csv")) if r["r"] == "1"}
G = {int(r["G"]): r for r in csv.DictReader(open(L.V3 / "results/p1b_grid_reconcile.csv"))}
wc = sorted((P1[m], np.mean(v)) for m, v in det.items() if m.startswith("width-class"))
b = np.array([x[0] for x in wc]); e = np.array([x[1] for x in wc])
rows = []
for g in (8, 16, 32, 64):
    for tag, bits, ex in (("phase0", float(G[g]["bits_phase0"]), res[f"G={g}"][0]), ("phase_avg", float(G[g]["bits_phase_avg"]), res[f"G={g}"][1])):
        w = float(np.interp(bits, b, e)); rows.append(dict(G=g, grid=tag, grid_bits=bits, grid_extra_px2=ex, wc_extra_px2_same_bits=w, ratio=ex / w))
for m in ("Padme", "width-class C=4", "width-class C=8", "width-class C=64", "field box", "fixed p95"):
    rows.append(dict(G="", grid=m, grid_bits=P1[m], grid_extra_px2=float(np.mean(det[m])), wc_extra_px2_same_bits="", ratio=""))
with open(L.V3 / "results/p1b_extra_px.csv", "w", newline="") as h:
    wr = csv.DictWriter(h, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
for r in rows: print({k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()})
