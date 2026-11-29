# Claim map

Each row is a printed headline and the file that holds it. Machine-checked table cells remain in `scripts/locked_values.json`. This file is the human map for the current manuscript. The 2.80-bit digit-string figure is not a claim here.

| Id | Paper | Printed | File |
|---|---|---|---|
| t4-exact-surnames | Table 4 | matched four-edge exact box, A1, n=36,000, 6.66 bits, top-10 50.2% (file 6.6556889676432816 and 0.5019722222222223) | `research/main_sweep/pooled/pooled.csv` |
| t5-pad-24px-only | Table 5 | pooled start-aligned width 128, 0.055 [0.051, 0.059], analytic 0.0586. The 12 px and 16 px rows are 0; only the 24 px cells are nonzero | `research/main_sweep/data/knowledge_matched/summary.csv` |
| t5-pad-128 | Table 5 | surnames, layout box, A2, pen-anchored 128, n=36,000, top-10 0.06233333333333333, bits 0.07857667109264782 | `research/main_sweep/pooled/pooled.csv` |
| t6-width-class | Table 6 | corrected width-only class, 18 cells, 5.2813030131 bits | `results/class_policies/pooled.csv` |
| t6-four-edge | Table 6 | corrected four-edge class, 18 cells, 6.6543112091 bits | `results/class_policies/pooled.csv` |
| t7-five-release | Table 7 | five-release padding 1.157 ± 0.001, from 1.1569637258 and 1.1569385518 at N=10,000, seed 20261130 | `results/repeated_releases/five_release_se.json` |
| t7-r1 | Table 7 | R1 at R=64, bits 0.5986393826228226 for T=1, 2, 3 and 5 | `results/random_padding/part_a_headline.csv` |
| t7-r2 | Table 7 | R2 at R=64 and T=5, bits 1.8373157955657073 | `results/random_padding/part_a_headline.csv` |
| t8-weaker | Table 8 | surname top-10 rows for the weaker attackers | `research/main_sweep/pooled/pooled.csv` |
| t9-font-known-22 | Table 9 | font-known exact, n=1,936, 22 px, bits 0.4159819190415436, interval [0.3450026728266609, 0.5070018116692444], seed 20261121 | `research/original_names/results/font_matched/summary.csv` |
| t9-generic-31 | Table 9 | generic exact, n=5,311, 31 px, bits 0.06092671210454497, interval [0.04458418641281253, 0.08040336740891488], seed 20261114 | `research/original_names/results/generic_attacker/summary.csv` |
| t9-sweep | Table 9 | exact-box bits at 0, 8, 16, 22 and 31 px | `results/tolerance_sweep/tol_sweep.csv` |
| scan-16 | §4.4 | 16 px, scan, LibreOffice-matched, exact, n=100, top-10 0.27 | `results/reruns/mock_forms_reconstruction/summary.csv` |
| scan-16-clean | §4.4 | same attacker, clean condition, n=100, top-10 0.36 | `results/reruns/mock_forms_reconstruction/summary.csv` |
| pdf-oracle | §4.4 | exact oracle, n=240, bits 4.288818767412631 | `results/controlled_pdf/summary.csv` |
| pdf-counts | §4.4 | unknown-policy true name kept on 157 of 160 in-library exact pages and 8 of 80 held-out exact pages | `results/controlled_pdf/SUMMARY.md` |
| font-alt | fonts | alternate Liberation Sans SHA-256 `f8ace1f892b2bd9dc1792ba7f097fa7588f84fed48321480e04de5390828221f` | `results/font_sensitivity/font_hashes.csv` |
| snapping-392 | archive | 392 of 392 redactions match, not a table cell | `results/snapping_check/summary.csv` |

The 0.055 [0.051, 0.059] and analytic 0.0586 pair is claim `t5-pad-24px-only`. It is the pooled start-aligned width-128 row. The 12 px and 16 px rows of that policy are 0, and the 24 px row divided by three is the pooled pair.

`tests/test_stored_a1_cell.py` checks one stored smoke cell. It is not attacker A1 in Table 1.
