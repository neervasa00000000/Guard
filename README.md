# Guard

This repository is the research code and archived results for the paper “How Much Does a Redaction Box Reveal? Geometry Leakage and Over-Redaction Under Matched-Renderer Attacks.”

Cite the software as: Vasa, N. Guard: Research Code and Data for Measuring Geometry Leakage of Redaction Boxes. GitHub Repository, 2026. The manuscript cites this repository as reference [30].

Older tags are historical snapshots. This tree is tag V1.

## Requirements

Python packages are listed in `requirements.txt` and `environment.yml`. The default check does not render pages and does not download data:

```sh
./reproduce.sh
```

That runs `make all`: it checks the archived inputs, rebuilds the pooled summary, regenerates the table values, checks the figures, and compares them with `scripts/locked_values.json`.

The main sweep was rendered with Pillow 12.3.0 and RAQM 0.10.5. The original-name study was scored with Pillow 12.0.0 and RAQM off. Do not mix those two stacks when re-rendering.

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

## Data

Third-party page images, font binaries, the full census file, and model weights are not in this tree.

- 2010 Census surnames: <https://www2.census.gov/topics/genealogy/2010surnames/names.zip>. SHA-256 `6b4933178060b4e5ac8dd9a611ec15472d35eab98fe9027474bc5ccc5b7a8708`. Public-domain US government work. `research/main_sweep/data/surnames_head1000.csv` is the first 1,000 alphabetic names only.
- DocLayNet and FUNSD: use the authors’ releases. Pages are not included.
- FOIA box geometry: measurements only, from van Heusden, Marx and Meijer, IJDAR 2025, Zenodo 10805206, CC BY 4.0. Page images are not included.
- Fonts: match the SHA-256 values in `research/main_sweep/data/fonts.json` and `results/font_sensitivity/font_hashes.csv`. DejaVu is under the Bitstream Vera / DejaVu licence. Liberation and Noto are under SIL OFL 1.1. Obtain the pinned builds from those projects and check the hash before rendering. The alternate Liberation Sans build is `f8ace1f892b2bd9dc1792ba7f097fa7588f84fed48321480e04de5390828221f`.
- wordfreq 3.1.1 is pinned for a dictionary rebuild. Its code is Apache-2.0 and its frequency data are CC BY-SA 4.0 (Speer et al.). `make all` uses the archived tables and does not import wordfreq.
- Scripts are MIT. Summary tables and derived measurements are CC BY 4.0. See `data/DATA_LICENSE.md`.

`scripts/fetch_data.py` can download the census file. It does not download model weights.
