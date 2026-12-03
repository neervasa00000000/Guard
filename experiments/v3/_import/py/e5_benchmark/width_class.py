"""Start-aligned width-class padding.

The published box shares one left edge, the list's text start. Its width is
the smallest multiple of the class width that covers the true span, and it
never extends past the widest span on that list.
"""
from __future__ import annotations

import numpy as np


def published_width(span: np.ndarray, class_width: int) -> np.ndarray:
    """Round each span up to a multiple of class_width, then cap at the field width.

    The field width is the maximum span in this array. A rounded bucket that
    would pass that maximum is published as the field width instead.
    """
    width = int(class_width)
    if width < 1:
        raise ValueError("class width must be a positive integer")
    values = np.asarray(span, dtype=np.int64)
    if np.any(values < 0):
        raise ValueError("span must be non-negative")
    rounded = ((values + width - 1) // width) * width
    if values.size == 0:
        return rounded
    return np.minimum(rounded, int(values.max()))


def field_width(span: np.ndarray) -> np.ndarray:
    """One start-aligned box that covers every span in the list."""
    values = np.asarray(span, dtype=np.int64)
    if values.size == 0:
        raise ValueError("span must not be empty")
    return np.full(values.shape, int(values.max()), dtype=np.int64)
