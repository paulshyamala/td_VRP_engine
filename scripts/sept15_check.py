"""Reprice the base case on the GoC zero curve of 2026-09-15.

TD's $96.34 is stated as of its pricing supplement date, Sept 15, 2026,
ten days before the pricing date. This swaps only the rate curve: the
schedule, the opening level (4,031.74), sigma and spread stay as in the
base case, so the difference shows how much the rates alone moved the value.

Run from the repo root:
    python3 scripts/sept15_check.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from base_case import BASE_SIGMA, BASE_SPREAD  # noqa: E402
from curve import load_curve  # noqa: E402
from pricer import price_note  # noqa: E402

N_PATHS = 100000
SEED = 42


def main():
    rows = []
    for date in ["2026-09-25", "2026-09-15"]:
        curve = load_curve(date)
        result = price_note(None, BASE_SIGMA, BASE_SPREAD, N_PATHS, SEED, curve=curve)
        rows.append((date, curve, result))
        print(f"curve {curve.curve_date} ({curve.source}): 2y {curve.zero_rate(2):.3%}, "
              f"7y {curve.zero_rate(7):.3%}; fair value {result['fair_value']:.2f} "
              f"+/- {result['se']:.2f}, fee {100 - result['fair_value']:.2f}")
    change = rows[1][2]["fair_value"] - rows[0][2]["fair_value"]
    print(f"\nSept 15 curve minus Sept 25 curve: {change:+.2f} per $100 "
          f"(sigma {BASE_SIGMA:.2%}, {BASE_SPREAD * 10000:.0f}bp, seed {SEED}, {N_PATHS:,} paths)")


if __name__ == "__main__":
    main()
