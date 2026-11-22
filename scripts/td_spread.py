"""TD's market credit spread around the pricing date, from its US-dollar senior bonds.

Source: SEC EDGAR, The Toronto-Dominion Bank (CIK 947263), pricing term sheets
(form FWP) for fixed-rate Senior Medium-Term Notes. Each term sheet states the
re-offer spread over the benchmark US Treasury ("Spread to Treasury Benchmark").
Floating-rate notes and structured notes are left out.

Window: trade dates 2026-06-01 to 2026-11-30; widened to 2026-01-01 if empty.
The 7-year spread is interpolated linearly in term to the note's 7.03 years.

Caveats (stated, not adjusted for):
 1. USD spreads over US Treasuries stand in for TD's CAD spread over GoC bonds.
 2. New-issue spreads include a small new-issue premium over secondary levels.
 3. These bonds are bail-inable. Canadian bail-in rules exclude structured notes
    such as Series 3686F, so the right spread for the note is slightly lower.

Cross-check (does not change the estimate): FRED ICE BofA US Corporate A and
AA option-adjusted spreads on the pricing date. FRED refuses some scripted
downloads, so a saved copy in data/raw/td_bonds/ is used when that happens.

Run from the repo root:
    python3 scripts/td_spread.py
Saves data/processed/td_credit_spread.csv; raw filings in data/raw/td_bonds/.
"""
import html
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "td_bonds"
OUT = ROOT / "data" / "processed" / "td_credit_spread.csv"

USER_AGENT = "Paul Shyamala p4reddy@uwaterloo.ca"     # SEC asks for a name and email
CIK = "0000947263"
SEARCH_URL = "https://efts.sec.gov/LATEST/search-index"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/947263/{folder}/{filename}"
QUERIES = ['"Senior Medium-Term Notes"', '"bail-inable"']

PRICING_DATE = pd.Timestamp("2026-09-25")
NOTE_TERM_YEARS = 7.03
WINDOW = ("2026-06-01", "2026-11-30")
WIDE_WINDOW = ("2026-01-01", "2026-11-30")

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd=2026-09-15&coed=2026-10-02"
FRED_SERIES = {"BAMLC0A3CA": "ICE BofA US Corporate A OAS",
               "BAMLC0A2CAA": "ICE BofA US Corporate AA OAS"}


def get(url, user_agent=USER_AGENT):
    time.sleep(0.25)                            # stay under 5 requests per second
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8", errors="ignore")


def search_term_sheets(start, end):
    """(file_date, adsh, filename) of TD FWPs matching any query in the window."""
    found = set()
    for query in QUERIES:
        params = urllib.parse.urlencode({"q": query, "forms": "FWP", "ciks": CIK,
                                         "dateRange": "custom", "startdt": start, "enddt": end})
        for hit in json.loads(get(f"{SEARCH_URL}?{params}"))["hits"]["hits"]:
            adsh, filename = hit["_id"].split(":")
            found.add((hit["_source"]["file_date"], adsh, filename))
    return sorted(found)


def filing_text(adsh, filename):
    path = RAW_DIR / f"{adsh}_{filename}"
    if path.exists():
        raw = path.read_text(encoding="utf-8")
    else:
        url = ARCHIVE_URL.format(folder=adsh.replace("-", ""), filename=filename)
        raw = get(url)
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(raw, encoding="utf-8")
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text)))


DATE = r"([A-Z][a-z]+ \d{1,2}, \d{4})"


def find(pattern, text):
    match = re.search(pattern, text)
    return match.group(1) if match else None


def parse_bond(adsh, filename, file_date):
    """One fixed-rate senior bond, or None if the filing is not one."""
    text = filing_text(adsh, filename)
    title = find(r"(US\$[\d,]+ [^ ]*% SENIOR MEDIUM-TERM NOTES[^,]*, SERIES \w+, DUE \d{4})", text)
    if title is None:                           # floating rate or not a senior bond term sheet
        return None
    trade = find(r"Trade Date: " + DATE, text)
    maturity = find(r"Maturity Date: " + DATE, text)
    spread = find(r"Spread to Treasury Benchmark: \+?(\d+) basis points", text)
    coupon = find(r"Interest Rate: ([\d.]+)%", text)
    if not (trade and maturity and spread and coupon):
        print(f"  extraction failed, skipped: {file_date} {adsh} {filename}")
        return None
    trade_date = datetime.strptime(trade.replace(",", ""), "%B %d %Y")
    maturity_date = datetime.strptime(maturity.replace(",", ""), "%B %d %Y")
    return {
        "pricing_date": trade_date.date().isoformat(),
        "maturity_date": maturity_date.date().isoformat(),
        "term_years": (maturity_date - trade_date).days / 365.25,
        "coupon_pct": float(coupon),
        "spread_bp": int(spread),
        "bail_inable": "yes" if "bail-inable notes" in text else "no",
        "issue": title,
        "filing_url": ARCHIVE_URL.format(folder=adsh.replace("-", ""), filename=filename),
    }


def collect(window):
    bonds = []
    for file_date, adsh, filename in search_term_sheets(*window):
        bond = parse_bond(adsh, filename, file_date)
        if bond and window[0] <= bond["pricing_date"] <= window[1]:
            bonds.append(bond)
    return pd.DataFrame(bonds).sort_values(["pricing_date", "term_years"]).reset_index(drop=True) \
        if bonds else pd.DataFrame()


def estimate_7y(bonds):
    """Linear interpolation in term to NOTE_TERM_YEARS.

    Uses the trade date closest to the pricing date if its bonds bracket the
    note's term (one consistent market snapshot); otherwise all bonds found.
    Returns (spread_bp, rounded, method, bonds used).
    """
    days_away = (pd.to_datetime(bonds["pricing_date"]) - PRICING_DATE).abs()
    closest = bonds[days_away == days_away.min()]
    if closest["term_years"].min() <= NOTE_TERM_YEARS <= closest["term_years"].max():
        used = closest
    else:
        used = bonds
    used = used.sort_values("term_years")
    if used["term_years"].nunique() == 1:
        value = float(used["spread_bp"].mean())
        method = "single term only: its spread used as is"
    else:
        lower = used[used["term_years"] <= NOTE_TERM_YEARS].iloc[-1]
        upper = used[used["term_years"] >= NOTE_TERM_YEARS].iloc[0] \
            if (used["term_years"] >= NOTE_TERM_YEARS).any() else used.iloc[-1]
        if lower["term_years"] == upper["term_years"]:
            value = float(lower["spread_bp"])
        else:
            value = float(np.interp(NOTE_TERM_YEARS, [lower["term_years"], upper["term_years"]],
                                    [lower["spread_bp"], upper["spread_bp"]]))
        used = pd.DataFrame([lower, upper])
        method = (f"linear in term between {lower['term_years']:.2f}y (+{lower['spread_bp']}bp) "
                  f"and {upper['term_years']:.2f}y (+{upper['spread_bp']}bp)")
    return value, int(round(value)), method, used


def fred_value(series):
    """(date, value in %) on or before the pricing date, from FRED or the saved copy."""
    path = RAW_DIR / f"fred_{series}.csv"
    try:
        text = get(FRED_URL.format(series=series), user_agent="Mozilla/5.0")
        path.write_text(text)
        source = "downloaded"
    except Exception:
        if not path.exists():
            return None, None, "not available"
        text = path.read_text()
        source = "saved copy (FRED refused the scripted download)"
    df = pd.read_csv(pd.io.common.StringIO(text))
    df = df[pd.to_datetime(df.iloc[:, 0]) <= PRICING_DATE]
    last = df.iloc[-1]
    return last.iloc[0], float(last.iloc[1]), source


def main():
    window = WINDOW
    bonds = collect(window)
    if bonds.empty:
        print(f"no fixed-rate senior bonds priced in {window[0]} to {window[1]}; widening")
        window = WIDE_WINDOW
        bonds = collect(window)
    if bonds.empty:
        print("no TD fixed-rate senior bonds found: Part A stops, keep 75bp")
        return

    print(f"TD fixed-rate USD senior bonds priced {window[0]} to {window[1]}: {len(bonds)}")
    for _, b in bonds.iterrows():
        print(f"  {b['pricing_date']}  {b['term_years']:5.2f}y  {b['coupon_pct']:.3f}%  "
              f"T+{b['spread_bp']}bp  bail-inable: {b['bail_inable']}")

    value, rounded, method, used = estimate_7y(bonds)
    print(f"\n7.03-year spread estimate: {value:.1f}bp -> {rounded}bp ({method})")

    print("\nCross-check (FRED, does not change the estimate):")
    fred_rows = []
    for series, label in FRED_SERIES.items():
        date, pct, source = fred_value(series)
        if pct is None:
            print(f"  {label} ({series}): not available")
            continue
        print(f"  {label} ({series}) on {date}: {pct * 100:.0f}bp [{source}]")
        fred_rows.append({"kind": "fred_cross_check", "issue": f"{label} ({series})",
                          "pricing_date": date, "spread_bp": pct * 100})

    print("\nCaveats (not adjusted for): USD spreads used as a proxy for TD's CAD spread over GoC; "
          "new-issue spreads include a small new-issue premium; "
          + ("the bonds are bail-inable while structured notes are exempt from bail-in, so the "
             "note's own spread should be slightly lower."
             if (bonds["bail_inable"] == "yes").all() else "bail-in status varies across bonds."))

    table = bonds.copy()
    table.insert(0, "kind", "bond")
    table["used_in_estimate"] = table["filing_url"].isin(used["filing_url"])
    estimate = {"kind": "estimate_7y", "issue": f"TD 7.03-year USD senior spread ({method})",
                "term_years": NOTE_TERM_YEARS, "spread_bp": rounded,
                "pricing_date": PRICING_DATE.date().isoformat()}
    table = pd.concat([table, pd.DataFrame([estimate]), pd.DataFrame(fred_rows)], ignore_index=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT, index=False, float_format="%.4f")
    print(f"\nsaved {OUT.relative_to(ROOT)}; raw files in {RAW_DIR.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
