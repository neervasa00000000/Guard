# Environment

Recorded from the Spot VMs that produced these tables.

| item | value |
|---|---|
| project | `YOUR_GCP_PROJECT`, from the `GCP_PROJECT` environment variable |
| machine | Spot `c2d-highcpu-4`, Ubuntu 24.04, no external IP |
| zones | `europe-west1-b`, then `c`, then `d` |
| Python packages | NumPy 2.5.5, Pillow 13.0.0, RAQM 0.11.0 |
| geometry gate | exact box 6.654311 bits, width only 5.281303 bits |
| `git rev-parse HEAD` | `6cd26fcb468237dbbef32d6c981cb4502abe64a4` on `v2-experiments` |
| list price | 0.26 AUD per hour, from 0.165076 USD per hour at 1 USD = 1.55 AUD, rounded up |

The `git rev-parse HEAD` row above is the VM history. The scripts are now committed in this repository; the commit that holds them is recorded after this file is committed.

`MANIFEST.sha256` names the result files.

In `name_lists/results.csv`, `p1_ci/results.csv`, and similar tables, the label "exact box" is the four-edge tight box (6.654 bits on the census list). The paper's width-only exact box is 5.281 bits.
