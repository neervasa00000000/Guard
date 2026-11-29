# Modules used by the class-policy program

| Need | Path | Status |
|---|---|---|
| Renderer, census, font check | `research/main_sweep/lib.py` | present |
| Font hashes | `research/main_sweep/data/fonts.json` | present |
| Class construction | `research/main_sweep/policies.py` (`class_index`, `start_aligned_padding`, `start_anchored_grid`, `field_box`) | present |
| All-offset archive script | `research/main_sweep/scripts/anchor_offsets.py` | present |
| d=0 archive | `research/main_sweep/data/per_person/tail_summary.csv` | present |
| Full-list geometry cache | `results/class_policies/geom.npz` | present; 18 cells, no font bytes |
| Census CSV | `data/census/Names_2010Census.csv` | fetched by `python3 scripts/fetch_data.py`; SHA-256 `6b4933178060b4e5ac8dd9a611ec15472d35eab98fe9027474bc5ccc5b7a8708` |
| Matching font bytes | local files named by `fonts.json` | not in this tree; set `E1_FONT_DIR` and run `python3 scripts/check_fonts.py` |

`anchor_offsets.py` takes the repository root as its argument and reads `research/main_sweep/` under that root. `GUARD1_ROOT`, when set, is that root. The default is this repository.
