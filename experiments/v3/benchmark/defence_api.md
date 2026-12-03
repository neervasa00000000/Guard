# Defence API

A defence is a function

```text
publish_box(span, font_cell, params) -> published_width
```

`span` is the integer width of each name in one font cell, measured from the shared text start to the padded right edge. `font_cell` carries the font name, the size in pixels, the line height, the tight box, and the prior. `params` selects the defence. The return value is one published width per name, in pixels. The attacker sees that width and nothing else. Bits are the entropy of the prior restricted to names that share a published width.

Built-in plugins, in `plugins.py`:

| params | published width |
|---|---|
| `{"defence": "exact"}` | the span itself |
| `{"defence": "width-class", "C": c}` | span rounded up to a multiple of `c`, capped at the widest span |
| `{"defence": "padme"}` | Padmé rounding of the span |
| `{"defence": "fixed-p95"}` | the smallest span that covers 95 percent of the names, counted once; wider names keep their own span |
| `{"defence": "field"}` | the widest span, for every name |

`score_plugins.py` runs each plugin on the 18 census cells and checks that the exact width stays within 5 percent of the width-only gate, 5.281303 bits. The four-edge box is 6.654311 bits and is scored separately, because this function returns a width. Uniform padding is not a plugin: the published width is random, and the score is the exact average over the padding distribution rather than one draw.

To add a defence, implement `publish_box` and pass a new `params` dict. Do not write name strings.
