"""Numbers quoted in the text that are not in a table: list entropies (Table 2), the Fig. 1 example counts,
the prior-weighted p95 variant, monospace distinct widths, and the field cap of the example cell."""
import numpy as np
from r6lib import load, H, published_width, LISTS, RULES
for lid in LISTS:
    cells, p = load(lid); print(lid, "H(N) = %.3f bits, %d names" % (float(-(p * np.log2(p)).sum()), p.size))
cells, p = load("census_2010"); c = {(x["font"], x["size"]): x for x in cells}[("DejaVuSans", 16)]; S = c["span"]
print("Fig.1 cell DejaVuSans 16: exact box 73 px fits %d names; C8 box 80 px fits %d; field %d px fits %d" % (
    (S == 73).sum(), (published_width(S, 8) == 80).sum(), S.max(), S.size))
def wp95(S, p):
    o = np.argsort(S, kind="stable"); cum = np.cumsum(p[o]); return int(S[o][np.searchsorted(cum, 0.95)])
print("prior-weighted p95 leak: %.3f bits (unweighted %.3f)" % (np.mean([H(np.maximum(x["span"], wp95(x["span"], p)), p) for x in cells]),
                                                             np.mean([H(RULES["p95"](x["span"]), p) for x in cells])))
for x in cells:
    if x["font"] == "LiberationMono":
        u = np.unique(x["span"]); g = np.diff(u); print("mono", x["size"], "distinct widths", u.size, "1-px gaps", int((g == 1).sum()))
