"""Table 11 (second release in a new size or font) from the released spans, for every deterministic rule.
First release DejaVu Sans 12 px; second DejaVu Sans 16 px or Liberation Sans 16 px. added = H(B1,B2) - H(B1),
total = H(B1,B2). Runs on all four lists (the paper's table is census)."""
from r6lib import load, RULES, H, Hjoint, LISTS, write_csv
rows = []
for lid in LISTS:
    cells, p = load(lid); cell = {(c["font"], c["size"]): c for c in cells}
    first = cell[("DejaVuSans", 12)]["span"]
    pairs = [(r, r) for r in ("exact", "padme", "C8", "C32", "C64", "p95", "field")] + [("C8", "exact"), ("exact", "C8")]
    for second_cell in (("DejaVuSans", 16), ("LiberationSans", 16)):
        S2 = cell[second_cell]["span"]
        for r1, r2 in pairs:
            b1 = RULES[r1](first); b2 = RULES[r2](S2); h1 = H(b1, p); h12 = Hjoint(b1, b2, p)
            rows.append(dict(list_id=lid, second=f"{second_cell[0]}{second_cell[1]}", first_rule=r1, second_rule=r2,
                             first_bits=h1, total=h12, added=h12 - h1))
        b1 = RULES["C8"](first)  # same box again, and a coarser class in the same cell
        rows.append(dict(list_id=lid, second="same cell", first_rule="C8", second_rule="C8 same box", first_bits=H(b1, p), total=Hjoint(b1, b1, p), added=Hjoint(b1, b1, p) - H(b1, p)))
        b2 = RULES["C32"](first)
        rows.append(dict(list_id=lid, second="same cell", first_rule="C8", second_rule="C32", first_bits=H(b1, p), total=Hjoint(b1, b2, p), added=Hjoint(b1, b2, p) - H(b1, p)))
write_csv("t11_rerelease_all_rules.csv", rows)
for r in rows:
    if r["list_id"] == "census_2010": print(r["second"], r["first_rule"], "->", r["second_rule"], "added %.4f total %.4f" % (r["added"], r["total"]))
import collections
for lid in LISTS:
    a = [r["added"] for r in rows if r["list_id"] == lid and r["first_rule"] == r["second_rule"] and r["first_rule"] != "field" and r["second"] != "same cell"]
    print(lid, "min added over like-for-like non-field rules %.4f" % min(a))
