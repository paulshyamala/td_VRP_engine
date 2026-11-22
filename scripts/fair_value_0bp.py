"""Add the 0bp credit spread row to data/processed/fair_value_grid.csv.

0bp (discounting at the GoC curve) is the closest to TD's internal funding
rate method. Same settings as scripts/fair_value.py (GoC curve, seed 42,
100,000 paths), so this saves rerunning the whole 9-minute script.

Run from the repo root:
    python3 scripts/fair_value_0bp.py
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from curve import load_curve  # noqa: E402
from pricer import price_note  # noqa: E402

GRID = ROOT / "data" / "processed" / "fair_value_grid.csv"
SIGMAS = [0.105, 0.12, 0.152, 0.178]
N_PATHS = 100000
SEED = 42


def main():
    curve = load_curve()
    rows = []
    for sigma in SIGMAS:
        result = price_note(None, sigma, 0.0, N_PATHS, SEED, curve=curve)
        rows.append({
            "credit_spread_bp": 0,
            "sigma": sigma,
            "fair_value": result["fair_value"],
            "se": result["se"],
            "fee": 100 - result["fair_value"],
            "pct_called_early": result["pct_called_early"],
            "pct_below_barrier": result["pct_below_barrier"],
        })
        print(f"0bp, sigma {sigma:.1%}: fair value {result['fair_value']:.2f} "
              f"+/- {result['se']:.2f}, fee {100 - result['fair_value']:.2f}")

    grid = pd.read_csv(GRID)
    grid = grid[grid["credit_spread_bp"] != 0]          # replace any earlier 0bp rows
    grid = pd.concat([pd.DataFrame(rows), grid], ignore_index=True)
    grid = grid.sort_values(["credit_spread_bp", "sigma"])
    grid.to_csv(GRID, index=False, float_format="%.4f")
    print(f"saved {GRID.relative_to(ROOT)} ({len(grid)} rows)")


if __name__ == "__main__":
    main()
