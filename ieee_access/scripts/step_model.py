"""Step-size model: predict the leak of a deterministic rounding rule from the width distribution alone.
For a rule that rounds a width w up with local step s(w), if widths were spread evenly inside each step,
H(B) ~= H(W) - E_p[log2 s(W)]. For Padme vs C=8 the H(W) term cancels, so the predicted difference is
    D_pred = L_padme - L_C8 ~= E_p[3 - log2 s_padme(W)],
which needs only the prior mass of widths in Padme's step bands (whole pixels: step 1 below 8 px, 2 for 8-31,
4 for 32-63, 8 for 64-127, 16 for 128-511). Tested on all 72 list-cells against the measured difference."""
import numpy as np, math
from r6lib import load, RULES, H, LISTS, write_csv, published_width
def padme_step(w):
    w = np.asarray(w, np.int64); out = np.ones_like(w)
    for i, x in enumerate(w):
        if x < 2: continue
        E = int(x).bit_length() - 1; z = max(0, E - E.bit_length()); out[i] = 1 << z
    return out
rows = []
for lid in LISTS:
    cells, p = load(lid)
    for c in cells:
        S = c["span"]; ls = np.log2(padme_step(S))
        Lx, Lp, L8, L32, L64 = (H(RULES[r](S), p) for r in ("exact", "padme", "C8", "C32", "C64"))
        rows.append(dict(list_id=lid, font=c["font"], size=c["size"], exact=Lx, padme=Lp, C8=L8, C32=L32, C64=L64,
                         d_meas=Lp - L8, d_pred=float((p * (3 - ls)).sum()),
                         padme_pred=Lx - float((p * ls).sum()), C8_pred=Lx - 3.0,
                         mass_lt64=float(p[S < 64].sum()), mass_ge128=float(p[S >= 128].sum())))
write_csv("step_model.csv", rows)
dm = np.array([r["d_meas"] for r in rows]); dp = np.array([r["d_pred"] for r in rows])
mono = np.array([r["font"] == "LiberationMono" for r in rows])
def rep(mask, tag):
    a, b = dm[mask], dp[mask]; r = np.corrcoef(a, b)[0, 1]; sign = np.mean(np.sign(a) == np.sign(b))
    k, m = np.polyfit(b, a, 1); res = a - (k * b + m)
    print(f"{tag}: n={mask.sum()} r={r:.3f} sign agreement={sign:.3f} ({int(round(sign*mask.sum()))}/{mask.sum()}) "
          f"fit d_meas = {k:.3f}*d_pred + {m:.3f}, resid SD {res.std(ddof=2):.3f}, MAE raw {np.abs(a-b).mean():.3f}")
rep(np.ones_like(mono), "all 72")
rep(~mono, "proportional 60")
for lid in LISTS:
    m = np.array([r["list_id"] == lid for r in rows]); rep(m, lid)
# mis-signed cells
for r in rows:
    if np.sign(r["d_meas"]) != np.sign(r["d_pred"]): print("  mis-signed:", r["list_id"], r["font"], r["size"], round(r["d_meas"], 3), round(r["d_pred"], 3))
# absolute predictions of each rule
for rule, key in (("padme", "padme_pred"), ("C8", "C8_pred")):
    a = np.array([r[rule] for r in rows]); b = np.array([r[key] for r in rows])
    print(rule, "absolute: r=%.3f MAE=%.3f mean bias=%.3f" % (np.corrcoef(a, b)[0, 1], np.abs(a - b).mean(), (b - a).mean()))

# ---- per-doubling gain of width classes, proportional cells, four lists pooled; and width spread
if __name__ == "__main__":
    per = {}; sds = []
    for lid in LISTS:
        cells, p = load(lid)
        for c in cells:
            if c["font"] == "LiberationMono": continue
            S = c["span"]; m = (p * S).sum(); sds.append(float(np.sqrt((p * (S - m) ** 2).sum())))
            L = {C: H(published_width(S, C), p) for C in (1, 2, 4, 8, 16, 32, 64)}
            for a, b in ((1, 2), (2, 4), (4, 8), (8, 16), (16, 32), (32, 64)):
                per.setdefault((a, b), []).append(L[a] - L[b])
    for k, v in per.items(): print("doubling C=%d->%d: mean %.3f bits (min %.3f, max %.3f) over %d proportional cells" % (k[0], k[1], np.mean(v), min(v), max(v), len(v)))
    print("prior-weighted SD of widths, proportional cells: %.1f-%.1f px" % (min(sds), max(sds)))
    a = dm[~mono]; b = dp[~mono]
    print("proportional Padme-C8: r=%.4f MAE=%.4f max|err|=%.4f sign %d/%d" % (np.corrcoef(a, b)[0, 1], np.abs(a - b).mean(), np.abs(a - b).max(), (np.sign(a) == np.sign(b)).sum(), a.size))
    a = dm[mono]; b = dp[mono]; print("mono: sign wrong %d/%d" % ((np.sign(a) != np.sign(b)).sum(), a.size))
