# Claim map

Each row is a printed headline and the file that holds it. Machine-checked table cells remain in `scripts/locked_values.json`. This file is the human map for this manuscript's eight tables. The repository is reference [30]. The 2.80-bit digit-string figure is not a claim here.

| Id | Paper | Printed | File |
|---|---|---|---|
| t4-exact-surnames | Table 2 | matched four-edge exact box, A1, n=36,000, 6.66 bits, top-10 50.2% (file 6.6556889676432816 and 0.5019722222222223) | `research/main_sweep/pooled/pooled.csv` |
| t5-pad-24px-only | section 4.2 | pooled start-aligned width 128, 0.055 [0.051, 0.059], analytic 0.0586. The 12 px and 16 px rows are 0; only the 24 px cells are nonzero | `research/main_sweep/data/knowledge_matched/summary.csv` |
| t5-pad-128 | Table 2 | surnames, layout box, A2, pen-anchored 128, n=36,000, top-10 0.06233333333333333, bits 0.07857667109264782 | `research/main_sweep/pooled/pooled.csv` |
| t6-width-class | Table 4 | corrected width-only class, 18 cells, 5.2813030131 bits | `results/class_policies/pooled.csv` |
| t6-four-edge | Table 4 | corrected four-edge class, 18 cells, 6.6543112091 bits | `results/class_policies/pooled.csv` |
| t7-five-release | Table 5 | five-release padding 1.157 ± 0.0012, from 1.1569637258 and 1.1569385518 at N=10,000, master seed 20261130. The two seed-index means are not independent | `results/repeated_releases/five_release_se.json` |
| t7-r1 | Table 5 | R1 at R=64, bits 0.5986393826228226 for T=1, 2, 3 and 5 | `results/random_padding/part_a_headline.csv` |
| t7-r2 | Table 5 | R2 at R=64 and T=5, bits 1.8373157955657073 | `results/random_padding/part_a_headline.csv` |
| t8-weaker | Table 6 | surname top-10 rows for the weaker attackers | `research/main_sweep/pooled/pooled.csv` |
| t9-font-known-22 | Table 7 | font-known exact, n=1,936, 22 px, bits 0.4159819190415436, interval [0.3450026728266609, 0.5070018116692444], seed 20261121 | `research/original_names/results/font_matched/summary.csv` |
| t9-generic-31 | Table 7 | generic exact, n=5,311, 31 px, bits 0.06092671210454497, interval [0.04458418641281253, 0.08040336740891488], seed 20261114 | `research/original_names/results/generic_attacker/summary.csv` |
| t9-sweep | Table 7 | exact-box bits at 0, 8, 16, 22 and 31 px | `results/tolerance_sweep/tol_sweep.csv` |
| scan-16 | §4.4 | 16 px, scan, LibreOffice-matched, exact, n=100, top-10 0.27 | `results/reruns/mock_forms_reconstruction/summary.csv` |
| scan-16-clean | §4.4 | same attacker, clean condition, n=100, top-10 0.36 | `results/reruns/mock_forms_reconstruction/summary.csv` |
| pdf-oracle | §4.4 | exact oracle, n=240, bits 4.288818767412631 | `results/controlled_pdf/summary.csv` |
| pdf-counts | §4.4 | unknown-policy true name kept on 157 of 160 in-library exact pages and 8 of 80 held-out exact pages | `results/controlled_pdf/SUMMARY.md` |
| font-alt | fonts | alternate Liberation Sans SHA-256 `f8ace1f892b2bd9dc1792ba7f097fa7588f84fed48321480e04de5390828221f` | `results/font_sensitivity/font_hashes.csv` |
| snapping-392 | archive | 392 of 392 redactions match, not a table cell | `results/snapping_check/summary.csv` |
| pdf-start-unknown | §4.4 | test, start-aligned, unknown policy, n=240, bits 4.064405051825068, top-10 0 | `results/controlled_pdf/summary.csv` |
| pdf-start-oracle | §4.4 | test, start-aligned, oracle, n=240, bits 0.00018092746445582306, top-10 0 | `results/controlled_pdf/summary.csv` |
| heldout-exact | §4.4 | held-out font, exact, n=816, 68 names, top-10 and truth-in 0.07352941176470588 | `research/pdf_writers/results/statistics.json` |
| heldout-grid | §4.4 | held-out font, 16 px grid, top-10 0.2181372549019608, truth-in 0.8553921568627451, difference 0.12990196078431374 | `research/pdf_writers/results/statistics.json` |
| c160 | Table 3 | pooled start-aligned width 160, mean bits 0.0057925588424403, max 14.56020421783338 at Liberation Serif 24 px, 10 names | `research/main_sweep/data/per_person/tail_summary.csv` |
| doclaynet-prior | §4.4 | evaluation prior top-10 0.12264150943396226, n=954 | `research/doclaynet_validation/results/summary.csv` |

The 25 case archives named in `research/main_sweep/cases/SHA256SUMS`, and the four knowledge-matched case archives named in `research/main_sweep/data/knowledge_matched/SHA256SUMS`, are in this tree. `results/tables/values.csv` is the rebuilt value table.

The 0.055 [0.051, 0.059] and analytic 0.0586 pair is claim `t5-pad-24px-only`. It is the pooled start-aligned width-128 row. The 12 px and 16 px rows of that policy are 0, and the 24 px row divided by three is the pooled pair.

`tests/test_stored_a1_cell.py` checks one stored smoke cell. It is not attacker A1 in Table 1.

Of the 254 locked rows that were marked as manuscript figures, 50 still match a figure printed for that result and use the table numbers above. The other 204 stay in `scripts/locked_values.json` as archive-only rows. Their expected values are unchanged, and they are not manuscript cells. A shared number was not enough: 7.70 is the DejaVu Serif exact-box end of the reported range, not a separate per-font top-10, and 0.01 is the mass threshold, not a per-font padding cell. Table 3's list-anchor cells (0.645, 0.076, 18.60, 0.0058 and the rest) are not stored as those printed figures in the locked file; claim `c160` points at the width-160 row.
