"""Recompute every locked number from the saved spans and the geometry cache.

Run from the repository after experiments/v3/fixes/spans_*.npz exists:

    python3 experiments/v3/verify_numbers.py 4
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "fixes"))
import run_fixes


def _lock_path():
    for path in (ROOT / "NUMBERS_LOCK.csv", ROOT / "fixes" / "NUMBERS_LOCK.csv"):
        if path.is_file():
            return path
    raise SystemExit("NUMBERS_LOCK.csv is missing")


def main():
    workers = min(4, int(sys.argv[1]) if len(sys.argv) > 1 else 4)
    groups = run_fixes.groups_from_spans()
    exact, width, n_names, n_cells = run_fixes.gate_values(groups["census_2010"], groups["census_2010"][0]["prior"])
    if n_names != 50000 or n_cells != 18 or abs(exact - run_fixes.EXACT_GATE) > 1e-9 or abs(width - run_fixes.WIDTH_GATE) > 1e-9:
        print(f"GATE CHANGED exact {exact!r} width {width!r}", flush=True)
        raise SystemExit(2)
    fresh, _tables = run_fixes.build(groups, workers)
    saved = {row["name"]: row for row in csv.DictReader(_lock_path().open(newline=""))}
    if set(saved) != {row["name"] for row in fresh}:
        missing = sorted(set(saved) - {row["name"] for row in fresh})
        extra = sorted({row["name"] for row in fresh} - set(saved))
        print(f"LOCK SET mismatch missing={missing[:8]} extra={extra[:8]}", flush=True)
        raise SystemExit(5)
    bad = 0
    for row in fresh:
        old = saved[row["name"]]
        if abs(float(old["value"]) - float(row["value"])) > 1e-8:
            print(f"MISMATCH {row['name']} lock={old['value']} rerun={row['value']}", flush=True)
            bad += 1
        if old["script"] != row["script"] or old["output_file"] != row["output_file"] or old["seed"] != row["seed"]:
            print(f"SOURCE MISMATCH {row['name']}", flush=True)
            bad += 1
    if bad:
        raise SystemExit(5)
    print(f"verified {len(fresh)} numbers", flush=True)


if __name__ == "__main__":
    main()
