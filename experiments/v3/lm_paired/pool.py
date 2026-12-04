"""Pool shard CSVs. Hashes and ranks only."""
from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path

METHODS = ("exact", "C8", "C16", "C64", "padme", "field")
HERE = Path(__file__).resolve().parent


def _rows() -> list[dict]:
    paths = sorted(HERE.glob("per_name_s*.csv"))
    if not paths:
        paths = [HERE / "per_name.csv"]
    rows = []
    for path in paths:
        if not path.is_file():
            continue
        with path.open(newline="") as handle:
            rows.extend(list(csv.DictReader(handle)))
    return rows


def _flag(row: dict, key: str) -> int:
    return int(float(row[key]))


def mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    total = sum(math.comb(n, i) for i in range(k + 1))
    return min(1.0, 2 * total / (2 ** n))


def main() -> None:
    rows = _rows()
    if not rows:
        raise SystemExit("no shard rows")
    with (HERE / "per_name.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    by = defaultdict(list)
    for row in rows:
        by[row["defence"]].append(row)
    pooled = []
    comparisons = []
    for method in METHODS:
        group = by[method]
        n = len(group)
        def count(key: str) -> int:
            return sum(_flag(row, key) for row in group)
        top1_lm = count("lm_top1")
        top10_lm = count("lm_top10")
        top1_prior = count("prior_top1")
        top10_prior = count("prior_top10")
        truth = count("truth_in_scored")
        lm_not_prior = sum(1 for row in group if _flag(row, "lm_top10") and not _flag(row, "prior_top10"))
        prior_not_lm = sum(1 for row in group if _flag(row, "prior_top10") and not _flag(row, "lm_top10"))
        pooled.append({
            "defence": method,
            "n": n,
            "top1_lm": f"{top1_lm}/{n}",
            "top10_lm": f"{top10_lm}/{n}",
            "top1_prior": f"{top1_prior}/{n}",
            "top10_prior": f"{top10_prior}/{n}",
            "top1_lm_count": top1_lm,
            "top10_lm_count": top10_lm,
            "top1_prior_count": top1_prior,
            "top10_prior_count": top10_prior,
            "scored_count_mean": f"{sum(int(row['scored_count']) for row in group) / n:.4f}" if n else "",
            "candidate_count_mean": f"{sum(int(row['candidate_count']) for row in group) / n:.4f}" if n else "",
            "truth_in_scored_count": f"{truth}/{n}",
            "capped_truth_in_scored": f"{count('capped_truth_in_scored')}/{n}",
            "capped_top1_prior": f"{count('capped_prior_top1')}/{n}",
            "capped_top10_prior": f"{count('capped_prior_top10')}/{n}",
        })
        comparisons.append({
            "comparison": f"{method} lm_top10 vs prior_top10",
            "first_yes_second_no": lm_not_prior,
            "second_yes_first_no": prior_not_lm,
            "n": n,
            "mcnemar_p": f"{mcnemar(lm_not_prior, prior_not_lm):.6g}",
        })
    by_case = defaultdict(dict)
    for row in rows:
        by_case[row["case_id"]][row["defence"]] = row
    for left, right in (("exact", "C8"), ("exact", "C64"), ("exact", "padme")):
        b = c = n = 0
        for case in by_case.values():
            if left not in case or right not in case:
                continue
            n += 1
            a = _flag(case[left], "lm_top10")
            d = _flag(case[right], "lm_top10")
            if a and not d:
                b += 1
            elif d and not a:
                c += 1
        comparisons.append({
            "comparison": f"lm_top10 {left} vs {right}",
            "first_yes_second_no": b,
            "second_yes_first_no": c,
            "n": n,
            "mcnemar_p": f"{mcnemar(b, c):.6g}",
        })
    with (HERE / "pooled.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(pooled[0]))
        writer.writeheader()
        writer.writerows(pooled)
    with (HERE / "comparisons.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(comparisons[0]))
        writer.writeheader()
        writer.writerows(comparisons)
    print(f"pooled {len(rows)} rows")


if __name__ == "__main__":
    main()
