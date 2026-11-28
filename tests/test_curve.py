"""Tests for src/curve.py and the curve wiring in paths.py / pricer.py."""
import math

import numpy as np
import pytest

from curve import BOND_SERIES, Curve, bootstrap, load_curve, par_bond_price
from paths import simulate_gbm
from pricer import AR0, price_note
from schedule import TD_VALUATION_DATES, business_day_grid, day_counts


@pytest.fixture(scope="module")
def curve():
    return load_curve()     # reads data/processed/zero_curve_2026-09-25.csv


def test_curve_is_for_pricing_date(curve):
    assert curve.curve_date == "2026-09-25"


def test_df_at_zero_is_one(curve):
    assert curve.discount_factor(0.0) == 1.0


def test_df_positive_and_strictly_decreasing_to_30y(curve):
    t = np.arange(0.0, 30.0 + 1e-9, 0.01)
    df = curve.discount_factor(t)
    assert np.all(df > 0)
    assert np.all(np.diff(df) < 0)


def test_interpolation_is_flat_outside_tenors(curve):
    assert curve.zero_rate(0.01) == curve.zero_rates[0]
    assert curve.zero_rate(40.0) == curve.zero_rates[-1]


def test_spread_scales_df(curve):
    t = 7.0
    ratio = curve.discount_factor(t, 0.0075) / curve.discount_factor(t)
    assert ratio == pytest.approx(math.exp(-0.0075 * t), rel=1e-12)


def test_flat_curve():
    flat = Curve.flat(0.03)
    assert flat.zero_rate(5.0) == 0.03
    assert flat.discount_factor(5.0) == pytest.approx(math.exp(-0.15), rel=1e-14)


# Valet quotes on 2026-09-25 (decimals). The curve itself came from Source A,
# so this checks the Source B fallback code on real inputs.
VALET_2026_09_25 = {
    "TB.CDN.30D.MID": 0.0227, "TB.CDN.90D.MID": 0.0239,
    "TB.CDN.180D.MID": 0.0261, "TB.CDN.1Y.MID": 0.0298,
    "BD.CDN.2YR.DQ.YLD": 0.0335, "BD.CDN.3YR.DQ.YLD": 0.0344,
    "BD.CDN.5YR.DQ.YLD": 0.0365, "BD.CDN.7YR.DQ.YLD": 0.0373,
    "BD.CDN.10YR.DQ.YLD": 0.0394,
}


def test_bootstrap_reprices_benchmarks_at_par():
    tenors, zero_rates = bootstrap(VALET_2026_09_25)
    for name, maturity in BOND_SERIES.items():
        price = par_bond_price(tenors, zero_rates, maturity, VALET_2026_09_25[name])
        assert price == pytest.approx(100.0, abs=1e-6)


def test_flat_curve_reproduces_flat_rate_prices():
    flat = Curve.flat(0.03)
    at_0bp = price_note(None, 0.152, credit_spread=0.0, curve=flat)
    at_75bp = price_note(None, 0.152, credit_spread=0.0075, curve=flat)
    assert round(at_0bp["fair_value"], 2) == 93.79
    assert round(at_75bp["fair_value"], 2) == 91.98


def test_mean_tr_is_forward_at_each_obs_date(curve):
    # Risk-neutral check: E[S_t] = S0 / DF(t) under the curve, at every valuation date.
    grid = business_day_grid()
    counts = day_counts(grid)
    n_steps = len(grid) - 1
    t_years = counts.sum() / 365.0
    grid_times = np.asarray((grid - grid[0]).days, dtype=float) / 365.0
    paths = simulate_gbm(AR0, None, 0.152, t_years, n_steps / t_years, n_paths=20000,
                         seed=42, curve=curve, times=grid_times)
    for d in TD_VALUATION_DATES:
        col = grid.get_loc(np.datetime64(d))
        values = paths[:, col]
        mean = values.mean()
        se = values.std(ddof=1) / math.sqrt(len(values))
        forward = AR0 / curve.discount_factor(grid_times[col])
        assert abs(mean - forward) < 3 * se, d
