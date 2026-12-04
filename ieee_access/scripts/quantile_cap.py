"""Sensitivity to the cap F (Q5 / point 8). The paper sets F = widest span in the cell. Here F is instead the
unweighted q-quantile of the spans in the cell (q = 0.99, 0.999), i.e. the field fits all but 1% / 0.1% of names.
Names wider than F cannot be covered by the field, so they get their own box: (a) the next multiple of 64 px
('field+64'), or for width classes their uncapped class. Reports bits, area (vs tight text box, prior-weighted,
full line height), alone name-cells, and the prior share of overflow names. Census and Arezzo (Arezzo has one
very long outlier name)."""
import numpy as np
from r6lib import load, H, pointwise, published_width, LISTS, write_csv
def area(c, pub, p): return float((p * pub * c["line"] / c["tight"]).sum())
rows = []
for lid in LISTS:
    cells, p = load(lid)
    for q in (1.0, 0.999, 0.99):
        for rule in ("field", "C32", "C64"):
            bits, ar, alone, over = [], [], 0, []
            for c in cells:
                S = c["span"]; F = int(S.max()) if q == 1.0 else int(np.sort(S)[int(np.ceil(q * S.size)) - 1])
                ov = S > F
                if rule == "field":
                    pub = np.where(ov, ((S + 63) // 64) * 64, F)
                else:
                    C = int(rule[1:]); pub = ((S + C - 1) // C) * C; pub = np.where(ov, pub, np.minimum(pub, F))
                l, n = pointwise(pub, p); bits.append(H(pub, p)); ar.append(area(c, pub, p)); alone += int((n == 1).sum()); over.append(float(p[ov].sum()))
            rows.append(dict(list_id=lid, q=q, rule=rule, bits=float(np.mean(bits)), area=float(np.mean(ar)), alone=alone, overflow_mass=float(np.mean(over))))
            print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in rows[-1].items()})
write_csv("quantile_cap.csv", rows)
