# Experiment 1 choices, frozen before any score

Synthetic Census surnames only. No real court PDFs. The CourtListener count is off.

Seed 20270228. Dictionary: 50,000 alphabetic Census surnames, prior proportional to the 2010 count.

Reference rendering is 96 DPI. One pixel is 72/96 = 0.75 pt. The 16 px square grid is 12 pt. Start-aligned C = 128 px is 96 pt. A width matches a published width when the absolute difference is at most 0.75 pt.

Writers: LibreOffice headless, ReportLab, and pdfTeX. If the small TeX install cannot embed the six pinned font files, the third writer is PyMuPDF and the reason is recorded. A writer that fails to install stops the run.

Templates: a surname line on a form, one sentence in a letter, and a two-column table. Each page has the target surname and five fixed filler lines in the same font and size. Sizes are 9, 10, and 12 pt.

Fonts are the six files named in `fonts.json`. Held out, chosen before any score: LiberationMono and NotoSans. The library arm is the other four.

Pages: 300, one hundred for each writer. Assignment cycles writer, template, font, and size. Surnames are a permutation of eligible Census rows. The first 60 are development. The other 240 are test. A surname that is also a filler word is not eligible. Stage 0 uses twelve development pages chosen by walking that list and taking two pages of each font. Stage 1 times the sixty development pages. Stage 2 is all 300, and only if stage 1 projects at most 12 hours.

Policies, applied to the surname ink box read from the PDF:

- P0 no box. The name is removed and no black rectangle is drawn.
- P1 exact ink box.
- P2 square grid, edges snapped outward to 12 pt.
- P3 start-aligned. The box starts at the surname ink and its width is the ink width rounded up to a multiple of 96 pt.
- P4 field box, 180 pt wide, or the ink width when the ink is wider.
- P5 k-class. Names ordered narrow to wide, groups of 10, last group kept even if short. The box width is the widest name in the true name's group. This is the K-NAMES k=10 rule from the finished k-class run: the smallest area among the settings with no singleton event. It is not refit on these pages.

Redaction uses PyMuPDF `add_redact_annot` and `apply_redactions`, then a black rectangle of the policy box.

The attacker reads only the PDF. The box is the largest filled black rectangle. The font name is the embedded BaseFont with a subset prefix removed. A recognised library font uses that font file. A held-out or unrecognised font uses the library font whose filler-word widths are closest to the widths on the page. The size is the filler size. Candidate widths are glyph advances from that font file at that size. Policy-unknown scores exact, grid, start-aligned, k-class, and field, and keeps the policy with at least one candidate whose predicted width is closest to the observed width. Ties go to the smaller candidate set, then to the order exact, grid, start, k-class, field. The oracle arm is given the true font, size, and policy. The no-box arm ranks the full prior.

Headline uncertainty is the font-clustered bootstrap, 2000 draws, seed 20270228. A page bootstrap is also stored. The paired family, fixed here, is the five boxed policies against no box on the test pages, sign-flip over pages, Holm at alpha 0.05.

The archived exact-box top-10 of 0.501972 is a different rendering. This run reports its own top-10 and does not treat a match as a gate.
