"""Shared helpers for the round-6 table scripts. Reads ONLY the released span files
experiments/v3/fixes/spans_<list>.npz (no rendering, no name strings) and the released
defense code in experiments/v3/_import/py/e5_benchmark. Set GUARD_REPO to the repo root."""
import os, sys
from pathlib import Path
import numpy as np
REPO = Path(os.environ.get("GUARD_REPO", "/workspace/repo_audit"))
sys.path.insert(0, str(REPO / "experiments/v3/_import/py"))
from e5_benchmark.padme import padme_array            # noqa: E402
from e5_benchmark.width_class import published_width   # noqa: E402
from e5_benchmark.baselines import fixed_published     # noqa: E402
OUT = Path(os.environ.get("ROUND6_OUT", Path(__file__).resolve().parents[1] / "results"))
LISTS = ("census_2010", "ssa_given", "synthetic_full", "arezzo_surnames")

def load(list_id="census_2010"):
    d = np.load(REPO / f"experiments/v3/fixes/spans_{list_id}.npz", allow_pickle=False)
    p = d["prior"].astype(float); p = p / p.sum()
    cells = [dict(font=str(d["font"][i]), size=int(d["size"][i]), span=d["span"][i].astype(np.int64),
                  bbox=d["bbox"][i].astype(np.int64), line=int(d["line_height"][i]), tight=d["tight_area"][i])
             for i in range(d["span"].shape[0])]
    return cells, p

RULES = {
    "exact": lambda S: S,
    "padme": lambda S: padme_array(S),
    "C8": lambda S: published_width(S, 8),
    "C32": lambda S: published_width(S, 32),
    "C64": lambda S: published_width(S, 64),
    "p95": lambda S: fixed_published(S, "p95"),
    "field": lambda S: fixed_published(S, "max"),
}

def labels(x):
    x = np.asarray(x)
    return np.unique(x, axis=0 if x.ndim > 1 else None, return_inverse=True)[1].ravel()

def H(x, w):
    q = np.bincount(labels(x), weights=w); q = q[q > 0]
    return float(-(q * np.log2(q)).sum())

def Hjoint(a, b, w):
    return H(np.column_stack([a, b]), w)

def pointwise(x, w):
    i = labels(x); q = np.bincount(i, weights=w); n = np.bincount(i)
    return -np.log2(q[i]), n[i]

def write_csv(name, rows):
    import csv
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print("wrote", OUT / name)
