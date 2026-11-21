"""Risk-neutral geometric Brownian motion paths.

S_{t+dt} = S_t * exp((r - 0.5*sigma^2)*dt + sigma*sqrt(dt)*Z)

No dividend yield (q = 0): the underlying is a total-return index.
"""
import math

import numpy as np


def simulate_gbm(S0, r, sigma, T_years, steps_per_year=252, n_paths=1000, seed=42):
    """Return an array of shape (n_paths, n_steps + 1). Column 0 is S0."""
    n_steps = int(round(T_years * steps_per_year))
    dt = 1.0 / steps_per_year
    rng = np.random.default_rng(seed)

    z = rng.standard_normal((n_paths, n_steps))
    log_steps = (r - 0.5 * sigma ** 2) * dt + sigma * math.sqrt(dt) * z

    log_paths = np.zeros((n_paths, n_steps + 1))
    log_paths[:, 1:] = np.cumsum(log_steps, axis=1)
    return S0 * np.exp(log_paths)


def simulate_gbm_batches(S0, r, sigma, T_years, steps_per_year=252, n_paths=100000,
                         seed=42, batch_size=10000):
    """Yield the paths in batches of at most batch_size rows.

    Batch b uses seed + b, so every batch is reproducible on its own and
    only one batch is in memory at a time.
    """
    batch = 0
    done = 0
    while done < n_paths:
        size = min(batch_size, n_paths - done)
        yield simulate_gbm(S0, r, sigma, T_years, steps_per_year, size, seed + batch)
        done += size
        batch += 1
