# Corrected and legacy K-class pool

Equal-weight mean of 18 font-size cells. Bits in the table are rounded to three decimals. Area ratios are rounded to two decimals. Full precision is in pooled.csv.

Geometry SHA-256 bc64f3c4cd1a1cf5e4da942a83eb9cf7c3ef0ab7642a708b526b520c48608451

| Policy | I(W; box) | H(class) | max pointwise (mean of cells) | max pointwise (max across cells) | names >10 bits (sum) | singletons (sum) | area tight | area full line |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Width-only exact box | 5.281 | 5.281 | 18.596 | 19.123 | 18835 | 80 | 1.56 | 1.00 |
| 4-edge exact box | 6.654 | 6.654 | 19.071 | 19.140 | 74747 | 1204 | 1.00 | 0.99 |
| K-NAMES k=10, corrected | 5.280 | 5.280 | 14.541 | 15.201 | 18734 | 0 | 1.56 | 1.00 |
| K-MASS tau=0.01, corrected | 5.006 | 5.006 | 6.456 | 6.638 | 0 | 0 | 1.56 | 1.00 |
| K-MASS tau=0.001, corrected | 5.260 | 5.260 | 9.780 | 9.960 | 0 | 0 | 1.56 | 1.00 |
| Field box | 0.000 | 0.000 | 0.000 | 0.000 | 0 | 0 | 3.43 | 2.33 |
| K-NAMES k=10, legacy (diagnosis) | 5.280 | 9.920 | 15.200 | 15.456 | 18670 | 0 | 1.56 | 1.00 |
| K-MASS tau=0.01, legacy (diagnosis) | 5.095 | 6.572 | 6.551 | 6.644 | 0 | 0 | 1.58 | 1.01 |
| K-MASS tau=0.001, legacy (diagnosis) | 5.270 | 9.523 | 9.963 | 9.966 | 0 | 0 | 1.56 | 1.00 |

## Legacy split widths

- K-NAMES 10: per-cell counts [85, 110, 158, 86, 111, 159, 74, 98, 136, 66, 85, 123, 82, 105, 150, 19, 18, 18]; mean 93.500
- K-MASS 0.01: per-cell counts [44, 53, 72, 44, 54, 73, 39, 49, 61, 36, 46, 58, 42, 52, 70, 8, 10, 8]; mean 45.500
- K-MASS 0.001: per-cell counts [64, 84, 117, 66, 83, 118, 58, 74, 103, 51, 67, 94, 61, 80, 113, 15, 14, 15]; mean 70.944

## Checks

- S1: PASS. K-NAMES 10 H(class) 9.919555 vs 9.92; K-MASS 0.01 H(class) 6.572337 vs 6.57; K-MASS 0.001 H(class) 9.523362 vs 9.527. These reproduced values are H(class), the entropy of the class index.
- S2: PASS. width-only 5.281303; K-NAMES 10 5.279768, K-MASS 0.01 5.005770, K-MASS 0.001 5.259503. largest corrected-minus-exact gap 0.000e+00 at 
- S3 K-MASS 0.01: PASS. worst across cells 6.638028, cap reference 6.644, every cell yes
- S3 K-MASS 0.001: PASS. worst across cells 9.960299, cap reference 9.966, every cell yes
- S3: PASS. max pointwise <= log2(1/tau) in every corrected K-MASS cell
- S4: PASS. legacy I(box) K-NAMES 10 5.280374; K-MASS 0.01 5.094621; K-MASS 0.001 5.270287. Width-only exact is 5.281303.
- S5: PASS. width-only 5.281303 (expect about 5.28); 4-edge 6.654311 (expect about 6.65)

## Field box against padding

When C equals that font's own field width F, both rectangles run from x_L to x_L+F at the full line height, so the area share is 100% at 12, 16 and 24 px. The two area definitions agree because the height cancels.

The printed 94.6%, 95.4% and 95.7% came from one shared C equal to the widest of six fonts, on the 1,000-name list. On this 50,000-name geometry the same shared-C comparison, as the median of the six font widths over the widest width, is:

- 12 px: 95.95% of the shared pad (C = 111 px)
- 16 px: 95.89% of the shared pad (C = 146 px)
- 24 px: 96.10% of the shared pad (C = 218 px)

That gap is the difference between a narrower font's field and the widest font. It is not rounding slack. Setting C = F inside each font removes it.
