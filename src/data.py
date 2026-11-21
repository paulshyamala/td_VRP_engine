"""Download daily prices with yfinance and cache them in data/raw/.

Adjusted closes (auto_adjust=True) include dividends, so they behave like a
total-return series, which is what the note's underlying is built from.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"

TICKERS = ["ZUT.TO", "XUT.TO"]


def cache_path(ticker):
    return RAW_DIR / f"{ticker}.csv"


def download_prices(ticker, start="1990-01-01"):
    """Daily adjusted closes for one ticker, as a pandas Series indexed by date.

    Reads data/raw/<ticker>.csv if it exists. Otherwise downloads from
    yfinance and saves that file. The early start date just means
    "as far back as available".
    """
    path = cache_path(ticker)
    if path.exists():
        prices = pd.read_csv(path, index_col=0, parse_dates=True)["Close"]
        prices.name = ticker
        return prices

    import yfinance as yf

    df = yf.download(ticker, start=start, auto_adjust=True, progress=False)
    if df.empty:
        raise RuntimeError(f"no data downloaded for {ticker}")

    # Newer yfinance returns columns like ("Close", "ZUT.TO"); keep only "Close".
    close = df["Close"]
    if isinstance(close, pd.DataFrame):
        close = close[ticker]
    close = close.dropna()
    close.name = "Close"
    close.index.name = "Date"

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    close.to_frame().to_csv(path)

    close.name = ticker
    return close


if __name__ == "__main__":
    for t in TICKERS:
        p = download_prices(t)
        print(f"{t}: {len(p)} days, {p.index[0].date()} to {p.index[-1].date()}")
