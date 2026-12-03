# Guard v3

Aggregate leakage tables for published redaction widths. The result files contain counts and rates. They do not contain name strings. Court PDFs and other real documents were not collected.

The 2010 gate passed on every VM: exact box 6.654311 bits, width only 5.281303 bits. Full precision is in the CSVs. Figures below are rounded to three decimals. Name intervals are raw resample percentiles and sit below the full-sample bits. Uniform rows have cell intervals; their name intervals are blank.

## 1. Other name lists

SSA given names, n=50,000, prior entropy 10.647 bits. The official zip returned HTTP 403; the bytes are the 2021-dated mirror, sha256 `67cf9c3fbbbcc18994cc071417267c48545130131112bcda83a9a36b2abcbc7e`. Synthetic full names, n=50,000, prior entropy 15.074 bits, are the head of the product of public given-name and surname frequencies. Arezzo surnames, n=16,648, prior entropy 12.176 bits, are one Italian municipality, CC BY 2.0 IT, not a national list.

| list | defence | bits | name CI | cell CI | worst | p99 | top-10 |
|---|---|---:|---|---|---:|---:|---:|
| SSA given | exact box | 6.441 | 6.264–6.326 | 5.911–6.958 | 22.663 | 15.375 | 0.746 |
| SSA given | width-class C=8 | 2.640 | 2.607–2.647 | 2.471–2.815 | 21.412 | 7.586 | 0.290 |
| SSA given | width-class C=32 | 1.028 | 1.004–1.045 | 0.900–1.153 | 16.457 | 5.082 | 0.168 |
| SSA given | width-class C=64 | 0.529 | 0.511–0.544 | 0.367–0.685 | 12.180 | 3.657 | 0.140 |
| SSA given | Padmé | 3.262 | 3.223–3.264 | 3.111–3.387 | 20.647 | 8.034 | 0.358 |
| SSA given | fixed p95 | 0.204 | 0.175–0.220 | 0.181–0.225 | 22.317 | 11.571 | 0.128 |
| SSA given | field box | 0 | 0–0 | 0–0 | 0 | 0 | 0.110 |
| SSA given | U(0,8), r=1 | 2.478 |  | 2.305–2.675 | 21.247 | 7.387 | 0.274 |
| SSA given | U(0,8), r=8 | 4.313 |  | 3.901–4.671 | 22.027 | 10.564 | 0.489 |
| SSA given | U(0,32), r=1 | 0.989 |  | 0.856–1.122 | 17.112 | 4.483 | 0.165 |
| SSA given | U(0,32), r=8 | 2.945 |  | 2.747–3.157 | 21.409 | 8.111 | 0.329 |
| synthetic | exact box | 7.240 | 7.223–7.231 | 6.592–7.862 | 16.959 | 12.122 | 0.230 |
| synthetic | width-class C=8 | 3.151 | 3.147–3.153 | 2.970–3.341 | 16.101 | 7.361 | 0.039 |
| synthetic | width-class C=32 | 1.389 | 1.386–1.392 | 1.220–1.547 | 12.655 | 5.094 | 0.016 |
| synthetic | width-class C=64 | 0.679 | 0.676–0.682 | 0.523–0.837 | 10.295 | 4.029 | 0.011 |
| synthetic | Padmé | 2.865 | 2.861–2.868 | 2.824–2.907 | 16.466 | 7.247 | 0.034 |
| synthetic | fixed p95 | 0.448 | 0.441–0.452 | 0.385–0.497 | 16.627 | 9.099 | 0.022 |
| synthetic | field box | 0 | 0–0 | 0–0 | 0 | 0 | 0.007 |
| synthetic | U(0,8), r=1 | 3.009 |  | 2.837–3.184 | 15.631 | 7.162 | 0.036 |
| synthetic | U(0,8), r=8 | 4.897 |  | 4.462–5.273 | 16.843 | 9.185 | 0.089 |
| synthetic | U(0,32), r=1 | 1.366 |  | 1.207–1.537 | 11.831 | 4.583 | 0.016 |
| synthetic | U(0,32), r=8 | 3.487 |  | 3.287–3.717 | 15.858 | 7.666 | 0.049 |
| Arezzo | exact box | 6.584 | 6.503–6.541 | 6.029–7.067 | 16.607 | 14.924 | 0.546 |
| Arezzo | width-class C=8 | 3.095 | 3.080–3.100 | 2.919–3.261 | 16.607 | 10.414 | 0.181 |
| Arezzo | width-class C=32 | 1.352 | 1.339–1.361 | 1.189–1.510 | 16.196 | 8.515 | 0.091 |
| Arezzo | width-class C=64 | 0.815 | 0.805–0.824 | 0.674–0.935 | 15.163 | 6.982 | 0.070 |
| Arezzo | Padmé | 3.577 | 3.558–3.579 | 3.449–3.691 | 16.607 | 9.980 | 0.217 |
| Arezzo | fixed p95 | 0.159 | 0.154–0.162 | 0.149–0.169 | 16.607 | 12.962 | 0.055 |
| Arezzo | field box | 0 | 0–0 | 0–0 | 0 | 0 | 0.046 |
| Arezzo | U(0,8), r=1 | 2.935 |  | 2.760–3.107 | 16.594 | 10.211 | 0.170 |
| Arezzo | U(0,8), r=8 | 4.799 |  | 4.372–5.162 | 16.607 | 12.184 | 0.339 |
| Arezzo | U(0,32), r=1 | 1.329 |  | 1.185–1.479 | 16.027 | 8.385 | 0.088 |
| Arezzo | U(0,32), r=8 | 3.408 |  | 3.219–3.636 | 16.587 | 10.731 | 0.212 |

## 2. Ablations

Census surnames. C=1 matches the width-only gate. Kerning on matches the exact-box gate. Start-aligned padding matches the width-only score. Centring a field-width box still leaks 4.472 bits, because the left edge moves with the ink.

| factor | setting | defence | bits | top-10 |
|---|---|---|---:|---:|
| class width | C=1 | width-class | 5.281 | 0.370 |
| class width | C=2 | width-class | 4.473 | 0.297 |
| class width | C=4 | width-class | 3.658 | 0.233 |
| class width | C=8 | width-class | 2.843 | 0.181 |
| class width | C=16 | width-class | 1.967 | 0.136 |
| class width | C=32 | width-class | 1.152 | 0.101 |
| class width | C=64 | width-class | 0.645 | 0.082 |
| class width | C=128 | width-class | 0.076 | 0.062 |
| class width | C=256 | width-class | 0 | 0.059 |
| font size | 12 px | exact box | 6.380 | 0.475 |
| font size | 16 px | exact box | 6.474 | 0.482 |
| font size | 24 px | exact box | 7.110 | 0.547 |
| font size | 12 px | width-class C=8 | 2.462 | 0.160 |
| font size | 16 px | width-class C=8 | 2.798 | 0.177 |
| font size | 24 px | width-class C=8 | 3.270 | 0.206 |
| font family | DejaVu Sans | exact box | 7.325 | 0.563 |
| font family | DejaVu Serif | exact box | 7.696 | 0.604 |
| font family | Liberation Sans | exact box | 6.450 | 0.477 |
| font family | Liberation Serif | exact box | 6.603 | 0.494 |
| font family | Noto Sans | exact box | 7.305 | 0.564 |
| font family | Liberation Mono | exact box | 4.547 | 0.305 |
| kerning | on | exact box | 6.654 | 0.501 |
| kerning | off | exact box | 6.658 | 0.502 |
| kerning | on | width-class C=8 | 2.843 | 0.181 |
| kerning | off | width-class C=8 | 2.833 | 0.180 |
| alignment | start | width-class C=8 | 2.843 | 0.181 |
| alignment | centre | width-class C=8 | 4.546 | 0.304 |
| alignment | start | fixed p95 | 0.215 | 0.070 |
| alignment | centre | fixed p95 | 4.491 | 0.299 |
| alignment | start | field box | 0 | 0.059 |
| alignment | centre | field box | 4.472 | 0.297 |

## 3. Attacker variants

Noisy width measures the published width. At ±0.5 px the exact box therefore matches the width-only gate, 5.281 bits. Width classes sit on a coarse grid, so ±1 and ±2 px leave C=8, C=32, and C=64 at 2.843, 1.152, and 0.645 bits. Truncation changes the ranking prior. Channel bits are blank. Coverage is the prior mass of the short list: 0.496 for the top 1,000 and 0.827 for the top 10,000. Size unknown averages the three sizes inside each font. The four-edge box still reveals the size, so the exact box stays at 6.654 bits. Uniform size-unknown is one release.

| attacker | defence | setting | bits | top-10 | coverage |
|---|---|---|---:|---:|---:|
| noisy width | exact box | ±0.5 px | 5.281 | 0.370 | 1 |
| noisy width | exact box | ±1 px | 3.996 | 0.258 | 1 |
| noisy width | exact box | ±2 px | 3.392 | 0.215 | 1 |
| noisy width | width-class C=8 | ±0.5 / 1 / 2 px | 2.843 | 0.181 | 1 |
| noisy width | Padmé | ±0.5 px | 3.398 | 0.217 | 1 |
| noisy width | Padmé | ±2 px | 3.158 | 0.200 | 1 |
| noisy width | fixed p95 | ±0.5 px | 0.215 | 0.070 | 1 |
| noisy width | fixed p95 | ±2 px | 0.142 | 0.065 | 1 |
| noisy width | field box | ±0.5 / 1 / 2 px | 0 | 0.059 | 1 |
| truncated list | exact box | top 1,000 |  | 0.452 | 0.496 |
| truncated list | width-class C=8 | top 1,000 |  | 0.179 | 0.496 |
| truncated list | exact box | top 10,000 |  | 0.500 | 0.827 |
| truncated list | width-class C=8 | top 10,000 |  | 0.181 | 0.827 |
| size unknown | exact box | r=1 | 6.654 | 0.501 | 1 |
| size unknown | width-class C=8 | r=1 | 1.847 | 0.130 | 1 |
| size unknown | width-class C=64 | r=1 | 0.347 | 0.072 | 1 |
| size unknown | Padmé | r=1 | 2.407 | 0.158 | 1 |
| size unknown | U(0,8) | r=1 | 1.684 | 0.123 | 1 |
| size unknown | U(0,32) | r=1 | 0.526 | 0.079 | 1 |

## 4. External unredact

Commit `196cc322d980666782e23a6e26aba9712ca4c6d1`. Four hundred prior-weighted census names per cell. Equality checks passed. The truth is in the tool's list for 0.970 of draws. A wide window returns the truth and leaves a long candidate list.

| defence | tolerance | truth in list | truth returned | median candidates | share with ≤10 |
|---|---:|---:|---:|---:|---:|
| exact box | 0.5 px | 0.970 | 0.850 | 3,980 | 0.011 |
| exact box | 1 px | 0.970 | 0.967 | 5,705 | 0.000 |
| exact box | 2 px | 0.970 | 0.970 | 9,129 | 0 |
| width-class C=8 | 5 px | 0.970 | 0.970 | 19,304 | 0 |
| width-class C=64 | 33 px | 0.970 | 0.970 | 69,319 | 0 |

## 5. Benchmark card

| defence | releases | bits | worst name | area cost |
|---|---:|---:|---:|---:|
| exact box | 1 | 6.654 | 19.071 | 1.000 |
| Padmé | 1 | 3.398 | 17.200 | 1.554 |
| width-class C=8 | 1 | 2.843 | 16.110 | 1.595 |
| width-class C=32 | 1 | 1.152 | 13.503 | 1.946 |
| width-class C=64 | 1 | 0.645 | 10.183 | 2.232 |
| fixed p95 | 1 | 0.215 | 18.543 | 2.460 |
| field box | 1 | 0 | 0 | 3.810 |
| uniform U(0,8) | 1 | 2.684 | 15.650 | 1.611 |
| uniform U(0,8) | 8 | 4.549 | 17.919 | 1.611 |
| uniform U(0,32) | 1 | 1.127 | 12.488 | 1.946 |
| uniform U(0,32) | 8 | 3.158 | 15.994 | 1.946 |

The card is `benchmark/defence_api.md`, `leaderboard.csv`, `croissant.jsonld`, `DATASHEET.md`, and `ARTIFACT-APPENDIX.md`. The plugin VM's exact width is 5.281303 bits.

## Spend

List price 0.26 AUD per hour, rounded up per VM. Twelve Spot VMs, 0.508 hours, **0.17 AUD** of the 35 AUD cap. `guard-v3-e2` is the language-model pilot and is not in this sum. It was still running at the end and was not read.

| VM | hours | AUD | outcome |
|---|---:|---:|---|
| gate, three attempts | 0.0947 | 0.04 | third attempt passed |
| p1 | 0.0383 | 0.01 | census intervals |
| p2 | 0.0250 | 0.01 | wrong prior and font unknown |
| names | 0.0728 | 0.02 | three lists |
| ablations | 0.0878 | 0.03 | passed |
| attackers | 0.0297 | 0.01 | passed |
| unredact | 0.0319 | 0.01 | import-path failure |
| unredact | 0.0697 | 0.02 | rates above |
| benchmark | 0.0275 | 0.01 | width compared with the four-edge gate |
| benchmark | 0.0306 | 0.01 | plugin scores written |

Every job VM was deleted. The only remaining instance is `guard-v3-e2`. The only remaining disk is its 100 GB disk.
