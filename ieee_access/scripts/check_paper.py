"""Self-check: every number the round-6 scripts recompute from the span files must appear, at the printed
precision, in the paper's generated tables (tables/*.tex). Usage: python3 check_paper.py <dir containing tables/>"""
import csv, sys
from pathlib import Path
from r6lib import OUT
T = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "tables"
rd = lambda n: list(csv.DictReader(open(OUT / n)))
f = lambda x, n=3: f"{float(x):.{n}f}"
fails = 0; total = 0
def need(table, s):
    global fails, total
    total += 1
    if s not in (T / table).read_text(): fails += 1; print("MISSING", table, s)
LN = {"census_2010": 0, "ssa_given": 1, "synthetic_full": 2, "arezzo_surnames": 3}
for r in rd("t06_t08_main.csv"):
    if r["defence"] == "field": continue
    need("lists.tex", f(r["bits"]))
    if r["list_id"] == "census_2010":
        for s in (f(r["bits"]), f(r["sd"], 2), f"{f(r['cell_min'],2)}--{f(r['cell_max'],2)}", f(r["area"]), f(r["top10"])): need("census.tex", s)
for r in rd("t05_tail.csv"):
    for s in (f(r["pooled_p99"], 2), f(r["mean_cell_max"], 2), f(r["worst_cell_max"], 2), f"{100*float(r['share_lt10']):.3f}", f" {r['alone']}\\\\"): need("tail.tex", s)
for r in rd("percell_padme_c8.csv"):
    if r["list_id"] == "census_2010":
        for k in ("exact", "C8", "padme"): need("fonts.tex", f(r[k], 2))
for r in rd("t09_unknown_font_size.csv"):
    for k in ("font_unknown", "size_unknown", "known"): need("attackers.tex", f(r[k]))
for r in rd("t09_truncated.csv"):
    need("trunc.tex", f(r["top10"])); need("trunc.tex", f"{float(r['expected_rank']):,.0f}")
for r in rd("t10_releases.csv"):
    if r["list_id"] == "census_2010" and r["defence"] in ("fresh U8", "fresh U32", "C8", "C32"): need("releases.tex", f(r["bits"]))
    if r["list_id"] == "synthetic_full" and r["defence"] == "fresh U8": need("releases.tex", f(r["bits"]))
for r in rd("t11_rerelease_all_rules.csv"):
    if r["list_id"] == "census_2010" and r["second"] != "same cell": need("rerelease.tex", f(r["added"], 2)); need("rerelease.tex", f(r["total"], 2))
for r in rd("t12_alignment.csv"):
    if r["list_id"] == "census_2010": need("align.tex", f(r["bits"], 4 if r["placement"] == "tight" else 3))
for r in rd("t14_bootstrap_bca.csv"):
    b = float(r["bias"])
    for s in (f(r["bits"]), f"{b:+.3f}", f"{f(r['plain_lo'])}--{f(r['plain_hi'])}", f"{f(float(r['plain_lo'])-b)}--{f(float(r['plain_hi'])-b)}"): need("cis.tex", s)
for r in rd("t15_merge.csv"):
    for s in (f(r["bits"]), f(r["mean_cell_max"], 2), f(r["worst_cell_max"], 2), f(r["width_vs_text"], 2)): need("merge.tex", s)
for r in rd("quantile_cap.csv"):
    if r["rule"] == "field": need("qcap.tex", f(r["area"], 2)); need("qcap.tex", f"{abs(float(r['bits'])):.3f}")
    if r["rule"] == "C64": need("qcap.tex", f"{f(r['bits'])} / {r['alone']}")
print(f"checked {total} values, {fails} missing"); sys.exit(1 if fails else 0)
