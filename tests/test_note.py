"""Tests for src/note.py. initial_level = 100, so levels read as percentages."""
import csv
from pathlib import Path

import pytest

from note import NoteTerms, payoff, summarize

I0 = 100.0
N = 84
ROOT = Path(__file__).resolve().parent.parent


def flat(level):
    return [level] * N


def run(path, initial_level=I0):
    return summarize(payoff(path, initial_level))


# --- Main scenarios ---------------------------------------------------------

def test_called_at_month_12():
    s = run(flat(108.0))
    assert s["coupons_paid"] == 12
    assert s["end_obs"] == 12
    assert s["called_early"] is True
    assert s["total"] == pytest.approx(100 + 12 * 0.70)


def test_sideways():
    s = run(flat(90.0))
    assert s["coupons_paid"] == 84
    assert s["end_obs"] == 84
    assert s["called_early"] is False
    assert s["total"] == pytest.approx(100 + 84 * 0.70)


def test_crash():
    path = [100.0] * 24 + [70.0] * 60
    cash_flows = payoff(path, I0)
    s = summarize(cash_flows)
    assert s["coupons_paid"] == 24
    assert s["end_obs"] == 84
    assert cash_flows[-1] == (84, pytest.approx(70.0))
    assert s["total"] == pytest.approx(24 * 0.70 + 70)


def test_dip_then_recover():
    path = [100.0] * 30 + [60.0] * 20 + [90.0] * 34
    cash_flows = payoff(path, I0)
    s = summarize(cash_flows)
    assert s["coupons_paid"] == 64
    assert s["end_obs"] == 84
    assert cash_flows[-1] == (84, pytest.approx(100.70))   # full principal + last coupon
    assert s["total"] == pytest.approx(64 * 0.70 + 100)


# --- Edge cases -------------------------------------------------------------

def test_exactly_75_pays_coupon_and_full_principal():
    cash_flows = payoff(flat(75.0), I0)
    assert cash_flows[0] == (1, pytest.approx(0.70))
    assert cash_flows[-1] == (84, pytest.approx(100.70))
    assert summarize(cash_flows)["coupons_paid"] == 84


def test_exactly_105_at_month_12_calls():
    path = flat(100.0)
    path[11] = 105.0
    s = run(path)
    assert s["end_obs"] == 12
    assert s["called_early"] is True
    assert s["total"] == pytest.approx(100 + 12 * 0.70)


def test_110_at_month_11_does_not_call():
    path = flat(100.0)
    path[10] = 110.0
    cash_flows = payoff(path, I0)
    assert cash_flows[10] == (11, pytest.approx(0.70))
    s = summarize(cash_flows)
    assert s["end_obs"] == 84
    assert s["called_early"] is False


def test_final_level_half_percent_pays_minimum():
    path = flat(100.0)
    path[83] = 0.5
    cash_flows = payoff(path, I0)
    assert cash_flows[-1] == (84, pytest.approx(1.00))
    assert summarize(cash_flows)["coupons_paid"] == 83


def test_final_7499_pays_7499_and_no_coupon():
    path = flat(100.0)
    path[83] = 74.99
    cash_flows = payoff(path, I0)
    assert cash_flows[-1] == (84, pytest.approx(74.99))
    assert summarize(cash_flows)["coupons_paid"] == 83


def test_dip_below_75_before_maturity_only_cancels_that_coupon():
    path = flat(100.0)
    path[40] = 50.0
    cash_flows = payoff(path, I0)
    assert cash_flows[40] == (41, 0.0)
    assert cash_flows[-1] == (84, pytest.approx(100.70))


def test_105_at_maturity_is_maturity_not_early_call():
    path = flat(100.0)
    path[83] = 105.0
    s = run(path)
    assert s["end_obs"] == 84
    assert s["called_early"] is False
    assert s["total"] == pytest.approx(100 + 84 * 0.70)


def test_wrong_path_length_raises():
    with pytest.raises(ValueError):
        payoff([100.0] * 83, I0)


# --- TD's four worked examples (investor summary pp.5-10) --------------------
# TD shows totals for $100,000 (1,000 notes); payoff() is per $100 note.

TD_I0 = 4198.56
TD_TOTALS = {          # name: (total for 1,000 notes, coupons paid, end obs)
    "ex1": (66425.87, 0, 84),
    "ex2": (127300.00, 39, 84),
    "ex3": (108400.00, 12, 12),
    "ex4": (158800.00, 84, 84),
}


def load_td_paths():
    paths = {name: [] for name in TD_TOTALS}
    with open(ROOT / "tests" / "fixtures" / "td_example_paths.csv") as f:
        for row in csv.DictReader(f):
            for name in paths:
                if row[name]:
                    paths[name].append(float(row[name]))
    return paths


@pytest.mark.parametrize("name", sorted(TD_TOTALS))
def test_td_examples(name):
    path = load_td_paths()[name]
    # Example 3 stops at month 12. Pad it with any levels: the note is already called.
    path = path + [TD_I0] * (N - len(path))
    s = summarize(payoff(path, TD_I0))
    total_1000_notes, coupons, end_obs = TD_TOTALS[name]
    assert round(s["total"] * 1000, 2) == pytest.approx(total_1000_notes, abs=0.005)
    assert s["coupons_paid"] == coupons
    assert s["end_obs"] == end_obs


def test_td_level_exactly_on_barrier_pays_coupon():
    # 0.75 * 4198.56 = 3148.92 exactly; "at or above" must pay.
    path = [3500.0] * N
    path[29] = 3148.92
    cash_flows = payoff(path, TD_I0)
    assert cash_flows[29] == (30, pytest.approx(0.70))
