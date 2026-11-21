"""Rebuild the AR index from an ETF's adjusted closes and compare it with the real index.

The daily step is index.tr_to_ar, the same rule used for simulated paths:
    level = level * (adj_close_t / adj_close_{t-1}) - decrement * (calendar days) / 360

Run from the repo root:
    python3 src/proxy.py
Writes data/processed/proxy_check.csv.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from data import TICKERS, download_prices
from index import tr_to_ar
from vol import annualized_vol

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "processed" / "proxy_check.csv"

START_DATE = "2019-11-28"
END_DATE = "2026-11-19"
START_LEVEL = 3282.8

# Real index, Solactive factsheet as of 19-Nov-2026 (docs/index_facts.md)
REAL_INDEX = {
    "end_level": 4502.62,
    "total_return": 0.3716,
    "max_drawdown": -0.3509,
    "vol": 0.1779,
}


def build_proxy_ar(prices, start_level, start_date, end_date, decrement=200.0):
    """AR-style index built from a price series, as a pandas Series."""
    window = prices[(prices.index >= start_date) & (prices.index <= end_date)]
    counts = np.diff(window.index.values).astype("timedelta64[D]").astype(int)
    ar, _ = tr_to_ar(window.values, counts, ar0=start_level, decrement=decrement)
    return pd.Series(ar[0], index=window.index, name=prices.name)


def max_drawdown(levels):
    levels = np.asarray(levels, dtype=float)
    running_peak = np.maximum.accumulate(levels)
    return float(np.min(levels / running_peak - 1))


def check_row(name, levels, start_level):
    return {
        "series": name,
        "start_date": levels.index[0].date().isoformat(),
        "end_date": levels.index[-1].date().isoformat(),
        "end_level": float(levels.iloc[-1]),
        "total_return": float(levels.iloc[-1] / start_level - 1),
        "max_drawdown": max_drawdown(levels),
        "vol": annualized_vol(levels),
    }


def main():
    rows = [{"series": "SOLCU200 (factsheet)", "start_date": START_DATE,
             "end_date": END_DATE, **REAL_INDEX}]
    for ticker in TICKERS:
        proxy = build_proxy_ar(download_prices(ticker), START_LEVEL, START_DATE, END_DATE)
        rows.append(check_row(f"{ticker} proxy", proxy, START_LEVEL))
    table = pd.DataFrame(rows)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT, index=False, float_format="%.4f")
    show = table.copy()
    show["end_level"] = show["end_level"].map(lambda x: f"{x:,.2f}")
    for col in ["total_return", "max_drawdown", "vol"]:
        show[col] = show[col].map(lambda x: f"{x:+.2%}" if col != "vol" else f"{x:.2%}")
    print(show.to_string(index=False))
    print(f"saved {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
