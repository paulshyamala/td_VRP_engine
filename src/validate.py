"""Check the Monte Carlo engine (paths.py) against Black-Scholes on a European put.

A European put has an exact price under GBM, so it shows whether our
simulated paths have the right risk-neutral distribution.
"""
import math

import numpy as np
from scipy.stats import norm

from paths import simulate_gbm_batches


def bs_d1_d2(S0, K, r, sigma, T):
    d1 = (math.log(S0 / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    return d1, d2


def bs_put(S0, K, r, sigma, T):
    """Black-Scholes price of a European put (no dividends)."""
    d1, d2 = bs_d1_d2(S0, K, r, sigma, T)
    return K * math.exp(-r * T) * norm.cdf(-d2) - S0 * norm.cdf(-d1)


def bs_call(S0, K, r, sigma, T):
    """Black-Scholes price of a European call (no dividends). Used for the parity test."""
    d1, d2 = bs_d1_d2(S0, K, r, sigma, T)
    return S0 * norm.cdf(d1) - K * math.exp(-r * T) * norm.cdf(d2)


def mc_put(S0, K, r, sigma, T, n_paths, seed, steps_per_year=252, batch_size=10000):
    """Monte Carlo price of a European put using paths.simulate_gbm_batches.

    Returns (price, standard_error, n_paths). Only each path's last value is kept.
    """
    discount = math.exp(-r * T)
    discounted_payoffs = []
    for batch in simulate_gbm_batches(S0, r, sigma, T, steps_per_year, n_paths, seed, batch_size):
        final = batch[:, -1]
        discounted_payoffs.append(discount * np.maximum(K - final, 0.0))
    discounted_payoffs = np.concatenate(discounted_payoffs)

    n = len(discounted_payoffs)
    price = float(discounted_payoffs.mean())
    standard_error = float(discounted_payoffs.std(ddof=1) / math.sqrt(n))
    return price, standard_error, n
