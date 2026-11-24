"""Replay one note, XIU issued in January 2008, for a check against the Excel payoff sheet.

Run from the repo root:
    python3 scripts/replay_check.py
Writes data/processed/check_2008.csv: row k = 0 is the issue date (AR0, -100),
rows 1..84 are the valuation dates. Paste ar_level for k = 1..84 into the sheet
(B1 = 4031.74) and run XIRR on payment_date and cash_flow (k = 0 included).
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from data import download_prices  # noqa: E402
from replay import AR0, issue_date_for_month, note_cash_flows, replay_note, replay_schedule  # noqa: E402

OUT = ROOT / "data" / "processed" / "check_2008.csv"
TICKER = "XIU.TO"


def main():
    prices = download_prices(TICKER)
    issue_date = issue_date_for_month(prices.index, 2008, 1)

    schedule = replay_schedule(prices, issue_date)
    flows, _ = note_cash_flows(schedule)
    schedule["cash_flow"] = 0.0
    for k, amount in flows:
        schedule.loc[k - 1, "cash_flow"] = amount

    issue_row = pd.DataFrame([{"k": 0, "valuation_date": issue_date, "payment_date": issue_date,
                               "ar_level": AR0, "cash_flow": -100.0}])
    table = pd.concat([issue_row, schedule], ignore_index=True)
    table["valuation_date"] = table["valuation_date"].dt.date
    table["payment_date"] = table["payment_date"].dt.date
    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT, index=False, float_format="%.2f")

    result = replay_note(prices, issue_date, TICKER)
    for key, value in result.items():
        print(f"{key}: {value}")
    print(f"saved {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
