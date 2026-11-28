"""Rerun the results at the new base case (5-year vol, TD's market spread).

Base case from src/base_case.py. GoC curve for 2026-09-25, seed 42, 100,000
paths. Only the new runs are done here; earlier rows in the CSVs are kept.

1. Fair value at BASE_SIGMA for 0/50/75/100bp and BASE_SPREAD, plus the
   stress cases (15.2%, 17.8%) at BASE_SPREAD -> fair_value_grid.csv
2. Decomposition at the base case -> decomposition.csv (case "base"; the
   earlier 15.2% / 75bp cases are relabelled "earlier_...")
3. Implied sigma for TD's 96.34 at BASE_SPREAD -> implied_sigma.csv
4. Note statistics and the sequential gap to TD -> rebase_summary.csv
5. Fee waterfall for the new base -> figures/fig1_fee_waterfall.png

Run from the repo root:
    python3 scripts/rebase.py
"""
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from base_case import BASE_SIGMA, BASE_SPREAD, STRESS_SIGMAS  # noqa: E402
from curve import load_curve  # noqa: E402
from decompose import decompose  # noqa: E402
from fair_value import (decomposition_rows, plot_waterfall, print_decomposition,  # noqa: E402
                        waterfall_title)
from implied_vol import implied_sigma  # noqa: E402
from pricer import price_note  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
GRID_CSV = PROCESSED / "fair_value_grid.csv"
DECOMP_CSV = PROCESSED / "decomposition.csv"
IMPLIED_CSV = PROCESSED / "implied_sigma.csv"
SUMMARY_OUT = PROCESSED / "rebase_summary.csv"

N_PATHS = 100000
SEED = 42
TD_ESTIMATE = 96.34
BASE_SPREAD_BP = round(BASE_SPREAD * 10000)
SPREADS_BP = sorted(set([0, 50, 75, 100, BASE_SPREAD_BP]))


def grid_row(result, sigma, spread_bp):
    return {
        "credit_spread_bp": spread_bp,
        "sigma": sigma,
        "fair_value": result["fair_value"],
        "se": result["se"],
        "fee": 100 - result["fair_value"],
        "pct_called_early": result["pct_called_early"],
        "pct_below_barrier": result["pct_below_barrier"],
    }


def replace_rows(table, new_rows, keys):
    """Add new_rows to table, dropping any old rows with the same key values."""
    new = pd.DataFrame(new_rows)
    if not table.empty:
        merged = table.merge(new[keys], on=keys, how="left", indicator=True)
        table = table[(merged["_merge"] == "left_only").to_numpy()]
    return pd.concat([table, new], ignore_index=True)


def main():
    start = time.perf_counter()
    curve = load_curve()
    print(f"base case: sigma {BASE_SIGMA:.3%} (ZUT 5y), spread {BASE_SPREAD_BP}bp (TD market); "
          f"seed {SEED}, {N_PATHS:,} paths")

    # 1. Fair values
    rows = []
    results = {}
    runs = [(BASE_SIGMA, bp) for bp in SPREADS_BP] + [(s, BASE_SPREAD_BP) for s in STRESS_SIGMAS]
    print("\n1. Fair value ± SE (fee)")
    for sigma, bp in runs:
        t0 = time.perf_counter()
        result = price_note(None, sigma, bp / 10000, N_PATHS, SEED, curve=curve)
        results[(sigma, bp)] = result
        rows.append(grid_row(result, sigma, bp))
        print(f"   sigma {sigma:.2%}, {bp:>3}bp: {result['fair_value']:.2f} ± {result['se']:.2f} "
              f"(fee {100 - result['fair_value']:.2f})  [{time.perf_counter() - t0:.1f}s]")
    grid = replace_rows(pd.read_csv(GRID_CSV), rows, ["credit_spread_bp", "sigma"])
    grid = grid.sort_values(["credit_spread_bp", "sigma"])
    grid.to_csv(GRID_CSV, index=False, float_format="%.5f")

    # 2. Decomposition
    base = decompose(curve, BASE_SIGMA, BASE_SPREAD, N_PATHS, SEED)
    print_decomposition(base, f"2. Decomposition, base case (sigma {BASE_SIGMA:.2%}, {BASE_SPREAD_BP}bp)")
    decomp = pd.read_csv(DECOMP_CSV)
    decomp["case"] = decomp["case"].replace({"base": "earlier_base_15.2pct_75bp",
                                             "implied_sigma": "earlier_implied_sigma_75bp"})
    decomp = decomp[decomp["case"] != "base"]
    decomp = pd.concat([decomp, pd.DataFrame(decomposition_rows(base, "base", BASE_SIGMA,
                                                                BASE_SPREAD_BP))], ignore_index=True)
    decomp.to_csv(DECOMP_CSV, index=False, float_format="%.6f")

    # 3. Implied sigma at the market spread
    print(f"\n3. Sigma that matches TD's {TD_ESTIMATE:.2f} at {BASE_SPREAD_BP}bp")
    sigma_implied, price_implied, n_evals = implied_sigma(TD_ESTIMATE, curve, BASE_SPREAD,
                                                          N_PATHS, SEED)
    implied = replace_rows(pd.read_csv(IMPLIED_CSV),
                           [{"credit_spread_bp": BASE_SPREAD_BP, "implied_sigma": sigma_implied,
                             "price_at_implied_sigma": price_implied, "evaluations": n_evals,
                             "target": TD_ESTIMATE}], ["credit_spread_bp"])
    implied = implied.sort_values("credit_spread_bp")
    implied.to_csv(IMPLIED_CSV, index=False, float_format="%.6f")

    # 4. Note statistics and the gap to TD
    s = results[(BASE_SIGMA, BASE_SPREAD_BP)]
    stats = {
        "called early": s["pct_called_early"],
        "called at obs 12": s["call_counts"][12] / s["n_paths"],
        "average coupons paid": s["avg_coupons_paid"],
        "coupons paid, % of scheduled": s["pct_coupons_paid"],
        "below 75% at maturity": s["pct_below_barrier"],
        "average loss given a loss ($)": s["avg_loss_given_loss"],
        "expected life (years)": s["expected_life_years"],
    }
    print("\n4. Note statistics (base case)")
    for name, value in stats.items():
        print(f"   {name:<32} {value:.3f}")

    base_value = s["fair_value"]
    at_0bp = results[(BASE_SIGMA, 0)]["fair_value"]
    zero = implied[implied["credit_spread_bp"] == 0].iloc[0]
    gap = TD_ESTIMATE - base_value
    steps = [
        (f"Step 1: spread {BASE_SPREAD_BP}bp -> 0bp at sigma {BASE_SIGMA:.2%}", at_0bp - base_value),
        (f"Step 2: sigma {BASE_SIGMA:.2%} -> {zero['implied_sigma']:.2%} at 0bp",
         zero["price_at_implied_sigma"] - at_0bp),
    ]
    print(f"\n   Gap from the base ({base_value:.2f}) to TD's {TD_ESTIMATE:.2f}: {gap:.2f}")
    for name, dollars in steps:
        print(f"   {name:<44} {dollars:+.2f}  ({dollars / gap:.0%})")

    summary = [{"section": "note_statistics", "item": k, "value": v} for k, v in stats.items()]
    summary += [{"section": "gap", "item": "base value", "value": base_value},
                {"section": "gap", "item": "TD estimated value", "value": TD_ESTIMATE},
                {"section": "gap", "item": "gap", "value": gap}]
    for name, dollars in steps:
        summary.append({"section": "gap", "item": name, "value": dollars})
        summary.append({"section": "gap_share", "item": name, "value": dollars / gap})
    summary.append({"section": "implied_sigma", "item": f"at {BASE_SPREAD_BP}bp", "value": sigma_implied})
    pd.DataFrame(summary).to_csv(SUMMARY_OUT, index=False, float_format="%.6f")

    # 5. Figure 1 for the new base
    plot_waterfall(base, BASE_SIGMA, BASE_SPREAD_BP, waterfall_title(BASE_SIGMA, BASE_SPREAD_BP))

    print(f"\nsaved {GRID_CSV.name}, {DECOMP_CSV.name}, {IMPLIED_CSV.name}, {SUMMARY_OUT.name}, "
          f"figures/fig1_fee_waterfall.png")
    print(f"total runtime {time.perf_counter() - start:.0f}s")


if __name__ == "__main__":
    main()
