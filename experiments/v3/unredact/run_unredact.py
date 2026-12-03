"""External unredact build, aggregate rates only.

The tool is Alex Gilbert's unredact at commit 196cc322d980666782e23a6e26aba9712ca4c6d1.
Its own surname list and its own width test are used. OCR and the language-model
ranking step are not. No name is written.
"""
import csv
import os
import sys
import types
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for candidate in (HERE.parent / "_import" / "scripts", HERE.parent / "scripts", Path("/opt/guard/v3/scripts")):
    if (candidate / "v3lib.py").is_file():
        sys.path.insert(0, str(candidate))
        break
import v3lib as L
from e5_benchmark.width_class import published_width

TOOL = Path(os.environ.get("UNREDACT_DIR", "/opt/unredact"))
sys.path.insert(0, str(TOOL))
N = 400
SEED = 0
COMMIT = "196cc322d980666782e23a6e26aba9712ca4c6d1"


def _solver():
    source = (TOOL / "unredact/pipeline/dictionary.py").read_text()
    module = types.ModuleType("unredact_dictionary")
    exec(compile("from __future__ import annotations\n" + source, "dictionary.py", "exec"), module.__dict__)
    return module.solve_dictionary


def _setup():
    engine = L._mod("e1lib_ur", L.REPO / "research/main_sweep/lib.py")
    ours = engine.dict_surnames()["strings"]
    if ours[0][:1].isupper() and not ours[0].isupper():
        cap = str.title
    elif ours[0].isupper():
        cap = str.upper
    else:
        cap = str
    theirs = [cap(line.strip()) for line in (TOOL / "unredact/data/last_names.txt").read_text().splitlines() if line.strip()]
    return engine, ours, theirs


def _cell(index):
    solve_dictionary = _solver()
    engine, ours, theirs = _setup()
    cells, prior = L.load_cells()
    cell = cells[index]
    face = engine.font(cell["font"], cell["size"])
    tool_width = np.array([face.getlength(name) for name in theirs])
    listed = {name: position for position, name in enumerate(theirs)}
    rng = np.random.default_rng(SEED)
    sample = rng.choice(prior.size, size=N, p=prior)
    equal = True
    for position in sample[:5]:
        target = float(cell["span"][position])
        from_tool = {item.text for item in solve_dictionary(face, theirs, target, 2.0)}
        from_width = {theirs[j] for j in np.nonzero(np.abs(tool_width - target) <= 2.0)[0]}
        equal = equal and from_tool == from_width
    calibration = np.random.default_rng(1).choice(prior.size, 300, replace=False)
    offset = float(np.median([cell["span"][position] - face.getlength(ours[position]) for position in calibration]))
    configs = [("exact box", None, tolerance) for tolerance in (0.5, 1.0, 2.0)]
    configs += [(f"width-class C={width}", width, None) for width in (8, 64)]
    rows = []
    for name, width, tolerance in configs:
        hits = 0
        covered = 0
        counts = []
        published = None if width is None else published_width(cell["span"], width)
        for position in sample:
            truth = ours[position]
            tool_index = listed.get(truth)
            if width is None:
                target = float(cell["span"][position]) - offset
                allowed = float(tolerance)
            else:
                target = float(published[position]) - width / 2.0 - offset
                allowed = width / 2.0 + 1.0
            matched = np.abs(tool_width - target) <= allowed
            counts.append(int(matched.sum()))
            if tool_index is not None:
                covered += 1
                hits += int(bool(matched[tool_index]))
        rows.append({
            "cell": index,
            "font": cell["font"],
            "size": cell["size"],
            "defence": name,
            "tolerance": tolerance if tolerance is not None else width / 2.0 + 1.0,
            "offset": offset,
            "n": N,
            "truth_in_tool_list": covered / N,
            "truth_returned": hits / N,
            "truth_returned_given_listed": hits / max(covered, 1),
            "tool_median_candidates": float(np.median(counts)),
            "tool_share_le10": float(np.mean(np.asarray(counts) <= 10)),
            "equality_check": equal,
        })
    return rows


def main():
    head = (TOOL / ".git/HEAD").read_text().strip() if (TOOL / ".git/HEAD").is_file() else ""
    print(f"unredact_dir {TOOL} head_file {head}", flush=True)
    workers = min(4, int(sys.argv[1]) if len(sys.argv) > 1 else 4)
    HERE.mkdir(parents=True, exist_ok=True)
    with Pool(workers) as pool:
        rows = [row for block in pool.map(_cell, range(18)) for row in block]
    with (HERE / "per_cell.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = []
    seen = []
    for row in rows:
        key = (row["defence"], row["tolerance"])
        if key not in seen:
            seen.append(key)
    for defence, tolerance in seen:
        group = [row for row in rows if row["defence"] == defence and row["tolerance"] == tolerance]
        item = {
            "defence": defence,
            "tolerance": tolerance,
            "commit": COMMIT,
            "n_per_cell": N,
            "all_equality_checks": all(row["equality_check"] for row in group),
        }
        for field in ("truth_in_tool_list", "truth_returned", "truth_returned_given_listed", "tool_median_candidates", "tool_share_le10"):
            item[field] = float(np.mean([row[field] for row in group]))
        summary.append(item)
        print({key: (round(value, 4) if isinstance(value, float) else value) for key, value in item.items()}, flush=True)
    with (HERE / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    if not all(row["all_equality_checks"] for row in summary):
        print("EQUALITY_CHECK_FAILED", flush=True)


if __name__ == "__main__":
    main()
