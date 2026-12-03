"""Stable per-unit seeds. The encoding is decimal base seed, one '|', then the key, as UTF-8."""
from __future__ import annotations

import hashlib

BASE_SEEDS = {
    "e1": 20261201,
    "e2": 20261202,
    "e3": 20261203,
    "e4": 20261204,
    "e5": 20261205,
}


def unit_seed(base_seed: int, key: str) -> int:
    payload = str(int(base_seed)).encode("ascii") + b"|" + str(key).encode("utf-8")
    digest = hashlib.sha256(payload).digest()
    return int.from_bytes(digest[:8], "big")
