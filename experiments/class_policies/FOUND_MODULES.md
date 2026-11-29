# Modules located before new Experiment 2 code

| Need | Path | Status |
|---|---|---|
| Renderer, census, font check | `research/main_sweep/lib.py` | present |
| Font hashes | `research/main_sweep/data/fonts.json` | present |
| Class construction | `Guard-1/research/main_sweep/policies.py` (`class_index`, `start_aligned_padding`, `start_anchored_grid`, `field_box`) | present; root `research/main_sweep/policies.py` is absent |
| All-offset archive script | `Guard-1/research/main_sweep/scripts/anchor_offsets.py` | present; root `research/main_sweep/scripts/anchor_offsets.py` is absent |
| d=0 archive | `Guard-1/research/main_sweep/data/per_person/tail_summary.csv` | present |
| Clean offset archive | `Guard-1/data/anchor_margin/summary.csv` | present; root `data/anchor_margin/summary.csv` is absent |
| Census CSV | `research/bland_compare/inputs/Names_2010Census.csv` | present; SHA-256 `6b4933178060b4e5ac8dd9a611ec15472d35eab98fe9027474bc5ccc5b7a8708` |
| Matching font bytes | `research/original_names/fonts/` | all six `fonts.json` SHA-256 values match a file in that directory |

`anchor_offsets.py` takes the repository root as its argument and reads `research/main_sweep/` and `data/anchor_margin/` under that root. Those two paths exist together when the root is `Guard-1`.
