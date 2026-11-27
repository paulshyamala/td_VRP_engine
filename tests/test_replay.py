"""Tests for src/replay.py."""
import numpy as np
import pandas as pd
import pytest

from data import download_prices
from proxy import build_proxy_ar
from replay import (AR0, hold_return, issue_date_for_month, reinvested_return, replay_all,
                    replay_note, replay_schedule, xirr)


def holiday_grid(start, end):
    """Weekdays with New Year's Day and Christmas removed, like a real exchange calendar."""
    grid = pd.bdate_range(start, end)
    holidays = (grid.month == 1) & (grid.day == 1) | (grid.month == 12) & (grid.day == 25)
    return grid[~holidays]


def no_goc():
    return pd.DataFrame({"bond_yield": [], "effective": [], "source": []},
                        index=pd.DatetimeIndex([]))


def test_constant_prices_fall_by_the_decrement_each_step():
    grid = holiday_grid("2008-01-01", "2015-03-31")
    prices = pd.Series(50.0, index=grid)
    issue = issue_date_for_month(grid, 2008, 1)
    schedule = replay_schedule(prices, issue)

    # With a flat price each step is AR_{t-1} - 200 * days / 360, rounded to the cent.
    window = grid[grid >= issue]
    level = AR0
    by_date = {window[0]: level}
    for i in range(1, len(window)):
        days = (window[i] - window[i - 1]).days
        level = round(level - 200 * days / 360, 2)
        by_date[window[i]] = level
    for _, row in schedule.iterrows():
        assert row["ar_level"] == pytest.approx(by_date[row["valuation_date"]], abs=1e-9)

    # Step by step on the daily path, every drop is 200 * days / 360 to the cent.
    ar = build_proxy_ar(prices, AR0, issue, schedule["valuation_date"].iloc[-1])
    days = np.diff(ar.index.values).astype("timedelta64[D]").astype(int)
    assert np.allclose(np.diff(ar.values), -np.round(200 * days / 360, 2), atol=1e-9)


def test_2008_note_path_matches_proxy_rule():
    prices = download_prices("XIU.TO")
    issue = issue_date_for_month(prices.index, 2008, 1)
    schedule = replay_schedule(prices, issue)
    assert schedule["ar_level"].notna().all()

    ar = build_proxy_ar(prices, AR0, issue, schedule["valuation_date"].iloc[-1])
    expected = ar[pd.DatetimeIndex(schedule["valuation_date"])].to_numpy()
    assert np.array_equal(np.round(schedule["ar_level"].to_numpy(), 2), np.round(expected, 2))

    # And the same levels from a plain loop over the rules.md section 4 formula.
    window = prices[(prices.index >= issue) & (prices.index <= schedule["valuation_date"].iloc[-1])]
    level = AR0
    by_date = {window.index[0]: level}
    for i in range(1, len(window)):
        days = (window.index[i] - window.index[i - 1]).days
        level = round(level * window.iloc[i] / window.iloc[i - 1] - 200 * days / 360, 2)
        by_date[window.index[i]] = level
    for _, row in schedule.iterrows():
        assert round(row["ar_level"], 2) == round(by_date[row["valuation_date"]], 2)


def test_schedule_dates_follow_the_rules():
    prices = download_prices("XIU.TO")
    issue = issue_date_for_month(prices.index, 2008, 1)
    schedule = replay_schedule(prices, issue)
    days = prices.index
    for _, row in schedule.iterrows():
        target = issue + pd.DateOffset(months=int(row["k"]))
        vdate = row["valuation_date"]
        assert vdate in days and vdate <= target
        assert len(days[(days > vdate) & (days <= target)]) == 0
        assert len(days[(days > vdate) & (days <= row["payment_date"])]) == 4


def test_xirr_one_year():
    d0 = pd.Timestamp("2025-01-01")
    irr = xirr([d0, d0 + pd.Timedelta(days=365)], [-100.0, 100.70])
    assert irr == pytest.approx(0.0070, abs=1e-12)


def test_note_past_data_end_is_live():
    # Flat prices: the AR level drifts down, so the note is never called.
    grid = holiday_grid("2020-01-01", "2024-06-30")
    prices = pd.Series(50.0, index=grid)
    issue = issue_date_for_month(grid, 2020, 1)
    result = replay_note(prices, issue, "flat", goc=no_goc())
    assert result["status"] == "live"
    assert result["irr"] is None
    assert result["redemption"] is None
    assert result["call_month"] is None
    assert result["coupons_paid"] > 0


def test_replay_all_row_matches_replay_note():
    prices = download_prices("XIU.TO")
    rows = replay_all(prices, "XIU.TO", "broad index")
    issue = issue_date_for_month(prices.index, 2008, 1)
    expected = replay_note(prices, issue, "XIU.TO")
    matches = [r for r in rows if r["issue_date"] == "2008-01-25"]
    assert len(matches) == 1
    row = matches[0]
    assert row["proxy_type"] == "broad index"
    assert row["issue_year"] == 2008
    for key, value in expected.items():
        assert row[key] == value, key

    # A capital loss means a redemption below $100, and nothing else.
    for r in rows:
        if r["status"] != "live":
            assert r["capital_loss"] == (r["redemption"] < 100)
            if r["status"] == "called":
                assert r["redemption"] == 100 and not r["capital_loss"]


def test_hold_return_of_constant_growth():
    grid = holiday_grid("2010-01-04", "2017-06-30")
    days = (grid - grid[0]).days.to_numpy(dtype=float)
    prices = pd.Series(40.0 * 1.07 ** (days / 365.0), index=grid)
    assert hold_return(prices, grid[0], grid[-1]) == pytest.approx(0.07, abs=1e-12)
    assert hold_return(prices, grid[100], grid[900]) == pytest.approx(0.07, abs=1e-12)


def test_irr_minus_hold_on_2008_note():
    prices = download_prices("XIU.TO")
    issue = issue_date_for_month(prices.index, 2008, 1)
    result = replay_note(prices, issue, "XIU.TO")
    last_vdate = replay_schedule(prices, issue)["valuation_date"].iloc[83]   # matured: k = 84
    days = (last_vdate - issue).days
    held = (prices[last_vdate] / prices[issue]) ** (365.0 / days) - 1
    assert result["hold_return"] == pytest.approx(held, abs=1e-12)
    assert result["irr_minus_hold"] == result["irr"] - result["hold_return"]
    assert result["realized_drift_minus_decrement"] == pytest.approx(held - 200 / 4031.74, abs=1e-12)


def test_reinvested_return_by_hand():
    # 110 paid after 1 year, reinvested at 5% for the second year: 115.5 after 2 years.
    # 2 more paid 73 days after the end is discounted back: 2 / 1.05^0.2.
    start = pd.Timestamp("2010-01-01")
    end = start + pd.Timedelta(days=730)
    dates = [start + pd.Timedelta(days=365), end + pd.Timedelta(days=73)]
    value = 110 * 1.05 + 2 / 1.05 ** 0.2
    expected = (value / 100) ** 0.5 - 1
    assert reinvested_return(dates, [110.0, 2.0], 0.05, start, end) == pytest.approx(expected, abs=1e-12)


def test_note_return_7y_constant_growth():
    # Prices grow 20% a year: the AR index is above 105% at month 12, so the note
    # pays 0.70 for months 1-11 and 100.70 at month 12, all reinvested at 3%.
    grid = holiday_grid("2010-01-04", "2017-06-30")
    days = (grid - grid[0]).days.to_numpy(dtype=float)
    prices = pd.Series(40.0 * 1.20 ** (days / 365.0), index=grid)
    goc = pd.DataFrame({"bond_yield": [0.03], "effective": [0.03], "source": ["7y"]},
                       index=pd.DatetimeIndex(["2010-01-25"]))
    issue = issue_date_for_month(grid, 2010, 1)
    result = replay_note(prices, issue, "growth", goc=goc)
    assert result["status"] == "called" and result["call_month"] == 12

    schedule = replay_schedule(prices, issue)
    end = schedule["valuation_date"].iloc[83]
    value = 0.0
    for k in range(1, 13):
        amount = 100.70 if k == 12 else 0.70
        years_left = (end - schedule["payment_date"].iloc[k - 1]).days / 365.0
        value += amount * 1.03 ** years_left
    years = (end - issue).days / 365.0
    expected = (value / 100) ** (1 / years) - 1
    assert result["note_return_7y"] == pytest.approx(expected, abs=1e-12)
    assert result["hold_return_7y"] == pytest.approx(0.20, abs=1e-12)
    assert result["note_minus_hold_7y"] == result["note_return_7y"] - result["hold_return_7y"]


def test_vol_at_issue():
    from vol import vol_at_issue
    grid = pd.bdate_range("2015-01-01", periods=400)
    issue = grid[300]

    steady = pd.Series(50.0 * np.exp(0.0004 * np.arange(len(grid))), index=grid)
    assert vol_at_issue(steady, issue) == pytest.approx(0.0, abs=1e-9)

    # Alternating +1% / -1% log returns: stdev 0.01 a day over the 252 days before issue.
    steps = np.where(np.arange(len(grid)) % 2 == 0, 0.01, -0.01)
    steps[0] = 0.0
    zigzag = pd.Series(50.0 * np.exp(np.cumsum(steps)), index=grid)
    assert vol_at_issue(zigzag, issue) == pytest.approx(0.01 * np.sqrt(252), abs=1e-6)

    # Fewer than 200 days of history: blank.
    assert vol_at_issue(zigzag, grid[150]) is None
