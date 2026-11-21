"""How much the 200-point decrement costs: simulated TR index vs AR index.

r = 3% (placeholder flat rate), sigma = 15.2%, 10,000 paths, seed 42,
on the weekday grid from the strike date to the final valuation date.

Run from the repo root:
    python3 scripts/decrement_check.py
Saves figures/tr_vs_ar.png.
"""
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from index import monthly_obs, tr_to_ar  # noqa: E402
from note import NoteTerms, payoff, summarize  # noqa: E402
from paths import simulate_gbm_batches  # noqa: E402
from schedule import business_day_grid, day_counts, valuation_dates  # noqa: E402

OUT = ROOT / "figures" / "tr_vs_ar.png"

AR0 = 4031.74
R = 0.03
SIGMA = 0.152
N_PATHS = 10000
BATCH_SIZE = 2000
SEED = 42
DECREMENT = 200.0
YEARS = [1, 3, 5, 7]

BLUE = "#2a78d6"      # AR
ORANGE = "#eb6834"    # TR
GREY = "#52514e"


def grid_position_on_or_before(grid, date):
    return int(np.searchsorted(grid.values, np.datetime64(date), side="right") - 1)


def note_stats(obs):
    """Run note.payoff on every row of obs (n_paths, 84)."""
    terms = NoteTerms()
    called = 0
    below = 0
    total_cash = 0.0
    for row in obs:
        s = summarize(payoff(list(row), AR0, terms), terms)
        total_cash += s["total"]
        if s["called_early"]:
            called += 1
        elif row[-1] < terms.maturity_barrier * AR0:
            below += 1
    n = len(obs)
    return {"called_early": called / n, "below_75_at_maturity": below / n,
            "avg_total_cash": total_cash / n}


def main():
    grid = business_day_grid()
    counts = day_counts(grid)
    vdates = valuation_dates(grid)
    n_steps = len(grid) - 1
    t_years = counts.sum() / 365.0                 # calendar time for the drift
    steps_per_year = n_steps / t_years             # so simulate_gbm makes exactly n_steps

    # Keep every 5th day for the chart (plus the last), and the year marks.
    plot_cols = list(range(0, len(grid), 5))
    if plot_cols[-1] != len(grid) - 1:
        plot_cols.append(len(grid) - 1)
    strike = grid[0]
    year_cols = [grid_position_on_or_before(grid, strike + pd.DateOffset(years=y)) for y in YEARS]

    tr_plot, ar_plot, tr_obs, ar_obs = [], [], [], []
    tr_years, ar_years = [], []
    n_floored = 0
    for tr in simulate_gbm_batches(AR0, R, SIGMA, t_years, steps_per_year, N_PATHS,
                                   SEED, BATCH_SIZE):
        assert tr.shape[1] == len(grid)
        ar, floored = tr_to_ar(tr, counts, ar0=AR0, decrement=DECREMENT)
        n_floored += floored
        tr_plot.append(tr[:, plot_cols])
        ar_plot.append(ar[:, plot_cols])
        tr_years.append(tr[:, year_cols])
        ar_years.append(ar[:, year_cols])
        tr_obs.append(monthly_obs(tr, grid, vdates))
        ar_obs.append(monthly_obs(ar, grid, vdates))

    tr_plot, ar_plot = np.vstack(tr_plot), np.vstack(ar_plot)
    tr_years, ar_years = np.vstack(tr_years), np.vstack(ar_years)
    tr_obs, ar_obs = np.vstack(tr_obs), np.vstack(ar_obs)

    # --- Yearly gap ---------------------------------------------------------
    print(f"paths: {N_PATHS}, grid days: {len(grid)}, paths that hit the floor: {n_floored}")
    print("\nMean levels (TR starts at 4,031.74)")
    print(f"{'year':>4} {'date':>10} {'mean TR':>9} {'mean AR':>9} {'gap':>7} {'gap/yr':>7}")
    for i, y in enumerate(YEARS):
        col = year_cols[i]
        t = (grid[col] - strike).days / 365.0
        mean_tr = tr_years[:, i].mean()
        mean_ar = ar_years[:, i].mean()
        gap = 1 - mean_ar / mean_tr
        gap_per_year = -math.log(mean_ar / mean_tr) / t    # as a continuous yield
        print(f"{y:>4} {grid[col].date()} {mean_tr:9.2f} {mean_ar:9.2f} {gap:7.2%} {gap_per_year:7.2%}")
    print(f"decrement as % of level: today {DECREMENT / AR0:.2%}, "
          f"after a 25% fall {DECREMENT / (0.75 * AR0):.2%}")

    # --- Note payoff on TR vs AR --------------------------------------------
    print("\nNote payoff (initial level 4,031.74, no discounting)")
    print(f"{'index':>5} {'called early':>13} {'below 75% at mat.':>18} {'avg total cash':>15}")
    for name, obs in [("TR", tr_obs), ("AR", ar_obs)]:
        s = note_stats(obs)
        print(f"{name:>5} {s['called_early']:13.1%} {s['below_75_at_maturity']:18.1%} "
              f"{s['avg_total_cash']:15.2f}")

    # --- Chart ---------------------------------------------------------------
    dates = grid[plot_cols]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.fill_between(dates, np.percentile(ar_plot, 5, axis=0), np.percentile(ar_plot, 95, axis=0),
                    color=BLUE, alpha=0.15, linewidth=0, label="AR, 5th-95th percentile")
    ax.plot(dates, tr_plot.mean(axis=0), color=ORANGE, linewidth=2, label="Mean TR")
    ax.plot(dates, ar_plot.mean(axis=0), color=BLUE, linewidth=2, label="Mean AR")
    for level, text in [(1.05 * AR0, "105% (auto-call)"), (0.75 * AR0, "75% (coupon / barrier)")]:
        ax.axhline(level, color=GREY, linestyle="--", linewidth=1)
        ax.text(dates[0], level, f" {text}", color=GREY, va="bottom", fontsize=9)
    ax.set_ylabel("Index level")
    ax.set_title(f"Simulated TR vs AR index, r = {R:.0%}, sigma = {SIGMA:.1%}, {N_PATHS:,} paths")
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color="#e5e4e0", linewidth=0.8)
    ax.legend(loc="upper left", frameon=False)
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=150)
    print(f"\nsaved {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
