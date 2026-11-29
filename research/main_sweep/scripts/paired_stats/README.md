# Paired test

`paired.py` is a one-sided sign-flip test. The unit is the target index within a font-size cell, n=2,000. The pooled row has n=36,000.

Sign flips: 100,000 draws, seed 20261119. The p-value is `(1 + count of null sums at least as large as the observed sum) / 100001`.

Bootstrap interval: 10,000 draws, seed 20261120.

Holm is applied across the 18 font-size cells within each comparison, list, attacker, observation model, and metric. The pooled p-value is separate.

The grouped npz inputs are not in this tree, so the test was not re-run. The archived table is `research/main_sweep/data/paired_tests.csv`.
