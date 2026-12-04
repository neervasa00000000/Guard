# Renderer

The widths in `experiments/v3/fixes/spans_*.npz` come from one geometry path. A PDF point is not that unit. The PDF check in `experiments/v3/extra/` compares a 12 pt text box with this renderer's size-12 pixel box and records the difference.

## Libraries

The rebuild that matched the shipped geometry cache, and the extra-experiment machine, used this stack. Pillow's `features.version` strings and the font-file hashes are the ones in `experiments/v3/extra/renderer_versions.json`.

| Library | Version |
|---|---|
| Pillow | 13.0.0 |
| RAQM | 0.11.0 |
| FreeType | 2.14.3 |
| HarfBuzz | 14.5.0 |
| FriBidi | 1.0.13 (Ubuntu package `libfribidi0` 1.0.13-3build1) |
| NumPy | 2.5.5 |
| PyMuPDF | 1.27.2 |
| MuPDF | 1.27.2 |
| LibreOffice Writer | 24.2.7 |

The paper's one-command path checks Pillow 12.3.0 with RAQM before it renders. The v3 cache was rebuilt with Pillow 13.0.0 and matched that cache on every font, size, box, ascent, and descent (`experiments/v3/gate/geometry_check.json`, 0 differing name-cells).

## Fonts

Each face is the file named below. The SHA-256 is the study receipt in `research/main_sweep/data/fonts.json`. Noto Sans is the variable font, instance `Regular`.

| Face | File | SHA-256 |
|---|---|---|
| DejaVu Sans | `DejaVuSans.ttf` | `57f73e11f51999432bf7ab22ce55b6f945d5eca1bf824404cfa9ec2e3718c84e` |
| DejaVu Serif | `DejaVuSerif.ttf` | `8cb29f7db250ebb2551a6ce2c1e0bfd5a0eb520e9e233370db0493e82e1f36f7` |
| Liberation Sans | `LiberationSans-Regular.ttf` | `bade59d822652f76e6941aa87b40a87c13d1cc70db98ededb5011127efafd1d3` |
| Liberation Serif | `LiberationSerif-Regular.ttf` | `9caef765d2e891c10dd73658894f01e660fe0c1c83e0bda7d6edf561d8f623d4` |
| Noto Sans | `NotoSans-VariableFont_wdth,wght.ttf` | `7b8cac46a1c86d2533a616b1fcf4e1926b8e39bda69034508b0df96791f56d97` |
| Liberation Mono | `LiberationMono-Regular.ttf` | `5883330d94debd992952cd8f0571b225f478c2d797d3f36c7521b0a5c9bde0f2` |

## Size, DPI, and rounding

The eighteen cells are those six faces at 12, 16, and 24 px. The size is the Pillow font size in pixels. The geometry path does not read a DPI and does not convert points. `ImageFont.truetype` is opened with `layout_engine=RAQM`. The box is `font.getbbox(text, anchor="ls")`, an integer pixel box, half-open on the right and bottom.

The tight box used as the exact redaction box adds one pixel on each side of that layout box: left and top move by −1, right and bottom move by +1. The start-aligned span is not the ink width. It is the right edge of the tight box minus the shared start, and the shared start is one pixel left of the leftmost layout edge in that cell. Width classes, Padmé, the p95 box, and the field box are functions of that span.

Width-class `C` rounds the span up to a multiple of `C`, then caps the result at the maximum span in the cell. The field box publishes that maximum for every name. The p95 width is the smallest span that covers at least 95 percent of the names when each name has one vote. Names wider than that p95 keep their own span. Padmé keeps the top `floor(log2(floor(log2(L)))) + 1` bits of the magnitude and rounds the rest up. Lengths below 2 stay unchanged.

A start-aligned box uses one shared left edge, so a full-edge reading of that box has the same information as the width. A centred box puts the extra pixels on both sides of the ink, with the odd pixel on the right. Its left edge still moves with the ink.
