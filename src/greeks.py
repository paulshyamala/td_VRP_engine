"""Sensitivities (Greeks) of the note by bump-and-reprice.

Common random numbers: the up and the down reprice use the same seed, so
every path sees the same random draws and only the bumped input differs.
The Monte Carlo noise is then almost the same in both prices and cancels in
their difference. The SE of a Greek is taken from the per-path differences,
which is much smaller than combining the SEs of two independent prices.
"""
import math

import numpy as np

from base_case import BASE_SIGMA, BASE_SPREAD
from note import NoteTerms
from pricer import AR0, payoff_matrix, price_note, simulate_obs_batches
from schedule import payment_year_fractions

N_PATHS = 100000
SEED = 42


def mean_and_se(per_path):
    per_path = np.asarray(per_path, dtype=float)
    se = float(per_path.std(ddof=1) / math.sqrt(len(per_path))) if len(per_path) > 1 else 0.0
    return float(per_path.mean()), se


def bump(f_up, f_down, size):
    """Central difference (f_up - f_down) / (2 * size), with its SE.

    f_up and f_down are per-path discounted values from the SAME seed, so
    the difference is taken path by path before averaging.
    """
    return mean_and_se((np.asarray(f_up) - np.asarray(f_down)) / (2 * size))


def second_difference(f_up, f_0, f_down, size):
    """(f_up - 2 f_0 + f_down) / size^2, path by path, with its SE."""
    return mean_and_se((np.asarray(f_up) - 2 * np.asarray(f_0) + np.asarray(f_down)) / size ** 2)


def path_values(curve, sigma=BASE_SIGMA, spread=BASE_SPREAD, seed=SEED, n_paths=N_PATHS,
                ar_start=None):
    result = price_note(None, sigma, spread, n_paths, seed, curve=curve, ar_start=ar_start,
                        return_path_values=True)
    return result["path_values"]


def delta_gamma(curve, base_values, pct, n_paths=N_PATHS):
    """Delta in $ per 1% index move and gamma in $ (of delta per 1%) per 1% move.

    Only where the index starts is bumped; the note's levels stay off 4,031.74.
    """
    up = path_values(curve, ar_start=AR0 * (1 + pct / 100), n_paths=n_paths)
    down = path_values(curve, ar_start=AR0 * (1 - pct / 100), n_paths=n_paths)
    return bump(up, down, pct), second_difference(up, base_values, down, pct)


def vega(curve, vol_points=1.0, seed_up=SEED, seed_down=SEED, n_paths=N_PATHS):
    """$ per vol point. seed_down != seed_up shows the cost of independent numbers."""
    up = path_values(curve, sigma=BASE_SIGMA + vol_points / 100, seed=seed_up, n_paths=n_paths)
    down = path_values(curve, sigma=BASE_SIGMA - vol_points / 100, seed=seed_down, n_paths=n_paths)
    if seed_up == seed_down:
        return bump(up, down, vol_points)
    # Independent numbers: the paths do not match, so the SEs add instead of cancelling.
    value = (up.mean() - down.mean()) / (2 * vol_points)
    se = math.sqrt(up.var(ddof=1) / len(up) + down.var(ddof=1) / len(down)) / (2 * vol_points)
    return float(value), float(se)


def cs01(curve, bp=10.0, n_paths=N_PATHS):
    """$ per 1bp of credit spread (discounting only)."""
    up = path_values(curve, spread=BASE_SPREAD + bp / 10000, n_paths=n_paths)
    down = path_values(curve, spread=BASE_SPREAD - bp / 10000, n_paths=n_paths)
    return bump(up, down, bp)


def rho(curve, bp=10.0, n_paths=N_PATHS):
    """$ per 1bp parallel shift of the risk-free curve (drift and discounting both move)."""
    up = path_values(curve.shifted(bp), n_paths=n_paths)
    down = path_values(curve.shifted(-bp), n_paths=n_paths)
    return bump(up, down, bp)


def pv_weighted_time(curve, sigma=BASE_SIGMA, spread=BASE_SPREAD, seed=SEED, n_paths=N_PATHS,
                     terms=NoteTerms()):
    """Average over paths of sum(t * PV of each cash flow), and of sum(PV).

    The spread only enters through exp(-s t) in the discount factors, so
    dV/ds = -sum(t * PV): the CS01 per bp is this times -0.0001.
    """
    t_pay = payment_year_fractions()
    df = curve.discount_factor(t_pay, spread)
    t_times_pv = []
    pv = []
    for obs, _ in simulate_obs_batches(curve, sigma, n_paths, seed, 10000, terms, AR0):
        flows = payoff_matrix(obs, AR0, terms)["cash_flows"]
        t_times_pv.append(flows @ (df * t_pay))
        pv.append(flows @ df)
    return float(np.concatenate(t_times_pv).mean()), float(np.concatenate(pv).mean())
