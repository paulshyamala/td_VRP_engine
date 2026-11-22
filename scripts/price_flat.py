"""First fair value of the note at issue, with a flat 3% rate.

a) Base case: sigma = 15.2%, credit spread 0bp and 75bp, vs TD's estimate.
b) Volatility check: sigma = 10.5%, 15.2%, 17.8% at 75bp (same seed).
c) Note statistics for the base case (75bp; the spread does not change them).
d) Bar chart of when the note ends.

Run from the repo root:
    python3 scripts/price_flat.py
Saves data/processed/price_flat.csv and figures/note_end_distribution.png.
"""
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from pricer import price_note  # noqa: E402

TABLE_OUT = ROOT / "data" / "processed" / "price_flat.csv"
FIG_OUT = ROOT / "figures" / "note_end_distribution.png"

R = 0.03            # placeholder flat rate
SEED = 42
N_PATHS = 100000
BASE_SIGMA = 0.152
SPREADS = [0.0, 0.0075]
SIGMAS = [0.105, 0.152, 0.178]
VOL_CHECK_SPREAD = 0.0075
TD_ESTIMATE = 96.34    # TD initial estimated value per $100 (pricing supplement p.2)

BLUE = "#2a78d6"
ORANGE = "#eb6834"
AQUA = "#1baf7a"


def run(sigma, spread):
    start = time.perf_counter()
    result = price_note(R, sigma, credit_spread=spread, n_paths=N_PATHS, seed=SEED)
    result["seconds"] = time.perf_counter() - start
    result["sigma"] = sigma
    result["credit_spread_bp"] = round(spread * 10000)
    return result


def table_row(result, case):
    return {
        "case": case,
        "sigma": result["sigma"],
        "credit_spread_bp": result["credit_spread_bp"],
        "fair_value": result["fair_value"],
        "se": result["se"],
        "implied_fee": 100 - result["fair_value"],
        "pct_called_early": result["pct_called_early"],
        "pct_below_barrier": result["pct_below_barrier"],
        "avg_coupons_paid": result["avg_coupons_paid"],
        "expected_life_years": result["expected_life_years"],
        "seconds": result["seconds"],
    }


def plot_end_distribution(result):
    months = list(result["call_counts"].keys())
    n = result["n_paths"]
    called = [100 * result["call_counts"][m] / n for m in months]
    above = 100 * result["n_matured_above"] / n
    below = 100 * result["n_matured_below"] / n

    fig, ax = plt.subplots(figsize=(11, 5))
    ax.bar(months, called, width=0.8, color=BLUE, label="Called early (obs 12-83)")
    ax.bar([85], [above], width=1.6, color=ORANGE, label="Matured, final level >= 75%")
    ax.bar([87], [below], width=1.6, color=AQUA, label="Matured, final level < 75%")
    for x, value in [(85, above), (87, below)]:
        ax.text(x, value, f"{value:.1f}%", ha="center", va="bottom", fontsize=9)
    ax.text(12, called[0], f"{called[0]:.1f}%", ha="center", va="bottom", fontsize=9)
    ax.set_xticks([12, 24, 36, 48, 60, 72, 83, 86])
    ax.set_xticklabels(["12", "24", "36", "48", "60", "72", "83", "84"])
    ax.set_xlabel("Observation the note ends on")
    ax.set_ylabel("Share of paths (%)")
    ax.set_title(f"When the note ends: r = {R:.0%}, sigma = {result['sigma']:.1%}, "
                 f"{n:,} paths")
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color="#e5e4e0", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper center")
    fig.tight_layout()
    FIG_OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_OUT, dpi=150)


def main():
    rows = []

    # a) Base case
    print(f"a) Base case: r = {R:.0%}, sigma = {BASE_SIGMA:.1%}, {N_PATHS:,} paths, seed {SEED}")
    base = {}
    for spread in SPREADS:
        result = run(BASE_SIGMA, spread)
        base[spread] = result
        rows.append(table_row(result, "base"))
        print(f"   spread {result['credit_spread_bp']:>3}bp: fair value {result['fair_value']:.2f} "
              f"+/- {result['se']:.2f}, implied fee {100 - result['fair_value']:.2f}  "
              f"({result['seconds']:.1f}s)")
    print(f"   TD estimated value {TD_ESTIMATE:.2f} (fee {100 - TD_ESTIMATE:.2f})")

    # b) Volatility check (base sigma at 75bp is already done)
    print(f"\nb) Volatility check at {VOL_CHECK_SPREAD * 10000:.0f}bp")
    for sigma in SIGMAS:
        if sigma == BASE_SIGMA:
            result = base[VOL_CHECK_SPREAD]
        else:
            result = run(sigma, VOL_CHECK_SPREAD)
            rows.append(table_row(result, "vol_check"))
        print(f"   sigma {sigma:.1%}: fair value {result['fair_value']:.2f} +/- {result['se']:.2f}, "
              f"called early {result['pct_called_early']:.1%}, "
              f"below 75% {result['pct_below_barrier']:.1%}")

    # c) Note statistics (base case)
    s = base[VOL_CHECK_SPREAD]
    most_common = max(s["call_counts"], key=s["call_counts"].get)
    print("\nc) Note statistics (base case)")
    print(f"   called early:            {s['pct_called_early']:.1%}")
    print(f"   most common call month:  obs {most_common} "
          f"({s['call_counts'][most_common] / s['n_paths']:.1%} of paths)")
    print(f"   called at obs 12:        {s['call_counts'][12] / s['n_paths']:.1%}")
    print(f"   average coupons paid:    {s['avg_coupons_paid']:.1f} "
          f"({s['pct_coupons_paid']:.1%} of coupons scheduled until the note ends)")
    print(f"   below 75% at maturity:   {s['pct_below_barrier']:.1%}")
    print(f"   avg loss given a loss:   {s['avg_loss_given_loss']:.2f} per $100 of principal")
    print(f"   expected life:           {s['expected_life_years']:.2f} years")
    print(f"   paths that hit the AR floor: {s['n_floored']}")

    table = pd.DataFrame(rows)
    TABLE_OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(TABLE_OUT, index=False, float_format="%.4f")
    plot_end_distribution(s)
    print(f"\nsaved {TABLE_OUT.relative_to(ROOT)} and {FIG_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
