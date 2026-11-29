# Choices frozen before any score

Seed 20270228. Dictionary: 50,000 alphabetic 2010 Census surnames. Prior proportional to the count.

The start-aligned span is the archive span. For a font and size, Pillow `getbbox` anchor `ls` gives the ink box. `right = right_edge + 1` and `xl = minimum left edge - 1`. A name's span is `right - xl`. This is the same key as `anchor_offsets.py`. The exact width used for area is that name's own padded ink width, `right - (left - 1)`.

Deterministic padding D publishes `ceil(span / C) * C` with C = 128. Its mean bits are H(K), which equals H(W) - H(W|K) because the class is a function of the name. Stage 0 must match the LiberationSans, 16 px, start-aligned, C=128 row of `tail_summary.csv`.

Random padding. U is uniform on the integers {0, 1, ..., R}. The published width is `span + U`, already a multiple of 1 px. The attacker knows this distribution. A name j remains possible for published width w when `0 <= w - span_j <= R`. The posterior is the prior restricted to that set and normalised. R is in {16, 32, 64, 128}.

- R1 draws U once and reuses it for every release. Extra releases add no information.
- R2 draws a fresh U each release. The feasible set is the intersection. It depends on the minimum and maximum of the T draws, so the average over the (R+1)^T outcomes is exact.
- R3 keeps C = 128 and draws the anchor shift d uniformly from {0, ..., 127}. R3-once reuses d. R3-fresh draws d again each release. The attacker sees the published class width and does not see d. The likelihood of a name is the fraction of shifts that publish that width.

A person is exposed when the posterior probability of the true name is greater than 0.5. A person is alone when the deterministic class contains one name. Pointwise leak is `-log2(feasible prior mass)`, the archive definition. Area is released width divided by the exact ink width. The reported median and p90 are the prior-weighted quantiles.

Part B sizes are 32, 48, and 50 px. 12 pt at 300 DPI is `12 * 300 / 72 = 50` px. 42 px is also run. No archived 42 px surname cell was found. Policies: exact width, square grids 16/32/64, width-only grids 16/32/64, padding C in {64, 128, 192, 256, 384, 512} plus C = 8 times the text size, and the field box. The all-offset singleton table is sizes 32, 48, 50 and C in {128, 192, 256, 384, 512}, every shift, all six fonts, all 50,000 names.

The headline interval resamples fonts (2,000 draws, seed 20270228). A target bootstrap is also stored. The paired family, fixed here, is D against R1 and D against R2 at each of the four R values, T = 1, plus padding at 8 times the text size against the exact box and against the field box on the large sizes. Holm at alpha 0.05. Equal-area comparison uses linear interpolation of R1 bits against median area. It does not extrapolate past the measured R values.

The 2,000 prior-weighted targets are a check that their mean bits sit within their own bootstrap interval of the exact population bits. Stage 0 also compares the vectorized posterior with a direct count on the same 200 targets. The maximum absolute difference must be at most 1e-6.
