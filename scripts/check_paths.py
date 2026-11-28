"""Check tests/fixtures/td_example_paths.csv against TD's example tables, row by row.

Reads the four example tables straight from the investor summary PDF and
compares every closing level with the CSV. Matching totals is not enough:
a typo in a level that stays on the same side of the 75% / 105% lines
would not change any total.

Also checks the PDF against itself: each printed coupon must agree with the
"close >= 0.75 * I0" rule, and each printed return with its printed level.

Needs pypdf (pip install pypdf). Run from the repo root:
    python3 scripts/check_paths.py
"""
import csv
import re
import sys
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "TDN7464 TD PAR Cdn Utils 200 AR Index Autocallable Cpn s3686F_IS.pdf"
CSV = ROOT / "tests" / "fixtures" / "td_example_paths.csv"

I0 = 4198.56                          # opening level used in TD's examples
PAGES = {1: 5, 2: 7, 3: 9, 4: 10}     # example number -> PDF page (1-indexed)
ROW = re.compile(r"^(\d{1,2})\s+([\d,]+\.\d{2})\s+(-?[\d.]+)%\s+\$([\d,]+\.\d{2})")


def num(s):
    return float(s.replace(",", ""))


def read_pdf(pdf):
    reader = PdfReader(pdf)
    td = {}
    for ex, page in PAGES.items():
        rows = {}
        for line in reader.pages[page - 1].extract_text().splitlines():
            m = ROW.match(line.strip())
            if m:
                rows[int(m.group(1))] = (num(m.group(2)), float(m.group(3)), num(m.group(4)))
        td[ex] = rows
        print(f"example {ex}: {len(rows)} rows read from PDF page {page}")
    return td


def read_csv(path):
    paths = {ex: {} for ex in PAGES}
    with open(path) as f:
        for rec in csv.DictReader(f):
            for ex in paths:
                if rec[f"ex{ex}"]:
                    paths[ex][int(rec["k"])] = float(rec[f"ex{ex}"])
    return paths


def main():
    td, mine = read_pdf(PDF), read_csv(CSV)
    bad = 0
    for ex in PAGES:
        if set(mine[ex]) != set(td[ex]):
            print(f"ex{ex}: months differ (csv {len(mine[ex])}, pdf {len(td[ex])})")
            bad += 1
        for k, (level, ret, coupon) in sorted(td[ex].items()):
            if mine[ex].get(k) != level:
                print(f"ex{ex} k={k}: csv {mine[ex].get(k)} vs PDF {level}")
                bad += 1
            if abs((level / I0 - 1) * 100 - ret) > 0.0006:
                print(f"ex{ex} k={k}: PDF level {level} vs PDF return {ret}%")
                bad += 1
            if coupon != (700.0 if level >= 0.75 * I0 else 0.0):
                print(f"ex{ex} k={k}: PDF coupon {coupon} breaks the 75% rule")
                bad += 1
    print("mismatches:", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
