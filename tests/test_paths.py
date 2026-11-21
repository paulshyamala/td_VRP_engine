"""Tests for src/paths.py."""
import math

import numpy as np

from paths import simulate_gbm, simulate_gbm_batches


def test_shape_and_first_column():
    paths = simulate_gbm(100.0, 0.03, 0.15, 2, steps_per_year=252, n_paths=50)
    assert paths.shape == (50, 2 * 252 + 1)
    assert np.all(paths[:, 0] == 100.0)


def test_same_seed_same_paths():
    a = simulate_gbm(100.0, 0.03, 0.15, 1, n_paths=20, seed=7)
    b = simulate_gbm(100.0, 0.03, 0.15, 1, n_paths=20, seed=7)
    assert np.array_equal(a, b)


def test_different_seed_different_paths():
    a = simulate_gbm(100.0, 0.03, 0.15, 1, n_paths=20, seed=7)
    b = simulate_gbm(100.0, 0.03, 0.15, 1, n_paths=20, seed=8)
    assert not np.array_equal(a, b)


def test_martingale():
    S0, r, sigma, T = 100.0, 0.03, 0.15, 7
    paths = simulate_gbm(S0, r, sigma, T, n_paths=50000, seed=42)
    final = paths[:, -1]
    mean = final.mean()
    std_error = final.std(ddof=1) / math.sqrt(len(final))
    expected = S0 * math.exp(r * T)
    assert abs(mean - expected) < 3 * std_error


def test_realized_vol_close_to_sigma():
    sigma = 0.15
    paths = simulate_gbm(100.0, 0.03, sigma, 7, n_paths=2000, seed=42)
    log_returns = np.diff(np.log(paths), axis=1)
    realized = log_returns.std(ddof=1) * math.sqrt(252)
    assert abs(realized / sigma - 1) < 0.02


def test_batches_count_shape_and_seeds():
    batches = list(simulate_gbm_batches(100.0, 0.03, 0.15, 1, n_paths=25,
                                        seed=42, batch_size=10))
    sizes = [b.shape[0] for b in batches]
    assert sizes == [10, 10, 5]
    # Batch b is the same as a single run with seed 42 + b.
    assert np.array_equal(batches[1], simulate_gbm(100.0, 0.03, 0.15, 1, n_paths=10, seed=43))
