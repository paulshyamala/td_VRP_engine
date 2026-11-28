"""Tests for src/pricer.py."""
import numpy as np
import pytest

from base_case import BASE_SIGMA, BASE_SPREAD
from curve import load_curve
from index import monthly_obs, tr_to_ar
from note import NoteTerms, payoff, summarize
from pricer import AR0, discounted_value, payoff_matrix, price_note, simulate_cash_flows
from schedule import business_day_grid, day_counts, payment_year_fractions, valuation_dates

N = 84


def note_rows(path, initial_level):
    """Cash flows from note.payoff laid out as one row of 84 columns."""
    row = np.zeros(N)
    for m, amount in payoff(list(path), initial_level):
        row[m - 1] = amount
    return row


def check_against_note(obs, initial_level):
    result = payoff_matrix(obs, initial_level)
    for i, path in enumerate(obs):
        cash_flows = payoff(list(path), initial_level)
        s = summarize(cash_flows)
        assert np.array_equal(result["cash_flows"][i], note_rows(path, initial_level))
        assert result["end_obs"][i] == s["end_obs"]
        assert result["called_early"][i] == s["called_early"]
        assert result["coupons_paid"][i] == s["coupons_paid"]
        below = s["end_obs"] == N and path[-1] < 0.75 * initial_level
        assert result["below_barrier_at_maturity"][i] == below


def test_matches_note_on_random_paths():
    rng = np.random.default_rng(0)
    # Random walks around 100 that cross 75 and 105 often, plus exact barrier hits.
    steps = rng.normal(0.0, 0.06, size=(1000, N))
    obs = 100.0 * np.exp(np.cumsum(steps, axis=1))
    obs[::7, 40] = 75.0
    obs[::11, 83] = 75.0
    obs[::13, 20] = 105.0
    check_against_note(obs, 100.0)


def test_matches_note_on_hand_built_scenarios():
    obs = np.array([
        [108.0] * N,                                   # called at month 12
        [90.0] * N,                                    # sideways
        [100.0] * 24 + [70.0] * 60,                    # crash
        [100.0] * 30 + [60.0] * 20 + [90.0] * 34,      # dip then recover
    ])
    check_against_note(obs, 100.0)
    totals = payoff_matrix(obs, 100.0)["cash_flows"].sum(axis=1)
    assert totals == pytest.approx([108.40, 158.80, 86.80, 144.80])


def deterministic_price(r):
    """Price by hand from the single sigma = 0 path, using note.payoff."""
    grid = business_day_grid()
    counts = day_counts(grid)
    grid_times = np.asarray((grid - grid[0]).days, dtype=float) / 365.0
    tr = AR0 * np.exp(r * grid_times)      # sigma = 0: TR grows at exactly r in calendar time
    ar, _ = tr_to_ar(tr.reshape(1, -1), counts, ar0=AR0)
    obs = monthly_obs(ar, grid, valuation_dates(grid))[0]
    t_pay = payment_year_fractions()
    value = 0.0
    for m, amount in payoff(list(obs), AR0):
        value += amount * np.exp(-r * t_pay[m - 1])
    return value


@pytest.mark.parametrize("r", [0.03, 0.10])   # 3%: runs to maturity; 10%: called at obs 12
def test_sigma_zero_matches_hand_calculation(r):
    result = price_note(r, 0.0, n_paths=10, batch_size=10)
    assert result["se"] == pytest.approx(0.0, abs=1e-12)
    assert result["fair_value"] == pytest.approx(deterministic_price(r), abs=1e-9)


def test_sigma_zero_cases_differ():
    # Guard that the two r values above really test different branches.
    assert price_note(0.03, 0.0, n_paths=1, batch_size=1)["pct_called_early"] == 0.0
    assert price_note(0.10, 0.0, n_paths=1, batch_size=1)["call_counts"][12] == 1


def test_credit_spread_lowers_price():
    low = price_note(0.03, 0.152, credit_spread=0.0, n_paths=2000, batch_size=2000)
    high = price_note(0.03, 0.152, credit_spread=0.01, n_paths=2000, batch_size=2000)
    assert high["fair_value"] < low["fair_value"]


def test_same_seed_same_price():
    a = price_note(0.03, 0.152, n_paths=2000, seed=7, batch_size=1000)
    b = price_note(0.03, 0.152, n_paths=2000, seed=7, batch_size=1000)
    assert a["fair_value"] == b["fair_value"]


def test_rediscounting_matches_price_note():
    curve = load_curve()
    batches, t_pay = simulate_cash_flows(curve, BASE_SIGMA, n_paths=10000, seed=42)
    for spread in [BASE_SPREAD, 0.0]:
        expected = price_note(None, BASE_SIGMA, spread, 10000, 42, curve=curve)
        value, se = discounted_value(batches, t_pay, curve, spread)
        assert value == expected["fair_value"]
        assert se == expected["se"]
