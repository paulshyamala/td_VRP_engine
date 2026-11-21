"""Turn total-return (TR) index paths into the AR index the note pays on.

Follows rules.md section 4 (Solactive guideline section 4.1):

    AR[t+1] = AR[t] * TR[t+1] / TR[t] - decrement * d_t / 360

d_t is the number of calendar days from one index day to the next
(1 on a normal weekday, 3 on a Monday). The guideline (section 4.2) rounds
the index level to 2 decimals; round_daily=True does that after each step.

The same function is used for the historical proxy in proxy.py, so the
simulated index and the proxy follow exactly the same rule.
"""
import numpy as np

AR_FLOOR = 0.01   # Solactive stops the index at zero; keep levels positive


def tr_to_ar(tr_paths, day_counts, ar0=4031.74, decrement=200.0, round_daily=True):
    """Return (ar_paths, n_paths_floored).

    tr_paths: array of shape (n_paths, n_days + 1); only ratios TR[t+1]/TR[t] matter.
    day_counts: n_days calendar-day counts, one per step.
    ar_paths has the same shape as tr_paths, with ar0 in column 0.
    n_paths_floored: how many paths fell to AR_FLOOR at some point.
    """
    tr_paths = np.asarray(tr_paths, dtype=float)
    if tr_paths.ndim == 1:
        tr_paths = tr_paths.reshape(1, -1)
    day_counts = np.asarray(day_counts, dtype=float)
    n_paths, n_cols = tr_paths.shape
    if len(day_counts) != n_cols - 1:
        raise ValueError(f"need {n_cols - 1} day counts, got {len(day_counts)}")

    ar = np.zeros((n_paths, n_cols))
    ar[:, 0] = ar0
    hit_floor = np.zeros(n_paths, dtype=bool)

    for t in range(n_cols - 1):
        growth = tr_paths[:, t + 1] / tr_paths[:, t]
        level = ar[:, t] * growth - decrement * day_counts[t] / 360.0
        if round_daily:
            level = np.round(level, 2)
        below = level < AR_FLOOR
        hit_floor = hit_floor | below
        level[below] = AR_FLOOR
        ar[:, t + 1] = level

    return ar, int(hit_floor.sum())


def monthly_obs(ar_paths, grid_dates, valuation_dates):
    """AR levels on the valuation dates: an array of shape (n_paths, len(valuation_dates)).

    Each valuation date must be on the grid (schedule.py maps them there).
    """
    position = {}
    for i, d in enumerate(grid_dates):
        position[d] = i

    columns = []
    for d in valuation_dates:
        if d not in position:
            raise ValueError(f"valuation date {d} is not on the grid")
        columns.append(position[d])
    return np.asarray(ar_paths)[:, columns]
