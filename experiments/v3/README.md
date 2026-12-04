# Guard v3 measurements

This folder measures how much a published redaction width narrows a public name list. The score is the prior entropy minus the expected posterior entropy, in bits. The files are counts and rates. They do not contain name strings or real documents.

The locked check compares those tables with a fresh run of the same scorer. It reads the saved span arrays and does not render.

## Layout

| Path | Contents |
|---|---|
| `_import/scripts/` | Shared scorer and the 2010 gate |
| `name_lists/` | SSA given names, synthetic full names, and Arezzo surnames |
| defence API, leaderboard, datasheet | Left in place because the launch scripts call that folder |
| `p1_ci/`, `ablations/`, `attackers/`, `unredact/`, `fixes/` | Result tables |
| `NUMBERS_LOCK.csv` | Every locked number, with the script, output file, and seed |
| `verify_numbers.py` | Recomputes the lock file |
| `NOISE_MODEL.md` | How measurement noise is simulated |
| `RESULTS.md` | The rounded result tables |

## Install

The check needs NumPy. From the repository root:

```sh
python3 -m pip install numpy
```

A fresh render, which the check does not do, also needs Pillow 13.0.0 with RAQM 0.11.0, the six study fonts, and the 2010 census file from `python3 scripts/fetch_data.py`.

## Google Cloud

The launch scripts read the account from the environment. Nothing in this folder contains a project id or a service-account email.

```sh
export GCP_PROJECT=YOUR_GCP_PROJECT
export GCP_SERVICE_ACCOUNT=YOUR_SERVICE_ACCOUNT
bash experiments/v3/gcp/launch_job.sh
```

`GCP_PROJECT` is the Google Cloud project id. `GCP_SERVICE_ACCOUNT` is the compute service-account email. Each launcher copies the project id into a temporary startup script and deletes that file when the launch ends. The job name is the first argument of `launch_job.sh`.

## Check the locked numbers

```sh
python3 experiments/v3/verify_numbers.py
```

## Name lists

| List | Source | Licence |
|---|---|---|
| 2010 census surnames | US Census Bureau surname file, sha256 `6b4933178060b4e5ac8dd9a611ec15472d35eab98fe9027474bc5ccc5b7a8708` | US government work |
| SSA given names | National baby-name files through 2020. `ssa.gov` returned HTTP 403, so the bytes are the copy whose sha256 is `67cf9c3fbbbcc18994cc071417267c48545130131112bcda83a9a36b2abcbc7e` | US government work |
| Synthetic full names | The 50,000 largest products of the top SSA given-name priors and the top census surname priors | Derived from the two US government files above |
| Arezzo surnames | Comune di Arezzo, surnames counted in the municipality at 31/12/2017, modified 2018-07-03 | CC BY 2.0 IT in the download. The portal label says CC BY 4.0. One municipality, not a national list |

Attribution for the Arezzo file: Comune di Arezzo, Statistica sulla frequenza dei cognomi censiti nel Comune di Arezzo al 31/12/2017.

## Label

In `name_lists/results.csv`, `p1_ci/results.csv`, and the locked names that contain the words "exact box", that label is the four-edge tight box (6.654 bits on the census list). The paper's width-only exact box is 5.281 bits. The lock file reads those names, so the label is unchanged.
