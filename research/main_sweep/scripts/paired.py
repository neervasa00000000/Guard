#!/usr/bin/env python3
"""Paired sign-flip test. Helpers live in paired_stats/.

Unit: target index within a font-size cell, n=2,000; pooled n=36,000.
One-sided sign flip, 100,000 draws, seed 20261119.
Bootstrap interval, 10,000 draws, seed 20261120.
Holm family: 18 font-size cells.
The grouped npz inputs are not in this tree, so this module is not re-run here.
"""
from paired_stats.paired import *  # noqa: F401,F403
