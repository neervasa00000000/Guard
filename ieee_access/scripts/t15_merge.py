"""Table 15 (merged extreme classes, census, width-only) from the released spans. Narrowest class -> next class;
widest two classes -> the wider width, using the original labels; cells with fewer than four classes unchanged.
width_vs_text = per cell, prior-weighted mean published width / prior-weighted mean span, averaged over cells."""
import numpy as np
from r6lib import load, published_width, pointwise, H, write_csv
cells, p = load("census_2010")
def merge(pub):
    u = np.unique(pub); out = pub.copy()
    if len(u) < 4: return out
    out[pub == u[0]] = u[1]; out[pub == u[-2]] = u[-1]; return out
rows = []
for C in (8, 32, 64):
    for variant in ("plain", "merged"):
        bits, mx, alone, wid = [], [], 0, []
        for c in cells:
            S = c["span"]; pub = published_width(S, C)
            if variant == "merged": pub = merge(pub)
            l, n = pointwise(pub, p); bits.append(H(pub, p)); mx.append(l.max()); alone += int((n == 1).sum())
            wid.append(float((p * pub).sum() / (p * S).sum()))
        rows.append(dict(C=C, variant=variant, bits=float(np.mean(bits)), mean_cell_max=float(np.mean(mx)),
                         worst_cell_max=float(max(mx)), alone=alone, width_vs_text=float(np.mean(wid))))
        print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in rows[-1].items()})
write_csv("t15_merge.csv", rows)
