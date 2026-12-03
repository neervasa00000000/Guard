"""Shared loaders and scorers for guard_v3. Aggregates only; names never written."""
import os, sys, importlib.util, math
from pathlib import Path
import numpy as np
def _repo_root():
    here = Path(__file__).resolve()
    bundled = here.parents[1] / "py"
    if bundled.is_dir():
        sys.path.insert(0, str(bundled))
    for candidate in (here.parents[1] / "repo", *here.parents):
        if (candidate / "research" / "main_sweep" / "lib.py").is_file():
            return candidate
    return here.parents[1] / "repo"

V3 = Path(__file__).resolve().parents[1]
REPO = _repo_root()
os.environ.setdefault("E1_CENSUS", str(REPO / "data/census/Names_2010Census.csv"))
os.environ.setdefault("E1_OUTPUT", str(V3 / "out/e1tmp"))
sys.path.insert(0, str(REPO / "experiments/v2"))
from e5_benchmark.padme import padme_array            # noqa: E402
from e5_benchmark.width_class import published_width, field_width  # noqa: E402
from e5_benchmark.baselines import fixed_published   # noqa: E402

CLASS_WIDTHS = (1, 2, 4, 8, 12, 16, 24, 32, 48, 64, 96, 128, 256)
GRIDS = (8, 16, 32, 64)
UNIFORM_KS = (8, 16, 32)
RELEASES = (1, 2, 4, 8)

def _mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def load_cells(geom=None):
    """Same construction as experiments/class_policies/class_policies.py load_geometry, on the rebuilt cache."""
    geom = Path(geom or V3 / "out/geom_rebuilt.npz")
    E = _mod("e1lib_v3", REPO / "research/main_sweep/lib.py")
    P = _mod("pol_v3", REPO / "research/main_sweep/policies.py")
    sys.path.insert(0, str(REPO / "experiments/class_policies"))
    C = _mod("classes_v3", REPO / "experiments/class_policies/classes.py")
    data = E.dict_surnames()
    prior = np.asarray(data["prior"] if "prior" in data else data["p"], dtype=np.float64)
    prior = prior / prior.sum()
    blob = np.load(geom)
    cells = []
    for i, font in enumerate(blob["font"].tolist()):
        bb = blob["bbox"][i]
        prep = P.prepare(bb, int(blob["ascent"][i]), int(blob["descent"][i]))
        right, xl = C.spans_from_bbox(bb)
        _, span = C.order_narrow_to_wide(right, xl, 0)
        cells.append(dict(font=str(font), size=int(blob["size"][i]), span=span.astype(np.int64), prior=prior,
                          xl=int(xl), bbox=bb.astype(np.int64), tight_area=np.asarray(prep["tight_area"], float),
                          line_height=int(prep["line_bottom"] - prep["line_top"])))
    return cells, prior

def H(p):
    p = p[p > 0]; return float(-(p * np.log2(p)).sum())

def channel(x, y, w, p, q=None, ks=(1, 10)):
    """General finite channel given as entries (name x, outcome id y, P(y|x)=w).
    p: true prior, q: attacker prior used for ranking (default p).
    Returns mutual information, min-entropy leakage, per-name expected pointwise leak, top-k success."""
    q = p if q is None else q
    x = np.asarray(x, np.int64); y = np.asarray(y, np.int64); w = np.asarray(w, float)
    _, yi = np.unique(y, return_inverse=True)
    # merge repeated (x, y) entries so that w is P(y|x); needed when several latent states (e.g. fonts) give the same box
    pair = yi.astype(np.int64) * p.size + x
    up, inv = np.unique(pair, return_inverse=True)
    if up.size < pair.size:
        w = np.bincount(inv.ravel(), weights=w); x = up % p.size; yi = up // p.size
    pxw = p[x] * w
    Py = np.bincount(yi, weights=pxw)
    pw_entry = np.log2(w / Py[yi])
    per_name = np.bincount(x, weights=w * pw_entry, minlength=p.size)
    mi = float((p * per_name).sum())
    vmax = np.zeros(Py.size); np.maximum.at(vmax, yi, pxw)
    lmin = float(math.log2(vmax.sum() / p.max()))
    gsize = np.bincount(yi)
    alone = np.zeros(p.size, bool); alone[x[gsize[yi] == 1]] = True
    score = q[x] * w
    order = np.lexsort((-score, yi))
    ys, ss = yi[order], score[order]
    n = ys.size
    gstart_flag = np.r_[True, ys[1:] != ys[:-1]]
    gstart = np.maximum.accumulate(np.where(gstart_flag, np.arange(n), 0))
    rstart_flag = gstart_flag | np.r_[True, ss[1:] != ss[:-1]]
    rid = np.cumsum(rstart_flag) - 1
    rstart = np.flatnonzero(rstart_flag)
    rlen = np.bincount(rid)
    A = rstart[rid] - gstart; T = rlen[rid]
    tops = {}
    for k in ks:
        prob = np.clip((k - A) / T, 0, 1)
        tops[k] = float((pxw[order] * prob).sum())
    return dict(bits=mi, min_entropy=lmin, per_name=per_name, n_alone=int(alone.sum()), top=tops)

def det_metrics(key, p, q=None):
    """Deterministic box: key is any per-name outcome id (array or rows)."""
    key = np.asarray(key)
    if key.ndim == 2:
        _, key = np.unique(key, axis=0, return_inverse=True)
    return channel(np.arange(p.size), key.ravel(), np.ones(p.size), p, q)

def summarise(r, p):
    pn = r["per_name"]
    return dict(bits=r["bits"], min_entropy=r["min_entropy"], worst_name=float(pn.max()),
                mass_over_10=float(p[pn > 10].sum()), names_over_10=int((pn > 10).sum()),
                singletons=r["n_alone"], top1=r["top"][1], top10=r["top"][10])

def four_edge(bb):
    return np.column_stack([bb[:, 0] - 1, bb[:, 1] - 1, bb[:, 2] + 1, bb[:, 3] + 1])

def grid_key(bb, g, px=0, py=0):
    """Snap the tight box (pen at (px,py)) outward to a page grid of size g; return tile tuple and area."""
    l = bb[:, 0] - 1 + px; t = bb[:, 1] - 1 + py; r = bb[:, 2] + 1 + px; b = bb[:, 3] + 1 + py
    L = np.floor_divide(l, g); T = np.floor_divide(t, g); R = -np.floor_divide(-r, g); B = -np.floor_divide(-b, g)
    R = np.maximum(R, L + 1); B = np.maximum(B, T + 1)
    area = (R - L) * g * (B - T) * g
    return np.column_stack([L, T, R, B]), area.astype(float)

def det_defences(cell):
    """Every deterministic defence: name -> outcome key, published area."""
    span, bb, line, tight = cell["span"], cell["bbox"], float(cell["line_height"]), cell["tight_area"]
    out = {"exact box": (four_edge(bb), tight)}
    for g in GRIDS:
        k, a = grid_key(bb, g); out[f"square grid G={g}"] = (k, a)
    pad = padme_array(span); out["Padme"] = (pad, pad * line)
    for c in CLASS_WIDTHS:
        pw = published_width(span, c); out[f"width-class C={c}"] = (pw, pw * line)
    p95 = fixed_published(span, "p95"); out["fixed p95"] = (p95, p95 * line)
    fw = field_width(span); out["field box"] = (fw, fw * line)
    return out

def nmin(d, r):
    """Number of r-tuples over {lo..hi} with min=lo and max=hi, as a function of d=hi-lo."""
    if d == 0: return 1
    return (d + 1) ** r - 2 * d ** r + (d - 1) ** r

def uniform_metrics(span, p, k, r, q=None):
    """Exact metrics for fresh uniform padding U{0..k} over r releases.
    Sufficient statistic: (min, max) of observed widths; candidates are names with span in [max-k, min]."""
    q = p if q is None else q
    vals, inv = np.unique(span, return_inverse=True)
    M = np.bincount(inv, weights=p); Q = np.bincount(inv, weights=q); cnt = np.bincount(inv)
    lo_v, hi_v = int(vals.min()), int(vals.max())
    grid = np.arange(lo_v - k, hi_v + 2 * k + 2)
    off = -grid[0]
    massg = np.zeros(grid.size); qg = np.zeros(grid.size); cg = np.zeros(grid.size); maxp = np.zeros(grid.size)
    massg[vals + off] = M; qg[vals + off] = Q; cg[vals + off] = cnt
    mp = np.zeros(vals.size); np.maximum.at(mp, inv, p); maxp[vals + off] = mp
    cm = np.r_[0, np.cumsum(massg)]; cc = np.r_[0, np.cumsum(cg)]
    def rng_sum(c, a, b):  # inclusive grid indices
        return c[b + 1] - c[a]
    pairs = [(lo, hi) for lo in range(k + 1) for hi in range(lo, k + 1)]
    wts = np.array([nmin(hi - lo, r) for lo, hi in pairs], float) / (k + 1) ** r
    assert abs(wts.sum() - 1) < 1e-9
    per_span = np.zeros(vals.size); alone = np.zeros(vals.size, bool); top10_unif = np.zeros(vals.size)
    for (lo, hi), wt in zip(pairs, wts):
        a = vals + hi - k + off; b = vals + lo + off
        m = rng_sum(cm, a, b); c = rng_sum(cc, a, b)
        per_span += wt * (-np.log2(m))
        alone |= (c == 1)
        top10_unif += wt * np.minimum(1.0, 10.0 / c)
    # min-entropy: sum over outcomes (a=min obs, b=max obs) of w(b-a) * max prior on spans in [b-k, a]
    vpost = 0.0
    from numpy.lib.stride_tricks import sliding_window_view
    for d in range(k + 1):
        L = k - d + 1
        win = sliding_window_view(maxp, L).max(axis=1)  # window starting at index j covers [j, j+L-1]
        # outcome a ranges over all grid; window = [a+d-k, a] = start a+d-k
        vpost += nmin(d, r) / (k + 1) ** r * win.sum()
    per_name = per_span[inv]
    bits = float((p * per_name).sum())
    return dict(bits=bits, min_entropy=float(math.log2(vpost / p.max())), worst_name=float(per_name.max()),
                per_name=per_name, mass_over_10=float(p[per_name > 10].sum()), names_over_10=int((per_name > 10).sum()),
                singletons=int(alone[inv].sum()), top10_uniform_attacker=float((p * top10_unif[inv]).sum()))
