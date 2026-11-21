"""Plot 20 simulated GBM paths with the 105% call and 75% barrier lines.

sigma is the 5-year ZUT.TO vol from data/processed/vol_estimates.csv
(run src/vol.py first). r = 3% is a placeholder flat rate.

Run from the repo root:
    python3 scripts/plot_sample_paths.py
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from paths import simulate_gbm  # noqa: E402

VOL_FILE = ROOT / "data" / "processed" / "vol_estimates.csv"
OUT = ROOT / "figures" / "sample_paths.png"

S0 = 100.0
R = 0.03          # placeholder flat rate
T_YEARS = 7
N_PATHS = 20
CALL_LINE = 105.0
BARRIER_LINE = 75.0


def zut_5y_vol():
    table = pd.read_csv(VOL_FILE)
    return float(table.loc[table["ticker"] == "ZUT.TO", "vol_5y"].iloc[0])


def main():
    sigma = zut_5y_vol()
    paths = simulate_gbm(S0, R, sigma, T_YEARS, n_paths=N_PATHS, seed=42)
    years = np.arange(paths.shape[1]) / 252

    fig, ax = plt.subplots(figsize=(9, 5))
    for row in paths:
        ax.plot(years, row, linewidth=0.8, alpha=0.8)
    ax.axhline(CALL_LINE, color="black", linestyle="--", linewidth=1, label="105 (auto-call)")
    ax.axhline(BARRIER_LINE, color="red", linestyle="--", linewidth=1, label="75 (coupon / barrier)")
    ax.set_xlabel("Years")
    ax.set_ylabel("Level (start = 100)")
    ax.set_title(f"{N_PATHS} GBM paths, r = {R:.0%}, sigma = {sigma:.1%} (ZUT 5y)")
    ax.legend(loc="upper left")
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=150)

    final = paths[:, -1]
    print(f"sigma = {sigma:.4f}")
    print(f"end below {BARRIER_LINE:.0f}: {int(np.sum(final < BARRIER_LINE))} of {N_PATHS}")
    print(f"end above {CALL_LINE:.0f}: {int(np.sum(final > CALL_LINE))} of {N_PATHS}")
    print(f"saved {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
