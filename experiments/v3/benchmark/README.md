# Benchmark card

`defence_api.md` is the plugin contract. `leaderboard.csv` is the 18-cell census leaderboard, taken from `p1_ci/results.csv`. `plugin_scores.csv` is the same defences scored on a Spot VM through `publish_box`. The exact plugin returns a width, so it matches the width-only gate, 5.281303 bits. Width-class, Padmé, fixed p95, and the field box match the leaderboard. `results.csv` is the same bytes as `plugin_scores.csv`.

`croissant.jsonld`, `DATASHEET.md`, and `ARTIFACT-APPENDIX.md` describe the aggregate tables.

The first scoring VM computed these numbers and then exited because the check compared that width with the four-edge gate, 6.654311 bits. The check now uses 5.281303. The second VM wrote the CSV. Both machines were deleted.
