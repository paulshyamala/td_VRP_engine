"""Compare replayed note returns with GoC, with holding the ETF, and with the priced volatility.

Reads data/processed/replay_results.csv (from scripts/replay_all.py) and the saved
implied-volatility results; nothing is re-simulated or re-replayed.

Run from the repo root:
    python3 scripts/replay_compare.py
Writes data/processed/replay_compare.csv and figures/fig5_replay_irr.png (Figure 5).
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import PercentFormatter  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from base_case import BASE_SIGMA  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
RESULTS_CSV = PROCESSED / "replay_results.csv"
IMPLIED_CSV = PROCESSED / "implied_sigma.csv"
OUT = PROCESSED / "replay_compare.csv"
FIG_OUT = ROOT / "figures" / "fig5_replay_irr.png"

PROXIES = {"XIU.TO": "XIU (broad index)", "ZUT.TO": "ZUT (utilities)"}
PERIODS = {"all": None, "2007-2008": (2007, 2008), "2019-2020": (2019, 2020)}
PERIODS_7Y = {"all": None, "2007-2008": (2007, 2008)}
GOC_BASIS = "IRR vs GoC 7y at issue"
LIFE_BASIS = "vs holding the ETF over the note's life (biased towards the ETF after early calls)"
SEVEN_YEAR_BASIS = "vs holding the ETF over the same 7 years (note cash flows reinvested at GoC 7y)"

BLUE = "#2a78d6"
ORANGE = "#eb6834"
AQUA = "#1baf7a"
GREY = "#52514e"
LIGHT_GREY = "#b9b8b4"
INK = "#0b0b0b"
PURPLE = "#7d4fc4"


def load_finished():
    table = pd.read_csv(RESULTS_CSV, parse_dates=["issue_date"])
    return table[table["status"] != "live"].copy()


def td_implied_sigma():
    """TD-implied sigma: the sigma that prices the note at TD's 96.34 at 0bp (saved results)."""
    implied = pd.read_csv(IMPLIED_CSV)
    return float(implied[implied["credit_spread_bp"] == 0]["implied_sigma"].iloc[0])


def comparison_rows(notes, proxy, period):
    """GoC and hold-the-ETF comparisons for one group of finished notes."""
    rows = []
    basis = GOC_BASIS

    def add(item, value):
        rows.append({"proxy": proxy, "period": period, "basis": basis, "item": item,
                     "value": value})

    add("finished notes", len(notes))
    if len(notes) == 0:
        return rows
    with_goc = notes[notes["irr_minus_goc"].notna()]
    add("notes with a GoC yield", len(with_goc))
    add("notes excluded (no GoC yield)", len(notes) - len(with_goc))
    if len(with_goc) > 0:
        add("mean IRR minus GoC", with_goc["irr_minus_goc"].mean())
        add("median IRR minus GoC", with_goc["irr_minus_goc"].median())
        add("% IRR above GoC", (with_goc["irr"] > with_goc["goc_7y_at_issue"]).mean())
    basis = LIFE_BASIS
    add("mean hold return", notes["hold_return"].mean())
    add("median hold return", notes["hold_return"].median())
    add("mean IRR minus hold", notes["irr_minus_hold"].mean())
    add("median IRR minus hold", notes["irr_minus_hold"].median())
    add("% note beat holding the ETF", (notes["irr_minus_hold"] > 0).mean())
    return rows


def seven_year_rows(notes, proxy, period):
    """Note vs ETF over the same 7 years from issue (notes with the full window and a GoC yield)."""
    used = notes[notes["note_return_7y"].notna()]
    rows = []

    def add(item, value):
        rows.append({"proxy": proxy, "period": period, "basis": SEVEN_YEAR_BASIS,
                     "item": item, "value": value})

    add("notes used", len(used))
    if len(used) == 0:
        return rows
    add("mean note return 7y", used["note_return_7y"].mean())
    add("median note return 7y", used["note_return_7y"].median())
    add("mean hold return 7y", used["hold_return_7y"].mean())
    add("median hold return 7y", used["hold_return_7y"].median())
    add("mean note minus hold 7y", used["note_minus_hold_7y"].mean())
    add("median note minus hold 7y", used["note_minus_hold_7y"].median())
    add("% note beat holding the ETF (7y)", (used["note_minus_hold_7y"] > 0).mean())
    return rows


def vol_rows(notes, proxy, implied):
    rows = []

    def add(item, value):
        rows.append({"proxy": proxy, "period": "all", "basis": "volatility", "item": item,
                     "value": value})

    add("priced sigma (ZUT 5y historical)", BASE_SIGMA)
    add("TD-implied sigma (96.34 at 0bp)", implied)
    add("mean realized vol", notes["realized_vol"].mean())
    add("median realized vol", notes["realized_vol"].median())
    add("% realized above priced sigma", (notes["realized_vol"] > BASE_SIGMA).mean())
    add("% realized above TD-implied sigma", (notes["realized_vol"] > implied).mean())
    add("corr(realized vol, IRR)", notes["realized_vol"].corr(notes["irr"]))
    add("corr(drift minus decrement, IRR)",
        notes["realized_drift_minus_decrement"].corr(notes["irr"]))
    return rows


def in_years(notes, years):
    if years is None:
        return notes
    return notes[(notes["issue_year"] >= years[0]) & (notes["issue_year"] <= years[1])]


def print_rows(rows):
    basis = None
    for r in rows:
        if r["basis"] != basis:
            basis = r["basis"]
            print(f"    [{basis}]")
        value = r["value"]
        if r["item"] in ("finished notes", "notes with a GoC yield", "notes excluded (no GoC yield)",
                         "notes used"):
            text = f"{int(value)}"
        elif r["item"].startswith("corr"):
            text = f"{value:+.2f}"
        else:
            text = f"{value:+.2%}" if "minus" in r["item"] else f"{value:.2%}"
        print(f"    {r['item']:<36} {text}")


def plot_figure(notes):
    fig, axes = plt.subplots(2, 2, figsize=(13, 10.5), gridspec_kw={"width_ratios": [1, 1.6]})
    for row, proxy in enumerate(PROXIES):
        part = notes[notes["proxy"] == proxy].sort_values("issue_date")
        is_2008 = part["issue_year"] == 2008
        is_2020 = part["issue_year"] == 2020
        other = ~(is_2008 | is_2020)
        mean_goc = part["goc_7y_at_issue"].mean()

        # Left: IRR histogram, 2008 and 2020 issues stacked on the rest.
        left = axes[row, 0]
        irr = 100 * part["irr"]
        bins = np.arange(np.floor(irr.min()) - 0.5, np.ceil(irr.max()) + 0.75, 0.25)
        left.hist([irr[other], irr[is_2008], irr[is_2020]], bins=bins, stacked=True,
                  color=[LIGHT_GREY, ORANGE, BLUE], edgecolor="white", linewidth=0.5,
                  label=["Other issues", "2008 issues", "2020 issues"])
        # Log scale: most notes sit in one bar at about 8.6% (called with every coupon
        # paid), which would otherwise hide the tail.
        left.set_yscale("log")
        left.axvline(0, color=INK, linestyle="--", linewidth=1)
        left.axvline(100 * mean_goc, color=GREY, linestyle="--", linewidth=1.5,
                     label=f"Mean GoC 7y at issue ({mean_goc:.2%})")
        left.set_xlabel("Note IRR (%)")
        left.set_ylabel("Number of notes (log scale)")
        left.xaxis.set_major_formatter(PercentFormatter(decimals=0))
        left.set_title(f"{PROXIES[proxy]}: IRR of {len(part)} finished notes", loc="left")
        left.legend(frameon=False, fontsize=9, loc="upper left")
        if not is_2008.any():
            left.text(0.32, 0.62, "(no 2008 issues: ZUT starts 2010)", transform=left.transAxes,
                      fontsize=8, color=GREY)

        # Right: IRR by issue date, with GoC and the 7-year note and ETF returns.
        right = axes[row, 1]
        for year, colour in [(2008, ORANGE), (2020, BLUE)]:
            if not (part["issue_year"] == year).any():
                continue
            right.axvspan(pd.Timestamp(year, 1, 1), pd.Timestamp(year, 12, 31),
                          color=colour, alpha=0.10, linewidth=0)
        # 7-year lines exist only for issues whose full 7 years are in the data
        # (up to about late 2019); the NaNs after that end the lines.
        right.plot(part["issue_date"], 100 * part["hold_return_7y"], color=AQUA, linewidth=1.5,
                   label="Holding the ETF, 7 years")
        right.plot(part["issue_date"], 100 * part["note_return_7y"], color=PURPLE, linewidth=1.5,
                   label="Note, 7 years (cash reinvested at GoC)")
        right.plot(part["issue_date"], 100 * part["goc_7y_at_issue"], color=INK, linewidth=1.5,
                   label="GoC 7y at issue (annual effective)")
        colours = np.where(is_2008, ORANGE, np.where(is_2020, BLUE, GREY))
        right.scatter(part["issue_date"], 100 * part["irr"], s=12, c=colours, zorder=3,
                      label="Note IRR")
        right.axhline(0, color=INK, linewidth=0.8)
        right.set_xlabel("Issue date")
        right.set_ylabel("Annual return (%)")
        right.yaxis.set_major_formatter(PercentFormatter(decimals=0))
        right.set_title(f"{PROXIES[proxy]}: IRR by issue date", loc="left")
        handles, labels = right.get_legend_handles_labels()
        if is_2008.any():
            handles.append(Patch(color=ORANGE, alpha=0.25))
            labels.append("2008 issues")
        handles.append(Patch(color=BLUE, alpha=0.25))
        labels.append("2020 issues")
        right.legend(handles, labels, frameon=False, fontsize=9, loc="upper center",
                     bbox_to_anchor=(0.5, -0.13), ncol=3)

        for ax in (left, right):
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
            ax.grid(axis="y", color="#e5e4e0", linewidth=0.8)
            ax.set_axisbelow(True)

    fig.suptitle("Historical replay: note IRR vs GoC and vs holding the ETF",
                 fontsize=14, x=0.01, ha="left")
    fig.text(0.01, 0.945, "Overlapping 7-year notes; ~2 (ZUT) and ~3-4 (XIU) independent windows. "
             "Finished notes only.", fontsize=10, color=GREY, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    FIG_OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_OUT, dpi=150)
    plt.close(fig)


def main():
    notes = load_finished()
    implied = td_implied_sigma()
    rows = []
    for proxy, name in PROXIES.items():
        part = notes[notes["proxy"] == proxy]
        print(f"\n{name}")
        for period, years in PERIODS.items():
            group = comparison_rows(in_years(part, years), proxy, period)
            print(f"  {period}")
            print_rows(group)
            rows += group
        for period, years in PERIODS_7Y.items():
            group = seven_year_rows(in_years(part, years), proxy, period)
            print(f"  {period}, same 7 years")
            print_rows(group)
            rows += group
        vols = vol_rows(part, proxy, implied)
        print("  volatility and correlations")
        print_rows(vols)
        rows += vols
    print(f"\n  Note: {BASE_SIGMA:.2%} is a historical estimate (ZUT's 5 years to the pricing date), "
          "not market-implied, so this is not a true implied-vs-realized volatility risk premium test.")

    pd.DataFrame(rows).to_csv(OUT, index=False)
    plot_figure(notes)
    print(f"\nsaved {OUT.relative_to(ROOT)}, {FIG_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
