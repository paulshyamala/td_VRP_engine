"""Greeks of the note at the base case, by bump-and-reprice with common random numbers.

Base case from src/base_case.py, GoC curve for 2026-09-25, 100,000 paths, seed 42.

Run from the repo root:
    python3 scripts/greeks.py
Saves data/processed/greeks.csv.
"""
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from base_case import BASE_SIGMA, BASE_SPREAD  # noqa: E402
from curve import load_curve  # noqa: E402
from greeks import (N_PATHS, SEED, cs01, delta_gamma, mean_and_se, path_values,  # noqa: E402
                    pv_weighted_time, rho, vega)

OUT = ROOT / "data" / "processed" / "greeks.csv"
DELTA_BUMPS_PCT = [0.5, 1.0, 2.0]


def main():
    start = time.perf_counter()
    curve = load_curve()
    print(f"base case: sigma {BASE_SIGMA:.2%}, spread {BASE_SPREAD * 10000:.0f}bp, "
          f"{curve.source} {curve.curve_date}, {N_PATHS:,} paths, seed {SEED}")

    base_values = path_values(curve)
    base, base_se = mean_and_se(base_values)
    print(f"base fair value {base:.2f} +/- {base_se:.2f}\n")

    rows = []

    def add(greek, size, value_se, units):
        value, se = value_se
        rows.append({"greek": greek, "bump": size, "value": value, "se": se, "units": units})
        print(f"{greek:<22} {size:<16} {value:>9.4f} ± {se:.4f}  {units}")

    for pct in DELTA_BUMPS_PCT:
        delta, gamma = delta_gamma(curve, base_values, pct)
        add("delta", f"±{pct:g}% index", delta, "$ per 1% index move")
        if pct == 1.0:
            gamma_1pct = gamma
    add("gamma", "±1% index", gamma_1pct, "$ change in delta (per 1%) per 1% move")
    add("vega", "±1 vol point", vega(curve), "$ per vol point")
    add("vega (seeds 42 / 43)", "±1 vol point", vega(curve, seed_down=SEED + 1),
        "$ per vol point, independent numbers")
    cs01_bump = cs01(curve)
    add("cs01", "±10bp spread", cs01_bump, "$ per 1bp credit spread")
    add("rho", "±10bp curve", rho(curve), "$ per 1bp parallel curve shift")

    t_pv, pv = pv_weighted_time(curve)
    formula = -t_pv * 0.0001
    duration = t_pv / pv
    rows.append({"greek": "cs01 (formula)", "bump": "-sum(t*PV) x 1bp", "value": formula,
                 "se": float("nan"), "units": "$ per 1bp credit spread"})
    print(f"\nCS01 check: bump {cs01_bump[0]:.4f} vs formula -V x D x 0.0001 = "
          f"-{pv:.2f} x {duration:.3f}y x 0.0001 = {formula:.4f}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT, index=False, float_format="%.6f")
    print(f"\nsaved {OUT.relative_to(ROOT)}; total runtime {time.perf_counter() - start:.0f}s")


if __name__ == "__main__":
    main()
