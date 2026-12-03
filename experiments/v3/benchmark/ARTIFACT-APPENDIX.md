# Artifact appendix draft

Draft in the shape of the PoPETs artifact appendix. It is not the paper, and it has not been submitted.

## Artifact

The tables live in `experiments/v3/`. The scoring code for a new defence is `experiments/v3/benchmark/plugins.py`. `experiments/v3` is untracked. `git rev-parse HEAD` on branch `v2-experiments` is `6cd26fcb468237dbbef32d6c981cb4502abe64a4`, and that commit does not contain this directory.

## Environment

Google Cloud project `YOUR_GCP_PROJECT`, Spot `c2d-highcpu-4` in `europe-west1`, no external IP, Ubuntu 24.04. Python packages pinned on the VM: NumPy 2.5.5, Pillow 13.0.0, RAQM 0.11.0. The 2010 geometry gate passed before each job: exact box 6.654311 bits, width only 5.281303 bits. List price used for the machine is 0.26 AUD per hour, from 0.165076 USD per hour at 1 USD = 1.55 AUD, rounded up.

## Claims and how to recompute them

Each command is one Spot VM. It deletes itself when the job ends. Do not start it while another 4-vCPU VM from this run is up, and do not touch `guard-v3-e2`.

| table | command | what to compare |
|---|---|---|
| Width-plugin scores | `bash experiments/v3/gcp/launch_job.sh benchmark` | exact width within 5 percent of 5.281303 bits |
| Other name lists | `bash experiments/v3/gcp/launch_names.sh` | `name_lists/results.csv` |
| Ablations | `bash experiments/v3/gcp/launch_job.sh ablations` | C=1 equals 5.281303; kerning-on exact box equals 6.654311 |
| Attackers | `bash experiments/v3/gcp/launch_job.sh attackers` | exact-box width at ±0.5 px equals 5.281303 |
| unredact rates | `bash experiments/v3/gcp/launch_job.sh unredact` | equality check true; rates in `unredact/results.csv` |

A local CPU rerun of a cached score needs the census file, NumPy, and the shipped `results/class_policies/geom.npz`. A rerun that renders needs the six study fonts, Pillow 13.0.0, and RAQM 0.11.0. Kerning off is Pillow's BASIC layout.

## Expected values

Tolerances below are 5 percent relative, except field-box bits, which are 0.

| quantity | value |
|---|---:|
| exact box, census, 18-cell bits | 6.654311 |
| width only, and width-class C=1 | 5.281303 |
| width-class C=8 | 2.843464 |
| width-class C=32 | 1.152009 |
| width-class C=64 | 0.645002 |
| Padmé | 3.397889 |
| fixed p95 | 0.214603 |
| field box | 0 |
| uniform U(0,8), one release | 2.683691 |
| uniform U(0,8), eight releases | 4.549372 |
| SSA given, exact box | 6.441 |
| synthetic full name, exact box | 7.240 |
| Arezzo surnames, exact box | 6.584 |
| centred field box | 4.472 |
| size unknown, exact box | 6.654 |
| size unknown, width-class C=8 | 1.847 |

## Limitations

Name intervals are raw resample percentiles and sit below the full-sample bits. Uniform padding has no name interval. The size-unknown uniform attacker is one release. Noisy width on the exact box is a width measurement, so ±0.5 px matches the width-only number rather than 6.654. The SSA file is the 2021-dated mirror because ssa.gov returned HTTP 403. Arezzo is one municipality. unredact's first VM failed before scoring because the tool's package was not on the path; the second VM, at the pinned commit, passed the equality check. Court PDFs were not collected. The language-model VM `guard-v3-e2` was left running and was not read.
