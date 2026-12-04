"""Per-cell width-only leak (census): exact and width classes, for every font and size. Writes per_cell_bits.csv."""
import sys, csv; sys.path.insert(0, 'experiments/v3/scripts')
import numpy as np, v3lib as L
from e5_benchmark.padme import padme_array
from e5_benchmark.baselines import fixed_published
cells, _ = L.load_cells(); p = cells[0]['prior']
def H(k):
    u, i = np.unique(k, return_inverse=True); q = np.bincount(i, weights=p); q = q[q > 0]; return float(-(q * np.log2(q)).sum())
rows = []
for c in cells:
    S = c['span']; r = dict(font=c['font'], size=c['size'], exact=H(S), field=int(S.max()), K_exact=len(np.unique(S)))
    for C in (8, 16, 32, 64): r[f'C{C}'] = H(L.published_width(S, C))
    r['padme'] = H(padme_array(S)); r['p95'] = H(fixed_published(S, 'p95'))
    r['C8_reduction_pct'] = 100 * (1 - r['C8'] / r['exact']); rows.append(r)
with open('per_cell_bits.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
for r in rows: print(r['font'], r['size'], *(round(r[k], 3) for k in ('exact', 'C8', 'C16', 'C32', 'C64')), round(r['C8_reduction_pct'], 1), r['K_exact'])
