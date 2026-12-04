"""Review check. The numbers stay in the scorer this file calls."""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "experiments/v3/fixes"))
sys.path.insert(0, str(REPO / "experiments/v3/scripts"))
sys.path.insert(0, str(REPO / "experiments/v3/review2"))
import run_fixes
import run_review2


def main():
    groups = run_fixes.groups_from_spans()
    run_fixes.gate_or_die(groups["census_2010"], groups["census_2010"][0]["prior"])
    rows = run_review2._render(run_review2.HERE / "render_bits.npz")
    run_review2._write(run_review2.HERE / "render.csv", rows)
    print(f"rendered_image {len(rows)}", flush=True)


if __name__ == "__main__":
    main()
