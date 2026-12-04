# Measurement noise

The score is the mean, over the 18 census cells, of `_noisy` in `experiments/v3/attackers/run_attackers.py`. `experiments/v3/fixes/run_fixes.py` uses the same rule. The Padmé row at ±1 px is `experiments/v3/fixes/noise_padme.csv`.

The published width `w` is an integer pixel count. For the exact box, the scalar that enters this model is the span, not the four edges.

## Error distribution

Let the tolerance be `t` pixels.

- A stored row labelled ±0.5 px is an integer observation. Its error set is `{0}` and its radius is `0`. The width is already an integer, so that label does not add a half pixel of noise. Read it as the integer width with no added error. The realistic measurements that replace it are in `experiments/v3/review2/`.
- If `t ≥ 1`, the radius is `int(t)`. The error `e` is uniform on the integers `{-radius, -radius+1, ..., radius}`. The score does not draw one `e`. It averages every integer in that set with weight `1 / (2 * radius + 1)`.

There is no Gaussian, no continuous noise, and no separate rounding step after the error. The only rounding is that radius, error, and width are integers. `t = 1` gives errors `{-1, 0, 1}`. `t = 2` gives `{-2, -1, 0, 1, 2}`.

The observation is `y = w + e`.

## Likelihood

The attacker treats the likelihood as flat on the integers within the same radius of the observation. A candidate width `w'` stays possible for `y` when `abs(w' - y) ≤ radius`, and only widths that some name publishes are in the support. Because `y = w + e`, the window around the true width is the inclusive integer interval `[w + e - radius, w + e + radius]`.

The posterior is the prior restricted to names whose published width falls in that window. The pointwise leak of one error is `-log2` of the prior mass of the window. Bits are the prior-weighted mean of that leak, then the mean over the error set.

At ±0.5 px the window is `{w}`, so the exact-box row equals the width-only plug-in. A width class is constant across a block of widths, so a ±1 or ±2 px window usually stays inside one class.
