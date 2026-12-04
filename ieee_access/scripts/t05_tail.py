"""Table 5 (tail metrics, census, width-only) from the released spans.
pooled p99 = prior-weighted 99th percentile of the pointwise leak -log2 P(B=b), pooled over the 18 cells (weight p/18);
mean/worst cell max = mean/max over cells of the largest pointwise leak; share_lt10 = prior share whose box leaves
<10 names (unweighted count), averaged over cells; alone = name-cells whose box fits only that name."""
import numpy as np
from r6lib import load, RULES, pointwise, write_csv
cells, p = load("census_2010")
def wq(v, w, q):
    o = np.argsort(v, kind="stable"); c = np.cumsum(w[o]) / w.sum(); return float(v[o][np.searchsorted(c, q)])
rows = []
for nm in ("exact", "padme", "C8", "C32", "C64", "p95", "field"):
    ls, lt10, alone = [], [], 0
    for c in cells:
        l, n = pointwise(RULES[nm](c["span"]), p); ls.append(l); lt10.append(p[n < 10].sum()); alone += int((n == 1).sum())
    pv = np.concatenate(ls); pw = np.concatenate([p / len(cells)] * len(cells))
    rows.append(dict(defence=nm, pooled_p99=wq(pv, pw, .99), mean_cell_max=float(np.mean([l.max() for l in ls])),
                     worst_cell_max=float(max(l.max() for l in ls)), share_lt10=float(np.mean(lt10)), alone=alone))
    print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in rows[-1].items()})
write_csv("t05_tail.csv", rows)
