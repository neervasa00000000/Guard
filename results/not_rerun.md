# Items not rerun

These inputs are not in the tree, so no new number was computed.

**Calibrated-tolerance held-out attacker.** `research/pdf_writers/results/statistics.json` already records the exact-match held-out arm: n = 816 pages, 68 names, top-10 and truth-in both 0.07352941176470588, no-box top-10 0.08823529411764706. The 16 px grid arm has top-10 0.2181372549019608, truth-in 0.8553921568627451, difference from no-box 0.12990196078431374, interval 0.06862745098039216 to 0.19730392156862744. A wider tolerance attacker needs the page boxes. They are not stored here.

**Census cutoff ties.** The 2010 surname file with counts is not in this tree. How many names share the count of the 50,000th included surname was not counted. Per-name pixel widths for those 50,000 names are also absent, so width ties were not counted.

**Centred padding.** The class means in `research/main_sweep/data/per_person/tail_summary.csv` are not the per-name layout widths a centred rule needs. No centred-padding mean was computed.

**Larger held-out surname pool.** The stored arm is already 68 names on 816 pages. A larger pool needs those page boxes. No new document render was started.

**FOIA reduction.** The measurement file is `research/main_sweep/data/foia_boxes.csv`. No script that reduces the source release to 11,351 boxes on 932 pages was found in this repository.

`research/main_sweep/data/results_cases.csv.gz` is not read by `make all`. It stays ignored.
