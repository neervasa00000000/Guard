# Real PDF boxes

The full run finished on `{cloud-vm}`, a `c2-standard-8` in `{cloud-zone}`. Pillow 12.3.0 with RAQM (`raqm=0.10.5`, harfbuzz 14.2.1, fribidi 1.0.8, freetype 2.14.3). Price per hour: UNKNOWN. The CourtListener count was not run.

Gates before the tables: Pillow and the six font hashes passed. `anchor_offsets.py` passed 540 archive checks. The 12-page smoke run kept every target name out of the text layer, matched the planned box within 0.5 pt, recovered the font on all 8 in-library pages, and repeated each ranking. The 60-page pilot had no missing scores and projected 1.414314 hours for 300 pages. The full run took 1.382576 hours, 16.591 seconds per page.

Targets are 300 Census surnames drawn uniformly, not by population weight. Sixty are development and 240 are test. The old exact-box top-10 of 0.501972 is a prior-weighted mean on a different renderer. It is not the estimand here.

Headline numbers are the font-clustered interval on the test pages. Full precision is in `summary.csv`.

| Policy | Arm | Bits | Font interval | Top-10 | Median area |
|---|---|---:|---|---:|---:|
| Exact | Oracle | 4.288819 | 3.674188 to 4.721555 | 0.0125 | 1 |
| Exact | Unknown policy | 4.542823 | 4.324556 to 4.772608 | 0.004167 | 1 |
| Grid, 12 pt | Oracle | 1.847081 | 1.702317 to 1.985818 | 0.004167 | 1.481482 |
| Start, 96 pt | Oracle | 0.000181 | 0.000047 to 0.000327 | 0 | 2.618493 |
| Field, 180 pt | Oracle | 0 | 0 to 0 | 0 | 4.909674 |
| K-names, 10 | Oracle | 4.300844 | 3.677017 to 4.744284 | 0.0125 | 1.000164 |

The oracle start-aligned box is the low-leak option short of the field box. K-names at k=10 does not lower the average leak below the exact box. The 0.75 pt match merges many groups, so the released width is barely wider than the ink (median area 1.000164). That rule was not changed after these scores.

The policy-unknown attacker does not always select the rule that drew the box. On test pages it selected the true rule for 106 of 240 exact boxes, 239 of 240 grid boxes, 118 of 240 start-aligned boxes, all 240 field boxes, and 135 of 240 k-name boxes. When it selects a tighter rule, the scored bits can be high even though the true name is outside the set. The true name stayed feasible for the unknown attacker on 0.981 of in-library exact pages and 0.100 of held-out exact pages. Held-out fonts are LiberationMono and NotoSans. The in-library name matched on every in-library test page. NotoSans did not match a library name, so those pages use the closest of the other four fonts.

Against no box, on the 240 test pages, Holm-adjusted sign-flip p-values are 0.00249875 for exact, grid, start, and k-names. The field difference is 0 and its p-value is 1. Alpha is 0.05. `comparisons.csv` has the pairs.

No other instance was stopped or resized. `pd-v5-10fold` was still running when this run ended.
