"""The GoC zero curve on the pricing date, and a first price on it.

Run from the repo root:
    python3 scripts/show_curve.py
Saves figures/zero_curve.png.
"""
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

from curve import PRICING_DATE, load_curve  # noqa: E402
from pricer import price_note  # noqa: E402

FIG_OUT = ROOT / "figures" / "zero_curve.png"

TENORS = [0.25, 1, 2, 3, 5, 7, 10]
MATURITY_DATE = "2033-10-03"
SPREADS_BP = [0, 50, 75, 100]
SIGMA = 0.152
N_PATHS = 100000
SEED = 42
FLAT_3PCT_75BP = 91.98

BLUE = "#2a78d6"
GREY = "#52514e"


def plot_curve(curve):
    t = np.linspace(0.0, 30.0, 601)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(t, 100 * curve.zero_rate(t), color=BLUE, linewidth=2, label="Zero curve (linear in rate)")
    ax.plot(curve.tenors, 100 * curve.zero_rates, linestyle="none", marker="o", markersize=3,
            color=GREY, label="Input points")
    t_mat = (pd.Timestamp(MATURITY_DATE) - pd.Timestamp(PRICING_DATE)).days / 365
    ax.axvline(t_mat, color=GREY, linestyle="--", linewidth=1)
    ax.text(t_mat, ax.get_ylim()[0], " note maturity", color=GREY, va="bottom", fontsize=9)
    ax.set_xlabel("Years")
    ax.set_ylabel("Zero rate, continuous (%)")
    ax.set_title(f"Government of Canada zero curve, {curve.curve_date}")
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color="#e5e4e0", linewidth=0.8)
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    FIG_OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_OUT, dpi=150)


def main():
    curve = load_curve()
    print(f"source: {curve.source}, curve date {curve.curve_date}")

    print("\nZero rates (continuous)")
    for t in TENORS:
        print(f"  {t:>5}y  {curve.zero_rate(t):.4%}")

    t_mat = (pd.Timestamp(MATURITY_DATE) - pd.Timestamp(PRICING_DATE)).days / 365
    print(f"\nDiscount factor to {MATURITY_DATE} (t = {t_mat:.4f})")
    for bp in SPREADS_BP:
        print(f"  {bp:>4}bp  {float(curve.discount_factor(t_mat, bp / 10000)):.5f}")

    plot_curve(curve)
    print(f"\nsaved {FIG_OUT.relative_to(ROOT)}")

    start = time.perf_counter()
    result = price_note(None, SIGMA, credit_spread=0.0075, n_paths=N_PATHS, seed=SEED, curve=curve)
    seconds = time.perf_counter() - start
    print(f"\nPreview price: sigma {SIGMA:.1%}, {N_PATHS:,} paths, seed {SEED}, GoC curve + 75bp")
    print(f"  fair value {result['fair_value']:.2f} +/- {result['se']:.2f}, "
          f"fee {100 - result['fair_value']:.2f}  ({seconds:.1f}s)")
    print(f"  flat 3% curve + 75bp (scripts/price_flat.py): {FLAT_3PCT_75BP:.2f}")
    print(f"  called early {result['pct_called_early']:.1%}, "
          f"below 75% at maturity {result['pct_below_barrier']:.1%}")


if __name__ == "__main__":
    main()
