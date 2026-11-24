"""Historical replay: what a Series 3686F-style note would have paid if issued in a past month.

For one issue date and one proxy ETF:
  - the AR path starts at AR0 = 4031.74 on the issue date and follows the proxy's
    adjusted closes with the rules.md section 4 daily rule (proxy.build_proxy_ar,
    on the proxy's own trading days, so real holidays are included);
  - issue date for a month = the last trading day on or before the 25th;
  - valuation date k (1..84) = the last trading day on or before issue date + k months;
  - payment date k = valuation date k + 4 business days (the proxy's trading days
    stand in for business days). This is the rule behind TD's Coupon Dates in
    schedule.py, maturity included;
  - cash flows come from note.payoff, the function the pricer is tested against;
  - IRR per $100 uses the Excel XIRR convention: sum CF / (1 + irr)^(days / 365) = 0.
"""
import numpy as np
import pandas as pd
from scipy.optimize import brentq

from data import goc_7y
from note import NoteTerms, payoff, summarize
from proxy import build_proxy_ar
from vol import annualized_vol

AR0 = 4031.74
ISSUE_DAY = 25
PAYMENT_LAG = 4          # business days from valuation date to payment date
GOC_MAX_AGE_DAYS = 7     # use a GoC yield at most this many days before the issue date

# ZUT's management expense ratio. Not stated anywhere in the repo, so this is an
# assumption, used only for the fee-sensitivity run (add_back_mer=True).
MER_ASSUMED = 0.0061


def last_on_or_before(trading_days, date):
    """The last trading day on or before date, or None if there is none."""
    earlier = trading_days[trading_days <= date]
    if len(earlier) == 0:
        return None
    return earlier[-1]


def issue_date_for_month(trading_days, year, month):
    """The last trading day on or before the 25th of that month."""
    target = pd.Timestamp(year, month, ISSUE_DAY)
    day = last_on_or_before(trading_days, target)
    if day is None or day.year != year or day.month != month:
        raise ValueError(f"no trading day in {year}-{month:02d} on or before the 25th")
    return day


def add_business_days(trading_days, date, n):
    """The n-th business day after date.

    Uses the proxy's trading days; past the end of the data, plain weekdays.
    """
    later = trading_days[trading_days > date]
    if len(later) >= n:
        return later[n - 1]
    start = trading_days[-1] if len(later) > 0 else date
    extra = pd.bdate_range(start + pd.Timedelta(days=1), periods=n - len(later))
    return extra[-1]


def replay_schedule(prices, issue_date, terms=NoteTerms()):
    """One row per valuation date k = 1..84, as a DataFrame.

    Columns: k, valuation_date, payment_date, ar_level. Valuation dates after the
    end of the data are left blank (NaT, and NaN level). The AR path runs to the
    last observed valuation date even if the note is called earlier, so all
    observed levels can be checked.
    """
    trading_days = prices.index
    issue_date = pd.Timestamp(issue_date)
    if issue_date not in trading_days:
        raise ValueError(f"issue date {issue_date.date()} is not a trading day of the proxy")

    rows = []
    for k in range(1, terms.n_obs + 1):
        target = issue_date + pd.DateOffset(months=k)
        if target > trading_days[-1]:
            rows.append({"k": k, "valuation_date": pd.NaT, "payment_date": pd.NaT})
            continue
        vdate = last_on_or_before(trading_days, target)
        pdate = add_business_days(trading_days, vdate, PAYMENT_LAG)
        rows.append({"k": k, "valuation_date": vdate, "payment_date": pdate})
    table = pd.DataFrame(rows)

    observed = table["valuation_date"].dropna()
    table["ar_level"] = np.nan
    if len(observed) > 0:
        ar = build_proxy_ar(prices, AR0, issue_date, observed.iloc[-1])
        for i in observed.index:
            table.loc[i, "ar_level"] = ar[table.loc[i, "valuation_date"]]
    return table


def with_mer_added_back(prices, mer=MER_ASSUMED):
    """Prices with the ETF's MER added back: each day's return grows by (1 + mer)^(days / 365)."""
    days = (prices.index - prices.index[0]).days.to_numpy(dtype=float)
    return prices * (1 + mer) ** (days / 365.0)


def hold_return(prices, start, end):
    """Annualized return of holding the proxy from start to end, days / 365 like the IRR."""
    days = (pd.Timestamp(end) - pd.Timestamp(start)).days
    growth = prices[pd.Timestamp(end)] / prices[pd.Timestamp(start)]
    return float(growth ** (365.0 / days) - 1)


def reinvested_return(dates, amounts, rate, start, end, principal=100.0):
    """Annualized return on principal invested at start, with every cash flow
    reinvested at rate (annual effective) until end.

    Each cash flow grows by (1 + rate)^((end - date) / 365). A cash flow paid
    after end (the maturity payment, a few days after the last valuation date)
    is discounted back the same way.
    """
    end = pd.Timestamp(end)
    value = 0.0
    for date, amount in zip(dates, amounts):
        days = (end - pd.Timestamp(date)).days
        value += amount * (1 + rate) ** (days / 365.0)
    years = (end - pd.Timestamp(start)).days / 365.0
    return float((value / principal) ** (1 / years) - 1)


def xirr(dates, amounts):
    """Annual IRR with the Excel XIRR convention, solved with brentq."""
    dates = pd.to_datetime(pd.Series(dates))
    days = (dates - dates.iloc[0]).dt.days.to_numpy(dtype=float)
    amounts = np.asarray(amounts, dtype=float)

    def npv(rate):
        return float(np.sum(amounts / (1 + rate) ** (days / 365.0)))

    return brentq(npv, -0.9999, 10.0, xtol=1e-12)


def goc_at(goc, date):
    """Annual effective GoC 7y on date, or the last value within GOC_MAX_AGE_DAYS before it.

    Returns (value, source), or (None, None) if nothing covers the date.
    """
    window = goc[(goc.index <= date) & (goc.index >= date - pd.Timedelta(days=GOC_MAX_AGE_DAYS))]
    if len(window) == 0:
        return None, None
    return float(window["effective"].iloc[-1]), window["source"].iloc[-1]


def note_cash_flows(schedule, terms=NoteTerms()):
    """note.payoff on the valuation-date levels.

    Levels after the end of the data are NaN. Every comparison with NaN is False,
    so a NaN month pays nothing and cannot trigger a call; payoff works month by
    month, so the observed months' cash flows are exactly those of the full note.
    Returns (flows, called): the (k, cash_flow) list up to the last observed month,
    and whether the note was called. payoff only stops before month 84 on a call.
    """
    levels = list(schedule["ar_level"])
    flows = payoff(levels, AR0, terms)
    called = flows[-1][0] < terms.n_obs
    n_observed = int(schedule["ar_level"].notna().sum())
    kept = []
    for k, amount in flows:
        if k <= n_observed:
            kept.append((k, amount))
    return kept, called


def replay_note(prices, issue_date, proxy_name, goc=None, terms=NoteTerms(),
                add_back_mer=False, mer=MER_ASSUMED):
    """Replay one note issued on issue_date. Returns a dict.

    status is "called", "matured", or "live" (not called and the 84th valuation
    date is after the end of the data). A live note has no redemption or IRR;
    its coupons and cash are those paid so far.
    add_back_mer=True adds the ETF's MER back to the daily return first (the
    decrement and everything else are unchanged).
    """
    if goc is None:
        goc = goc_7y()
    if add_back_mer:
        prices = with_mer_added_back(prices, mer)
    issue_date = pd.Timestamp(issue_date)
    schedule = replay_schedule(prices, issue_date, terms)
    flows, called = note_cash_flows(schedule, terms)
    # end_k = 0: issued less than a month before the end of the data.
    end_k = 0
    if len(flows) > 0:
        end_k = flows[-1][0]
    if called:
        status = "called"
    elif end_k == terms.n_obs:
        status = "matured"
    else:
        status = "live"

    total_cash = 0.0
    for _, amount in flows:
        total_cash += amount
    if status == "live":
        # Every month so far pays either 0 or one coupon.
        coupons_paid = 0
        for _, amount in flows:
            if amount > 0:
                coupons_paid += 1
    else:
        coupons_paid = summarize(flows, terms)["coupons_paid"]
    total_coupons = coupons_paid * terms.principal * terms.coupon_rate

    goc_value, goc_source = goc_at(goc, issue_date)

    # Realized vol and lowest level: issue date to the last valuation date the
    # note used (the call month, month 84, or the last observed month if live).
    # Left blank if no valuation date has passed yet.
    realized_vol = None
    min_level_pct = None
    if end_k > 0:
        last_vdate = schedule.loc[end_k - 1, "valuation_date"]
        window = prices[(prices.index >= issue_date) & (prices.index <= last_vdate)]
        realized_vol = annualized_vol(window.values)
        min_level_pct = float(100 * schedule["ar_level"].iloc[:end_k].min() / AR0)

    result = {
        "proxy": proxy_name,
        "issue_date": issue_date.date().isoformat(),
        "status": status,
        "call_month": end_k if called else None,
        "coupons_paid": coupons_paid,
        "total_coupons": round(total_coupons, 2),
        "redemption": None,
        "total_cash": round(total_cash, 2),
        "irr": None,
        "goc_7y_at_issue": goc_value,
        "goc_source": goc_source,
        "irr_minus_goc": None,
        "realized_vol": realized_vol,
        "min_level_pct": min_level_pct,
        "lost_money": None,
        "capital_loss": None,
        "hold_return": None,
        "irr_minus_hold": None,
        "realized_drift_minus_decrement": None,
        "hold_return_7y": None,
        "note_return_7y": None,
        "note_minus_hold_7y": None,
    }
    if status == "live":
        return result

    # Rounded to the cent: total_cash - total_coupons carries float noise
    # (99.99999999 for a full redemption), which would flag a false capital loss.
    redemption = round(total_cash - total_coupons, 2)
    dates = [issue_date]
    amounts = [-terms.principal]
    for k, amount in flows:
        if amount != 0:
            dates.append(schedule.loc[k - 1, "payment_date"])
            amounts.append(amount)
    irr = xirr(dates, amounts)
    result["redemption"] = redemption
    result["irr"] = irr
    if goc_value is not None:
        result["irr_minus_goc"] = irr - goc_value
    result["lost_money"] = irr < 0
    result["capital_loss"] = redemption < terms.principal

    # Holding the ETF over the same window: issue date to the last valuation
    # date. The decrement as a yield at issue is 200 / 4031.74 = 4.96%.
    held = hold_return(prices, issue_date, last_vdate)
    result["hold_return"] = held
    result["irr_minus_hold"] = irr - held
    result["realized_drift_minus_decrement"] = held - terms.decrement_points / AR0

    # Same 7 years for both: issue date to the 84th valuation date, only when
    # that date is inside the data. The note's cash flows are reinvested at the
    # GoC 7y yield at issue until then; skipped if there is no GoC yield.
    end_7y = schedule.loc[terms.n_obs - 1, "valuation_date"]
    if pd.notna(end_7y):
        held_7y = hold_return(prices, issue_date, end_7y)
        result["hold_return_7y"] = held_7y
        if goc_value is not None:
            note_7y = reinvested_return(dates[1:], amounts[1:], goc_value, issue_date, end_7y,
                                        terms.principal)
            result["note_return_7y"] = note_7y
            result["note_minus_hold_7y"] = note_7y - held_7y
    return result


def issue_months(trading_days):
    """(year, month) for every month that has an issue date in the data.

    From the first month with a trading day on or before the 25th, to the last
    month whose 25th is on or before the last day of data (a later month's
    issue date is not known yet).
    """
    months = []
    month = pd.Timestamp(trading_days[0].year, trading_days[0].month, 1)
    while month + pd.Timedelta(days=ISSUE_DAY - 1) <= trading_days[-1]:
        day = last_on_or_before(trading_days, month + pd.Timedelta(days=ISSUE_DAY - 1))
        if day is not None and day.year == month.year and day.month == month.month:
            months.append((month.year, month.month))
        month = month + pd.DateOffset(months=1)
    return months


def replay_all(prices, proxy_name, proxy_type, goc=None, add_back_mer=False, mer=MER_ASSUMED):
    """replay_note for every issue month of one proxy. Returns a list of dicts.

    Each dict is replay_note's result with proxy_type and issue_year added.
    """
    if goc is None:
        goc = goc_7y()
    rows = []
    for year, month in issue_months(prices.index):
        issue_date = issue_date_for_month(prices.index, year, month)
        result = replay_note(prices, issue_date, proxy_name, goc=goc,
                             add_back_mer=add_back_mer, mer=mer)
        row = {"proxy": result["proxy"], "proxy_type": proxy_type,
               "issue_date": result["issue_date"], "issue_year": year}
        for key, value in result.items():
            row[key] = value
        rows.append(row)
    return rows
