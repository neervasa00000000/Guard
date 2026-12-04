# Release additions: what regenerates each table and figure

Everything below is for the census list unless noted. Paths assume the repository layout `experiments/v3/` (scripts in `experiments/v3/scripts/`, geometry cache in `experiments/v3/out/`). On the author's box the same files are under `/workspace/guard_v3/`.

## Software and hardware
- Python 3 (version not recorded), `numpy==2.5.5`, `Pillow==13.0.0` built with Raqm 0.11.0 / FreeType 2.14.3 / HarfBuzz 14.5.0 / FriBidi 1.0.13, `PyMuPDF==1.27.2`, `pandas`, `matplotlib` (figures), `scipy` (McNemar exact test).
- Fonts: the 18 cells are 6 font families at 12, 16 and 24 px (DejaVu Sans and Liberation Sans/Mono among them; the full list and checksums are in the results folder). Use the same font files or widths will differ.
- Core scripts: any laptop CPU, a few minutes each, under 4 GB RAM. `defence_aware_unredact.py` needs about 1 hour on CPU and the external tool.
- `lm_paired` (language-model run): one GPU with at least 16 GB (Spot instance), about AUD 2 per run, `torch`, `transformers`, `bitsandbytes`, `accelerate`; model `Qwen/Qwen2.5-7B-Instruct`, revision `a09a35458c702b33eeacc393d103063234e8bc28`, 4-bit NF4.

## Install
```
python3 -m venv .venv && . .venv/bin/activate
pip install numpy==2.5.5 Pillow==13.0.0 PyMuPDF==1.27.2 pandas matplotlib scipy
git clone <unredact repository URL, see the paper's reference> /tmp/unredact && git -C /tmp/unredact checkout 196cc322d980666782e23a6e26aba9712ca4c6d1   # only for defence_aware_unredact.py
```
Check the install first: the geometry gate in the harness must reproduce 5.281303 (width-only exact) and 6.654311 (four-edge tight box) bits.

## Table and figure map
| Paper item | Script | Inputs | Expected output |
|---|---|---|---|
| Tail table (`tables/tail.tex`), Fig. mean vs p99 | `tail_extra.py` | `scripts/v3lib.py`, `out/geom_rebuilt.npz` | `tail_extra.csv`: exact pooled p99 9.96, worst cell max 18.7 |
| Census table (`census.tex`) bits, area, top-10 | main v3 results CSVs (`results_t311/`) | cell geometry | exact 5.281, Padme 3.398, C8 2.843, C32 1.152, C64 0.645, p95 0.215 |
| Census table "Cell range" column | `per_cell_bits.py` | `v3lib.py`, geometry | `per_cell_bits.csv`: exact 2.74-6.44, Padme 2.71-3.60, C8 2.20-3.51, C32 0.74-1.77, C64 0.04-0.98, p95 0.08-0.27 |
| Bootstrap intervals, Appendix A table (`cis.tex`) | `bootstrap_names.py` (1,000 draws, seed 20261205) | `v3lib.py`, geometry | `bootstrap_names.csv`: exact bias -0.027, C8 -0.005, four-edge tight box -0.064 |
| Font table (`fonts.tex`) | `per_cell_bits.py` | same | `per_cell_bits.csv` |
| Merged classes (Appendix D, `merge.tex`) | `merge_extremes.py` | same | `merge_extremes.csv`: worst cell max C8 15.23, C32 11.38, C64 18.60 |
| Second release (`rerelease.tex`), including exact second-box rows | `second_release_exact.py` | same | `second_release_exact.csv`: census 3.42 and 3.44 bits; run for all four lists |
| External tool (Appendix C, `unredact.tex`) | `defence_aware_unredact.py` | tool at `/tmp/unredact`, census list | `defence_aware.csv` (prior top-10: exact 0.323, Padme 0.211, C8 0.178, C64 0.083) |
| Language-model table (`lm.tex`) | `experiments/v3/lm_paired/` | prompts, candidate lists, model revision | `lm_paired.csv` (15/150 exact, 12/150 C8, 29/150 C64 and field) |
| Lists table, attackers, truncation, releases, alignment, render, PDF tables; Figs. leak vs area, releases, alignment | `make_all.py` in the paper folder | `data_used/*.csv` | regenerates every `tables/*.tex` and `figures/fig3-6.pdf` |

## Not regenerated yet
- Bootstrap intervals and exact-second-box rows for SSA, synthetic and Arezzo need those lists' span files (not on the author's box): run `bootstrap_names.py` and `second_release_exact.py` in the repository with each list.
- `fixes/ci_compare.csv` is superseded (it used per-cell bootstrap seeds); use `bootstrap_names.csv`.
