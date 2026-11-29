#!/usr/bin/env python3
"""Compare regenerated values with the locked result numbers."""
import csv
import json
import sys
from pathlib import Path
from number_checks import compare,compare_aggregate

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = ROOT / "scripts" / "locked_values.json"
VALUES = ROOT / "results" / "tables" / "values.csv"


def main():
    if not EXPECTED.is_file():
        print("FAIL\tscripts/locked_values.json is missing")
        return 1
    if not VALUES.is_file():
        print("FAIL\tresults/tables/values.csv is missing; run scripts/regenerate_tables.py")
        return 1
    spec = json.loads(EXPECTED.read_text())
    got = {}
    for row in csv.DictReader(VALUES.open()):
        got[row["id"]] = float(row["value"])
    failed = 0
    passed = 0
    exploratory = 0
    for item in spec["numbers"]:
        status = item.get("status", "CHECK")
        label = f"{item['source']}\t{item['id']}"
        if status == "EXPLORATORY":
            exploratory += 1
            print(f"EXPLORATORY\t{label}\t{item.get('reason', '')}")
            continue
        if item["id"] not in got:
            failed += 1
            print(f"FAIL\t{label}\tmissing from results/tables/values.csv")
            continue
        value = got[item["id"]]
        rule = item.get("rule", "abs")
        expected = item.get("expected")
        tol = float(item.get("tol", 0))
        if rule == "lt":
            ok = value < expected
            detail = f"got {value:.6g}, expected < {expected}"
        else:
            ok = abs(value - expected) <= tol
            detail = f"got {value:.6g}, expected {expected} ± {tol}"
        if ok:
            passed += 1
            print(f"PASS\t{label}\t{detail}")
        else:
            failed += 1
            print(f"FAIL\t{label}\t{detail}")
    print(f"SUMMARY\tPASS {passed}\tFAIL {failed}\tEXPLORATORY {exploratory}")
    section=spec.get('reruns',{})
    numeric_passed=0
    for source in section.get('sources',[]):
        count,errors=compare(ROOT,source,section.get('absolute_tolerance',1e-12))
        numeric_passed+=count;failed+=len(errors)
        print(f"RERUNS\t{source['path']}\tPASS {count}\tFAIL {len(errors)}")
        for error in errors[:20]:print('FAIL\tRERUNS\t'+error)
    for item in section.get('aggregates',[]):
        count,errors=compare_aggregate(ROOT,item,section.get('absolute_tolerance',1e-12))
        numeric_passed+=count;failed+=len(errors)
        print(f"RERUNS AGGREGATE\t{item['id']}\tPASS {count}\tFAIL {len(errors)}")
        for error in errors:print('FAIL\tRERUNS\t'+error)
    if section:
        print(f"RERUNS SUMMARY\tPASS {numeric_passed}\tOVERALL FAIL {failed}\t{section['status']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
