Where it ran: cloud VM {cloud-vm}, n_workers 8, script wall time 78 s.
Section 1A: ordered 5-tuples, each offset independent and uniform on 0..127, repeats allowed. 400 vectors per cell. Seed 20270228 is hard-coded as classes.SEED. The bracket [0.930, 1.391] is 10,000 resamples of one stored vector per cell, averaged over 18 cells, percentiles 2.5 and 97.5, seed 20261128. It is the single-draw interval, not a font interval.
Section 1B: each cell figure is the median over 50,000 names; the 18-cell figure is the mean of those medians. Line height is one pixel outside ascent and descent, widened to the list ink. The tight denominator is the layout box plus 1 px on every edge. The printed 1.014 divides the padded published span by that tight width.
Step A reproduced 1.162997: yes (1.1629968378549786).

Five-release padding, repeats allowed: mean 1.155570, SE 0.001187, single-draw 0.925124 to 1.388880, font-clustered 1.088623 to 1.209738 (450 of 462 possible resamples; a six-font percentile interval is unstable). Per-font means 1.008301 to 1.228710. N = 10,000 per cell.
Five-release padding, no repeats: mean 1.171935, SE 0.001182, single-draw 0.937348 to 1.399276, font-clustered 1.103362 to 1.228352 (447 of 462). Per-font means 1.024071 to 1.244905. N = 10,000 per cell.

1.162997 is outside mean ± 2 SE for both schemes. 1.161954 is outside mean ± 2 SE for both schemes.
The with-replacement mean is 1.159, 1.156, 1.150, 1.154, 1.156 at N = 400, 1,000, 2,000, 5,000 and 10,000. The third decimal has settled at 1.156 (SE 0.001). Print 1.156 for five releases with repeats allowed: the 18-cell mean of 10,000 exact vector leaks.
One-release all-offset 0.3049120917 bits. Same-anchor five-release 0.3049120917 bits.
K-MASS τ = 0.01, five new offsets 5.0057698648 bits, equal to one release. Worst name 6.6380276315 bits. All four checked shifts left the class key unchanged on every cell.

Top-10 / top-1, 18-cell means, and the comparison values:
no box 5.9315% / 1.0019% against 5.93 / 1.00, agree
width-only exact 36.9934% / 12.6080% against 36.99 / 12.61, agree
K-NAMES k=10 36.9836% / 12.5861% against 36.98 / 12.59, agree
K-MASS τ=0.01 34.3332% / 11.2399% against 34.33 / 11.24, agree
K-MASS τ=0.001 36.7431% / 12.4369% against 36.74 / 12.44, agree
four-edge exact 50.1238% / 20.0868% against 50.12 / 20.09, agree
Width-only top-10 ranges from 17.26% to 47.44% across cells. K-MASS τ=0.01 top-10 ranges from 16.67% to 42.53%.

The printed 1.014 is R4: width-only published span / tight ink width, mean of cell medians 1.013847. R5 prints as 1.015. R1 is 1.279 and R2 is 1.443. R6, the code line height times span over the tight area, is 1.556. R7 field tight is 3.427 and field full-line is 2.335. The full-line ratio for the width-only, K-NAMES and both K-MASS boxes is 1.000, because the median name is already the widest in its class.

R0 PASS
R1c PASS
R2c PASS
R3c PASS
R4c PASS
R5c PASS
R6c PASS
R7c PASS
R8c PASS

