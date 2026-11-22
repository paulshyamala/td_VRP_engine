"""Tests for src/decompose.py, src/implied_vol.py and the allow_call switch."""
import numpy as np
import pytest

from curve import Curve, load_curve
from decompose import decompose
from implied_vol import implied_sigma
from index import monthly_obs, tr_to_ar
from note import NoteTerms, payoff
from pricer import AR0, payoff_matrix, price_note
from schedule import business_day_grid, day_counts, payment_year_fractions, valuation_dates

N_SMALL = 5000


@pytest.fixture(scope="module")
def curve():
    return load_curve()


@pytest.fixture(scope="module")
def base(curve):
    return decompose(curve, 0.152, 0.0075, n_paths=N_SMALL)


def test_pieces_sum_to_value(base):
    def mean(name):
        return base[name][0]
    total = mean("bond") + mean("coupons_nocall") - mean("put_nocall") + mean("autocall")
    assert abs(total - mean("value")) < 1e-9
    parts = mean("lost_coupons") + mean("early_principal") + mean("avoided_losses")
    assert abs(parts - mean("autocall")) < 1e-9
    assert base["sum_error"] < 1e-9
    assert base["autocall_sum_error"] < 1e-9
    assert mean("fee") == pytest.approx(100 - mean("value"), abs=1e-12)


def test_signs(base):
    assert base["lost_coupons"][0] <= 0
    assert base["early_principal"][0] >= 0
    assert base["avoided_losses"][0] >= 0
    assert base["put_nocall"][0] >= 0


def test_value_matches_price_note(curve, base):
    price = price_note(None, 0.152, 0.0075, n_paths=N_SMALL, curve=curve)
    assert base["value"][0] == pytest.approx(price["fair_value"], abs=1e-9)


def test_value_nocall_matches_price_note_without_call(curve, base):
    price = price_note(None, 0.152, 0.0075, n_paths=N_SMALL, curve=curve, allow_call=False)
    assert base["value_nocall"][0] == pytest.approx(price["fair_value"], abs=1e-9)


def test_allow_call_false_runs_to_maturity():
    obs = np.full((3, 84), 120.0)           # above 105% every month
    result = payoff_matrix(obs, 100.0, allow_call=False)
    assert np.all(result["end_obs"] == 84)
    assert not result["called_early"].any()
    assert np.all(result["coupons_paid"] == 84)
    cash_flows = payoff([120.0] * 84, 100.0, allow_call=False)
    assert len(cash_flows) == 84
    assert np.allclose(result["cash_flows"][0], [amount for _, amount in cash_flows])


def hand_decomposition(curve, credit_spread):
    """All pieces from the single sigma = 0 path, using note.payoff."""
    grid = business_day_grid()
    counts = day_counts(grid)
    grid_times = np.asarray((grid - grid[0]).days, dtype=float) / 365.0
    tr = AR0 / curve.discount_factor(grid_times)           # sigma = 0: TR grows at the forwards
    ar, _ = tr_to_ar(tr.reshape(1, -1), counts, ar0=AR0)
    obs = list(monthly_obs(ar, grid, valuation_dates(grid))[0])
    df = curve.discount_factor(payment_year_fractions(), credit_spread)
    terms = NoteTerms()
    coupon = terms.principal * terms.coupon_rate

    coupons_nocall = 0.0
    for m in range(1, 85):
        if obs[m - 1] >= 0.75 * AR0:
            coupons_nocall += coupon * df[m - 1]
    last_nocall = payoff(obs, AR0, allow_call=False)[-1][1]
    redemption_nocall = last_nocall - (coupon if obs[83] >= 0.75 * AR0 else 0.0)
    put_nocall = (100 - redemption_nocall) * df[83]

    flows = payoff(obs, AR0)
    end_obs = flows[-1][0]
    value = sum(amount * df[m - 1] for m, amount in flows)
    coupons_call = sum(coupon * df[m - 1] for m in range(1, end_obs + 1) if obs[m - 1] >= 0.75 * AR0)
    called = end_obs < 84
    return {
        "bond": 100 * df[83],
        "coupons_nocall": coupons_nocall,
        "put_nocall": put_nocall,
        "value": value,
        "lost_coupons": coupons_call - coupons_nocall,
        "early_principal": 100 * (df[end_obs - 1] - df[83]) if called else 0.0,
        "avoided_losses": put_nocall if called else 0.0,
        "called": called,
    }


@pytest.mark.parametrize("which", ["goc", "flat_10pct"])   # GoC: runs to maturity; 10%: called
def test_sigma_zero_matches_hand_calculation(curve, which):
    c = curve if which == "goc" else Curve.flat(0.10)
    hand = hand_decomposition(c, 0.0075)
    assert hand["called"] == (which == "flat_10pct")
    d = decompose(c, 0.0, 0.0075, n_paths=2, batch_size=2)
    for name in ["bond", "coupons_nocall", "put_nocall", "value",
                 "lost_coupons", "early_principal", "avoided_losses"]:
        assert d[name][0] == pytest.approx(hand[name], abs=1e-9), name


def test_implied_sigma_round_trip(curve):
    target = price_note(None, 0.14, 0.0075, n_paths=N_SMALL, curve=curve)["fair_value"]
    sigma, price, _ = implied_sigma(target, curve, 0.0075, n_paths=N_SMALL, verbose=False)
    assert sigma == pytest.approx(0.14, abs=0.001)
    assert price == pytest.approx(target, abs=0.01)
