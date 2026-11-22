"""Tests for src/validate.py: Black-Scholes formulas and our Monte Carlo engine."""
import math

import pytest

from validate import bs_call, bs_put, mc_put


def test_bs_textbook_case():
    # Hull, Options, Futures and Other Derivatives: S0=42, K=40, r=10%, sigma=20%, T=0.5
    assert bs_put(42, 40, 0.10, 0.20, 0.5) == pytest.approx(0.81, abs=0.005)
    assert bs_call(42, 40, 0.10, 0.20, 0.5) == pytest.approx(4.76, abs=0.005)


@pytest.mark.parametrize("K", [40, 75, 100, 130])
def test_put_call_parity(K):
    S0, r, sigma, T = 100.0, 0.03, 0.152, 7
    left = bs_call(S0, K, r, sigma, T) - bs_put(S0, K, r, sigma, T)
    right = S0 - K * math.exp(-r * T)
    assert abs(left - right) < 1e-10


def test_bs_put_our_case():
    assert bs_put(100, 75, 0.03, 0.152, 7) == pytest.approx(1.606, abs=0.0005)
    assert bs_put(100, 100, 0.03, 0.152, 7) == pytest.approx(6.845, abs=0.0005)


@pytest.mark.parametrize("K", [75, 100])
def test_mc_put_within_3_se(K):
    price, se, n = mc_put(100, K, 0.03, 0.152, 7, n_paths=100000, seed=42)
    assert n == 100000
    assert abs(price - bs_put(100, K, 0.03, 0.152, 7)) < 3 * se
