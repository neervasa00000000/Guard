"""Gate: the rebuilt geometry must reproduce the paper's 2010 numbers (exact box 6.654311, width only 5.281303 bits, 18-cell mean)."""
import sys, json
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent)); import v3lib as L
cells, p = L.load_cells()
wo = float(np.mean([L.det_metrics(c["span"], p)["bits"] for c in cells]))
ex = float(np.mean([L.det_metrics(L.four_edge(c["bbox"]), p)["bits"] for c in cells]))
ok = abs(ex - 6.654311) < 5e-7 and abs(wo - 5.281303) < 5e-7
json.dump(dict(**{"pass": ok}, n_names=int(p.size), n_cells=len(cells), width_only_bits=wo, exact_box_bits=ex,
               paper_width_only_bits=5.281, paper_exact_box_bits=6.654), open(L.V3 / "out/gate_2010.json", "w"), indent=1)
print("gate", ok, ex, wo); sys.exit(0 if ok else 1)
