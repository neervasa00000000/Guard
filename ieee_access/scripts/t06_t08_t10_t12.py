"""Tables 6, 8, 10, 12 and the noise sentence (Sec. IV-B) from the released spans; also the inputs of Figs. 3-6.
Bits = mean over the 18 cells of I(N;B) (= H(B) for deterministic rules); area = prior-weighted mean of
published width x line height / tight ink box area; top-10 = prior-weighted chance that the true name is among the
attacker's ten most likely names in its box (ties split in expectation); worst name = largest pointwise leak.
Releases: fresh U(0,k) padding drawn anew each release; the attacker keeps the min and max of the r boxes (a
sufficient statistic), so I = H(S+min, S+max) - H(min, max), computed exactly. Stored padding reuses one draw, so
it leaks the one-release value at any r. Alignment: the centred box puts its left edge at ink_left - (published -
ink_width)//2 (as in experiments/v3/fixes/run_fixes.py); four-edge rows add the ink top and bottom."""
import numpy as np
from r6lib import load, RULES, H, pointwise, published_width, LISTS, write_csv
def area(c, pub, p): return float((p * np.asarray(pub, float) * c["line"] / c["tight"]).sum())
def top10(pub, p):
    cls = np.unique(pub, return_inverse=True)[1]; t = 0.0
    keyarr = np.column_stack([cls, -p]); u, key = np.unique(keyarr, axis=0, return_inverse=True); key = key.ravel()
    neq = np.bincount(key); kc = u[:, 0]; start = np.r_[0, np.flatnonzero(np.diff(kc)) + 1]; cs = np.cumsum(neq) - neq
    gt = (cs - np.repeat(cs[start], np.diff(np.r_[start, kc.size])))[key]; ne = neq[key]
    return float((p * np.clip((10 - gt) / ne, 0, 1)).sum())
def minmax_pmf(k, r):
    out = {}
    f = lambda l, h: max(h - l + 1, 0) ** r
    for lo in range(k + 1):
        for hi in range(lo, k + 1):
            pr = (f(lo, hi) - f(lo + 1, hi) - f(lo, hi - 1) + f(lo + 1, hi - 1)) / (k + 1) ** r
            if pr > 0: out[(lo, hi)] = pr
    return out
def fresh_bits(S, p, k, r):
    pm = minmax_pmf(k, r); keys = list(pm); pr = np.array([pm[x] for x in keys]); Hc = float(-(pr * np.log2(pr)).sum())
    lo = np.array([x[0] for x in keys]); hi = np.array([x[1] for x in keys])
    code = ((S[:, None] + lo[None, :]) * 4096 + (S[:, None] + hi[None, :])).ravel()  # spans < 4096 px
    W = (p[:, None] * pr[None, :]).ravel(); q = np.bincount(code - code.min(), weights=W); q = q[q > 0]
    return float(-(q * np.log2(q)).sum()) - Hc
def noise_bits(widths, prior, tol):
    widths = np.asarray(widths, np.int64); errors, radius = ((0,), 0) if tol < 1 else (tuple(range(-int(tol), int(tol) + 1)), int(tol))
    vals, inv = np.unique(widths, return_inverse=True); cum = np.r_[0.0, np.cumsum(np.bincount(inv, weights=prior))]; per = np.zeros(prior.size)
    for e in errors:
        lo = np.searchsorted(vals, widths + e - radius, "left"); hi = np.searchsorted(vals, widths + e + radius, "right"); per += -np.log2(cum[hi] - cum[lo])
    return float((prior * per / len(errors)).sum())
def centred(c, pub):
    il = c["bbox"][:, 0] - 1; iw = (c["bbox"][:, 2] + 1) - il; extra = np.asarray(pub) - iw
    assert (extra >= 0).all(); cl = il - extra // 2; return np.column_stack([cl, cl + pub])
main, rel, ali, noi = [], [], [], []
for lid in LISTS:
    cells, p = load(lid)
    for rule in ("exact", "padme", "C8", "C32", "C64", "p95", "field"):
        bits = [H(RULES[rule](c["span"]), p) for c in cells]
        worst = max(pointwise(RULES[rule](c["span"]), p)[0].max() for c in cells)
        main.append(dict(list_id=lid, defence=rule, bits=float(np.mean(bits)), sd=float(np.std(bits, ddof=1)), cell_min=min(bits), cell_max=max(bits),
                         area=float(np.mean([area(c, RULES[rule](c["span"]), p) for c in cells])),
                         top10=float(np.mean([top10(RULES[rule](c["span"]), p) for c in cells])), worst_name=float(worst)))
    for k in (8, 32):
        for r in (1, 2, 4, 8):
            if lid in ("census_2010", "synthetic_full"):
                rel.append(dict(list_id=lid, defence=f"fresh U{k}", releases=r, bits=float(np.mean([fresh_bits(c["span"], p, k, r) for c in cells])),
                                area=float(np.mean([area(c, c["span"] + k / 2, p) for c in cells]))))
    for C in (8, 32):
        b = float(np.mean([H(published_width(c["span"], C), p) for c in cells]))
        for r in (1, 2, 4, 8): rel.append(dict(list_id=lid, defence=f"C{C}", releases=r, bits=b, area=float("nan")))
    for rule in ("exact", "C8", "C64", "field"):
        for place in ("start", "centre"):
            for edges in ("width", "four"):
                v = []
                for c in cells:
                    pub = RULES[rule](c["span"]); key = pub[:, None] if place == "start" else centred(c, pub)
                    if edges == "four": key = np.column_stack([key, c["bbox"][:, 1], c["bbox"][:, 3]])
                    v.append(H(key, p))
                ali.append(dict(list_id=lid, edges=edges, placement=place, defence=rule, bits=float(np.mean(v))))
    for edges in ("width", "four"):
        v = [H(c["bbox"][:, [0, 2]] if edges == "width" else c["bbox"], p) for c in cells]
        ali.append(dict(list_id=lid, edges=edges, placement="tight", defence="exact", bits=float(np.mean(v))))
    if lid == "census_2010":
        for rule in ("exact", "padme", "C8", "C32", "C64"):
            for tol in (0.5, 1, 2):
                noi.append(dict(defence=rule, tolerance=tol, bits=float(np.mean([noise_bits(RULES[rule](c["span"]), p, tol) for c in cells]))))
write_csv("t06_t08_main.csv", main); write_csv("t10_releases.csv", rel); write_csv("t12_alignment.csv", ali); write_csv("noise.csv", noi)
for r in main:
    if r["list_id"] == "census_2010": print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
for r in main:
    if r["list_id"] != "census_2010" and r["defence"] in ("exact", "C8"): print(r["list_id"], r["defence"], round(r["bits"], 3), round(r["area"], 3), round(r["worst_name"], 2))
for r in rel:
    if r["defence"].startswith("fresh"): print(r["list_id"], r["defence"], r["releases"], round(r["bits"], 3), round(r["area"], 3))
for r in ali:
    if r["list_id"] == "census_2010": print(r["edges"], r["placement"], r["defence"], round(r["bits"], 4))
for r in noi: print("noise", r["defence"], r["tolerance"], round(r["bits"], 3))
