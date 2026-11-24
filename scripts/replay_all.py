"""Replay every monthly issue on XIU.TO and ZUT.TO and summarize.

Run from the repo root:
    python3 scripts/replay_all.py
Writes data/processed/replay_results.csv (one row per note), replay_summary.csv
and replay_by_year.csv. The risk-neutral figures are read from saved CSVs; no
pricer run is made.
"""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from base_case import BASE_SIGMA, BASE_SPREAD  # noqa: E402
from data import download_prices, goc_7y  # noqa: E402
from replay import MER_ASSUMED, replay_all  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
RESULTS_OUT = PROCESSED / "replay_results.csv"
SUMMARY_OUT = PROCESSED / "replay_summary.csv"
BY_YEAR_OUT = PROCESSED / "replay_by_year.csv"
GRID_CSV = PROCESSED / "fair_value_grid.csv"
REBASE_CSV = PROCESSED / "rebase_summary.csv"

PROXIES = {"XIU.TO": "broad index", "ZUT.TO": "utilities"}
COLUMNS = ["proxy", "proxy_type", "issue_date", "issue_year", "status", "call_month",
           "coupons_paid", "total_coupons", "redemption", "total_cash", "irr",
           "goc_7y_at_issue", "goc_source", "irr_minus_goc", "realized_vol",
           "min_level_pct", "lost_money", "capital_loss", "hold_return", "irr_minus_hold",
           "realized_drift_minus_decrement", "hold_return_7y", "note_return_7y",
           "note_minus_hold_7y"]


def finished_notes(table):
    done = table[table["status"] != "live"].copy()
    done["irr"] = done["irr"].astype(float)
    done["redemption"] = done["redemption"].astype(float)
    return done


def summary_rows(table, proxy):
    """Summary of one proxy's finished notes, as (section, item, value, issue_date) rows."""
    notes = table[table["proxy"] == proxy]
    done = finished_notes(notes)
    n = len(done)
    call = done["call_month"].astype(float)
    with_goc = done[done["goc_7y_at_issue"].notna()]

    rows = []

    def add(section, item, value, issue_date=None):
        rows.append({"proxy": proxy, "section": section, "item": item,
                     "value": value, "issue_date": issue_date})

    add("coverage", "first finished issue", None, done["issue_date"].min())
    add("coverage", "last finished issue", None, done["issue_date"].max())
    add("coverage", "finished notes", n)
    add("coverage", "live notes", int((notes["status"] == "live").sum()))
    add("outcomes", "called at month 12", float((call == 12).mean()))
    add("outcomes", "called within 2 years", float((call <= 24).mean()))
    add("outcomes", "called at any point", float((done["status"] == "called").mean()))
    full = (done["status"] == "matured") & (done["redemption"] >= 100)
    add("outcomes", "matured with full principal", float(full.mean()))
    add("outcomes", "capital loss", float(done["capital_loss"].astype(bool).mean()))
    add("outcomes", "lost money (IRR < 0)", float(done["lost_money"].astype(bool).mean()))
    add("outcomes", "average coupons paid", float(done["coupons_paid"].mean()))
    add("irr", "mean", float(done["irr"].mean()))
    add("irr", "median", float(done["irr"].median()))
    add("irr", "5th percentile", float(np.percentile(done["irr"], 5)))
    add("irr", "95th percentile", float(np.percentile(done["irr"], 95)))
    add("goc", "notes with a GoC yield", len(with_goc))
    add("goc", "notes excluded (no GoC yield)", n - len(with_goc))
    add("goc", "mean GoC 7y at issue", float(with_goc["goc_7y_at_issue"].astype(float).mean()))
    add("goc", "mean IRR minus GoC", float(with_goc["irr_minus_goc"].astype(float).mean()))
    add("vol", "mean realized vol", float(done["realized_vol"].astype(float).mean()))
    worst = done.sort_values("irr").head(5)
    for i, (_, row) in enumerate(worst.iterrows(), start=1):
        add("worst", f"worst {i} irr", float(row["irr"]), row["issue_date"])
        add("worst", f"worst {i} redemption", float(row["redemption"]), row["issue_date"])
    return rows


def by_year(table):
    rows = []
    for proxy in PROXIES:
        done = finished_notes(table[table["proxy"] == proxy])
        for year, group in done.groupby("issue_year"):
            rows.append({
                "proxy": proxy,
                "issue_year": int(year),
                "count": len(group),
                "pct_called": float((group["status"] == "called").mean()),
                "pct_capital_loss": float(group["capital_loss"].astype(bool).mean()),
                "mean_irr": float(group["irr"].mean()),
            })
    return pd.DataFrame(rows)


def risk_neutral_figures():
    """Base-case pricer figures from the saved CSVs (sigma 14.18%, 73bp)."""
    grid = pd.read_csv(GRID_CSV)
    base = grid[(grid["credit_spread_bp"] == round(BASE_SPREAD * 10000))
                & (np.isclose(grid["sigma"], BASE_SIGMA))].iloc[0]
    stats = pd.read_csv(REBASE_CSV)
    stats = stats[stats["section"] == "note_statistics"].set_index("item")["value"]
    return {
        "called at month 12": float(stats["called at obs 12"]),
        "called within 2 years": None,          # call counts by month are not saved
        "called at any point": float(base["pct_called_early"]),
        "capital loss": float(base["pct_below_barrier"]),
        "average coupons paid": float(stats["average coupons paid"]),
    }


def print_summary(rows):
    proxy = rows[0]["proxy"]
    print(f"\n{proxy} ({PROXIES[proxy]})")
    for r in rows:
        value = r["value"]
        if r["section"] == "coverage":
            text = r["issue_date"] if value is None else f"{value}"
        elif r["section"] == "worst":
            if r["item"].endswith("irr"):
                text = f"{r['issue_date']}  IRR {value:+.2%}"
            else:
                text = f"{r['issue_date']}  redemption {value:.2f}"
        elif r["item"] in ("notes with a GoC yield", "notes excluded (no GoC yield)",
                           "average coupons paid"):
            text = f"{value:.1f}" if r["item"] == "average coupons paid" else f"{value}"
        else:
            text = f"{value:.2%}"
        print(f"  {r['item']:<32} {text}")


def mer_sensitivity(prices, goc, raw):
    """Mean IRR and % capital loss for ZUT, raw vs MER added back."""
    gross = pd.DataFrame(replay_all(prices, "ZUT.TO", PROXIES["ZUT.TO"], goc=goc,
                                    add_back_mer=True))
    out = {}
    for name, table in [("raw", raw), ("MER added back", gross)]:
        done = finished_notes(table)
        out[name] = (float(done["irr"].mean()), float(done["capital_loss"].astype(bool).mean()))
    return out


def main():
    start = time.perf_counter()
    goc = goc_7y()
    tables = {}
    prices = {}
    for proxy, proxy_type in PROXIES.items():
        prices[proxy] = download_prices(proxy)
        tables[proxy] = pd.DataFrame(replay_all(prices[proxy], proxy, proxy_type, goc=goc))
    table = pd.concat(list(tables.values()), ignore_index=True)[COLUMNS]
    table["call_month"] = table["call_month"].astype("Int64")   # 12, not 12.0; blank if not called
    PROCESSED.mkdir(parents=True, exist_ok=True)
    table.to_csv(RESULTS_OUT, index=False)

    summary = []
    for proxy in PROXIES:
        rows = summary_rows(table, proxy)
        print_summary(rows)
        summary += rows
    pd.DataFrame(summary).to_csv(SUMMARY_OUT, index=False)

    years = by_year(table)
    years.to_csv(BY_YEAR_OUT, index=False)

    # Risk-neutral (pricer) vs historical (ZUT replay)
    rn = risk_neutral_figures()
    zut = {r["item"]: r["value"] for r in summary if r["proxy"] == "ZUT.TO"}
    print(f"\nRisk-neutral (sigma {BASE_SIGMA:.2%}, {round(BASE_SPREAD * 10000)}bp, saved CSVs) "
          "vs historical (ZUT replay, finished notes)")
    for item, value in rn.items():
        hist = zut[item]
        if item == "average coupons paid":
            print(f"  {item:<24} {value:>8.1f}  {hist:>8.1f}")
        elif value is None:
            print(f"  {item:<24} {'not saved':>8}  {hist:>8.1%}")
        else:
            print(f"  {item:<24} {value:>8.1%}  {hist:>8.1%}")

    sens = mer_sensitivity(prices["ZUT.TO"], goc, tables["ZUT.TO"])
    print(f"\nZUT with MER added back ({MER_ASSUMED:.2%}, assumed; not stated in the repo)")
    for name, (mean_irr, loss) in sens.items():
        print(f"  {name:<16} mean IRR {mean_irr:+.2%}, capital loss {loss:.1%}")

    print("\nHighest capital-loss issue years")
    top = years.sort_values(["pct_capital_loss", "count"], ascending=False)
    for proxy in PROXIES:
        part = top[(top["proxy"] == proxy) & (top["pct_capital_loss"] > 0)].head(5)
        text = ", ".join(f"{int(r.issue_year)} ({r.pct_capital_loss:.0%} of {int(r['count'])})"
                         for _, r in part.iterrows())
        print(f"  {proxy}: {text if text else 'none'}")

    print(f"\nsaved {RESULTS_OUT.name}, {SUMMARY_OUT.name}, {BY_YEAR_OUT.name}; "
          f"runtime {time.perf_counter() - start:.0f}s")


if __name__ == "__main__":
    main()
