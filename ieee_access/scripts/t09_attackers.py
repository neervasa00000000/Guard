"""Table 9 (census, width-only) from the released spans.
Top: bits I(N;B) when the font (size known) or the size (font known) is unknown to the attacker and modeled as
uniform: P(b|n) = mean over the unknown cells of P_cell(b|n). Font unknown = mean over the 3 sizes; size unknown =
mean over the 6 fonts. U(0,k) adds an integer uniform on 0..k to the span (one release).
Bottom: top-10 rate and guesswork (prior-weighted expected rank of the true name) when the attacker knows only the
top 1,000 or 10,000 names: names outside its list keep zero score, ties are broken at random in expectation."""
import numpy as np
from r6lib import load, RULES, write_csv
cells, p = load("census_2010"); N = p.size
def entries(c, rule):
    S = c["span"]
    if rule.startswith("U"):
        k = int(rule[1:]); b = (S[:, None] + np.arange(k + 1)[None, :]); pr = np.full(b.shape, 1 / (k + 1))
        return b, pr
    return RULES[rule](S)[:, None], np.ones((N, 1))
def mi(cellset, rule):
    B, P = [], []
    for c in cellset:
        b, pr = entries(c, rule); B.append(b); P.append(pr / len(cellset))
    B = np.concatenate(B, 1); P = np.concatenate(P, 1); n = np.repeat(np.arange(N), B.shape[1])
    b = B.ravel(); pr = P.ravel()
    _, ib = np.unique(b, return_inverse=True); qb = np.bincount(ib, weights=p[n] * pr); qb = qb[qb > 0]
    HB = -(qb * np.log2(qb)).sum()
    _, inb = np.unique(n.astype(np.int64) * 10**6 + b, return_inverse=True); q = np.bincount(inb, weights=pr)
    nn = np.bincount(inb, weights=n) / np.bincount(inb)  # name of each (n,b) group
    HBN = -(p[nn.astype(int)] * q * np.log2(q)).sum()
    return float(HB - HBN)
fonts = sorted({c["font"] for c in cells}); sizes = sorted({c["size"] for c in cells})
rows = []
for rule in ("exact", "C8", "C32", "C64", "padme", "p95", "U8", "U32"):
    fu = np.mean([mi([c for c in cells if c["size"] == s], rule) for s in sizes])
    su = np.mean([mi([c for c in cells if c["font"] == f], rule) for f in fonts])
    kn = np.mean([mi([c], rule) for c in cells])
    rows.append(dict(defence=rule, font_unknown=fu, size_unknown=su, known=kn)); print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in rows[-1].items()})
write_csv("t09_unknown_font_size.csv", rows)
# --- truncated list: top-10 and guesswork
rows = []
for keep in (N, 10000, 1000):
    score = p.copy(); score[keep:] = 0.0
    for rule in ("exact", "C8", "C64", "padme"):
        t10, G = [], []
        for c in cells:
            cls = np.unique(RULES[rule](c["span"]), return_inverse=True)[1]
            key = np.unique(np.column_stack([cls, -score]), axis=0, return_inverse=True)[1].ravel()  # sorted by cls, then score desc
            neq = np.bincount(key)
            kc = np.unique(np.column_stack([cls, -score]), axis=0)[:, 0]  # class of each key, in key order
            start = np.r_[0, np.flatnonzero(np.diff(kc)) + 1]; csum = np.cumsum(neq) - neq
            gt_key = csum - np.repeat(csum[start], np.diff(np.r_[start, kc.size]))
            ngt = gt_key[key]; ne = neq[key]
            t10.append(float((p * np.clip((10 - ngt) / ne, 0, 1)).sum())); G.append(float((p * (ngt + (ne + 1) / 2)).sum()))
        rows.append(dict(keep=keep, defence=rule, top10=np.mean(t10), expected_rank=np.mean(G),
                         truth_outside=float(p[keep:].sum())))
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in rows[-1].items()})
write_csv("t09_truncated.csv", rows)
