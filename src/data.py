"""Download daily prices with yfinance and GoC benchmark yields from the
Bank of Canada Valet API, and cache them in data/raw/.

Adjusted closes (auto_adjust=True) include dividends, so they behave like a
total-return series, which is what the note's underlying is built from.
"""
import json
from pathlib import Path

import pandas as pd

from curve import fetch

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
GOC_OUT = PROCESSED_DIR / "goc_7y.csv"

TICKERS = ["ZUT.TO", "XUT.TO"]
REPLAY_TICKERS = ["XIU.TO", "ZUT.TO"]

# Valet benchmark bond yields (names checked with the Valet lists endpoint).
# Values are semi-annual bond yields in percent.
GOC_7Y = "BD.CDN.7YR.DQ.YLD"
GOC_5Y = "BD.CDN.5YR.DQ.YLD"
GOC_10Y = "BD.CDN.10YR.DQ.YLD"
VALET_SERIES_URL = "https://www.bankofcanada.ca/valet/observations/{series}/json?start_date=1990-01-01"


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


def valet_series(series):
    """One Valet series as a pandas Series of floats (percent), blanks dropped.

    The raw JSON is cached as data/raw/valet_<series>.json.
    """
    path = RAW_DIR / f"valet_{series}.json"
    if path.exists():
        text = path.read_text()
    else:
        text = fetch(VALET_SERIES_URL.format(series=series))
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    dates = []
    values = []
    for row in json.loads(text)["observations"]:
        cell = row.get(series)
        if cell is None or cell.get("v") in (None, ""):
            continue
        dates.append(pd.Timestamp(row["d"]))
        values.append(float(cell["v"]))
    return pd.Series(values, index=pd.DatetimeIndex(dates), name=series)


def bond_yield_to_effective(y):
    """Semi-annual bond yield (decimal) to annual effective: (1 + y/2)^2 - 1."""
    return (1 + y / 2) ** 2 - 1


def goc_7y():
    """GoC 7-year yield per day, as a DataFrame indexed by date.

    Columns: bond_yield (semi-annual, decimal), effective (annual effective,
    decimal), source ("7y", or "avg_5y_10y" where the 7-year is missing but
    both the 5- and 10-year exist). Dates with none of these have no row.
    Reads data/processed/goc_7y.csv if it exists.
    """
    if GOC_OUT.exists():
        return pd.read_csv(GOC_OUT, index_col=0, parse_dates=True)

    y7 = valet_series(GOC_7Y) / 100
    y5 = valet_series(GOC_5Y) / 100
    y10 = valet_series(GOC_10Y) / 100

    bond_yield = y7.copy()
    source = pd.Series("7y", index=y7.index)
    both = y5.index.intersection(y10.index)
    missing = both.difference(y7.index)
    if len(missing) > 0:
        fallback = (y5[missing] + y10[missing]) / 2
        bond_yield = pd.concat([bond_yield, fallback]).sort_index()
        source = pd.concat([source, pd.Series("avg_5y_10y", index=missing)]).sort_index()

    table = pd.DataFrame({
        "bond_yield": bond_yield,
        "effective": bond_yield_to_effective(bond_yield),
        "source": source,
    })
    table.index.name = "date"
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(GOC_OUT, float_format="%.8f")
    return table


if __name__ == "__main__":
    for t in TICKERS + [t for t in REPLAY_TICKERS if t not in TICKERS]:
        p = download_prices(t)
        print(f"{t}: {len(p)} days, {p.index[0].date()} to {p.index[-1].date()}")
    goc = goc_7y()
    n_fallback = int((goc["source"] != "7y").sum())
    print(f"GoC 7y: {len(goc)} days, {goc.index[0].date()} to {goc.index[-1].date()}, "
          f"{n_fallback} days use the 5y/10y average")
