"""Second release with an EXACT box, census: first release DejaVu Sans 12 px C=8, second release exact box in another size/font.
Added bits = H(B1,B2) - H(B1) (same definition as Table 14). Writes second_release_exact.csv."""
import sys, csv; sys.path.insert(0, 'experiments/v3/scripts')
import numpy as np, v3lib as L
cells, _ = L.load_cells(); p = cells[0]['prior']
def get(f, s): return [c for c in cells if c['font'] == f and c['size'] == s][0]['span']
def H(*keys):
    k = np.unique(np.column_stack(keys), axis=0, return_inverse=True)[1].ravel(); q = np.bincount(k, weights=p); q = q[q > 0]; return float(-(q * np.log2(q)).sum())
b1 = L.published_width(get('DejaVuSans', 12), 8); h1 = H(b1); rows = []
for name, f, s, rule in (('same_font_new_size_C8', 'DejaVuSans', 16, 'C8'), ('same_font_new_size_exact', 'DejaVuSans', 16, 'exact'), ('new_font_and_size_C8', 'LiberationSans', 16, 'C8'), ('new_font_and_size_exact', 'LiberationSans', 16, 'exact')):
    S = get(f, s); b2 = L.published_width(S, 8) if rule == 'C8' else S
    rows.append(dict(second=name, first_bits=h1, second_bits=H(b2), combined=H(b1, b2), added=H(b1, b2) - h1)); print(rows[-1])
with open('second_release_exact.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
