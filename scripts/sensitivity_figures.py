"""Figure 3 (fair value heatmap, volatility x credit spread) and Figure 4 (decrement drag).

Base case from src/base_case.py, GoC curve for 2026-09-25, 100,000 paths and
seed 42 for every run. Common random numbers keep the heatmap smooth: every
cell sees the same random draws, so neighbouring cells differ only by the input.

The credit spread only affects discounting, so each sigma is simulated once
and its cash flows are re-discounted at every spread.

Run from the repo root:
    python3 scripts/sensitivity_figures.py
Saves data/processed/heatmap_grid.csv, data/processed/fv_vs_start.csv,
figures/fig3_fv_heatmap.png and figures/fig4_decrement_drag.png.
"""
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from base_case import BASE_SIGMA, BASE_SPREAD, STRESS_SIGMAS  # noqa: E402
from curve import load_curve  # noqa: E402
from pricer import AR0, discounted_value, price_note, simulate_cash_flows  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
GRID_OUT = PROCESSED / "heatmap_grid.csv"
START_OUT = PROCESSED / "fv_vs_start.csv"
HEATMAP_OUT = ROOT / "figures" / "fig3_fv_heatmap.png"
DRAG_OUT = ROOT / "figures" / "fig4_decrement_drag.png"

N_PATHS = 100000
SEED = 42
TD_ESTIMATE = 96.34
DIVIDEND_YIELD = 3.57        # target index trailing yield, % (TD investor summary)
DECREMENT = 200.0
BASE_SPREAD_BP = round(BASE_SPREAD * 10000)

# 10% to 18% in 1-point steps, plus the base and the stress cases as exact rows
SIGMAS = sorted(set([s / 100 for s in range(10, 19)] + [BASE_SIGMA] + STRESS_SIGMAS))
SPREADS_BP = sorted(set([0, 25, 50, BASE_SPREAD_BP, 100, 125]))
START_PCTS = list(range(70, 111, 5))

BLUE = "#2a78d6"
ORANGE = "#eb6834"
GREY = "#52514e"
INK = "#0b0b0b"


# --- a) Heatmap grid -------------------------------------------------------------

def heatmap_grid(curve):
    rows = []
    for sigma in SIGMAS:
        batches, t_pay = simulate_cash_flows(curve, sigma, N_PATHS, SEED)
        for bp in SPREADS_BP:
            value, se = discounted_value(batches, t_pay, curve, bp / 10000)
            rows.append({"sigma": sigma, "spread_bp": bp, "fair_value": value, "se": se,
                         "fee": 100 - value})
    return pd.DataFrame(rows)


def contour_points(table):
    """For each spread: the sigma where fair value crosses TD's 96.34.

    Fair value falls as sigma rises, so the crossing is found by linear
    interpolation between the two neighbouring rows. Returns a list of
    (column index, fractional row index, sigma at the crossing).
    """
    points = []
    for j, bp in enumerate(SPREADS_BP):
        values = [table[(table["sigma"] == s) & (table["spread_bp"] == bp)]["fair_value"].iloc[0]
                  for s in SIGMAS]
        for i in range(len(SIGMAS) - 1):
            if values[i] >= TD_ESTIMATE > values[i + 1]:
                frac = (values[i] - TD_ESTIMATE) / (values[i] - values[i + 1])
                sigma = SIGMAS[i] + frac * (SIGMAS[i + 1] - SIGMAS[i])
                points.append((j, i + frac, sigma))
                break
    return points


# --- b) Figure 3 -------------------------------------------------------------------

def plot_heatmap(table, points):
    values = np.array([[table[(table["sigma"] == s) & (table["spread_bp"] == bp)]["fair_value"].iloc[0]
                        for bp in SPREADS_BP] for s in SIGMAS])
    fig, ax = plt.subplots(figsize=(9, 8))
    image = ax.imshow(values, cmap="cividis", origin="lower", aspect="auto")
    middle = (values.min() + values.max()) / 2
    for i in range(len(SIGMAS)):
        for j in range(len(SPREADS_BP)):
            color = "white" if values[i, j] < middle else INK
            ax.text(j, i, f"{values[i, j]:.2f}", ha="center", va="center", fontsize=9, color=color,
                    zorder=6)

    # Borders on the cells themselves: thick for the base case, thin for the stress cases.
    base_col = SPREADS_BP.index(BASE_SPREAD_BP)
    base_row = SIGMAS.index(BASE_SIGMA)
    ax.add_patch(Rectangle((base_col - 0.5, base_row - 0.5), 1, 1, fill=False, edgecolor=ORANGE,
                           linewidth=3.5, zorder=5,
                           label=f"Base case ({BASE_SIGMA:.2%}, {BASE_SPREAD_BP}bp)"))
    for k, sigma in enumerate(STRESS_SIGMAS):
        label = None
        if k == 0:
            label = ("Stress cases (" + ", ".join(f"{s:.1%}" for s in STRESS_SIGMAS)
                     + f", {BASE_SPREAD_BP}bp)")
        ax.add_patch(Rectangle((base_col - 0.5, SIGMAS.index(sigma) - 0.5), 1, 1, fill=False,
                               edgecolor=ORANGE, linewidth=1.5, zorder=5, label=label))

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    ax.plot(xs, ys, color="white", linestyle="--", linewidth=2, zorder=4)
    ax.plot(xs, ys, color=INK, linestyle="--", linewidth=1, zorder=4,
            label=f"Fair value = {TD_ESTIMATE:.2f} (TD's estimated value)")
    # Label the line between two columns, where there are no cell values.
    label_x = (xs[2] + xs[3]) / 2
    label_y = (ys[2] + ys[3]) / 2
    ax.text(label_x, label_y, f"{TD_ESTIMATE:.2f}", ha="center", va="center", fontsize=9,
            color=INK, fontweight="bold", zorder=7,
            bbox={"boxstyle": "round,pad=0.2", "facecolor": "white", "edgecolor": "none"})

    ax.set_xticks(range(len(SPREADS_BP)))
    ax.set_xticklabels([f"{bp}\n(market)" if bp == BASE_SPREAD_BP else str(bp) for bp in SPREADS_BP])
    ax.set_yticks(range(len(SIGMAS)))
    ax.set_yticklabels([f"{s:.2%}" if s in [BASE_SIGMA] + STRESS_SIGMAS else f"{s:.0%}"
                        for s in SIGMAS])
    ax.set_xlabel("Credit spread over the GoC curve (bp)")
    ax.set_ylabel("Volatility")
    ax.set_title(f"Fair value per \\$100 by volatility and credit spread\n"
                 f"base case: 5-year vol {BASE_SIGMA:.2%}, TD market spread {BASE_SPREAD_BP}bp "
                 f"(GoC curve, {N_PATHS:,} paths)")
    colorbar = fig.colorbar(image, ax=ax)
    colorbar.set_label("Fair value (\\$ per \\$100)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=1, frameon=False, fontsize=9)
    fig.text(0.5, 0.01, "Rows are not evenly spaced: 14.18%, 15.2% and 17.8% are the base and "
             "stress cases.", ha="center", va="bottom", fontsize=9, color=GREY)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    HEATMAP_OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(HEATMAP_OUT, dpi=150)


# --- c) Figure 4 -------------------------------------------------------------------

def drag_pct(drawdown):
    """Annual decrement as % of the AR level after a drawdown from the initial level."""
    return 100 * DECREMENT / (AR0 * (1 - drawdown))


def fair_value_vs_start(curve):
    rows = []
    for pct in START_PCTS:
        result = price_note(None, BASE_SIGMA, BASE_SPREAD, N_PATHS, SEED, curve=curve,
                            ar_start=AR0 * pct / 100)
        rows.append({"ar_start_pct": pct, "ar_start": AR0 * pct / 100,
                     "fair_value": result["fair_value"], "se": result["se"]})
    table = pd.DataFrame(rows)
    # Slope between neighbouring points, $ per 1% of the initial level
    table["delta_to_next"] = table["fair_value"].diff().shift(-1) / 5
    return table


def plot_drag(start_table):
    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 5))

    drawdowns = np.linspace(0, 0.60, 241)
    drag = drag_pct(drawdowns)
    # If the index's dividends stay the same in dollars, their yield rises as the index falls,
    # like the decrement's. The gap between the two still grows, as 1.39% / (1 - drawdown).
    held = DIVIDEND_YIELD / (1 - drawdowns)
    left.plot(100 * drawdowns, drag, color=BLUE, linewidth=2, label="Decrement drag: 200 / AR level")
    left.plot(100 * drawdowns, held, color=ORANGE, linewidth=2, linestyle="--",
              label="Dividend yield if dividends hold in dollars")
    left.axhline(DIVIDEND_YIELD, color=ORANGE, linewidth=1, linestyle="--", alpha=0.45,
                 label=f"Dividend yield at issue ({DIVIDEND_YIELD:.2f}%)")
    left.fill_between(100 * drawdowns, held, drag, color=BLUE, alpha=0.15, label="Excess drag")
    left.axvline(25, color=GREY, linewidth=1, linestyle=":")
    left.text(25.5, 0.3, "25% drawdown (75% barrier)", color=GREY, fontsize=9, va="bottom")
    for d in [0.0, 0.25, 0.50]:
        excess = drag_pct(d) - DIVIDEND_YIELD / (1 - d)
        left.plot([100 * d], [drag_pct(d)], marker="o", color=BLUE, markersize=6)
        left.annotate(f"{drag_pct(d):.2f}%", (100 * d, drag_pct(d)), xytext=(6, 6),
                      textcoords="offset points", fontsize=9, color=INK)
        left.annotate(f"excess {excess:.2f} pts", (100 * d, DIVIDEND_YIELD / (1 - d) + excess / 2),
                      xytext=(6, 0), textcoords="offset points", va="center", fontsize=8,
                      color=INK)
    left.set_xlabel("Drawdown from the initial level 4,031.74 (%)")
    left.set_ylabel("Annual drag (% of index level)")
    left.set_title("The fixed 200-point decrement grows as the index falls")
    left.set_ylim(0, drag.max() * 1.08)
    left.legend(frameon=False, loc="upper left", fontsize=9)

    right.plot(start_table["ar_start_pct"], start_table["fair_value"], color=BLUE, linewidth=2,
               marker="o", markersize=6)
    for _, row in start_table.iterrows():
        right.annotate(f"{row['fair_value']:.2f}", (row["ar_start_pct"], row["fair_value"]),
                       xytext=(0, 8), textcoords="offset points", ha="center", fontsize=8, color=INK)
    for x, label in [(75, "75% barrier"), (105, "105% call level")]:
        right.axvline(x, color=GREY, linewidth=1, linestyle=":")
        right.text(x + 0.5, start_table["fair_value"].min(), label, color=GREY, fontsize=9,
                   va="bottom")
    right.set_xlabel("Index start, % of the initial level 4,031.74 (note levels fixed)")
    right.set_ylabel("Fair value (\\$ per \\$100)")
    right.set_title(f"Fair value vs index start (vol {BASE_SIGMA:.2%}, {BASE_SPREAD_BP}bp)")

    for ax in (left, right):
        for side in ["top", "right"]:
            ax.spines[side].set_visible(False)
        ax.grid(color="#e5e4e0", linewidth=0.8)
        ax.set_axisbelow(True)
    fig.tight_layout()
    DRAG_OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(DRAG_OUT, dpi=150)


# --- d) Headlines -------------------------------------------------------------------

def cell(table, sigma, bp):
    return table[(table["sigma"] == sigma) & (table["spread_bp"] == bp)]["fair_value"].iloc[0]


def main():
    start = time.perf_counter()
    curve = load_curve()

    table = heatmap_grid(curve)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    table.to_csv(GRID_OUT, index=False, float_format="%.10f")
    points = contour_points(table)
    plot_heatmap(table, points)

    print("Fair value grid (rows: sigma, columns: spread bp)")
    print(f"{'sigma':>7} " + " ".join(f"{bp:>7}" for bp in SPREADS_BP))
    for s in SIGMAS:
        print(f"{s:>7.2%} " + " ".join(f"{cell(table, s, bp):>7.2f}" for bp in SPREADS_BP))
    print(f"(SE {table['se'].min():.2f} to {table['se'].max():.2f})")

    start_table = fair_value_vs_start(curve)
    start_table.to_csv(START_OUT, index=False, float_format="%.10f")
    plot_drag(start_table)

    print("\nFair value vs index start (note levels fixed off 4,031.74)")
    print(f"{'start':>6} {'level':>8} {'value':>7} {'SE':>5} {'delta to next ($/1%)':>21}")
    for _, row in start_table.iterrows():
        delta = "" if pd.isna(row["delta_to_next"]) else f"{row['delta_to_next']:.3f}"
        print(f"{row['ar_start_pct']:>5.0f}% {row['ar_start']:>8.2f} {row['fair_value']:>7.2f} "
              f"{row['se']:>5.2f} {delta:>21}")

    low = table.loc[table["fair_value"].idxmin()]
    high = table.loc[table["fair_value"].idxmax()]
    per_vol = cell(table, 0.14, BASE_SPREAD_BP) - cell(table, 0.15, BASE_SPREAD_BP)
    per_25bp = (cell(table, BASE_SIGMA, 50) - cell(table, BASE_SIGMA, 100)) / 2
    print("\nHeadlines")
    print(f"  fair value range: {low['fair_value']:.2f} (sigma {low['sigma']:.0%}, {low['spread_bp']:.0f}bp) "
          f"to {high['fair_value']:.2f} (sigma {high['sigma']:.0%}, {high['spread_bp']:.0f}bp)")
    print(f"  near the base: ${per_vol:.2f} per vol point (14% -> 15% at {BASE_SPREAD_BP}bp), "
          f"${per_25bp:.2f} per 25bp (50 -> 100bp at {BASE_SIGMA:.2%})")
    print(f"  fair value >= {TD_ESTIMATE:.2f} needs sigma below:")
    for j, row_frac, sigma in points:
        print(f"    {SPREADS_BP[j]:>4}bp: {sigma:.2%}")
    print(f"  decrement drag: {drag_pct(0):.2f}% at 0%, {drag_pct(0.25):.2f}% at 25% and "
          f"{drag_pct(0.5):.2f}% at 50% drawdown, vs a {DIVIDEND_YIELD:.2f}% dividend yield")
    print(f"\nsaved {GRID_OUT.name}, {START_OUT.name}, {HEATMAP_OUT.name}, {DRAG_OUT.name}; "
          f"total runtime {time.perf_counter() - start:.0f}s")


if __name__ == "__main__":
    main()
