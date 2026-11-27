"""Historical volatility of the utilities ETFs used as proxies for the index.

Run from the repo root:
    python3 src/vol.py
Writes data/processed/vol_estimates.csv.
"""
import math
from pathlib import Path

import numpy as np
import pandas as pd

from data import TICKERS, download_prices

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "processed" / "vol_estimates.csv"

TRADING_DAYS = 252

# Windows used by the Solactive factsheet (as of 19-Nov-2026, docs/index_facts.md)
INDEX_START = "2019-11-28"
INDEX_END = "2026-11-19"
INDEX_VOL_SINCE_START = 0.1779
INDEX_VOL_360D = 0.1055


def annualized_vol(prices):
    """Sample stdev of daily log returns, times sqrt(252)."""
    prices = np.asarray(prices, dtype=float)
    log_returns = np.diff(np.log(prices))
    return float(np.std(log_returns, ddof=1) * math.sqrt(TRADING_DAYS))


def between(prices, start, end):
    """The part of the series from start to end, both included."""
    return prices[(prices.index >= start) & (prices.index <= end)]


def last_calendar_days(prices, days, end):
    """The part of the series in the `days` calendar days up to `end`."""
    end = pd.Timestamp(end)
    return between(prices, end - pd.Timedelta(days=days), end)


def vol_at_issue(prices, issue_date, window=252, min_days=200):
    """Annualized vol of daily log returns over the `window` trading days before issue_date.

    Uses the closes before issue_date only (what was known at issue). Returns None
    if fewer than `min_days` daily returns are available. Population stdev (ddof=0),
    times sqrt(252).
    """
    before = prices[prices.index < pd.Timestamp(issue_date)]
    before = before.iloc[-(window + 1):]
    log_returns = np.diff(np.log(np.asarray(before, dtype=float)))
    if len(log_returns) < min_days:
        return None
    return float(np.std(log_returns) * math.sqrt(TRADING_DAYS))


def vol_to_pricing_date(ticker="ZUT.TO", years=5, pricing_date="2026-09-25"):
    """Annualized vol over the `years` years ending on the pricing date (base_case.BASE_SIGMA)."""
    end = pd.Timestamp(pricing_date)
    start = end - pd.DateOffset(years=years)
    return annualized_vol(between(download_prices(ticker), start, end))


def last_years(prices, years):
    """The part of the series from `years` years before its last date."""
    start = prices.index[-1] - pd.DateOffset(years=years)
    return prices[prices.index >= start]


def vol_table(tickers=TICKERS):
    rows = []
    for ticker in tickers:
        prices = download_prices(ticker)
        rows.append({
            "ticker": ticker,
            "start_date": prices.index[0].date().isoformat(),
            "end_date": prices.index[-1].date().isoformat(),
            "trading_days": len(prices),
            "vol_full": annualized_vol(prices),
            "vol_5y": annualized_vol(last_years(prices, 5)),
            "vol_1y": annualized_vol(last_years(prices, 1)),
            "vol_since_2019_11_28": annualized_vol(between(prices, INDEX_START, INDEX_END)),
            "vol_360d": annualized_vol(last_calendar_days(prices, 360, INDEX_END)),
        })
    # The real index's own figures, for comparison (only these two windows are published).
    rows.append({
        "ticker": "SOLCU200 (factsheet)",
        "start_date": INDEX_START,
        "end_date": INDEX_END,
        "vol_since_2019_11_28": INDEX_VOL_SINCE_START,
        "vol_360d": INDEX_VOL_360D,
    })
    return pd.DataFrame(rows)


def main():
    table = vol_table()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT, index=False, float_format="%.4f")
    show = table.drop(columns=["trading_days"])
    print(show.to_string(index=False, float_format=lambda x: f"{x:.2%}", na_rep="-"))
    print(f"saved {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
