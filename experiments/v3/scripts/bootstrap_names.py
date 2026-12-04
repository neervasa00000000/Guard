"""Name-resample bootstrap for the leak estimates (census list, 18 cells).
One shared resample: each draw picks 50,000 names uniformly with replacement from the list, and the same draw is
used for every cell and defense. A resampled name keeps its prior, multiplied by how often it was drawn, then the
weights are renormalised; leak = entropy of the published box under those weights, averaged over the 18 cells.
Names that are not drawn drop out, so resampled estimates sit below the full-list value; the script reports this
bias and gives (a) raw percentile and (b) bias-corrected percentile intervals (raw percentiles shifted by
point minus bootstrap mean), which contain the point estimate. Miller-Madow = plug-in + (K-1)/(2 N ln 2).
Run: python3 bootstrap_names.py   (needs /workspace/guard_v3/scripts/v3lib.py and the geometry cache)."""
import sys, csv; sys.path.insert(0, 'experiments/v3/scripts')
import numpy as np, v3lib as L
from e5_benchmark.padme import padme_array
from e5_benchmark.baselines import fixed_published
DRAWS, SEED = 1000, 20261205
cells, _ = L.load_cells(); p = cells[0]['prior']; n = p.size
rules = {'exact': lambda c: c['span'], 'padme': lambda c: padme_array(c['span']), 'C8': lambda c: L.published_width(c['span'], 8),
         'C32': lambda c: L.published_width(c['span'], 32), 'C64': lambda c: L.published_width(c['span'], 64),
         'p95': lambda c: fixed_published(c['span'], 'p95'), 'field': lambda c: fixed_published(c['span'], 'max'),
         'four': lambda c: c['bbox']}
inv = {d: [np.unique(np.asarray(f(c)), axis=0 if d == 'four' else None, return_inverse=True)[1].ravel() for c in cells] for d, f in rules.items()}
def H(i, w):
    q = np.bincount(i, weights=w); q = q[q > 0]; return float(-(q * np.log2(q)).sum()), q.size
point = {}; K = {}
for d in rules:
    hs = [H(i, p) for i in inv[d]]; point[d] = np.mean([h[0] for h in hs]); K[d] = np.mean([h[1] for h in hs])
rng = np.random.Generator(np.random.PCG64(SEED)); draws = {d: np.empty(DRAWS) for d in rules}
for b in range(DRAWS):
    w = p * np.bincount(rng.integers(0, n, n), minlength=n); w /= w.sum()
    for d in rules: draws[d][b] = np.mean([H(i, w)[0] for i in inv[d]])
rows = []
for d in rules:
    x = draws[d]; lo, hi = np.quantile(x, [.025, .975]); bias = x.mean() - point[d]
    rows.append(dict(list_id='census_2010', defence=d, bits=point[d], boot_mean=x.mean(), bias=bias, raw_lo=lo, raw_hi=hi,
                     bc_lo=lo - bias, bc_hi=hi - bias, mm_add=(K[d] - 1) / (2 * n * np.log(2)), draws=DRAWS, seed=SEED))
    print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in rows[-1].items()})
with open('bootstrap_names.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
