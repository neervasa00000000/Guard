# Ablations

Census surnames, verified 18-cell geometry. Kerning on is RAQM and matched that cache (no differing name-cells). Kerning off is Pillow's BASIC layout. Every font, including the variable Noto Sans face, rendered both ways. Centred padding splits the extra pixels and leaves an odd pixel on the right. The centred score uses the box position. Start-aligned padding keeps the shared text start, so its bits match the width-only class.

C=1 reproduces the width-only gate, 5.281303 bits. C=8 is 2.843 bits and C=256 is the field box. Exact-box bits rise with size: 6.380 at 12 px, 6.474 at 16 px, 7.110 at 24 px. Liberation Mono is the low font, 4.547 bits for the exact box; DejaVu Serif is the high font, 7.696. Turning kerning off changes the exact box from 6.654311 to 6.658 bits.

A start-aligned field box leaks 0 bits. The same width, centred on the ink, leaks 4.472 bits, because the left edge moves with the name. Width-class C=8 goes from 2.843 start-aligned to 4.546 centred.

Intervals and the other font rows are in `results.csv`. Field-box bits that print as 1e-14 are rounding dust.
