# Modules found before new code

The worktree is `exp/randpad-large` at `deddc4e`. Files that exist only in the main folder are read from there and packed for the VM. They are not edited.

| Need | Path | Purpose |
|---|---|---|
| Fonts, Census prior, metrics, `boot_ci` | `research/main_sweep/lib.py` | Render surnames and score a feasible set |
| Exact, square grid, start-aligned, width-only, field | Main folder `Guard-1/research/main_sweep/policies.py` | Box geometry. `class_attack` is H(W) minus H(W given the class) |
| All-offset sweep | Main folder `Guard-1/research/main_sweep/scripts/anchor_offsets.py` | Gate A2, and the class-key formula reused for larger sizes |
| Archived tail | Main folder `Guard-1/research/main_sweep/data/per_person/tail_summary.csv` | The LiberationSans 16 px, C=128 row that stage 0 must reproduce |
| Anchor margin | Main folder `Guard-1/data/anchor_margin/summary.csv` | A2 comparison file |
| Font bytes | Main folder `research/original_names/fonts/` | Files named in `fonts.json` |
| Census | Main folder `research/bland_compare/inputs/Names_2010Census.csv` | SHA-256 checked at runtime |
| k-class curve | Main folder `results_kclass/full_summary.csv` | Read-only points for the leakage-versus-area figure |
| Number checks | Worktree `scripts/check_numbers.py` | Not used to score this experiment |
| GPU VM scripts | Worktree `exp_lm_geometry/gcp/create_vm.sh` | Not used. This run reuses `{cloud-vm}` |

Searched `tail_summary.csv`, `lib.SIZES`, and the e1 data summaries for a 42 px surname cell. `lib.SIZES` is 12, 16, 24. No 42 px row in `tail_summary.csv`. 42 px is measured here as a new size, with no archived number to copy.
