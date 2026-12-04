"""Defence-aware unredact window. The tool (commit 196cc322) matches names whose rendered width is within a
tolerance of one target width. For a padded box the attacker knows the rule, so the window covers every
original span consistent with the published class: [lo-tol, hi+tol] in span units (tool width + calibration
offset). Same 18 cells, same census names (truth), same tool list (88,799). Aggregates only; no name written.
Rankings inside the window: 'alpha' (tool tie-break, alphabetical) and 'prior' (census prior, ties alphabetical)
and 'closeness' (distance to window midpoint, ties alphabetical)."""
import sys, os, csv, types
from pathlib import Path
sys.path.insert(0, 'experiments/v3/scripts')
import numpy as np, v3lib as L
from e5_benchmark.padme import padme_array
TOOL = Path('/tmp/unredact')
assert os.popen(f'git -C {TOOL} rev-parse HEAD').read().strip() == '196cc322d980666782e23a6e26aba9712ca4c6d1'
engine = L._mod('e1lib_da', L.REPO / 'research/main_sweep/lib.py')
cells, _ = L.load_cells()
ours = engine.dict_surnames()['strings']
prior = cells[0]['prior']; weight = prior / prior.sum()
theirs = [l.strip().title() if False else l.strip() for l in (TOOL / 'unredact/data/last_names.txt').read_text().splitlines() if l.strip()]
cap = str.title  # tool list is lower case; census list is Title case, as in measure_external.py
theirs = [cap(t) for t in theirs]
listed = {n: i for i, n in enumerate(theirs)}
truth_pos = np.array([listed.get(n, -1) for n in ours]); present = truth_pos >= 0
alpha = np.argsort(np.array(theirs, dtype=object), kind='mergesort'); alpha_rank = np.empty(len(theirs), np.int64); alpha_rank[alpha] = np.arange(len(theirs))
tool_prior = np.zeros(len(theirs)); tool_prior[truth_pos[present]] = prior[present]
SAMPLE = 3000
rng_s = np.random.default_rng(20261205)
def wq(v, w, q):
    o = np.argsort(v); c = np.cumsum(w[o]) / w.sum(); return float(v[o][np.searchsorted(c, q)])
def interval(defence, P, field, S_all):
    """inclusive integer span range consistent with published width P under the rule."""
    P = np.asarray(P)
    if defence == 'exact': return P, P
    if defence in ('C8', 'C64'):
        C = int(defence[1:]); return ((P - 1) // C) * C + 1, P
    grid = np.arange(0, int(field) + 1); pv = np.asarray(padme_array(grid))
    lo = np.array([grid[pv == q].min() if (pv == q).any() else q for q in np.unique(P)]); hi = np.array([grid[pv == q].max() if (pv == q).any() else q for q in np.unique(P)])
    u = np.unique(P); idx = np.searchsorted(u, P); return lo[idx], hi[idx]
rows_acc = {}
ENGINE_OFFSETS = []
for ci, cell in enumerate(cells):
    face = engine.font(cell['font'], cell['size'])
    tool_w = np.array([face.getlength(n) for n in theirs]); ours_w = np.array([face.getlength(n) for n in ours])
    cal = np.random.default_rng(1).choice(len(ours), 300, replace=False)
    offset = float(np.median(cell['span'][cal] - ours_w[cal]))
    order = np.argsort(tool_w, kind='mergesort'); sw = tool_w[order]; sa = alpha_rank[order]; sp = tool_prior[order]
    tw_truth = np.zeros(len(ours)); ta_truth = np.zeros(len(ours), np.int64); tp_truth = np.zeros(len(ours))
    tw_truth[present] = tool_w[truth_pos[present]]; ta_truth[present] = alpha_rank[truth_pos[present]]; tp_truth[present] = prior[present]
    S = cell['span'].astype(np.int64); F = int(S.max())
    pub = {'exact': S.astype(float), 'C8': L.published_width(S, 8).astype(float), 'C64': L.published_width(S, 64).astype(float), 'padme': np.asarray(padme_array(S), float)}
    sample = rng_s.choice(len(ours), SAMPLE, p=weight)
    for d, P in pub.items():
        lo_s, hi_s = interval(d, P, F, S)
        for tol in (0.5, 2.0):
            lo_w = lo_s - offset - tol; hi_w = hi_s - offset + tol
            a = np.searchsorted(sw, lo_w, 'left'); b = np.searchsorted(sw, hi_w, 'right'); cnt = b - a
            inside = present & (tw_truth >= lo_w - 1e-9) & (tw_truth <= hi_w + 1e-9)
            r = {'cnt_med': wq(cnt, weight, .5), 'cnt_max': int(cnt.max()), 'in_list': float((weight * present).sum()), 'in_win': float((weight * inside).sum())}
            hits = {k: [0, 0] for k in ('alpha', 'prior', 'close')}
            for n in sample:
                if not inside[n]: continue
                seg = slice(a[n], b[n])
                ra = 1 + int((sa[seg] < ta_truth[n]).sum())
                gt = sp[seg] > tp_truth[n]; eq = (sp[seg] == tp_truth[n]) & (sa[seg] < ta_truth[n])
                rp = 1 + int(gt.sum()) + int(eq.sum())
                mid = (lo_w[n] + hi_w[n]) / 2; dist = np.abs(sw[seg] - mid); dt = abs(tw_truth[n] - mid)
                rc = 1 + int(((dist < dt - 1e-9) | ((np.abs(dist - dt) <= 1e-9) & (sa[seg] < ta_truth[n]))).sum())
                for k, rk in (('alpha', ra), ('prior', rp), ('close', rc)):
                    hits[k][0] += rk == 1; hits[k][1] += rk <= 10
            for k in hits: r[f'{k}_top1'] = hits[k][0] / SAMPLE; r[f'{k}_top10'] = hits[k][1] / SAMPLE
            # matched-renderer reference: names sharing the published box exactly (our attacker)
            u, inv, n_ = np.unique(P, return_inverse=True, return_counts=True); r['ours_class_med'] = wq(n_[inv], weight, .5)
            rows_acc.setdefault((d, tol), []).append(r)
    print('cell', ci, cell['font'], cell['size'], 'offset', round(offset, 3), flush=True)
out = []
for (d, tol), lst in rows_acc.items():
    row = {'defence': d, 'tolerance_px': tol, 'n_cells': len(lst), 'sample_per_cell': SAMPLE, 'universe': len(theirs)}
    for k in lst[0]:
        row[k] = float(np.mean([x[k] for x in lst])) if k != 'cnt_max' else max(x[k] for x in lst)
    out.append(row)
with open(Path(__file__).parent / 'defence_aware.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=out[0].keys()); w.writeheader(); w.writerows(out)
for r in out: print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
