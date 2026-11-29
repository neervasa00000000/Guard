# Ink-anchored padding against the 64 px grid

Source: `research/main_sweep/data/paired_tests.csv`, comparison `64>pad`, metric top-10, surnames, LAYOUT-BOX, attacker A1. One row per font and size. n = 2,000.

A cell is counted as significant when `p_holm` is below 0.05. Liberation: 9 of 9 cells. DejaVu: 0 of 6 cells. Noto: 0 of 3 cells. The pooled row is not one of those 18 cells.

The positive `difference` is the 64 px grid minus the padding top-10. Liberation cells are the ones with a significant padding advantage on this comparison. That is nine Liberation cells (Mono, Sans and Serif at 12, 16 and 24 px), none of the six DejaVu cells, and none of the three Noto cells.
