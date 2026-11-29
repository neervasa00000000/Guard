"""Bound checks. These must pass before any result table is written."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import classes
import run_experiment as run

CENSUS = Path(__file__).resolve().parents[3] / "data" / "census" / "Names_2010Census.csv"


def _need_census():
    if not CENSUS.is_file():
        pytest.skip("Census file is absent. See the README and run python3 scripts/fetch_data.py")


def test_claim_a_on_every_cell():
    _need_census()
    cells = run.load_cells()
    largest = max(float(np.max(cell["prior"])) for cell in cells)
    assert largest > 0
    for cell in cells:
        for tau in (1e-4, 1e-3, 1e-2):
            order, span = classes.order_narrow_to_wide(cell["right"], cell["xl"], 0)
            key = classes.greedy_mass(order, cell["prior"], tau)
            inverse, mass, counts = classes.class_masses(cell["prior"], key)
            assert float(mass.min()) >= tau - 1e-9, (cell["font"], cell["size"], tau, float(mass.min()))
            mean_bits, max_pointwise = classes.archive_bits(mass)
            cap = math.log2(1.0 / tau) + 1e-9
            assert max_pointwise <= cap
            assert mean_bits <= cap
            assert np.all(mass >= tau - 1e-9)
            alone = counts == 1
            if alone.any():
                members = np.flatnonzero(inverse)
                for class_id in np.flatnonzero(alone):
                    person = np.flatnonzero(inverse == class_id)[0]
                    assert cell["prior"][person] >= tau - 1e-9
            # Membership does not depend on a uniform shift, so every refit shift matches.
            for shift in (0, 1, 7):
                order_d, _ = classes.order_narrow_to_wide(cell["right"], cell["xl"], shift)
                key_d = classes.greedy_mass(order_d, cell["prior"], tau)
                assert np.array_equal(key_d, key)
    assert largest == max(float(np.max(cell["prior"])) for cell in cells)


def test_claim_b_posterior_cap():
    _need_census()
    cells = run.load_cells()
    cell = cells[0]
    order, _ = classes.order_narrow_to_wide(cell["right"], cell["xl"], 0)
    for k in (10, 100, 1000):
        key = classes.greedy_count(order, k)
        inverse, mass, counts = classes.class_masses(cell["prior"], key)
        assert int(counts.min()) >= k
        for class_id, class_mass in enumerate(mass):
            members = np.flatnonzero(inverse == class_id)
            p_min = float(cell["prior"][members].min())
            cap = cell["prior"][members] / (k * p_min)
            posterior = cell["prior"][members] / class_mass
            assert np.all(posterior <= cap + 1e-9)


def test_leftover_merge():
    prior = np.array([0.4, 0.4, 0.15, 0.05])
    order = np.arange(4)
    key = classes.greedy_mass(order, prior, 0.3)
    _, mass, _ = classes.class_masses(prior, key)
    assert float(mass.min()) >= 0.3 - 1e-12
    assert not np.any(np.isclose(mass, 0.05))
