"""Per-cell Padme vs C=8 (width-only, four lists) and the prior mass in the Padme step bands
(<64 px: step <8; 64-127 px: step 8; >=128 px: step >=16). For Table 7 and the Padme/C=8 statement."""
import numpy as np
from r6lib import load, RULES, H, LISTS, write_csv
rows = []
for lid in LISTS:
    cells, p = load(lid)
    for c in cells:
        S = c["span"]
        rows.append(dict(list_id=lid, font=c["font"], size=c["size"], exact=H(S, p), padme=H(RULES["padme"](S), p),
                         C8=H(RULES["C8"](S), p), mass_lt64=float(p[S < 64].sum()), mass_64_127=float(p[(S >= 64) & (S < 128)].sum()),
                         mass_ge128=float(p[S >= 128].sum()), mean_span=float((p * S).sum())))
write_csv("percell_padme_c8.csv", rows)
for lid in LISTS:
    r = [x for x in rows if x["list_id"] == lid]; w = [x for x in r if x["padme"] < x["C8"]]
    print(lid, "Padme<C8 in %d/18 cells:" % len(w), [(x["font"], x["size"]) for x in w])
    print("   mass>=128 range %.3f-%.3f mean %.3f" % (min(x["mass_ge128"] for x in r), max(x["mass_ge128"] for x in r), np.mean([x["mass_ge128"] for x in r])))
