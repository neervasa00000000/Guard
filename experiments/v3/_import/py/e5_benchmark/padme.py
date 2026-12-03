"""Padmé length classes for a box width in pixels.

The rounding is the one in Nikitin et al., PoPETs 2019: keep the top
floor(log2(floor(log2(L)))) + 1 bits of the exponent's worth of magnitude
and round the rest up. Lengths below 2 are unchanged.
"""
from __future__ import annotations

import math

import numpy as np


def _exponent(length: int) -> int:
    return int(length).bit_length() - 1


def zeroed_bits(length: int) -> int:
    if int(length) < 2:
        return 0
    exponent = _exponent(int(length))
    significant = exponent.bit_length()
    return max(0, exponent - significant)


def padme_bound(length: int) -> int:
    """Largest overhead the rounding can add, in the same unit as length."""
    bits = zeroed_bits(length)
    if bits == 0:
        return 0
    return (1 << bits) - 1


def padme(length: int) -> int:
    length = int(length)
    if length < 2:
        return length
    bits = zeroed_bits(length)
    if bits == 0:
        return length
    mask = (1 << bits) - 1
    return (length + mask) & ~mask


def padme_array(lengths: np.ndarray) -> np.ndarray:
    values = np.asarray(lengths, dtype=np.int64)
    out = values.copy()
    for index, length in enumerate(values.tolist()):
        out[index] = padme(int(length))
    return out


def overhead_ok(length: int) -> bool:
    padded = padme(length)
    return padded >= int(length) and padded - int(length) <= padme_bound(length)


def class_count_bound(n_classes: int) -> float:
    if n_classes <= 1:
        return 0.0
    return math.log2(n_classes)
