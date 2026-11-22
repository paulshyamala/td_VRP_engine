"""Risk-neutral geometric Brownian motion paths.

Flat rate r:
    S_{t+dt} = S_t * exp((r - 0.5*sigma^2)*dt + sigma*sqrt(dt)*Z)

Rate curve (curve.Curve): the drift on step i is the risk-free forward rate
between the step's start and end times, with no credit spread:
    log drift_i = ln(DF(t_i) / DF(t_{i+1})) - 0.5*sigma^2*dt

No dividend yield (q = 0): the underlying is a total-return index.
"""
import math

import numpy as np


def simulate_gbm(S0, r, sigma, T_years, steps_per_year=252, n_paths=1000, seed=42,
                 curve=None, times=None):
    """Return an array of shape (n_paths, n_steps + 1). Column 0 is S0.

    If curve is given, r is ignored and the drift comes from the curve.
    times: optional n_steps + 1 year fractions of the grid points for the
    curve (default: 0, dt, 2*dt, ...). The volatility always uses dt.
    """
    n_steps = int(round(T_years * steps_per_year))
    dt = 1.0 / steps_per_year
    rng = np.random.default_rng(seed)

    z = rng.standard_normal((n_paths, n_steps))
    if curve is None:
        drift = (r - 0.5 * sigma ** 2) * dt
    else:
        if times is None:
            times = np.arange(n_steps + 1) * dt
        times = np.asarray(times, dtype=float)
        if len(times) != n_steps + 1:
            raise ValueError(f"times must have {n_steps + 1} entries, got {len(times)}")
        df = curve.discount_factor(times)
        drift = np.log(df[:-1] / df[1:]) - 0.5 * sigma ** 2 * dt
    log_steps = drift + sigma * math.sqrt(dt) * z

    log_paths = np.zeros((n_paths, n_steps + 1))
    log_paths[:, 1:] = np.cumsum(log_steps, axis=1)
    return S0 * np.exp(log_paths)


def simulate_gbm_batches(S0, r, sigma, T_years, steps_per_year=252, n_paths=100000,
                         seed=42, batch_size=10000, curve=None, times=None):
    """Yield the paths in batches of at most batch_size rows.

    Batch b uses seed + b, so every batch is reproducible on its own and
    only one batch is in memory at a time.
    """
    batch = 0
    done = 0
    while done < n_paths:
        size = min(batch_size, n_paths - done)
        yield simulate_gbm(S0, r, sigma, T_years, steps_per_year, size, seed + batch,
                           curve, times)
        done += size
        batch += 1
