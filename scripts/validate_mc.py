"""Validate the Monte Carlo engine against Black-Scholes on a European put.

a) Main comparison: 100,000 daily-step paths (the real engine setup), K = 75 and 100.
b) Convergence: RMS error vs number of paths, 10 seeds per N (Figure 2).
c) Saves the comparison table to data/processed/bs_validation.csv.

Run from the repo root:
    python3 scripts/validate_mc.py
"""
import math
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from validate import bs_put, mc_put  # noqa: E402

TABLE_OUT = ROOT / "data" / "processed" / "bs_validation.csv"
FIG_OUT = ROOT / "figures" / "fig2_convergence.png"

S0 = 100.0
R = 0.03
SIGMA = 0.152
T = 7
STRIKES = [75, 100]
N_MAIN = 100000
SEED = 42

N_LIST = [1000, 2000, 5000, 10000, 20000, 50000, 100000, 200000]
N_SEEDS = 10
# Batch b of a run uses seed + b, so seeds 1, 2, 3, ... would share batches
# between runs. Spacing the seeds 1,000 apart keeps every run independent.
SEED_SPACING = 1000

BLUE = "#2a78d6"
GREY = "#52514e"


def main_comparison():
    rows = []
    for K in STRIKES:
        start = time.perf_counter()
        price, se, n = mc_put(S0, K, R, SIGMA, T, N_MAIN, SEED, steps_per_year=252)
        seconds = time.perf_counter() - start
        exact = bs_put(S0, K, R, SIGMA, T)
        rows.append({
            "strike": K,
            "bs_price": exact,
            "mc_price": price,
            "se": se,
            "gap_in_se": (price - exact) / se,
            "gap_dollars": price - exact,
            "n_paths": n,
            "steps_per_year": 252,
            "seconds": seconds,
        })
    return pd.DataFrame(rows)


def convergence(K=75):
    # For a European payoff GBM is exact at any step size, so annual steps
    # give the same distribution of S_T as daily steps, only much faster.
    exact = bs_put(S0, K, R, SIGMA, T)
    rows = []
    for n in N_LIST:
        errors = []
        ses = []
        for i in range(N_SEEDS):
            price, se, _ = mc_put(S0, K, R, SIGMA, T, n, seed=(i + 1) * SEED_SPACING,
                                  steps_per_year=1)
            errors.append(price - exact)
            ses.append(se)
        errors = np.array(errors)
        rows.append({
            "n_paths": n,
            "rms_error": float(math.sqrt(np.mean(errors ** 2))),
            "avg_se": float(np.mean(ses)),
        })
    return pd.DataFrame(rows)


def plot_convergence(table):
    n = table["n_paths"].to_numpy(dtype=float)
    rms = table["rms_error"].to_numpy()
    reference = rms[0] * np.sqrt(n[0] / n)    # 1/sqrt(N), anchored at the first point

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.loglog(n, rms, color=BLUE, linewidth=2, marker="o", markersize=6,
              label=f"RMS error over {N_SEEDS} seeds")
    ax.loglog(n, reference, color=GREY, linestyle="--", linewidth=1.5,
              label="Reference: proportional to 1/sqrt(N)")
    ax.set_xlabel("Number of paths N")
    ax.set_ylabel("RMS error vs Black-Scholes ($)")
    ax.set_title(f"Monte Carlo convergence, European put K = 75, T = {T}y, sigma = {SIGMA:.1%}")
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    ax.grid(which="major", color="#e5e4e0", linewidth=0.8)
    ax.legend(frameon=False)
    fig.tight_layout()
    FIG_OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_OUT, dpi=150)


def main():
    table = main_comparison()
    TABLE_OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(TABLE_OUT, index=False, float_format="%.6f")
    print(f"Main comparison: {N_MAIN:,} paths, daily steps, seed {SEED}")
    print(f"{'K':>4} {'BS':>8} {'MC':>8} {'SE':>7} {'gap/SE':>7} {'gap $':>8} {'secs':>6}")
    for _, row in table.iterrows():
        print(f"{row['strike']:>4.0f} {row['bs_price']:8.4f} {row['mc_price']:8.4f} "
              f"{row['se']:7.4f} {row['gap_in_se']:7.2f} {row['gap_dollars']:8.4f} "
              f"{row['seconds']:6.1f}")
    print(f"saved {TABLE_OUT.relative_to(ROOT)}")

    conv = convergence()
    slope = np.polyfit(np.log(conv["n_paths"]), np.log(conv["rms_error"]), 1)[0]
    print(f"\nConvergence, K = 75, {N_SEEDS} seeds per N, annual steps")
    print(f"{'N':>7} {'RMS error':>10} {'avg SE':>8}")
    for _, row in conv.iterrows():
        print(f"{row['n_paths']:>7.0f} {row['rms_error']:10.4f} {row['avg_se']:8.4f}")
    print(f"fitted slope of log(RMS) vs log(N): {slope:.3f}")
    plot_convergence(conv)
    print(f"saved {FIG_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
