"""Census width-only tail columns: pooled prior-weighted p99, mean per-cell max, worst-cell max,
share of prior mass whose box leaves < 10 names, singleton name-cells. Aggregates only."""
import sys, csv; sys.path.insert(0, 'experiments/v3/scripts')
import numpy as np, v3lib as L
from e5_benchmark.padme import padme_array
from e5_benchmark.baselines import fixed_published
cs, _ = L.load_cells(); p = cs[0]['prior']
def wq(v, w, q):
    o = np.argsort(v); c = np.cumsum(w[o]) / w.sum(); return float(v[o][np.searchsorted(c, q)])
rules = {'exact': lambda S: S, 'C8': lambda S: L.published_width(S, 8), 'C32': lambda S: L.published_width(S, 32),
         'C64': lambda S: L.published_width(S, 64), 'padme': lambda S: padme_array(S),
         'p95': lambda S: fixed_published(S, 'p95'), 'field': lambda S: fixed_published(S, 'max')}
rows = []
for nm, f in rules.items():
    ls = []; lt10 = []; single = 0
    for c in cs:
        pub = np.asarray(f(c['span'])); u, i, n = np.unique(pub, return_inverse=True, return_counts=True)
        q = np.bincount(i, weights=p); ls.append(-np.log2(q[i])); lt10.append(p[n[i] < 10].sum()); single += int((n == 1).sum())
    pv = np.concatenate(ls); pw = np.concatenate([p / 18] * 18)
    rows.append(dict(defence=nm, pooled_p99=round(wq(pv, pw, .99), 4), mean_cell_max=round(float(np.mean([l.max() for l in ls])), 4),
                     worst_cell_max=round(float(max(l.max() for l in ls)), 4), share_lt10=round(float(np.mean(lt10)), 6), singleton_name_cells=single))
    print(rows[-1])
w = csv.DictWriter(open('tail_extra.csv', 'w', newline=''), fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
