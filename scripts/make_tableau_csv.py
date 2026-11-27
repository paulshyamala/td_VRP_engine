"""One tidy CSV of the historical replay for a Tableau Public dashboard.

Reads data/processed/replay_results.csv and the cached prices in data/raw/;
nothing is re-replayed.

Run from the repo root:
    python3 scripts/make_tableau_csv.py
Writes data/processed/tableau_replay.csv.
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from data import download_prices  # noqa: E402
from vol import vol_at_issue  # noqa: E402

RESULTS_CSV = ROOT / "data" / "processed" / "replay_results.csv"
OUT = ROOT / "data" / "processed" / "tableau_replay.csv"

PROXY_NAMES = {"XIU.TO": "XIU", "ZUT.TO": "ZUT"}
EXPECTED_FINISHED = {"XIU": 313, "ZUT": 187}
EXPECTED_CAPITAL_LOSSES = {"XIU": 3, "ZUT": 0}


def pct(value):
    """Decimal to percent, 2 dp; blank stays blank."""
    if pd.isna(value):
        return None
    return round(100 * float(value), 2)


def outcome(row):
    if row["status"] == "called":
        return "Called"
    if row["status"] == "matured":
        if row["capital_loss"] == True:   # noqa: E712 (read from CSV, may be blank)
            return "Matured - capital loss"
        return "Matured - paid back"
    return None


def tableau_row(row, prices):
    finished = row["status"] != "live"
    beat_goc = None
    if finished and pd.notna(row["goc_7y_at_issue"]):
        beat_goc = bool(row["irr"] > row["goc_7y_at_issue"])
    # Note vs ETF over the same 7 years (blank without a full 7-year window or a GoC yield).
    beat_hold_7y = None
    if pd.notna(row["note_minus_hold_7y"]):
        beat_hold_7y = bool(row["note_minus_hold_7y"] > 0)

    episode = "Other"
    if row["issue_year"] == 2008:
        episode = "2008 issue"
    elif row["issue_year"] == 2020:
        episode = "2020 issue"

    call_month = None
    if pd.notna(row["call_month"]):
        call_month = int(row["call_month"])

    redemption = None
    if pd.notna(row["redemption"]):
        redemption = round(float(row["redemption"]), 2)

    return {
        "proxy": PROXY_NAMES[row["proxy"]],
        "issue_date": row["issue_date"],
        "issue_year": int(row["issue_year"]),
        "finished": finished,
        "outcome": outcome(row),
        "call_month": call_month,
        "coupons_paid": int(row["coupons_paid"]),
        "redemption": redemption,
        "irr_pct": pct(row["irr"]),
        "goc_pct": pct(row["goc_7y_at_issue"]),
        "irr_minus_goc_pct": pct(row["irr_minus_goc"]),
        "hold_return_7y_pct": pct(row["hold_return_7y"]),
        "note_minus_hold_7y_pct": pct(row["note_minus_hold_7y"]),
        "vol_at_issue_pct": pct(vol_at_issue(prices, row["issue_date"])),
        "realized_vol_pct": pct(row["realized_vol"]),
        "lowest_level_pct": None if pd.isna(row["min_level_pct"]) else round(float(row["min_level_pct"]), 2),
        "episode": episode,
        "beat_goc": beat_goc,
        "beat_hold_7y": beat_hold_7y,
    }


def main():
    results = pd.read_csv(RESULTS_CSV)
    print("replay_results.csv columns:", ", ".join(results.columns))

    prices = {}
    for ticker in PROXY_NAMES:
        prices[ticker] = download_prices(ticker)

    rows = []
    for _, row in results.iterrows():
        rows.append(tableau_row(row, prices[row["proxy"]]))
    table = pd.DataFrame(rows)
    table["call_month"] = table["call_month"].astype("Int64")
    table["redemption"] = table["redemption"].astype(float)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT, index=False)

    # Checks
    print("\nChecks")
    problems = []
    for proxy in PROXY_NAMES.values():
        part = table[table["proxy"] == proxy]
        done = part[part["finished"]]
        counts = done["outcome"].value_counts()
        losses = int(counts.get("Matured - capital loss", 0))
        vols = part[["vol_at_issue_pct", "irr_pct"]].dropna()
        print(f"  {proxy}: {len(part)} rows, {len(done)} finished; outcomes "
              + ", ".join(f"{name} {n}" for name, n in counts.items()))
        print(f"       mean vol_at_issue_pct {part['vol_at_issue_pct'].mean():.2f} "
              f"({part['vol_at_issue_pct'].notna().sum()} with a value); "
              f"corr(vol_at_issue_pct, irr_pct) {vols['vol_at_issue_pct'].corr(vols['irr_pct']):+.2f} "
              f"over {len(vols)} finished notes")
        seven = part[part["note_minus_hold_7y_pct"].notna()]
        print(f"       7y: {len(seven)} rows with note_minus_hold_7y_pct "
              f"({part['hold_return_7y_pct'].notna().sum()} with hold_return_7y_pct); "
              f"mean note_minus_hold_7y_pct {seven['note_minus_hold_7y_pct'].mean():+.2f}; "
              f"beat_hold_7y {seven['beat_hold_7y'].astype(bool).mean():.1%}")
        if len(done) != EXPECTED_FINISHED[proxy]:
            problems.append(f"{proxy}: {len(done)} finished, expected {EXPECTED_FINISHED[proxy]}")
        if losses != EXPECTED_CAPITAL_LOSSES[proxy]:
            problems.append(f"{proxy}: {losses} capital losses, expected {EXPECTED_CAPITAL_LOSSES[proxy]}")
        if proxy == "ZUT" and counts.get("Called", 0) != len(done):
            problems.append("ZUT: not every finished note was called")
    if problems:
        print("  MISMATCH: " + "; ".join(problems))
    else:
        print("  all counts match")
    print(f"\nsaved {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
