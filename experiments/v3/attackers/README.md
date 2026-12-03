# Attacker variants

Census surnames and the verified geometry. Noisy width is an error added to the integer published width, uniform on the integers inside the tolerance. A tolerance of 0.5 px keeps only the exact integer. The exact-box row is that width, not the four edges, so ±0.5 px reproduces the width-only gate at 5.281 bits.

Width classes sit on a coarse grid, so ±1 px and ±2 px do not merge neighbouring C=8, C=32, or C=64 classes. The bits stay 2.843, 1.152, and 0.645. Padmé falls from 3.398 to 3.158 at ±2 px. Fixed p95 falls from 0.215 to 0.142.

A truncated list changes the ranking prior, not the information in the box, so channel bits are left blank. The top 1,000 names hold 0.496 of the prior. The top 10,000 hold 0.827. Exact-box top-10 goes from 0.501 on the full list to 0.452 with the top 1,000 and 0.500 with the top 10,000.

Size unknown mixes 12, 16, and 24 px inside one font, then averages the six fonts. The exact four-edge box still leaks 6.654 bits: the box dimensions tell the attacker the size. Width-class C=8 falls from 2.843 to 1.847 because the same published width can come from more than one size. Uniform U(0,8) and U(0,32) are one release. Eight releases were not run for the size-unknown attacker.

| attacker | method | setting | bits | top-10 |
|---|---|---|---:|---:|
| noisy width | exact box, width only | ±0.5 px | 5.281 | 0.370 |
| noisy width | exact box, width only | ±1 px | 3.996 | 0.258 |
| noisy width | exact box, width only | ±2 px | 3.392 | 0.215 |
| noisy width | width-class C=8 | ±2 px | 2.843 | 0.181 |
| noisy width | width-class C=32 | ±2 px | 1.152 | 0.101 |
| noisy width | width-class C=64 | ±2 px | 0.645 | 0.082 |
| noisy width | Padmé | ±2 px | 3.158 | 0.200 |
| noisy width | fixed p95 | ±2 px | 0.142 | 0.065 |
| truncated list | exact box | top 1,000 |  | 0.452 |
| truncated list | exact box | top 10,000 |  | 0.500 |
| truncated list | width-class C=8 | top 1,000 |  | 0.179 |
| size unknown | exact box | 3 sizes | 6.654 | 0.501 |
| size unknown | width-class C=8 | 3 sizes | 1.847 | 0.130 |
| size unknown | width-class C=32 | 3 sizes | 0.540 | 0.080 |
| size unknown | width-class C=64 | 3 sizes | 0.347 | 0.072 |
| size unknown | Padmé | 3 sizes | 2.407 | 0.158 |
| size unknown | uniform U(0,8) | r=1 | 1.684 | 0.123 |
| size unknown | uniform U(0,32) | r=1 | 0.526 | 0.079 |
