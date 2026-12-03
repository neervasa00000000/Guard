# 2010 gate

Rebuilt on a Spot `c2d-highcpu-4` in `europe-west1-b` (project `YOUR_GCP_PROJECT`), Ubuntu 24.04, numpy 2.5.5, Pillow 13.0.0, RAQM 0.11.0. The VM had no external IP and used the existing NAT. It was deleted after the result was copied back. `guard-v3-e2` was not changed.

The rebuilt 18-cell geometry is identical to `results/class_policies/geom.npz` (0 differing name-cells).

| check | value | required |
|---|---:|---:|
| exact box bits | 6.654311 | 6.654311 |
| width-only bits | 5.281303 | 5.281303 |
| names | 50000 | 50000 |
| cells | 18 | 18 |

Pass. Later items may use this verified cache. They do not start a second GPU VM.
