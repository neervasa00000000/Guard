"""P2a: weaker attackers on every defence.
wrong prior : attacker ranks with a uniform prior over the same 50,000 names (truth still drawn from the Census prior). 18 cells.
font unknown: attacker knows size, text start and list, but not which of the six fonts; font uniform and independent of the name.
              It observes the published span (width defences) or the four-edge / tile tuple (exact, grids). Per size, 3 sizes.
Bits = I(name; box) with the font marginalised. Top-10 = attacker's Bayes ranking."""
import sys, csv
from pathlib import Path
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); import v3lib as L
OUT = L.V3 / "results"

def width_keys(c):
    d = L.det_defences(c); out = {}
    for m, (key, _a) in d.items():
        out[m] = key
    return out

def wrong_prior_cell(i):
    cells, p = L.load_cells(); c = cells[i]; q = np.full(p.size, 1.0 / p.size); rows = []
    for m, key in width_keys(c).items():
        r = L.det_metrics(key, p, q)
        rows.append(dict(cell=i, method=m, r=1, top1=r["top"][1], top10=r["top"][10]))
    for k in L.UNIFORM_KS:
        for rr in L.RELEASES:
            s = L.uniform_metrics(c["span"], p, k, rr, q)
            rows.append(dict(cell=i, method=f"uniform U(0,{k})", r=rr, top1=float("nan"), top10=s["top10_uniform_attacker"]))
    return rows

def font_unknown_size(size):
    cells, p = L.load_cells(); cs = [c for c in cells if c["size"] == size]; n = p.size; rows = []
    keys = [width_keys(c) for c in cs]
    for m in keys[0]:
        ys = []
        for kd in keys:
            k = np.asarray(kd[m]); ys.append(k if k.ndim == 2 else k[:, None])
        allk = np.concatenate(ys, axis=0)
        _, yid = np.unique(allk, axis=0, return_inverse=True)
        x = np.tile(np.arange(n), len(cs)); w = np.full(x.size, 1.0 / len(cs))
        r = L.channel(x, yid.ravel(), w, p)
        rows.append(dict(size=size, method=m, r=1, bits=r["bits"], min_entropy=r["min_entropy"],
                         worst_name=float(r["per_name"].max()), mass_over_10=float(p[r["per_name"] > 10].sum()),
                         top1=r["top"][1], top10=r["top"][10]))
    for k in L.UNIFORM_KS:   # one release only
        xs, ys, ws = [], [], []
        for c in cs:
            for u in range(k + 1):
                xs.append(np.arange(n)); ys.append(c["span"] + u); ws.append(np.full(n, 1.0 / (len(cs) * (k + 1))))
        x = np.concatenate(xs); y = np.concatenate(ys); w = np.concatenate(ws)
        # merge duplicate (x, y) entries (two fonts can give the same width)
        key = x * 10**6 + y; uk, inv = np.unique(key, return_inverse=True); w = np.bincount(inv, weights=w)
        x = uk // 10**6; y = uk % 10**6
        r = L.channel(x, y, w, p)
        rows.append(dict(size=size, method=f"uniform U(0,{k})", r=1, bits=r["bits"], min_entropy=r["min_entropy"],
                         worst_name=float(r["per_name"].max()), mass_over_10=float(p[r["per_name"] > 10].sum()),
                         top1=r["top"][1], top10=r["top"][10]))
    return rows

def write(path, rows):
    with open(path, "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def pool_mean(rows, group_keys, fields, by):
    keys = []
    for r in rows:
        kk = tuple(r[g] for g in group_keys)
        if kk not in keys: keys.append(kk)
    out = []
    for kk in keys:
        g = [r for r in rows if tuple(r[x] for x in group_keys) == kk]
        d = dict(zip(group_keys, kk)); d[f"n_{by}"] = len(g)
        for f in fields: d[f] = float(np.mean([r[f] for r in g]))
        if "worst_name" in fields: d["worst_name_max"] = float(max(r["worst_name"] for r in g))
        out.append(d)
    return out

if __name__ == "__main__":
    nproc = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    with Pool(nproc) as pool:
        wp = sum(pool.map(wrong_prior_cell, range(18)), [])
        fu = sum(pool.map(font_unknown_size, (12, 16, 24)), [])
    write(OUT / "p2a_wrong_prior_per_cell.csv", wp)
    write(OUT / "p2a_font_unknown_per_size.csv", fu)
    s1 = pool_mean(wp, ["method", "r"], ["top1", "top10"], "cells"); write(OUT / "p2a_wrong_prior_summary.csv", s1)
    s2 = pool_mean(fu, ["method", "r"], ["bits", "min_entropy", "worst_name", "mass_over_10", "top1", "top10"], "sizes")
    write(OUT / "p2a_font_unknown_summary.csv", s2)
    for d in s1 + s2: print({k: round(v, 4) if isinstance(v, float) else v for k, v in d.items()})
