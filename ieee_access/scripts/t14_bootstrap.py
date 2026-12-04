"""Table 14 (name-resample intervals, four lists) from the released spans, with the paper's scheme:
ONE shared resample per list (1,000 draws, numpy PCG64 seed 20261205, a fresh generator per list), the same
draw used for every cell and defense; a drawn name keeps its prior times its draw count (renormalised); leak =
mean over the 18 cells of the plug-in entropy of the published box. Reports point, bias (mean of draws - point),
plain 2.5-97.5 percentile interval, and the BCa interval (bias correction z0 from the share of draws below the
point; acceleration from a delete-one-group jackknife over 100 random groups of names, seed 20261205)."""
import numpy as np
from math import erf, sqrt
from r6lib import load, RULES, labels, LISTS, write_csv, OUT
DRAWS, SEED, GROUPS = 1000, 20261205, 100
DEF = ("exact", "padme", "C8", "C32", "C64", "p95", "four")
def Phi(x): return 0.5 * (1 + erf(x / sqrt(2)))
def Phinv(q):
    lo, hi = -10.0, 10.0
    for _ in range(100):
        m = (lo + hi) / 2; lo, hi = (m, hi) if Phi(m) < q else (lo, m)
    return (lo + hi) / 2
def ent(i, w):
    q = np.bincount(i, weights=w); q = q[q > 0]; q = q / q.sum(); return float(-(q * np.log2(q)).sum())
rows = []
for lid in LISTS:
    cells, p = load(lid); n = p.size
    inv = {d: [labels(c["bbox"] if d == "four" else RULES[d](c["span"])) for c in cells] for d in DEF}
    point = {d: np.mean([ent(i, p) for i in inv[d]]) for d in DEF}
    rng = np.random.Generator(np.random.PCG64(SEED)); draws = {d: np.empty(DRAWS) for d in DEF}
    for b in range(DRAWS):
        w = p * np.bincount(rng.integers(0, n, n), minlength=n); w /= w.sum()
        for d in DEF: draws[d][b] = np.mean([ent(i, w) for i in inv[d]])
    grp = np.random.Generator(np.random.PCG64(SEED)).integers(0, GROUPS, n)
    for d in DEF:
        x = draws[d]; lo, hi = np.quantile(x, [.025, .975])
        jack = np.array([np.mean([ent(i, np.where(grp == g, 0.0, p)) for i in inv[d]]) for g in range(GROUPS)])
        dj = jack.mean() - jack; a = (dj ** 3).sum() / (6 * ((dj ** 2).sum()) ** 1.5) if (dj ** 2).sum() > 0 else 0.0
        share = (x < point[d]).mean() + 0.5 * (x == point[d]).mean()
        share = min(max(share, 0.5 / DRAWS), 1 - 0.5 / DRAWS); z0 = Phinv(share)
        qs = [Phi(z0 + (z0 + z) / (1 - a * (z0 + z))) for z in (-1.959964, 1.959964)]
        blo, bhi = np.quantile(x, qs)
        rows.append(dict(list_id=lid, defence=d, bits=point[d], bias=x.mean() - point[d], plain_lo=lo, plain_hi=hi,
                         z0=z0, accel=a, bca_q_lo=qs[0], bca_q_hi=qs[1], bca_lo=blo, bca_hi=bhi, share_below=float((x < point[d]).mean())))
        print(lid, d, "point %.3f bias %.3f plain %.3f-%.3f  BCa %.3f-%.3f (z0 %.2f a %.4f q %.3f/%.3f)" % (
            point[d], x.mean() - point[d], lo, hi, blo, bhi, z0, a, qs[0], qs[1]), flush=True)
    np.savez_compressed(OUT / f"t14_draws_{lid}.npz", **{d: draws[d] for d in DEF})
write_csv("t14_bootstrap_bca.csv", rows)
