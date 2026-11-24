"""Tests for the Greeks additions: ar_start, path values, curve shift, CS01."""
import numpy as np
import pytest

from base_case import BASE_SIGMA, BASE_SPREAD
from curve import load_curve
from greeks import cs01, pv_weighted_time
from pricer import AR0, price_note

N_SMALL = 5000


@pytest.fixture(scope="module")
def curve():
    return load_curve()


def test_default_ar_start_is_the_existing_price(curve):
    default = price_note(None, BASE_SIGMA, BASE_SPREAD, N_SMALL, curve=curve)
    explicit = price_note(None, BASE_SIGMA, BASE_SPREAD, N_SMALL, curve=curve, ar_start=AR0,
                          return_path_values=True)
    assert default["fair_value"] == explicit["fair_value"]
    assert explicit["path_values"].mean() == pytest.approx(default["fair_value"], abs=1e-12)


def test_base_price_regression(curve):
    result = price_note(None, BASE_SIGMA, BASE_SPREAD, 100000, 42, curve=curve)
    assert round(result["fair_value"], 2) == 93.70


def test_ar_start_does_not_move_note_levels(curve):
    # sigma = 0, so each run is one deterministic path.
    # Start 10% up: about 4,365 at month 12 is above 105% of 4,031.74 -> called at obs 12.
    # (If the levels moved with the start, 4,365 / 4,435 = 98% would not call.)
    up = price_note(None, 0.0, BASE_SPREAD, 1, curve=curve, ar_start=AR0 * 1.10)
    assert up["call_counts"][12] == 1
    # Start 50% down: always below 75% of 4,031.74 -> no coupons, loss at maturity.
    # (If the levels moved with the start, every coupon would be paid.)
    down = price_note(None, 0.0, BASE_SPREAD, 1, curve=curve, ar_start=AR0 * 0.50)
    assert down["avg_coupons_paid"] == 0
    assert down["pct_below_barrier"] == 1.0


def test_shifted_zero_gives_base_price(curve):
    base = price_note(None, BASE_SIGMA, BASE_SPREAD, N_SMALL, curve=curve)
    shifted = price_note(None, BASE_SIGMA, BASE_SPREAD, N_SMALL, curve=curve.shifted(0))
    assert shifted["fair_value"] == base["fair_value"]


def test_curve_shift_moves_every_rate(curve):
    up = curve.shifted(10)
    assert np.allclose(up.zero_rates - curve.zero_rates, 0.001)


def test_cs01_negative_and_matches_pv_weighted_time(curve):
    value, _ = cs01(curve, bp=10.0, n_paths=20000)
    t_pv, _ = pv_weighted_time(curve, n_paths=20000)
    formula = -t_pv * 0.0001
    assert value < 0
    assert value == pytest.approx(formula, rel=0.02)
