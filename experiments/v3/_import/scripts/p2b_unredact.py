"""P2b: unredact (Alex Gilbert, github.com/Alex-Gilbert/unredact) as an outside width attacker.
Uses the tool's own surname dictionary (unredact/data/last_names.txt, 88,799 entries) and its own width
function (solve_dictionary: |font.getlength(entry) - target| <= tolerance, advance widths, no context).
OCR, font detection and the Claude ranking step are not used: font, size and text start are given, as in our threat model.
For speed the tool's width test is precomputed per cell; an equality check against solve_dictionary is run first.
Only counts and rates are written; no names."""
import sys, os, json, csv
from pathlib import Path
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); import v3lib as L
UR = Path(os.environ.get("UNREDACT_DIR", "/opt/unredact")); sys.path.insert(0, str(UR))
OUT = L.V3 / "results"; N = int(os.environ.get("P2B_N", 400)); SEED = 0

def setup():
    E = L._mod("e1lib_v3", L.REPO / "research/main_sweep/lib.py")
    ours = E.dict_surnames()["strings"]
    cap = (lambda s: s.title()) if ours[0][:1].isupper() and not ours[0].isupper() else (str.upper if ours[0].isupper() else str)
    theirs = [cap(l.strip()) for l in open(UR / "unredact/data/last_names.txt") if l.strip()]
    return E, ours, theirs

def load_tool_solver():
    """The tool's dictionary.py fails to import on Python < 3.14 (a method named `list` shadows the builtin
    in an annotation). Load it unchanged except for a prepended `from __future__ import annotations`."""
    import types
    src = (UR / "unredact/pipeline/dictionary.py").read_text()
    m = types.ModuleType("unredact_dictionary"); exec(compile("from __future__ import annotations\n" + src, "dictionary.py", "exec"), m.__dict__)
    return m.solve_dictionary

def cell_job(i):
    solve_dictionary = load_tool_solver()
    E, ours, theirs = setup(); cells, p = L.load_cells(); c = cells[i]
    face = E.font(c["font"], c["size"])
    tw = np.array([face.getlength(t) for t in theirs]); idx = {t: j for j, t in enumerate(theirs)}
    rng = np.random.default_rng(SEED); sample = rng.choice(p.size, size=N, p=p)
    # equality check of the precomputed test against the tool's own function, 5 queries
    eq = True
    for s in sample[:5]:
        tgt = float(c["span"][s]); a = {r.text for r in solve_dictionary(face, theirs, tgt, 2.0)}
        b = {theirs[j] for j in np.nonzero(np.abs(tw - tgt) <= 2.0)[0]}; eq &= (a == b)
    span = c["span"]; rows = []
    # an attacker can calibrate box-edge vs advance-width offset on visible words; here on 300 random list entries
    cal = np.random.default_rng(1).choice(p.size, 300, replace=False)
    off = float(np.median([span[s] - face.getlength(ours[s]) for s in cal]))
    configs = [("exact box, raw", None, t, 0.0) for t in (1, 2, 4)] + [("exact box, calibrated", None, t, off) for t in (0.5, 1, 2)] \
        + [(f"width-class C={C}, calibrated", C, None, off) for C in (8, 16, 32, 64)]
    for name, C, tol, o in configs:
        hit = cnt = ourc = 0; n_cov = 0; cnts = []; ours_c = []
        for s in sample:
            truth = ours[s]; j = idx.get(truth)
            if C is None:
                tgt, t = float(span[s]) - o, float(tol); oc = int((span == span[s]).sum())
            else:
                P = -(-int(span[s]) // C) * C; tgt, t = P - C / 2.0 - o, C / 2.0 + 1.0
                oc = int(((-(-span // C)) * C == P).sum())
            m = np.abs(tw - tgt) <= t; k = int(m.sum()); cnts.append(k); ours_c.append(oc)
            if j is not None:
                n_cov += 1; hit += bool(m[j])
        rows.append(dict(cell=i, font=c["font"], size=c["size"], defence=name, tolerance=tol if tol else C / 2 + 1, offset=o,
                         n=N, truth_in_tool_list=n_cov / N, truth_returned_given_listed=hit / max(n_cov, 1),
                         tool_median_candidates=float(np.median(cnts)), ours_median_candidates=float(np.median(ours_c)),
                         tool_share_le10=float(np.mean(np.array(cnts) <= 10)),
                         tool_median_fraction_of_list=float(np.median(cnts)) / len(theirs), ours_median_fraction_of_list=float(np.median(ours_c)) / p.size, equality_check=eq))
    return rows

if __name__ == "__main__":
    nproc = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    with Pool(nproc) as pool: rows = sum(pool.map(cell_job, range(18)), [])
    with open(OUT / "p2b_unredact_per_cell.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    summ = []
    for d in dict.fromkeys(r["defence"] + "|" + str(r["tolerance"]) for r in rows):
        g = [r for r in rows if r["defence"] + "|" + str(r["tolerance"]) == d]
        summ.append(dict(defence=g[0]["defence"], tolerance=g[0]["tolerance"],
                         **{k: float(np.mean([r[k] for r in g])) for k in ("truth_in_tool_list", "truth_returned_given_listed",
                            "tool_median_candidates", "ours_median_candidates", "tool_share_le10", "tool_median_fraction_of_list", "ours_median_fraction_of_list")},
                         all_equality_checks=all(r["equality_check"] for r in g)))
    with open(OUT / "p2b_unredact_summary.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(summ[0])); w.writeheader(); w.writerows(summ)
    for s in summ: print({k: round(v, 3) if isinstance(v, float) else v for k, v in s.items()})
