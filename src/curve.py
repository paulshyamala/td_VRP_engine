"""Government of Canada zero curve on the pricing date, plus a credit spread.

Source A (preferred): the Bank of Canada zero-coupon yield curve file
(bankofcanada.ca/rates/interest-rates/bond-yield-curves/), 0.25y to 30y.
Source B (fallback): Bank of Canada Valet T-bill and benchmark bond yields,
bootstrapped into zero rates.

The BoC file does not state its compounding. We treat it as continuously
compounded: on 2026-09-25 it matches a curve bootstrapped from the Valet
quotes best that way (mean gap 1.9bp over 0.25y-10y, vs 2.5bp if read as
semi-annual and 4.0bp if read as annual).

After the first download the curve is read from
data/processed/zero_curve_<date>.csv, so the project runs offline.

Run from the repo root:
    python3 src/curve.py
"""
import json
import math
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"

PRICING_DATE = "2026-09-25"

BOC_ZERO_URL = ("https://www.bankofcanada.ca/stats/results/csv?lookupPage=lookup_yield_curve.php"
                "&startRange=1986-01-01&searchRange=&dFrom={start}&dTo={end}")
VALET_URL = "https://www.bankofcanada.ca/valet/observations/{series}/json?start_date={start}&end_date={end}"

# Valet series (names checked with the Valet lists endpoint) -> tenor in years
TBILL_SERIES = {
    "TB.CDN.30D.MID": 30 / 365,
    "TB.CDN.90D.MID": 90 / 365,
    "TB.CDN.180D.MID": 180 / 365,
    "TB.CDN.1Y.MID": 1.0,
}
BOND_SERIES = {
    "BD.CDN.2YR.DQ.YLD": 2.0,
    "BD.CDN.3YR.DQ.YLD": 3.0,
    "BD.CDN.5YR.DQ.YLD": 5.0,
    "BD.CDN.7YR.DQ.YLD": 7.0,
    "BD.CDN.10YR.DQ.YLD": 10.0,
}


class Curve:
    """Zero rates (continuously compounded) at a set of tenors.

    Linear interpolation in zero rate; flat before the first tenor and after the last.
    """

    def __init__(self, tenors, zero_rates, source="", curve_date=""):
        self.tenors = np.asarray(tenors, dtype=float)
        self.zero_rates = np.asarray(zero_rates, dtype=float)
        self.source = source
        self.curve_date = curve_date

    @classmethod
    def flat(cls, r):
        return cls([0.0, 30.0], [r, r], source=f"flat {r:.2%}")

    def zero_rate(self, t):
        return np.interp(t, self.tenors, self.zero_rates)

    def shifted(self, bp):
        """A new curve with every zero rate moved by bp basis points (parallel shift)."""
        return Curve(self.tenors, self.zero_rates + bp / 10000,
                     f"{self.source}, shifted {bp:+g}bp", self.curve_date)

    def discount_factor(self, t, credit_spread=0.0):
        t = np.asarray(t, dtype=float)
        return np.exp(-self.zero_rate(t) * t) * np.exp(-credit_spread * t)


# --- Downloads ----------------------------------------------------------------

def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8")


def window_start(date, days=14):
    return (pd.Timestamp(date) - pd.Timedelta(days=days)).date().isoformat()


def boc_zero_curve(date):
    """Source A. Returns (curve_date, tenors, zero_rates), or None if it does not cover date.

    Uses the closest business day on or before date that has data.
    """
    text = fetch(BOC_ZERO_URL.format(start=window_start(date), end=date))
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    (RAW_DIR / f"boc_zero_curve_{date}.csv").write_text(text)

    tenors = None
    best = None
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(",")]
        while parts and parts[-1] == "":       # rows end with a trailing comma
            parts.pop()
        if not parts:
            continue
        if parts[0] == "Date":
            # Column names like ZC025YR = 0.25 years, ZC3000YR = 30.00 years
            tenors = np.array([int(name[2:-2]) / 100 for name in parts[1:]])
            continue
        if tenors is None or len(parts) != len(tenors) + 1 or parts[0] > date:
            continue
        if "na" in parts[1:]:
            continue
        best = parts                    # rows are in date order: keep the latest
    if best is None:
        return None
    return best[0], tenors, np.array([float(x) for x in best[1:]])


def valet_quotes(date):
    """Source B inputs. Returns (quote_date, {series: yield as a decimal})."""
    series = ",".join(list(TBILL_SERIES) + list(BOND_SERIES))
    text = fetch(VALET_URL.format(series=series, start=window_start(date), end=date))
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    (RAW_DIR / f"valet_{date}.json").write_text(text)

    best = None
    for obs in json.loads(text)["observations"]:
        have_all = all(name in obs and obs[name].get("v") for name in list(TBILL_SERIES) + list(BOND_SERIES))
        if obs["d"] <= date and have_all:
            best = obs
    if best is None:
        raise RuntimeError(f"Valet has no complete set of quotes on or before {date}")
    quotes = {}
    for name in list(TBILL_SERIES) + list(BOND_SERIES):
        quotes[name] = float(best[name]["v"]) / 100
    return best["d"], quotes


# --- Bootstrap (Source B) -----------------------------------------------------

def tbill_zero_rate(simple_yield, t):
    # Canadian T-bill yields are simple interest on an act/365 basis:
    # price = 1 / (1 + y * t). The continuous zero rate z solves exp(-z t) = price.
    return math.log(1 + simple_yield * t) / t


def par_bond_price(tenors, zero_rates, maturity, coupon_rate):
    """Price per 100 of a bond paying coupon_rate / 2 every 6 months, off a zero curve."""
    price = 0.0
    for t in np.arange(0.5, maturity + 1e-9, 0.5):
        z = np.interp(t, tenors, zero_rates)
        price += 100 * coupon_rate / 2 * math.exp(-z * t)
    z_end = np.interp(maturity, tenors, zero_rates)
    return price + 100 * math.exp(-z_end * maturity)


def bootstrap(quotes):
    """Zero curve (tenors, zero_rates) from T-bill yields and benchmark par yields.

    1. Each T-bill gives one zero rate directly.
    2. Each benchmark yield is read as the coupon of a semi-annual bond that
       prices at par (100). Going from short to long, the coupons that fall before
       the last known tenor are discounted off the curve so far; the zero rate at
       the new maturity is the one number that makes the bond worth exactly 100.
       Coupons between the last known tenor and the new maturity use linear
       interpolation towards that unknown rate, so it is found with a root solver.
    """
    tenors = []
    zero_rates = []
    for name, t in TBILL_SERIES.items():
        tenors.append(t)
        zero_rates.append(tbill_zero_rate(quotes[name], t))

    for name, maturity in BOND_SERIES.items():
        coupon = quotes[name]

        def pricing_error(z_new):
            return par_bond_price(tenors + [maturity], zero_rates + [z_new], maturity, coupon) - 100

        z_new = brentq(pricing_error, -0.05, 0.25, xtol=1e-14)
        tenors.append(maturity)
        zero_rates.append(z_new)
    return np.array(tenors), np.array(zero_rates)


# --- Load or build -----------------------------------------------------------

def processed_path(date):
    return PROCESSED_DIR / f"zero_curve_{date}.csv"


def load_curve(date=PRICING_DATE):
    """The GoC zero curve for the pricing date, from the CSV cache or the Bank of Canada."""
    path = processed_path(date)
    if path.exists():
        df = pd.read_csv(path)
        return Curve(df["tenor"], df["zero_rate"], df["source"].iloc[0], df["curve_date"].iloc[0])

    found = boc_zero_curve(date)
    if found is not None:
        curve_date, tenors, zero_rates = found
        source = "A: BoC zero-coupon yield curve file"
    else:
        curve_date, quotes = valet_quotes(date)
        tenors, zero_rates = bootstrap(quotes)
        source = "B: BoC Valet T-bills + benchmark bonds, bootstrapped"

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({
        "tenor": tenors,
        "zero_rate": zero_rates,
        "source": source,
        "curve_date": curve_date,
    }).to_csv(path, index=False, float_format="%.10f")
    return Curve(tenors, zero_rates, source, curve_date)


if __name__ == "__main__":
    curve = load_curve()
    print(f"source: {curve.source}; curve date {curve.curve_date} "
          f"(requested {PRICING_DATE}); {len(curve.tenors)} tenors, "
          f"{curve.tenors[0]:g}y to {curve.tenors[-1]:g}y")
