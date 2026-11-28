"""Daily grid and the 84 monthly valuation dates for Series 3686F.

Run from the repo root:
    python3 src/schedule.py
"""
import numpy as np
import pandas as pd

STRIKE_DATE = "2026-09-25"       # initial valuation date
FINAL_DATE = "2033-09-26"        # final valuation date

# TD investor summary, p.2, "Valuation Dates" (84 dates). They are not
# listed in rules.md or docs/terms.md.
TD_VALUATION_DATES = [
    "2026-10-21", "2026-11-23", "2026-12-21", "2027-01-21", "2027-02-22", "2027-03-22",
    "2027-04-21", "2027-05-21", "2027-06-21", "2027-07-21", "2027-08-23", "2027-09-21",
    "2027-10-21", "2027-11-22", "2027-12-21", "2028-01-21", "2028-02-22", "2028-03-21",
    "2028-04-21", "2028-05-23", "2028-06-21", "2028-07-21", "2028-08-21", "2028-09-21",
    "2028-10-23", "2028-11-21", "2028-12-21", "2029-01-22", "2029-02-21", "2029-03-21",
    "2029-04-23", "2029-05-22", "2029-06-21", "2029-07-23", "2029-08-21", "2029-09-21",
    "2029-10-22", "2029-11-21", "2029-12-21", "2030-01-22", "2030-02-21", "2030-03-21",
    "2030-04-22", "2030-05-21", "2030-06-21", "2030-07-22", "2030-08-21", "2030-09-23",
    "2030-10-21", "2030-11-21", "2030-12-23", "2031-01-21", "2031-02-21", "2031-03-21",
    "2031-04-21", "2031-05-21", "2031-06-23", "2031-07-21", "2031-08-21", "2031-09-22",
    "2031-10-21", "2031-11-21", "2031-12-22", "2032-01-21", "2032-02-23", "2032-03-22",
    "2032-04-21", "2032-05-21", "2032-06-21", "2032-07-21", "2032-08-23", "2032-09-21",
    "2032-10-21", "2032-11-22", "2032-12-21", "2033-01-21", "2033-02-22", "2033-03-21",
    "2033-04-21", "2033-05-24", "2033-06-21", "2033-07-21", "2033-08-22", "2033-09-26",
]

# TD investor summary, p.2, "Coupon Dates" (84 dates): payment date for the
# coupon and any call or maturity redemption on valuation date k. Mostly 4
# business days after the valuation date (5-6 around holidays); the last one,
# 2033-10-03, is the Maturity Date.
TD_PAYMENT_DATES = [
    "2026-10-27", "2026-11-27", "2026-12-29", "2027-01-27", "2027-02-26", "2027-03-29",
    "2027-04-27", "2027-05-28", "2027-06-25", "2027-07-27", "2027-08-27", "2027-09-27",
    "2027-10-27", "2027-11-26", "2027-12-29", "2028-01-27", "2028-02-28", "2028-03-27",
    "2028-04-27", "2028-05-29", "2028-06-27", "2028-07-27", "2028-08-25", "2028-09-27",
    "2028-10-27", "2028-11-27", "2028-12-29", "2029-01-26", "2029-02-27", "2029-03-27",
    "2029-04-27", "2029-05-28", "2029-06-27", "2029-07-27", "2029-08-27", "2029-09-27",
    "2029-10-26", "2029-11-27", "2029-12-31", "2030-01-28", "2030-02-27", "2030-03-27",
    "2030-04-26", "2030-05-27", "2030-06-27", "2030-07-26", "2030-08-27", "2030-09-27",
    "2030-10-25", "2030-11-27", "2030-12-31", "2031-01-27", "2031-02-27", "2031-03-27",
    "2031-04-25", "2031-05-27", "2031-06-27", "2031-07-25", "2031-08-27", "2031-09-26",
    "2031-10-27", "2031-11-27", "2031-12-30", "2032-01-27", "2032-02-27", "2032-03-29",
    "2032-04-27", "2032-05-28", "2032-06-25", "2032-07-27", "2032-08-27", "2032-09-27",
    "2032-10-27", "2032-11-26", "2032-12-29", "2033-01-27", "2033-02-28", "2033-03-25",
    "2033-04-27", "2033-05-30", "2033-06-27", "2033-07-27", "2033-08-26", "2033-10-03",
]


def business_day_grid(start=STRIKE_DATE, end=FINAL_DATE):
    """Weekdays from start to end, both included.

    TODO: drop TSX holidays (needs a TSX holiday calendar). Until then every
    weekday is an index day, which slightly changes some d_t values but not
    the total decrement, since d_t counts calendar days.
    """
    return pd.bdate_range(start, end)


def day_counts(grid):
    """Calendar days between consecutive grid dates (Fri -> Mon = 3)."""
    return np.diff(grid.values).astype("timedelta64[D]").astype(int)


def valuation_dates(grid, dates=TD_VALUATION_DATES):
    """Map each valuation date to the nearest grid date on or before it."""
    mapped = []
    for d in pd.to_datetime(dates):
        on_or_before = grid[grid <= d]
        mapped.append(on_or_before[-1])
    return pd.DatetimeIndex(mapped)


def payment_year_fractions(pricing_date=STRIKE_DATE, dates=TD_PAYMENT_DATES):
    """Years from the pricing date to each payment date: calendar days / 365."""
    days = (pd.to_datetime(dates) - pd.Timestamp(pricing_date)).days
    return np.asarray(days, dtype=float) / 365.0


if __name__ == "__main__":
    grid = business_day_grid()
    counts = day_counts(grid)
    vdates = valuation_dates(grid)
    moved = int((vdates != pd.to_datetime(TD_VALUATION_DATES)).sum())
    print(f"grid: {len(grid)} days, {grid[0].date()} to {grid[-1].date()}, "
          f"{counts.sum()} calendar days")
    print(f"valuation dates: {len(vdates)} ({moved} moved to an earlier grid date)")
    print("first 3:", [d.date().isoformat() for d in vdates[:3]])
    print("last 3: ", [d.date().isoformat() for d in vdates[-3:]])
    t_pay = payment_year_fractions()
    print(f"payment dates: {len(TD_PAYMENT_DATES)}, first {TD_PAYMENT_DATES[0]} "
          f"(t = {t_pay[0]:.4f}), last {TD_PAYMENT_DATES[-1]} (t = {t_pay[-1]:.4f})")
