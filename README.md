# How Much Does a Redaction Box Give Away? An Empirical Evaluation of Width-Based Defenses

Start here: [`ieee_access/README.md`](ieee_access/README.md). That folder has a script and a result file for every table and plotted figure in the IEEE Access paper.

## Older study (tag V1)

This repository is the research code and archived results for the paper “How Much Does a Redaction Box Reveal? Geometry Leakage and Over-Redaction Under Matched-Renderer Attacks.”

Cite the software as: Vasa, N. Guard: Research Code and Data for Measuring Geometry Leakage of Redaction Boxes. GitHub Repository, 2026. The manuscript cites this repository.

Older tags are historical snapshots.

## Requirements

Python packages for the archive rebuild are listed in `requirements.txt` and `environment.yml`. Pillow 13.0.0 is the pin for that non-render path. New renders must use `research/main_sweep/requirements-render.txt` (Pillow 12.3.0 with RAQM 0.10.5). That Pillow 12.3.0 / RAQM 0.10.5 line is for the older study. The original-name study used Pillow 12.0.0 with RAQM off. Do not mix those stacks.

`requirements-optional.txt` adds pytesseract, PyMuPDF, ReportLab, and pypdf for research tests. Those packages are not required for the archive rebuild.

The one-command archive rebuild, including on a machine without `make`, is:

```sh
sh scripts/run_all.sh
```

`./reproduce.sh` runs that same script. `make all` remains for systems that have `make`. Either command checks the archived inputs, rebuilds the pooled summary, regenerates the table values, checks the figures, and compares them with `scripts/locked_values.json`. `PYTHON` or `PY` selects the interpreter. The default is `python3`.

## Layout

| Path | Contents |
|---|---|
| `research/main_sweep/` | Synthetic surname and word study, box policies, pooled tables |
| `research/original_names/` | Original-name attackers on DocLayNet and FUNSD |
| `research/pdf_writers/` | ReportLab, PyMuPDF, and Pillow pages |
| `research/doclaynet_validation/` | Controlled DocLayNet pages |
| `research/funsd_validation/` | FUNSD forms |
| `research/area_eval/` | Text lost around the box |
| `experiments/` | Later measurement programs |
| `results/` | Archived outputs for those programs |
| `data/` | Shared archives and the data licence |
| `manuscript/` | Claim map and figure scripts |
| `experiments/v3/` | span files, scorer and locked numbers used by the IEEE Access paper |

## v3 measurements

`experiments/v3/` compares defences by how much a published redaction width narrows a public name list. The tables are aggregates. Name strings and real documents are not in the tree. Sources, licences, and the folder layout are in `experiments/v3/README.md`. From the repository root, with NumPy installed:

```sh
python3 experiments/v3/verify_numbers.py
```

## Reproducing the tables

| Paper | Start | Result |
|---|---|---|
| Table 1, attacker knowledge | the claim map | `manuscript/claims.json` |
| Table 2, exact boxes and grids | `make all` | `research/main_sweep/pooled/pooled.csv` |
| Table 3, start-aligned padding at the list's own anchor | `research/main_sweep/scripts/` | `research/main_sweep/data/per_person/tail_summary.csv` |
| Table 4, full-list average and per-name class policies | `experiments/class_policies/class_policies.py` | `results/class_policies/` |
| Table 5, repeated releases | `experiments/repeated_releases/` and `experiments/random_padding/` | `results/repeated_releases/`, `results/random_padding/part_a_headline.csv` |
| Table 6, attacker-knowledge ladder | pooled surname rows | `research/main_sweep/pooled/pooled.csv` |
| Table 7, original-name tolerances | `research/original_names/run_font_matched.py` and `run_generic_attacker.py` | `research/original_names/results/font_matched/summary.csv`, `research/original_names/results/generic_attacker/summary.csv`, `results/tolerance_sweep/tol_sweep.csv` |
| Table 8, choice guide | the claim map | `manuscript/claims.json` |
| Scan-like pages | archived reconstruction | `results/reruns/mock_forms_reconstruction/summary.csv` |
| Controlled PDFs | `experiments/controlled_pdf/` | `results/controlled_pdf/summary.csv` |

A fresh render needs the pinned fonts and, for the original-name study, the local page JSON. Those files are not in this tree. The commands above check or reread the archived scores.

The original-name calibration rows are `research/original_names/results/font_matched/calibration.csv.gz` (15,490 tokens for each of font-known, font-estimated, and renderer-mismatch) and `research/original_names/results/generic_attacker/calibration_notext.csv` (38,214 rows). On the `min_tolerance_px` column, the smallest integer with at least 95% of rows at or below it is 22 for font-known (0.956746), 23 for font-estimated (0.955972), and 22 for renderer-mismatch (0.952615). The frozen generic tolerance is 31 px, with share 0.9514575809912598. The frozen 22 px figure is the font-known tolerance. Evaluation scores at the frozen tolerances are in `results/tolerance_sweep/tol_sweep.csv`.

Table 4 can be recomputed from the shipped geometry cache without font files. Fetch the census file, then run the program. It reads `results/class_policies/geom.npz` and does not render when that cache is present:

```sh
python3 scripts/fetch_data.py
python3 experiments/class_policies/class_policies.py
```

## Data

Third-party page images, font binaries, the full census file, and model weights are not in this tree.

- 2010 Census surnames: <https://www2.census.gov/topics/genealogy/2010surnames/names.zip>. SHA-256 `6b4933178060b4e5ac8dd9a611ec15472d35eab98fe9027474bc5ccc5b7a8708` is the hash of `Names_2010Census.csv` inside `names.zip`, not the hash of the zip. Public-domain US government work. `research/main_sweep/data/surnames_head1000.csv` is the first 1,000 alphabetic names only.
- DocLayNet and FUNSD: use the authors’ releases. Pages are not included.
- FOIA box geometry: measurements only, from van Heusden, Marx and Meijer, IJDAR 2025, Zenodo 10805206, CC BY 4.0. Page images are not included.
- Fonts. The six study fonts, with the SHA-256 values in `research/main_sweep/data/fonts.json` and the baseline rows of `results/font_sensitivity/font_hashes.csv`, are DejaVu Sans `57f73e11f51999432bf7ab22ce55b6f945d5eca1bf824404cfa9ec2e3718c84e`, DejaVu Serif `8cb29f7db250ebb2551a6ce2c1e0bfd5a0eb520e9e233370db0493e82e1f36f7`, Liberation Sans `bade59d822652f76e6941aa87b40a87c13d1cc70db98ededb5011127efafd1d3`, Liberation Serif `9caef765d2e891c10dd73658894f01e660fe0c1c83e0bda7d6edf561d8f623d4`, Noto Sans `7b8cac46a1c86d2533a616b1fcf4e1926b8e39bda69034508b0df96791f56d97`, and Liberation Mono `5883330d94debd992952cd8f0571b225f478c2d797d3f36c7521b0a5c9bde0f2`. DejaVu is under the Bitstream Vera / DejaVu licence. Liberation and Noto are under SIL OFL 1.1. Bit-exact Liberation re-renders need those exact builds, not merely a font of the same family. The alternate Liberation Sans build is `f8ace1f892b2bd9dc1792ba7f097fa7588f84fed48321480e04de5390828221f`. `scripts/fetch_data.py` does not download fonts. Put the six files in one directory, set `E1_FONT_DIR` to that directory, and run `python3 scripts/check_fonts.py`. The renderer reads `E1_FONT_DIR` the same way and exits if a file is missing or the hash does not match.
- wordfreq 3.1.1 is pinned for a dictionary rebuild. Its code is Apache-2.0 and its frequency data are CC BY-SA 4.0 (Speer et al.). `make all` uses the archived tables and does not import wordfreq.
- Scripts are MIT. Summary tables and derived measurements are CC BY 4.0. See `data/DATA_LICENSE.md`.

`scripts/fetch_data.py` downloads the census file into `data/census/Names_2010Census.csv`. It does not download fonts or model weights.
