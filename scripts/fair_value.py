"""Final fair value on the GoC curve, implied volatility, decomposition and fee waterfall.

a) Fair value grid: credit spreads 0/50/75/100bp x sigma 10.5/12/15.2/17.8%.
b) Implied sigma that matches TD's estimated value ($96.34) at 0/50/75/100bp.
c) Decomposition at the base case and at the implied sigma (base spread).
   The base case (sigma and spread) comes from src/base_case.py.
d) Figure 1: fee waterfall for the base case.
e) Headline fee range.

Everything: GoC zero curve for 2026-09-25, seed 42, 100,000 paths.

Run from the repo root:
    python3 scripts/fair_value.py
Saves data/processed/fair_value_grid.csv, data/processed/decomposition.csv,
data/processed/implied_sigma.csv and figures/fig1_fee_waterfall.png.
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

from base_case import BASE_SIGMA, BASE_SPREAD, STRESS_SIGMAS  # noqa: E402
from curve import load_curve  # noqa: E402
from decompose import decompose  # noqa: E402
from implied_vol import implied_sigma  # noqa: E402
from pricer import price_note  # noqa: E402

GRID_OUT = ROOT / "data" / "processed" / "fair_value_grid.csv"
DECOMP_OUT = ROOT / "data" / "processed" / "decomposition.csv"
IMPLIED_OUT = ROOT / "data" / "processed" / "implied_sigma.csv"
FIG_OUT = ROOT / "figures" / "fig1_fee_waterfall.png"

N_PATHS = 100000
SEED = 42
TD_ESTIMATE = 96.34
BASE_SPREAD_BP = round(BASE_SPREAD * 10000)
GRID_SPREADS_BP = sorted(set([0, 50, 75, 100, BASE_SPREAD_BP]))
HEADLINE_SPREADS_BP = [50, 75, 100]
GRID_SIGMAS = sorted(set([0.105, 0.12, BASE_SIGMA] + STRESS_SIGMAS))
IMPLIED_SPREADS_BP = GRID_SPREADS_BP

# Rows of the decomposition table: (piece, label, sign used in the sum)
DECOMP_ROWS = [
    ("bond", "Bond floor", "+"),
    ("coupons_nocall", "Coupons (no call)", "+"),
    ("put_nocall", "Short put (no call)", "-"),
    ("value_nocall", "= Value without call", ""),
    ("lost_coupons", "  Lost coupons", ""),
    ("early_principal", "  Early principal", ""),
    ("avoided_losses", "  Avoided losses", ""),
    ("autocall", "Autocall (sum of the three)", "+"),
    ("value", "= Fair value", ""),
    ("fee", "Fee (100 - fair value)", ""),
]

BLUE = "#2a78d6"
ORANGE = "#eb6834"
AQUA = "#1baf7a"
GREY = "#52514e"
INK = "#0b0b0b"


def fair_value_grid(curve):
    rows = []
    for bp in GRID_SPREADS_BP:
        for sigma in GRID_SIGMAS:
            result = price_note(None, sigma, bp / 10000, N_PATHS, SEED, curve=curve)
            rows.append({
                "credit_spread_bp": bp,
                "sigma": sigma,
                "fair_value": result["fair_value"],
                "se": result["se"],
                "fee": 100 - result["fair_value"],
                "pct_called_early": result["pct_called_early"],
                "pct_below_barrier": result["pct_below_barrier"],
            })
    return pd.DataFrame(rows)


def print_grid(grid):
    print(f"{'':>8}" + "".join(f"{f'sigma {s:.1%}':>18}" for s in GRID_SIGMAS))
    for bp in GRID_SPREADS_BP:
        line = f"{bp:>5}bp "
        for sigma in GRID_SIGMAS:
            row = grid[(grid["credit_spread_bp"] == bp) & (grid["sigma"] == sigma)].iloc[0]
            line += f"{row['fair_value']:>11.2f} ±{row['se']:.2f} "
        print(line)
    print(f"{'':>8}(fee = 100 - fair value)")


def decomposition_rows(d, case, sigma, spread_bp):
    rows = []
    for piece, label, _ in DECOMP_ROWS:
        mean, se = d[piece]
        rows.append({"case": case, "sigma": sigma, "credit_spread_bp": spread_bp,
                     "piece": piece, "label": label, "value": mean, "se": se,
                     "pct_of_100": mean / 100})
    return rows


def print_decomposition(d, title):
    print(f"\n{title}")
    print(f"  {'piece':<28} {'$':>9} {'SE':>6} {'% of $100':>10}")
    for piece, label, _ in DECOMP_ROWS:
        mean, se = d[piece]
        print(f"  {label:<28} {mean:>9.2f} {se:>6.2f} {mean / 100:>10.1%}")
    print(f"  check: pieces - value = {d['sum_error']:.1e}, "
          f"autocall parts - autocall = {d['autocall_sum_error']:.1e}")


def waterfall_title(sigma, spread_bp):
    return (f"Where the \\$100 goes: 5-year vol {sigma:.1%}, TD market spread {spread_bp}bp "
            f"(GoC curve, {N_PATHS:,} paths)")


def plot_waterfall(d, sigma, spread_bp, title=None):
    bond = d["bond"][0]
    coupons = d["coupons_nocall"][0]
    put = d["put_nocall"][0]
    autocall = d["autocall"][0]
    value = d["value"][0]
    fee = d["fee"][0]

    # (label, bottom, height, color, text)
    bars = []
    level = 0.0
    for label, change in [("Bond floor", bond), ("Coupons", coupons),
                          ("Short put", -put), ("Autocall", autocall)]:
        bottom = min(level, level + change)
        color = BLUE if change >= 0 else ORANGE
        bars.append((label, bottom, abs(change), color, f"{change:+.2f}"))
        level += change
    bars.append(("Fair value", 0.0, value, GREY, f"{value:.2f}"))
    bars.append(("Fee", value, fee, AQUA, f"{fee:.2f}"))

    fig, ax = plt.subplots(figsize=(9, 5.5))
    for i, (label, bottom, height, color, text) in enumerate(bars):
        ax.bar(i, height, bottom=bottom, width=0.6, color=color)
        top = bottom + height
        if TD_ESTIMATE - 4 < top < TD_ESTIMATE + 0.5:
            # The label would sit on the TD line: put it inside the top of the bar.
            ax.text(i, top - 0.8, text, ha="center", va="top", fontsize=10, color="white")
        else:
            ax.text(i, top + 0.6, text, ha="center", va="bottom", fontsize=10, color=INK)
    # Thin connectors between consecutive bars
    tops = [bond, bond + coupons, bond + coupons - put, value, value]
    for i, y in enumerate(tops):
        ax.plot([i + 0.3, i + 0.7], [y, y], color=GREY, linewidth=0.8)
    ax.plot([5 - 0.3, 5 + 0.3], [100, 100], color=GREY, linewidth=0.8)

    ax.axhline(TD_ESTIMATE, color=INK, linestyle="--", linewidth=1)
    ax.text(-0.3, TD_ESTIMATE + 0.8, f"TD {TD_ESTIMATE:.2f}",
            ha="left", va="bottom", fontsize=9, color=INK)
    ax.set_xticks(range(len(bars)))
    ax.set_xticklabels([b[0] for b in bars])
    ax.set_ylabel(r"\$ per \$100 note")
    ax.set_ylim(0, max(bond + coupons, 100) + 10)
    if title is None:
        title = (f"Where the \\$100 goes: GoC curve + {spread_bp}bp, sigma {sigma:.1%}, "
                 f"{N_PATHS:,} paths")
    ax.set_title(title)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color="#e5e4e0", linewidth=0.8)
    ax.set_axisbelow(True)
    fig.tight_layout()
    FIG_OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_OUT, dpi=150)


def main():
    start = time.perf_counter()
    curve = load_curve()
    print(f"curve: {curve.source}, {curve.curve_date}; seed {SEED}, {N_PATHS:,} paths")

    # a) Fair value grid
    print("\na) Fair value ± SE")
    grid = fair_value_grid(curve)
    GRID_OUT.parent.mkdir(parents=True, exist_ok=True)
    grid.to_csv(GRID_OUT, index=False, float_format="%.4f")
    print_grid(grid)

    # b) Implied sigma for TD's estimate
    print(f"\nb) Sigma that matches TD's {TD_ESTIMATE:.2f}")
    implied = {}
    implied_rows = []
    for bp in IMPLIED_SPREADS_BP:
        sigma, price, n_evals = implied_sigma(TD_ESTIMATE, curve, bp / 10000, N_PATHS, SEED)
        implied[bp] = sigma
        implied_rows.append({"credit_spread_bp": bp, "implied_sigma": sigma,
                             "price_at_implied_sigma": price, "evaluations": n_evals,
                             "target": TD_ESTIMATE})
    pd.DataFrame(implied_rows).to_csv(IMPLIED_OUT, index=False, float_format="%.6f")

    # c) Decompositions
    base = decompose(curve, BASE_SIGMA, BASE_SPREAD_BP / 10000, N_PATHS, SEED)
    sigma_implied = implied[BASE_SPREAD_BP]
    at_implied = decompose(curve, sigma_implied, BASE_SPREAD_BP / 10000, N_PATHS, SEED)
    print_decomposition(base, f"c) Decomposition, base case (sigma {BASE_SIGMA:.1%}, {BASE_SPREAD_BP}bp)")
    print_decomposition(at_implied, f"   Decomposition at implied sigma ({sigma_implied:.2%}, {BASE_SPREAD_BP}bp)")
    rows = decomposition_rows(base, "base", BASE_SIGMA, BASE_SPREAD_BP)
    rows += decomposition_rows(at_implied, "implied_sigma", sigma_implied, BASE_SPREAD_BP)
    pd.DataFrame(rows).to_csv(DECOMP_OUT, index=False, float_format="%.6f")

    # d) Figure 1
    plot_waterfall(base, BASE_SIGMA, BASE_SPREAD_BP, waterfall_title(BASE_SIGMA, BASE_SPREAD_BP))

    # e) Headline
    at_base_sigma = grid[(grid["sigma"] == BASE_SIGMA)
                         & grid["credit_spread_bp"].isin(HEADLINE_SPREADS_BP)]
    print(f"\ne) Headline: at sigma {BASE_SIGMA:.1%} the fee is "
          f"{at_base_sigma['fee'].min():.2f} to {at_base_sigma['fee'].max():.2f} per $100 "
          f"across {HEADLINE_SPREADS_BP[0]}-{HEADLINE_SPREADS_BP[-1]}bp; at the implied sigma "
          f"({sigma_implied:.2%}, {BASE_SPREAD_BP}bp) it is {at_implied['fee'][0]:.2f} "
          f"(TD's {100 - TD_ESTIMATE:.2f}, matched by construction).")

    print(f"\nsaved {GRID_OUT.relative_to(ROOT)}, {DECOMP_OUT.relative_to(ROOT)}, "
          f"{FIG_OUT.relative_to(ROOT)}")
    print(f"total runtime {time.perf_counter() - start:.0f}s")


if __name__ == "__main__":
    main()
