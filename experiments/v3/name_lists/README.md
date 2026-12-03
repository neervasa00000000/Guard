# Other name lists

Same 18 font and size cells as the census geometry, rendered again for each list. Defences are the exact box, width-class C=8/32/64, Padmé, fixed p95, the field box, and uniform U(0,8) and U(0,32) at 1 and 8 releases.

Bits for a deterministic box are the class entropy. The name interval is 1,000 resamples of the names inside each cell, then the 2.5 and 97.5 percentiles of the 18-cell mean. That interval sits below the full-sample value, because a resample drops classes. The cell interval resamples the 18 cell means. Uniform rows have a cell interval only. Worst name is the largest pointwise leak. p99 is the unweighted 99th percentile of the pointwise leak. Top-10 ranks by the list prior, with ties in expectation. For uniform padding the top-10 is the prior-ranked attacker averaged over the exact distribution of the release intersection.

Field-box bits are numerical zero (the stored values are rounding dust around 1e-14).

The official SSA zip returned HTTP 403 from the VM. The file used instead is the SSA `names.zip` stored at `hackerb9/ssa-baby-names` `raw-data/names.zip`, sha256 `67cf9c3fbbbcc18994cc071417267c48545130131112bcda83a9a36b2abcbc7e`, 141 yearly files through 2020. The data are a US government work. The mirror repository's code is LGPL-2.1 and was not used. Arezzo is one municipality (16,648 surnames), not a national list. Attribution: Comune di Arezzo, Statistica sulla frequenza dei cognomi censiti nel Comune di Arezzo al 31/12/2017, modified 2018-07-03, CC BY 2.0 IT in the zip (the EU portal label says CC BY 4.0).

Full intervals are in `results.csv`. Means below are the 18-cell averages.

| list | method | bits | worst | p99 | top-10 |
|---|---|---:|---:|---:|---:|
| SSA given | exact box | 6.441 | 22.663 | 15.375 | 0.746 |
| SSA given | width-class C=8 | 2.640 | 21.412 | 7.586 | 0.290 |
| SSA given | width-class C=32 | 1.028 | 16.457 | 5.082 | 0.168 |
| SSA given | width-class C=64 | 0.529 | 12.180 | 3.657 | 0.140 |
| SSA given | Padmé | 3.262 | 20.647 | 8.034 | 0.358 |
| SSA given | fixed p95 | 0.204 | 22.317 | 11.571 | 0.128 |
| SSA given | field box | 0 | 0 | 0 | 0.110 |
| SSA given | uniform U(0,8), r=1 | 2.478 | 21.247 | 7.387 | 0.274 |
| SSA given | uniform U(0,8), r=8 | 4.313 | 22.027 | 10.564 | 0.489 |
| SSA given | uniform U(0,32), r=1 | 0.989 | 17.112 | 4.483 | 0.165 |
| SSA given | uniform U(0,32), r=8 | 2.945 | 21.409 | 8.111 | 0.329 |
| synthetic full | exact box | 7.240 | 16.959 | 12.122 | 0.230 |
| synthetic full | width-class C=8 | 3.151 | 16.101 | 7.361 | 0.039 |
| synthetic full | width-class C=32 | 1.389 | 12.655 | 5.094 | 0.016 |
| synthetic full | width-class C=64 | 0.679 | 10.295 | 4.029 | 0.011 |
| synthetic full | Padmé | 2.865 | 16.466 | 7.247 | 0.034 |
| synthetic full | fixed p95 | 0.448 | 16.627 | 9.099 | 0.022 |
| synthetic full | field box | 0 | 0 | 0 | 0.007 |
| synthetic full | uniform U(0,8), r=1 | 3.009 | 15.631 | 7.162 | 0.036 |
| synthetic full | uniform U(0,8), r=8 | 4.897 | 16.843 | 9.185 | 0.089 |
| synthetic full | uniform U(0,32), r=1 | 1.366 | 11.831 | 4.583 | 0.016 |
| synthetic full | uniform U(0,32), r=8 | 3.487 | 15.858 | 7.666 | 0.049 |
| Arezzo surnames | exact box | 6.584 | 16.607 | 14.924 | 0.546 |
| Arezzo surnames | width-class C=8 | 3.095 | 16.607 | 10.414 | 0.181 |
| Arezzo surnames | width-class C=32 | 1.352 | 16.196 | 8.515 | 0.091 |
| Arezzo surnames | width-class C=64 | 0.815 | 15.163 | 6.982 | 0.070 |
| Arezzo surnames | Padmé | 3.577 | 16.607 | 9.980 | 0.217 |
| Arezzo surnames | fixed p95 | 0.159 | 16.607 | 12.962 | 0.055 |
| Arezzo surnames | field box | 0 | 0 | 0 | 0.046 |
| Arezzo surnames | uniform U(0,8), r=1 | 2.935 | 16.594 | 10.211 | 0.170 |
| Arezzo surnames | uniform U(0,8), r=8 | 4.799 | 16.607 | 12.184 | 0.339 |
| Arezzo surnames | uniform U(0,32), r=1 | 1.329 | 16.027 | 8.385 | 0.088 |
| Arezzo surnames | uniform U(0,32), r=8 | 3.408 | 16.587 | 10.731 | 0.212 |
