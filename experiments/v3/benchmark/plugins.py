"""Deterministic defences as publish_box(span, font_cell, params) -> width.

The returned array is the published width in pixels, one entry per name.
Scoring code turns that width into a class id. A plugin must not print names.
"""
from e5_benchmark.baselines import fixed_published
from e5_benchmark.padme import padme_array
from e5_benchmark.width_class import field_width, published_width


def publish_box(span, font_cell, params):
    kind = params["defence"]
    if kind == "exact":
        return span
    if kind == "width-class":
        return published_width(span, int(params["C"]))
    if kind == "padme":
        return padme_array(span)
    if kind == "fixed-p95":
        return fixed_published(span, "p95")
    if kind == "field":
        return field_width(span)
    raise ValueError(f"unknown defence {kind}")
