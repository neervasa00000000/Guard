"""Tail check: width classes with and without merging the extreme (narrowest and widest) class into its neighbour; a merged class publishes the wider of the two widths.
Census, 18 cells, width-only. Prints per class width: bits, mean cell max, worst cell max, alone name-cells, and where the alone names are."""
import sys, csv; sys.path.insert(0, 'experiments/v3/scripts')
import numpy as np, v3lib as L
cells, _ = L.load_cells(); p = cells[0]['prior']
def leaks(pub):
    u, i, n = np.unique(pub, return_inverse=True, return_counts=True); q = np.bincount(i, weights=p); return -np.log2(q[i]), n[i], q
def merge(pub, min_classes=4):
    """Narrowest class -> next class; widest two classes -> the widest width (a merged class publishes the wider width, so the
    box still covers the text). Both moves use the ORIGINAL labels. Cells with fewer than `min_classes` classes are left unchanged
    (applying the rule there would collapse them into the field box)."""
    u = np.unique(pub); out = pub.copy()
    if len(u) < min_classes: return out
    out[pub == u[0]] = u[1]; out[pub == u[-2]] = u[-1]
    return out
rows = []
for C in (8, 32, 64):
    print('classes per cell at C=%d:' % C, [len(np.unique(L.published_width(c['span'], C))) for c in cells])
for C in (8, 32, 64):
    for variant in ('plain', 'merged'):
        mx = []; alone = []; bits = []; wid = []
        for c in cells:
            S = c['span']; pub = L.published_width(S, C).astype(np.int64)
            if variant == 'merged': pub = merge(pub)
            l, cnt, q = leaks(pub); q = q[q > 0]; bits.append(-(q * np.log2(q)).sum()); mx.append(l.max()); wid.append(float((p * pub).sum() / (p * S).sum()))
            for j in np.flatnonzero(cnt == 1): alone.append((c['font'], c['size'], int(S[j]), int(S.max()), int(S.min())))
        r = dict(C=C, variant=variant, bits=round(float(np.mean(bits)), 4), mean_cell_max=round(float(np.mean(mx)), 3), worst_cell_max=round(float(max(mx)), 3), alone=len(alone), mean_width_vs_exact=round(float(np.mean(wid)), 3))
        rows.append(r); print(r)
        if variant == 'plain': print('   alone (font,size,span,field,minspan):', alone)
with open('merge_extremes.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
