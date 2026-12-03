# External unredact

Commit `196cc322d980666782e23a6e26aba9712ca4c6d1`. The tool's own surname list and `solve_dictionary` are used. OCR and the language-model ranker are not. Four hundred prior-weighted census names per cell, seed 0. The first five queries in each cell matched the tool's own function. Rates are means over the 18 cells.

The truth is in the tool's list for 0.970 of the draws. `truth_returned` counts a miss when the true name is absent from that list. A tolerance of 0.5 px on the exact width returns the truth on 0.850 of draws, with a median of 3,980 candidates, and at most 10 candidates on 0.011 of draws. At 2 px the truth is returned on 0.970 of draws and the median list is 9,129 names. Width-class C=8 returns the truth on 0.970 of draws with a median of 19,304 candidates. C=64 returns it whenever it is listed, with a median of 69,319 candidates. A wide window finds the name and does not identify it.

The first VM exited before scoring: `dictionary.py` imports the `unredact` package, and that package was not on the path. That attempt is `fail-import.log`. The second VM is the table in `results.csv`.
