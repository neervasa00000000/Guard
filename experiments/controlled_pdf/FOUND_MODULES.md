# Modules found before new code

The worktree is `exp/real-pdf` at `deddc4e`. Files that are only in the main folder are read from there and packed for the VM. They are not edited.

| Need | Path | Purpose |
|---|---|---|
| Metrics and Census prior | `research/main_sweep/lib.py` | `metrics`, `dict_surnames`, font check |
| PDF text and redaction | Main folder `Guard-1/research/pdf_writers/src/run_validation.py` | `render_text` draws with ReportLab or PyMuPDF; `sanitize_text_pdf` calls `add_redact_annot` and `apply_redactions` |
| Policies | Main folder `Guard-1/research/main_sweep/policies.py` | Exact, square grid, start-aligned padding, field box |
| Offset script | Main folder `Guard-1/research/main_sweep/scripts/anchor_offsets.py` | Gate A2 |
| Tail archive | Main folder `Guard-1/research/main_sweep/data/per_person/tail_summary.csv` | A2 comparison |
| Anchor margin | Main folder `Guard-1/data/anchor_margin/summary.csv` | A2 comparison |
| Font bytes | Main folder `research/original_names/fonts/` | Files whose SHA-256 match `fonts.json` |
| Census | Main folder `research/bland_compare/inputs/Names_2010Census.csv` | SHA-256 `6b4933178060b4e5ac8dd9a611ec15472d35eab98fe9027474bc5ccc5b7a8708` |
| k-class results | Main folder `results_kclass/` | Present, so policy P5 is included |
| Number and figure checks | Worktree `scripts/check_numbers.py`; figure check and `figs_data.csv` are under main folder `Guard-1/` | Not used to score PDFs |

`exp_lm_geometry/gcp/create_vm.sh` is the GPU script. This experiment uses `{cloud-vm}` only.
