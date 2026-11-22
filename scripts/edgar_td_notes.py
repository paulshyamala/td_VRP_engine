"""Collect TD's disclosed estimated values on US autocallable notes from SEC EDGAR.

Source: SEC EDGAR full-text search, The Toronto-Dominion Bank (CIK 947263),
form 424B2, final pricing supplements only (preliminary ones have no final
estimated value). Filings from 2023-01-01 to 2026-11-20.

Selection: barrier notes (like Series 3686F; buffer notes are left out because
they have no final barrier), index / ETF underlyings with a term of 3 years or
more (up to PER_YEAR per filing year), plus a few short single-stock notes as
contrast.

Each filing's HTML is saved under data/raw/edgar/ and reused on later runs.
Fields that cannot be read from a filing are not guessed: the filing is
skipped and listed at the end. Some filings use a second template that states
the coupon per period ($ per $1,000) instead of per annum; those are listed
as failures rather than converted with an assumed payment frequency.

Run from the repo root:
    python3 scripts/edgar_td_notes.py
Saves data/processed/td_us_estimated_values.csv.
"""
import html
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "edgar"
OUT = ROOT / "data" / "processed" / "td_us_estimated_values.csv"

USER_AGENT = "Paul Shyamala p4reddy@uwaterloo.ca"     # SEC asks for a name and email
CIK = "0000947263"
START, END = "2023-01-01", "2026-11-20"
SEARCH_URL = "https://efts.sec.gov/LATEST/search-index"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/947263/{folder}/{filename}"

INDEX_QUERY = '"autocallable" "contingent interest" "Index"'
STOCK_QUERY = '"autocallable" "contingent interest" "common stock"'
YEARS = [2023, 2024, 2025, 2026]
PER_YEAR = 5                 # long index/ETF notes kept per filing year
MIN_TERM_YEARS = 3.0
N_SINGLE_STOCK = 4           # short single-stock notes, one per year
MAX_FETCH_PER_YEAR = 100
MAX_SHORT_TERM_YEARS = 2.1    # single-stock contrast notes: about 2 years or less


# --- Requests (SEC allows up to 10 per second; stay well under 5) -------------

def get(url):
    time.sleep(0.25)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8", errors="ignore")


def search(query):
    """All final 424B2 pricing supplements matching query: list of (date, adsh, filename)."""
    found = []
    start = 0
    while True:
        params = urllib.parse.urlencode({
            "q": query, "forms": "424B2", "ciks": CIK, "dateRange": "custom",
            "startdt": START, "enddt": END, "from": start})
        hits = json.loads(get(f"{SEARCH_URL}?{params}"))["hits"]["hits"]
        if not hits:
            break
        for hit in hits:
            description = (hit["_source"].get("file_description") or "").upper()
            # Final supplements are described "PRICING SUPPLEMENT"; preliminary ones
            # start with PRELIMINARY (sometimes misspelled), so keep only "PRICING...".
            if not description.startswith("PRICING"):
                continue
            adsh, filename = hit["_id"].split(":")
            found.append((hit["_source"]["file_date"], adsh, filename))
        start += len(hits)
    return sorted(set(found))


def filing_text(adsh, filename):
    """Plain text of one filing; the HTML is cached in data/raw/edgar/."""
    path = RAW_DIR / f"{adsh}_{filename}"
    if path.exists():
        raw = path.read_text(encoding="utf-8")
    else:
        raw = get(filing_url(adsh, filename))
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(raw, encoding="utf-8")
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S | re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return re.sub(r"\s+", " ", text)


def filing_url(adsh, filename):
    return ARCHIVE_URL.format(folder=adsh.replace("-", ""), filename=filename)


# --- Extraction ----------------------------------------------------------------

DATE = r"([A-Z][a-z]+ \d{1,2}, \d{4})"


def first(patterns, text):
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    return None


def to_date(s):
    return datetime.strptime(s.replace(",", ""), "%B %d %Y") if s else None


def to_number(s):
    return float(s.replace(",", "")) if s else None


def underlying_type(underlying):
    u = underlying.lower()
    if "common stock" in u or "depositary" in u or "ordinary shares" in u or "class a" in u:
        return "single stock"
    if "etf" in u or "fund" in u or "trust" in u:
        return "index/ETF"
    if "index" in u:
        return "index/ETF"
    return "unknown"


def extract(text):
    row = {}
    title = re.search(r"The Toronto-Dominion Bank \$[\d,]+ (.+?) Linked to (?:the )?(.+?) Due "
                      + DATE, text)
    row["product"] = title.group(1) if title else None
    row["underlying"] = title.group(2) if title else None
    row["pricing_date"] = to_date(first([r"Pricing Date: " + DATE], text))
    row["maturity_date"] = to_date(first([r"Maturity Date: " + DATE], text))
    row["coupon_rate_pa"] = to_number(first([
        r"Contingent Interest Rate:? (?:approximately )?([\d.]+)% per annum",
        r"per annum rate of (?:approximately )?([\d.]+)%",
        r"rate of ([\d.]+)% per annum",
    ], text))
    row["coupon_barrier_pct"] = to_number(first([
        r"Contingent Interest Barrier (?:Value|Level)[^%]{0,120}?equal to ([\d.]+)% of",
        r"Contingent Interest Barrier (?:Value|Level)[^%]{0,120}?([\d.]+)% of (?:the|its) Initial",
    ], text))
    row["final_barrier_pct"] = to_number(first([
        r"(?<!Interest )Barrier (?:Value|Level)[^%]{0,120}?equal to ([\d.]+)% of",
        r"(?<!Interest )Barrier (?:Value|Level)[^%]{0,120}?([\d.]+)% of (?:the|its) Initial",
    ], text))
    row["memory"] = "yes" if "Memory Interest" in text else "no"
    row["estimated_value"] = to_number(first([
        # "The estimated value of your Notes [at the time the terms of your Notes
        # were set] on the Pricing Date was $X per Note"
        r"estimated value of (?:your|the) Notes[^$]{0,120}?on the Pricing Date was \$([\d,]+\.\d{2})",
    ], text))
    row["underwriting_discount"] = to_number(first([
        # Some discounts have more than 2 decimals (e.g. $0.4283, $2.647)
        r"Per Note \$1,000\.00 \$([\d,]+\.\d+)",
        r"Per Note \$1,000\.00 (?:Up to|up to) \$([\d,]+\.\d+)",
    ], text))
    return row


def build_row(date, adsh, filename):
    row = {"filing_date": date, "filing_url": filing_url(adsh, filename)}
    row.update(extract(filing_text(adsh, filename)))
    if row["pricing_date"] and row["maturity_date"]:
        row["term_years"] = (row["maturity_date"] - row["pricing_date"]).days / 365.25
    else:
        row["term_years"] = None
    row["type"] = underlying_type(row["underlying"]) if row["underlying"] else "unknown"
    if row["estimated_value"] is not None:
        row["fee_pct"] = (1000 - row["estimated_value"]) / 10
        row["fee_pct_per_year"] = row["fee_pct"] / row["term_years"] if row["term_years"] else None
    else:
        row["fee_pct"] = None
        row["fee_pct_per_year"] = None
    required = ["underlying", "term_years", "coupon_rate_pa", "coupon_barrier_pct",
                "final_barrier_pct", "estimated_value"]
    row["missing"] = ",".join(name for name in required if row[name] is None)
    return row


# --- Selection -------------------------------------------------------------------

def is_barrier_note(row):
    return row["product"] is not None and "Barrier Notes" in row["product"]


def by_year(candidates):
    groups = {year: [] for year in YEARS}
    for date, adsh, filename in candidates:
        year = int(date[:4])
        if year in groups:
            groups[year].append((date, adsh, filename))
    return groups


def collect():
    rows = []
    failed = []
    seen = set()

    index_candidates = by_year(search(INDEX_QUERY))
    for year in YEARS:
        kept = 0
        for date, adsh, filename in index_candidates[year][:MAX_FETCH_PER_YEAR]:
            if kept == PER_YEAR:
                break
            row = build_row(date, adsh, filename)
            seen.add(adsh)
            if row["type"] != "index/ETF" or not is_barrier_note(row):
                continue
            if row["term_years"] is not None and row["term_years"] < MIN_TERM_YEARS:
                continue
            if row["missing"]:
                failed.append(row)
                continue
            rows.append(row)
            kept += 1

    stock_candidates = by_year(search(STOCK_QUERY))
    for year in YEARS[-N_SINGLE_STOCK:]:
        for date, adsh, filename in stock_candidates[year][:MAX_FETCH_PER_YEAR]:
            if adsh in seen:
                continue
            row = build_row(date, adsh, filename)
            seen.add(adsh)
            if row["type"] != "single stock" or not is_barrier_note(row):
                continue
            if row["term_years"] is None or row["term_years"] > MAX_SHORT_TERM_YEARS:
                continue
            if row["missing"]:
                failed.append(row)
                continue
            rows.append(row)
            break
    return rows, failed


def main():
    rows, failed = collect()
    table = pd.DataFrame(rows)
    columns = ["filing_date", "type", "underlying", "product", "term_years", "coupon_rate_pa",
               "coupon_barrier_pct", "final_barrier_pct", "memory", "estimated_value",
               "underwriting_discount", "fee_pct", "fee_pct_per_year", "pricing_date",
               "maturity_date", "filing_url"]
    table = table[columns].sort_values(["type", "filing_date"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT, index=False, float_format="%.4f", date_format="%Y-%m-%d")

    print(f"collected {len(table)} filings "
          f"({(table['type'] == 'index/ETF').sum()} index/ETF, "
          f"{(table['type'] == 'single stock').sum()} single stock)")
    print(f"saved {OUT.relative_to(ROOT)}; raw HTML in {RAW_DIR.relative_to(ROOT)}/")
    if failed:
        print(f"\n{len(failed)} filings skipped because extraction failed:")
        for row in failed:
            print(f"  {row['filing_date']}  missing: {row['missing']}  {row['filing_url']}")


if __name__ == "__main__":
    main()
