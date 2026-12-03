# Confidence intervals and tail metrics

Spot `c2d-highcpu-4`, `europe-west1-b`, no external IP. The VM rechecked the 2010 gate on the verified geometry cache, scored every defence in the imported P1 list, and was deleted. `guard-v3-e2` was not changed.

Bits, min-entropy, worst-name, the 99th and 99.9th percentile of per-name leak, prior mass above 8, 10 and 12 bits, names alone in their box, top-1, top-10 and area cost are in `results.csv`. `per_cell.csv` is the 18 cells.

The name interval is 1,000 resamples of the 50,000 names, then the 2.5 and 97.5 percentiles of the 18-cell mean. It is computed for bits of the deterministic defences. A resample drops some classes, so those percentiles sit a little below the full-sample bits. The cell interval resamples the 18 cell means and is the one that moves when cells differ. Uniform rows have a cell interval for bits. Their name interval, percentile tails and top-10 were not computed in this run: the uniform scorer returns the mean and the worst name, not a per-name vector, and top-10 under the true prior is undefined for that channel in the imported scorer.

| method | r | bits | name interval | cell interval | worst name | p99 | top-10 |
|---|---:|---:|---|---|---:|---:|---:|
| exact box | 1 | 6.654 | 6.573, 6.606 | 6.091, 7.132 | 19.07 | 13.57 | 0.501 |
| width-class C=8 | 1 | 2.843 | 2.829, 2.849 | 2.671, 3.021 | 16.11 | 8.01 | 0.181 |
| width-class C=32 | 1 | 1.152 | 1.140, 1.162 | 0.996, 1.307 | 13.50 | 5.82 | 0.101 |
| fixed p95 | 1 | 0.215 | 0.207, 0.221 | 0.184, 0.240 | 18.54 | 10.61 | 0.070 |
| field box | 1 | 0.000 | 0.000, 0.000 | 0.000, 0.000 | 0.00 | 0.00 | 0.059 |
| uniform U(0, 8) | 1 | 2.684 |  | 2.509, 2.870 | 15.65 |  |  |
| uniform U(0, 8) | 8 | 4.549 |  | 4.119, 4.913 | 17.92 |  |  |
| uniform U(0, 32) | 8 | 3.158 |  | 2.945, 3.377 | 15.99 |  |  |

Full rows, including grids, Padmé and every class width, are in `results.csv`.
