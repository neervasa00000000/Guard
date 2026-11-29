# Class policies

Corrected K-NAMES and K-MASS scoring. The program is `class_policies.py`. Seed 20270228.

The published tables are in `results/class_policies/`. They support the class-policy rows in Table 4. The full-list geometry cache is `results/class_policies/geom.npz`: 18 font–size cells and 50,000 surname boxes, with the font name and size, and no font files. After `python3 scripts/fetch_data.py`, `python3 experiments/class_policies/class_policies.py` reads that cache and the census file. It does not need the font files when the cache is present.

`anchor_offsets.csv` is the later all-offset table.
