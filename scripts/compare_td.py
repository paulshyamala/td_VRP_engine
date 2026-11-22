"""Compare our fee with the estimated values TD discloses on its US notes.

Reads saved results only (no 9-minute rerun):
  data/processed/td_us_estimated_values.csv   (scripts/edgar_td_notes.py)
  data/processed/fair_value_grid.csv          (scripts/fair_value.py + fair_value_0bp.py)
  data/processed/implied_sigma.csv            (scripts/fair_value.py)
One extra 100,000-path run gives the base-case note statistics.

a) Summary of TD's disclosed fees (EDGAR sample).
b) Figure: disclosed fee vs term, with Series 3686F marked twice.
c) Gap from TD's 96.34 to our 92.50: credit spread and volatility effects.
d) Saves data/processed/td_comparison_summary.csv.

Run from the repo root:
    python3 scripts/compare_td.py
Saves figures/td_fee_vs_term.png.
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from base_case import BASE_SIGMA, BASE_SPREAD  # noqa: E402
from curve import load_curve  # noqa: E402
from pricer import price_note  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
EDGAR_CSV = PROCESSED / "td_us_estimated_values.csv"
GRID_CSV = PROCESSED / "fair_value_grid.csv"
IMPLIED_CSV = PROCESSED / "implied_sigma.csv"
SUMMARY_OUT = PROCESSED / "td_comparison_summary.csv"
FIG_OUT = ROOT / "figures" / "td_fee_vs_term.png"

TD_ESTIMATE = 96.34
NOTE_TERM_YEARS = (pd.Timestamp("2033-10-03") - pd.Timestamp("2026-09-25")).days / 365.25
BASE_SPREAD_BP = round(BASE_SPREAD * 10000)
STRESS_SIGMA = 0.152          # full-history vol, shown as a stress case
LONG_TERM_YEARS = 5.0

BLUE = "#2a78d6"
ORANGE = "#eb6834"
AQUA = "#1baf7a"
INK = "#0b0b0b"
GREY = "#52514e"


def stats(values):
    return {"n": len(values), "median": values.median(), "min": values.min(), "max": values.max()}


def edgar_summary(td):
    groups = [
        ("all", td),
        ("index/ETF", td[td["type"] == "index/ETF"]),
        (f"term >= {LONG_TERM_YEARS:g}y", td[td["term_years"] >= LONG_TERM_YEARS - 0.05]),
    ]
    rows = []
    for name, group in groups:
        for measure in ["fee_pct", "fee_pct_per_year"]:
            s = stats(group[measure])
            rows.append({"group": name, "measure": measure, **s})
    return pd.DataFrame(rows)


def grid_value(grid, sigma, spread_bp):
    row = grid[(grid["sigma"] == sigma) & (grid["credit_spread_bp"] == spread_bp)]
    return float(row["fair_value"].iloc[0])


def gap_table(grid, implied):
    base = grid_value(grid, BASE_SIGMA, BASE_SPREAD_BP)
    at_0bp = grid_value(grid, BASE_SIGMA, 0)
    sigma_75 = float(implied.loc[implied["credit_spread_bp"] == BASE_SPREAD_BP, "implied_sigma"].iloc[0])
    price_75 = float(implied.loc[implied["credit_spread_bp"] == BASE_SPREAD_BP,
                                 "price_at_implied_sigma"].iloc[0])
    sigma_0 = float(implied.loc[implied["credit_spread_bp"] == 0, "implied_sigma"].iloc[0])
    price_0 = float(implied.loc[implied["credit_spread_bp"] == 0, "price_at_implied_sigma"].iloc[0])
    gap = TD_ESTIMATE - base

    b = f"{BASE_SPREAD_BP}bp"
    v = f"{BASE_SIGMA:.2%}"
    rows = [
        (f"Base value (sigma {v}, {b})", base, None),
        ("TD estimated value", TD_ESTIMATE, None),
        ("Gap to explain", gap, 1.0),
        (f"Credit spread alone: {b} -> 0bp at sigma {v}", at_0bp - base, (at_0bp - base) / gap),
        (f"Volatility alone: {v} -> {sigma_75:.2%} at {b}", price_75 - base, (price_75 - base) / gap),
        (f"Sequential, step 1: {b} -> 0bp at sigma {v}", at_0bp - base, (at_0bp - base) / gap),
        (f"Sequential, step 2: {v} -> {sigma_0:.2%} at 0bp", price_0 - at_0bp, (price_0 - at_0bp) / gap),
    ]
    return pd.DataFrame(rows, columns=["item", "dollars", "share_of_gap"])


def plot_fee_vs_term(td, our_fee, stress_fee):
    fig, ax = plt.subplots(figsize=(8, 5))
    for kind, color in [("index/ETF", BLUE), ("single stock", ORANGE)]:
        group = td[td["type"] == kind]
        ax.scatter(group["term_years"], group["fee_pct"], s=40, color=color,
                   edgecolor="white", linewidth=0.8, label=f"TD US notes: {kind} ({len(group)})", zorder=3)
    ax.scatter([NOTE_TERM_YEARS], [100 - TD_ESTIMATE], s=90, marker="D", color=AQUA,
               edgecolor="white", linewidth=0.8, zorder=4, label="Series 3686F: TD's estimate")
    ax.scatter([NOTE_TERM_YEARS], [our_fee], s=110, marker="*", color=INK, zorder=4,
               label=f"Series 3686F: this model (5-year vol {BASE_SIGMA:.1%}, {BASE_SPREAD_BP}bp)")
    ax.scatter([NOTE_TERM_YEARS], [stress_fee], s=40, marker="o", facecolor="none",
               edgecolor=INK, linewidth=1, zorder=4,
               label=f"Series 3686F: stress case (vol {STRESS_SIGMA:.1%}, {BASE_SPREAD_BP}bp)")
    ax.annotate(f"{stress_fee:.2f}%", (NOTE_TERM_YEARS, stress_fee), xytext=(-10, 0),
                textcoords="offset points", ha="right", va="center", fontsize=8, color=GREY)
    ax.annotate(f"{100 - TD_ESTIMATE:.2f}%", (NOTE_TERM_YEARS, 100 - TD_ESTIMATE),
                xytext=(-10, 0), textcoords="offset points", ha="right", va="center",
                fontsize=9, color=INK)
    ax.annotate(f"{our_fee:.2f}%", (NOTE_TERM_YEARS, our_fee), xytext=(-10, 0),
                textcoords="offset points", ha="right", va="center", fontsize=9, color=INK)
    ax.set_xlabel("Term (years)")
    ax.set_ylabel("Fee = (issue price - estimated value), % of principal")
    ax.set_title("TD autocallable notes: disclosed fee vs term (SEC 424B2, 2023-2026)")
    ax.set_xlim(0, 8)
    ax.set_ylim(0, max(td["fee_pct"].max(), our_fee, stress_fee) + 1.5)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    ax.grid(color="#e5e4e0", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    fig.tight_layout()
    FIG_OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_OUT, dpi=150)


def note_statistics():
    result = price_note(None, BASE_SIGMA, BASE_SPREAD_BP / 10000, 100000, 42, curve=load_curve())
    return {
        "called early": result["pct_called_early"],
        "called at obs 12": result["call_counts"][12] / result["n_paths"],
        "average coupons paid": result["avg_coupons_paid"],
        "coupons paid, % of scheduled": result["pct_coupons_paid"],
        "below 75% at maturity": result["pct_below_barrier"],
        "average loss given a loss ($)": result["avg_loss_given_loss"],
        "expected life (years)": result["expected_life_years"],
    }


def main():
    td = pd.read_csv(EDGAR_CSV)
    grid = pd.read_csv(GRID_CSV)
    implied = pd.read_csv(IMPLIED_CSV)
    our_fee = 100 - grid_value(grid, BASE_SIGMA, BASE_SPREAD_BP)
    stress_fee = 100 - grid_value(grid, STRESS_SIGMA, BASE_SPREAD_BP)

    # a) EDGAR summary
    summary = edgar_summary(td)
    print(f"a) TD US disclosures: {len(td)} final pricing supplements")
    print(f"   {'group':<14} {'measure':<17} {'n':>3} {'median':>7} {'min':>6} {'max':>6}")
    for _, row in summary.iterrows():
        print(f"   {row['group']:<14} {row['measure']:<17} {row['n']:>3} {row['median']:>7.2f} "
              f"{row['min']:>6.2f} {row['max']:>6.2f}")
    print(f"   Series 3686F: TD {100 - TD_ESTIMATE:.2f}% ({(100 - TD_ESTIMATE) / NOTE_TERM_YEARS:.2f}%/yr), "
          f"this model {our_fee:.2f}% ({our_fee / NOTE_TERM_YEARS:.2f}%/yr) over {NOTE_TERM_YEARS:.2f}y")

    # b) Figure
    plot_fee_vs_term(td, our_fee, stress_fee)

    # c) Gap table
    gap = gap_table(grid, implied)
    print(f"\nc) From the base value {100 - our_fee:.2f} to TD's {TD_ESTIMATE:.2f}")
    for _, row in gap.iterrows():
        share = "" if pd.isna(row["share_of_gap"]) else f"{row['share_of_gap']:>6.0%}"
        print(f"   {row['item']:<52} {row['dollars']:>7.2f} {share}")
    print("   The two 'alone' effects overlap (each on its own covers much of the gap),")
    print("   so the split is approximate; the sequential path adds up to the gap")
    print("   within the $0.01 tolerance of the implied-volatility solver.")

    # Note statistics for the README
    note_stats = note_statistics()
    print(f"\nNote statistics (sigma {BASE_SIGMA:.2%}, GoC curve; the spread does not change them)")
    for name, value in note_stats.items():
        print(f"   {name:<32} {value:.3f}")

    # d) Save
    rows = []
    for _, row in summary.iterrows():
        for key in ["n", "median", "min", "max"]:
            rows.append({"section": "edgar_summary", "item": f"{row['group']} | {row['measure']} | {key}",
                         "value": row[key]})
    for _, row in gap.iterrows():
        rows.append({"section": "gap_dollars", "item": row["item"], "value": row["dollars"]})
        if not pd.isna(row["share_of_gap"]):
            rows.append({"section": "gap_share", "item": row["item"], "value": row["share_of_gap"]})
    for name, value in note_stats.items():
        rows.append({"section": "note_statistics", "item": name, "value": value})
    pd.DataFrame(rows).to_csv(SUMMARY_OUT, index=False, float_format="%.4f")
    print(f"\nsaved {SUMMARY_OUT.relative_to(ROOT)} and {FIG_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
