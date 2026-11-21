"""Tests for src/index.py, src/schedule.py and the shared rule in src/proxy.py."""
import numpy as np
import pandas as pd
import pytest

from index import tr_to_ar, monthly_obs
from paths import simulate_gbm
from proxy import build_proxy_ar
from schedule import business_day_grid, day_counts, valuation_dates

AR0 = 4031.74


def flat_tr(grid):
    """sigma = 0, r = 0: the TR index never moves."""
    n_steps = len(grid) - 1
    return simulate_gbm(100.0, 0.0, 0.0, n_steps / 252, steps_per_year=252, n_paths=1)


def test_flat_tr_falls_by_365_days_of_decrement():
    grid = pd.bdate_range("2027-01-04", "2028-01-04")   # exactly 365 calendar days
    counts = day_counts(grid)
    assert counts.sum() == 365
    # Unrounded, so the drop is exactly 200 * 365 / 360. See the rounding test below.
    ar, _ = tr_to_ar(flat_tr(grid), counts, ar0=AR0, round_daily=False)
    assert round(AR0 - ar[0, -1], 2) == round(200 * 365 / 360, 2)


def test_flat_tr_final_level_over_note_term():
    grid = business_day_grid()
    counts = day_counts(grid)
    ar, _ = tr_to_ar(flat_tr(grid), counts, ar0=AR0, round_daily=False)
    expected = AR0 - 200 * counts.sum() / 360
    assert round(ar[0, -1], 2) == round(expected, 2)


def test_daily_rounding_rounds_each_deduction():
    # With a flat TR and the level rounded to 2 decimals each day (guideline 4.2),
    # a weekday deducts 0.56 (200/360 = 0.5556) and a Monday 1.67 (600/360 = 1.6667).
    grid = pd.bdate_range("2027-01-04", "2027-01-11")   # Mon .. next Mon
    ar, _ = tr_to_ar(np.ones((1, len(grid))), day_counts(grid), ar0=AR0)
    steps = np.round(-np.diff(ar[0]), 2)
    assert list(steps) == [0.56, 0.56, 0.56, 0.56, 1.67]


def test_ar_below_scaled_tr_after_day_0():
    grid = business_day_grid()
    counts = day_counts(grid)
    n_steps = len(grid) - 1
    tr = simulate_gbm(100.0, 0.03, 0.15, n_steps / 252, steps_per_year=252, n_paths=5, seed=1)
    ar, _ = tr_to_ar(tr, counts, ar0=AR0)
    tr_scaled = tr / tr[:, [0]] * AR0
    assert np.all(ar[:, 0] == AR0)
    assert np.all(ar[:, 1:] < tr_scaled[:, 1:])


def test_floor_counts_paths():
    tr = np.array([[100.0, 100.0, 1.0, 1.0],      # crashes: decrement pushes it below 0
                   [100.0, 101.0, 102.0, 103.0]])
    ar, n_floored = tr_to_ar(tr, [1, 1, 1], ar0=100.0)
    assert n_floored == 1
    assert np.all(ar > 0)


def test_monthly_obs_shape_and_dates():
    grid = business_day_grid()
    vdates = valuation_dates(grid)
    # Fill each column with its grid position, so the output tells us which dates were picked.
    positions = np.tile(np.arange(len(grid), dtype=float), (3, 1))
    obs = monthly_obs(positions, grid, vdates)
    assert obs.shape == (3, 84)
    picked = grid[obs[0].astype(int)]
    assert picked[0] == pd.Timestamp("2026-10-21")
    assert picked[11] == pd.Timestamp("2027-09-21")    # 12th date, first call test
    assert picked[-1] == pd.Timestamp("2033-09-26")
    assert list(picked) == list(vdates)


def test_proxy_and_index_agree():
    # A short price series with a weekend and a holiday gap (Mon 2026-12-28 missing).
    dates = pd.to_datetime(["2026-12-23", "2026-12-24", "2026-12-29", "2026-12-30",
                            "2026-12-31", "2027-01-04"])
    prices = pd.Series([50.0, 50.4, 49.9, 50.2, 50.6, 51.0], index=dates, name="TEST")
    proxy = build_proxy_ar(prices, 3282.8, "2026-12-23", "2027-01-04")

    counts = np.diff(dates.values).astype("timedelta64[D]").astype(int)
    assert list(counts) == [1, 5, 1, 1, 4]
    ar, _ = tr_to_ar(prices.values.reshape(1, -1), counts, ar0=3282.8)
    assert np.array_equal(proxy.values, ar[0])
    assert proxy.iloc[1] == pytest.approx(round(3282.8 * 50.4 / 50.0 - 200 / 360, 2))
