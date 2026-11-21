# Note Rules — TD Canada Utilities 200 AR Autocallable Coupon Notes, Series 3686F

Plain-English rules for the note, written before any code. Every rule in `note.py` and `index.py` must match this file.

**Sources**
- TD investor summary, Series 3686F (dated Sept 15, 2026): https://notes.tdsecurities.com/api/v1/notes/file/17398/investor_summary/EN
- TD pricing supplement, Series 3686F (dated Sept 15, 2026)
- Solactive Canada Utilities 200 AR Index guideline, Version 1, Dec 2, 2025 (formula §4.1, dates §6): https://www.solactive.com/downloads/Guideline-Solactive-Canada-Utilities-200-AR-Index.pdf
- Opening level: closing level on Sept 25, 2026, published on notes.tdsecurities.com (not in the pricing supplement, which predates it)

---

## 1. Key dates

| Item | Value |
|---|---|
| Issue / initial valuation date | Sept 25, 2026 |
| Opening level ($I_0$) | **4,031.74** (AR index close on Sept 25, 2026, Solactive index page) |
| Auto-call level ($1.05\,I_0$) | **4,233.327** (a close of 4,233.33 calls; 4,233.32 doesn't) |
| Barrier / coupon level ($0.75\,I_0$) | **3,023.805** (a close of 3,023.81 pays; 3,023.80 doesn't) |
| Valuation dates | 84, monthly, Oct 21, 2026 to Sept 26, 2033 |
| Payment dates | Use TD's published list of Coupon Dates (do not derive them with a business-day rule). Most are about 4 business days after the valuation date, but the last valuation date (Sept 26, 2033) is paid on Oct 3, 2033 |
| Auto-call dates | Same as the Coupon Dates from $k = 12$ on (first: Sept 27, 2027; last: Oct 3, 2033, which is also the Maturity Date) |
| Maturity | Oct 3, 2033 |

The two levels above are for reference only. In the code and the sheet, always compute them from $I_0$ ($0.75\,I_0$, $1.05\,I_0$); never type them in.

## 2. Tests on each valuation date

Let $k = 1, \dots, 84$ be the valuation dates, $I_k$ the AR index close on date $k$, and

$$
R_k = \frac{I_k}{I_0} - 1
$$

The coupon and the auto-call are **two separate tests** on the same valuation date, as in TD's documents. Run both while the note is still live. Per $100 of principal:

1. **Coupon test ($k = 1, \dots, 84$):** if $I_k \ge 0.75\,I_0$ (i.e. $R_k \ge -25\%$), pay **$0.70** on Coupon Date $k$. Otherwise pay $0 for that month. Missed coupons are never paid later (no memory).
2. **Auto-call test ($k = 12, \dots, 83$):** if $I_k \ge 1.05\,I_0$, **also** pay the **$100** redemption on Coupon Date $k$. The note ends; nothing is paid after this date. On date 84 there is no call test: the note matures (§3).

A call on date $k$ does not cancel the coupon for date $k$: the coupon is only lost if the note was called on an **earlier** date.

## 3. Maturity redemption (date $k = 84$, if not called on dates 12 to 83)

This section gives the **redemption amount only**. The final coupon, if any, comes from test 1 in §2.

| Final level | Redemption paid on Oct 3, 2033 |
|---|---|
| $I_{84} \ge 0.75\,I_0$ | $100 |
| $I_{84} < 0.75\,I_0$ | $\max\!\left(100 \cdot \dfrac{I_{84}}{I_0},\ 1\right)$ |

- The 75% barrier is checked **only** on the final valuation date. Falling below 75% mid-term only costs that month's coupon.
- Because the coupon threshold and the barrier are both 75%, at maturity you either get your principal **and** the last coupon, or neither.
- Minimum redemption is $1 per $100 note.

**Classification for summary statistics:** a close at or above $1.05\,I_0$ on date 84 is treated as **maturity**, not as an early call: it pays principal plus the last coupon ($100.70 on Oct 3, 2033) under the first row of the table above. TD also lists Oct 3, 2033 as an auto-call date, but the cash flow is the same either way. "Called early" means called on one of dates 12 to 83; "matured" means reached date 84.

## 4. How the index is calculated

The underlying is the **Solactive Canada Utilities 200 AR Index**. It is built from the **Solactive Canada Utilities Index TR** (gross total return, dividends reinvested), then a fixed 200 points per year is subtracted.

On each TSX trading day $t$:

$$
I_t = I_{t-1} \cdot \frac{UI_t}{UI_{t-1}} - 200 \cdot \frac{DC_{t,t-1}}{360}
$$

- $UI_t$: total-return index level on day $t$
- $DC_{t,t-1}$: calendar days from the previous trading day (excluded) to today (included). A normal weekday is 1; a Monday is 3.
- 360-day basis, so a full calendar year deducts $200 \times 365/360 \approx 202.8$ points.
- The deduction is in **points**, so its percentage size grows as the index falls.
- Calculation days are days the TSX is open. The index level is rounded to 2 decimals each day (§4.2).
- If the index ever reaches zero or below, Solactive terminates it.
- Levels before the index's launch date are backtested, not real.

**Example:** index at 4,200 and the TR index flat over a weekend.

$$
\text{Monday deduction} = 200 \times \frac{3}{360} = 1.67 \text{ points}, \qquad \text{normal day} = 200 \times \frac{1}{360} = 0.56 \text{ points}
$$

## 5. Numbers from the documents

| Number | Value | Source |
|---|---|---|
| AR index level, Aug 31, 2026 | 4,198.56 | TD investor summary |
| Decrement as % of that level | 4.76% / yr | TD investor summary |
| Target index trailing dividend yield | 3.57% | TD investor summary |
| Total decrement over the term | ≈ 1,405 points (33.46% of the Aug 31 level) | TD investor summary |
| Same, from this file's formula | ≈ 1,420 points ($200 \times$ calendar days Sept 25, 2026 → Sept 26, 2033 $/360$) | Calculated; TD likely counts days slightly differently |
| TD initial estimated value | $96.34 per $100 (as of Sept 15, 2026) | Pricing supplement, p. 2 |
| Independent agent fee | up to 0.15%, included in the $100 price; no selling commission | Pricing supplement, p. 2 |
| TD senior debt ratings | A+ (S&P), AA (DBRS), Aa1 (Moody's) | Pricing supplement, p. 12 |
| Decrement as % of opening level | $200 / 4{,}031.74 = 4.96\%$ / yr | Calculated |
| Target index (TR) launch date | July 28, 2020 | Pricing supplement, p. 25 |
| AR index live date | Dec 2, 2025 (levels before this are backtested) | Solactive guideline, §6 |
| AR index backtest start date | Nov 28, 2019 | Solactive guideline, §6 |
TD's sample calculations use 4,198.56 (the Aug 31 level) as an illustrative start, which gives 4,408.49 / 3,148.92. The real levels use the opening level in §1.

## 6. Simplifications in the model

- TD credit risk is handled with a credit spread when discounting, not a default simulation.
- Market disruption events and postponed valuation dates are ignored.
- Trading-day calendar: use a TSX holiday calendar if available, otherwise weekdays only.
