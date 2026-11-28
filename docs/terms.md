# Term Sheet: TD Canada Utilities 200 AR Index-Linked Autocallable Coupon Notes, Series 3686F

Source: Investor Summary dated September 15, 2026 (Fundserv **TDN7464**), pages 1–4.
Underlying: **Solactive Canada Utilities 200 AR Index** (ticker SOLCU200). 4,198.56 is the index close on Aug 31, 2026, which TD uses in its disclosures and sample calculations. It is **not** the Opening Level (see "Opening Level" below).
Pricing supplement (PS): Pricing Supplement No. 2433, dated Sept 15, 2026. PS page numbers are cited as "PS p.X".
Principal: **$100 per Note** (p.4: "$100,000.00 (1,000 Notes)"). Currency: CAD.

## Terms

| # | Term | Value | Page |
|---|------|-------|------|
| 1 | **Coupon barrier** (Payment Threshold) | Underlying Interest Return **≥ −25%**, i.e. Closing Level ≥ **75%** of the Opening Level on that Valuation Date | 2 |
| 2 | **Coupon amount** | Payment Rate **0.70%** of Principal per month = **$0.70 per $100 Note**; 8.40% p.a. if every coupon pays | 3 (rate), 1 (8.40% p.a.) |
| 3 | **Memory (are missed coupons paid later?)** | **No.** "if the applicable Underlying Interest Return is less than the Payment Threshold: Coupon = $0." There's no catch-up clause, so a missed coupon is lost for good. | 2 |
| 4 | **Autocall level** | **105%** of the Opening Level (Closing Level ≥ Auto-Call Level) | 3 (also 1 banner, 2) |
| 5 | **First call date** | Auto-Call Date **September 27, 2027**, based on the 12th Valuation Date (Sept 21, 2027). Can be called only "on a Valuation Date after the eleventh Valuation Date". | 2 |
| 6 | **How often you can be called** | **Monthly**, on every Valuation Date from #12 to #84: **73 call observations**. The last one (Oct 3, 2033) is also the Maturity Date. No call is possible in the first 11 months. | 2 |
| 7 | **Principal barrier** | **75%** of the Opening Level | 3 |
| 8 | **Barrier observation: at the end only, or daily?** | **At the end only (European).** It is tested only on the **Final Level** (Closing Level on the final Valuation Date, Sept 26, 2033). The wording on p.3 is "unless the Final Level is less than 75% of the Opening Level". Daily or intraday levels play no part. | 3 (also 1) |
| 9 | **Payout below the barrier** | Greater of (a) **Principal × (1 + Underlying Interest Return)** and (b) **$1 per Note**. The loss is 1:1 from the Opening Level with no buffer, so a 25.01% drop means losing 25.01%. | 3 |
| 10 | **Minimum repayment** | **Yes: $1 per Note** (1% of the $100 Principal) | 3 |
| 11 | **Issue Date** | **September 25, 2026** (Initial Valuation Date is the same day, "subject to adjustment") | 1 |
| 12 | **Maturity Date** | **October 3, 2033** (≈ 7.02 years) | 1 |
| 13 | **Number of Valuation Dates** | **84** monthly dates, from Oct 21, 2026 to Sept 26, 2033. There are also 84 Coupon Dates and 73 Auto-Call Dates; the Auto-Call Dates are exactly Coupon Dates #12–84. | 2 |
| 14 | **Gap from Valuation Date to payment date** | Usually **4 Toronto business days (T+4)**. In calendar days: 6 days ×47, 4 days ×25 (Fri→Thu), 7–10 days ×12 where holidays fall in between (Christmas/Boxing Day, Good Friday, Victoria Day). **Exception: the final date**, Sept 26 → Oct 3, 2033, is 7 calendar days, or 5 weekdays (4 if Sept 30 is treated as a holiday). | 2 (derived) |
| 15 | **Decrement (exact wording)** | "…aims to track the gross total return of a Target Index, the Solactive Canada Utilities Index TR, reduced by an Adjusted Return Factor of **200 index points per annum calculated daily in arrears on a 360 day basis**." | 1 |
| 16 | **Decrement context (exact wording)** | "The Adjusted Return Factor divided by such closing level is equal to **4.76% per annum**. Over the maximum term of the Notes, the sum of the Adjusted Return Factor would reduce the level of the Solactive Canada Utilities 200 AR Index by approximately **1405 index points**, representing **33.46%** of the closing level … on August 31, 2026." Target-index trailing 12-month yield: **3.57%** (25.09% over the term, not reinvested). | 1 |
| 17 | **Fees** | "There is **no selling agent's commission** payable in connection with a sale of the Notes. The fee of the independent agent is **included in the issue price** of the Notes. There are **no additional fees or expenses** of the offering directly payable by Noteholders." The PS gives the amount: Desjardins (the independent agent) gets **up to 0.15%** of the issue price. TD's own **estimated value is $96.34 per $100**, so $3.66 (3.66%) of the price goes to fees, TD's margin and hedging/structuring costs. | 3; PS p.2, 11, 13 |

## Notes for the engine

- **Underlying Interest Return** = (Closing Level − Opening Level) / Opening Level, as defined in PS p.11 and p.17. The examples match this formula (2,834.03 / 4,198.56 − 1 = −32.49995%, p.5). Dividends are not added on top (PS p.11), because the AR index already includes them.
- **Coupon barrier and principal barrier are both 75%**, but they are observed differently. The coupon test runs on all 84 monthly dates. The principal test runs only on the final date.
- **Coupons still pay on the call date.** If the Notes are called, the coupon for that date is paid as well as the $100 (p.3). The final coupon is also paid at maturity if the Return is ≥ −25%.
- **Order of checks at each Valuation Date i:** (1) coupon if Return ≥ −25%; (2) if i ≥ 12 and level ≥ 105%, redeem at $100 and stop; (3) at i = 84 with no call, pay $100 if level ≥ 75%, otherwise max(100 × level/Opening, $1).
- **The decrement is a fixed point amount, not a percentage.** 200 points/yr equals 4.76% at 4,198.56, but the percentage drag grows as the index falls (about 6.35% at 75% of the Opening Level). Accrual is daily on Act/360, so over a 365-day year it comes to about 202.8 points.
- **The 1,405-point figure doesn't match Act/360.** 1,405 points ≈ 200 × (2,565 days / 365), the issue-to-maturity span on Act/365. A strict Act/360 count gives about 1,425 points (issue → maturity) or 1,421 points (issue → final valuation). Use the methodology's Act/360 in the model and treat 1,405 as TD's rounded illustration.
- **The decrement exceeds the yield.** It is 4.76%, versus a 3.57% dividend yield on the Target Index, so the AR index has a built-in drift of about −1.2%/yr relative to price return, before any price change.
- The T+4 gaps in row 14 are my own calculation from the date lists on p.2. The document doesn't state a settlement convention.

## Opening Level (from the pricing supplement)

**The pricing supplement does not give a number for the Opening Level.** It only gives the rule that sets it:

| Definition | Wording | PS page |
|---|---|---|
| Opening Level | "the Closing Level on the Initial Valuation Date" | 15 |
| Initial Valuation Date | "The Issue Date" (on or about Sept 25, 2026, not later than Oct 26, 2026), rolled forward to the next Exchange Business Day if needed | 9, 15 |
| Closing Level | "calculated as **one plus the sum of the Weighted Returns** for each component … **multiplied by 100**" | 14 |
| Weighted Return | Component Return × Component Weight (weight = **1/1**, one component) | 16, 24 |
| Component Return | (Closing Price − Initial Price) / Initial Price | 14 |
| Initial Price | Closing Price of SOLCU200 on the Initial Valuation Date | 15 |

Three consequences follow from these definitions:

1. **The formal Opening Level is 100.00.** On the Initial Valuation Date the Component Return is 0, so Closing Level = (1 + 0) × 100 = 100. The Auto-Call Level is therefore **105.00** and the Barrier Level is **75.00**. TD's sample tables show index points (4,198.56 → 4,408.49) instead, for illustration only.
2. **For payoffs, the level in index points doesn't matter.** Return = SOLCU200(t) / SOLCU200(Initial Valuation Date) − 1 under either convention.
3. **For modelling the decrement, it does matter.** The 200 points/yr is fixed in index points, so the drag is 200 / Initial Price per year. That uses the real SOLCU200 close on **Sept 25, 2026**, which isn't in the PS (it's dated Sept 15, 10 days earlier). TD says it will post Closing Levels at https://notes.tdsecurities.com (PS p.13). 4,198.56 (Aug 31) is the best stand-in from the documents.

## Other facts from the pricing supplement

| Item | Value | PS page |
|---|---|---|
| Final Level | Closing Level on the Final Valuation Date = "the last Valuation Date prior to the Maturity Date" = **Sept 26, 2033** (confirms row 8) | 15 |
| Maximum possible return | **$58.80 per Note** (84 × $0.70), the same as Example 4 | 32 |
| Business Day | Toronto banks open. A payment due on a non-Business Day moves to the next one, with no interest for the delay | 14, 16 |
| Valuation Date that isn't an exchange day | Moves to the next Exchange Business Day. A market disruption can postpone it by up to **8** Exchange Business Days | 10; prospectus p.15 |
| Adjusted Return Factor | "applied by the Index Sponsor on a daily basis at the time the Closing Level is calculated". The actual annual drag "may be greater or less than" 200 pts | 25, 32 |
| Index history | SOLCU200 launched **Dec 2, 2025**. The Target Index (Solactive Canada Utilities Index TR) launched **July 28, 2020** | 25, 33 |
| Target Index | Free-float cap-weighted TSX utilities, **25% cap** per stock, gross total return | 25 |
| Credit | Senior unsecured TD debt, **not CDIC-insured**, not rated itself. TD is rated A+ (S&P), AA (DBRS), Aa1 (Moody's). As a "structured note" it is **excluded from bail-in** | 12; prospectus p.28–29 |
| Size / minimum | Up to $25M (250,000 Notes); minimum $2,000 (20 Notes), then multiples of $1,000 | 1, 9 |
