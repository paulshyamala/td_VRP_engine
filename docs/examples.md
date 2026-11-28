# Sample Calculations, Recomputed: Series 3686F (pp.4–11)

All four of TD's examples were recomputed from their closing levels alone, using the rules in [terms.md](terms.md). **Every coupon count and payment matches TD to the cent, and every annual return matches to 2 decimals.**

Row-by-row expected values (for checking the Excel sheet) are in [tests/fixtures/test\_cases/](../tests/fixtures/test_cases/): `example1.csv` … `example4.csv`.

## Fixed inputs (same in every example)

| Input                                | Value                            | How it's derived                                                                                                                                         |
| ------------------------------------ | -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Illustrative starting level `L0`     | 4,198.56                         | Row 0 of TD's tables (the Aug 31, 2026 index close). The formal Opening Level is 100; see [terms.md](terms.md#opening-level-from-the-pricing-supplement) |
| Investment                           | $100,000 = 1,000 Notes × $100    | p.4                                                                                                                                                      |
| Coupon threshold = principal barrier | **3,148.92**                     | 0.75 × 4,198.56                                                                                                                                          |
| Autocall level                       | **4,408.49** (exactly 4,408.488) | 1.05 × 4,198.56                                                                                                                                          |
| Monthly coupon                       | **\$700**                        | \$100,000 × 0.70%                                                                                                                                        |
| Term, issue → maturity               | 2,565 days = **7.0274 yrs**      | Sep 25, 2026 → Oct 3, 2033, Act/365                                                                                                                      |

## Rules applied at each Valuation Date *i* (1…84)

1. `Return_i = L_i / L0 − 1`
2. Coupon: \*\*$700 if Return_i ≥ −25%**, otherwise $0. Missed coupons are never made up.
3. If **i ≥ 12** and `L_i ≥ 4,408.49`: pay \$100,000 (plus that month's coupon) and stop.
4. At i = 84 if not called: $100,000 if `L_84 ≥ 3,148.92`, otherwise `max($100,000 × L\_84/L0, \$1,000)\`.

## Results

| <br />                                        | Ex 1              | Ex 2              | Ex 3                 | Ex 4              |
| --------------------------------------------- | ----------------- | ----------------- | -------------------- | ----------------- |
| Ends                                          | Maturity (obs 84) | Maturity (obs 84) | **Called at obs 12** | Maturity (obs 84) |
| Coupons paid / possible                       | 0 / 84            | **39** / 84       | 12 / 12              | 84 / 84           |
| Coupon total                                  | \$0.00            | \$27,300.00       | \$8,400.00           | \$58,800.00       |
| Final level (% of L0)                         | 2,788.93 (66.43%) | 3,463.81 (82.50%) | 5,105.25 (121.60%)   | 3,621.26 (86.25%) |
| Final payment                                 | **\$66,425.87**   | \$100,000.00      | \$100,000.00         | \$100,000.00      |
| Total received                                | \$66,425.87       | \$127,300.00      | \$108,400.00         | \$158,800.00      |
| **Annual return, TD**                         | −5.66%            | 3.98%             | 8.68%                | 8.70%             |
| Annual return, recomputed (IRR)               | −5.655%           | 3.982%            | 8.680%               | 8.700%            |
| Annual return if coupons are *not* reinvested | −5.66%            | 3.49%             | 8.35%                | 6.80%             |
| Status                                        | ✅ match           | ✅ match           | ✅ match              | ✅ match           |

### How each was checked

**Example 1 (big loss).** The highest level from obs 1 to 84 is 2,834.03 (67.5%), which is below 3,148.92 every time, so **0 coupons**. It is never near 4,408.49, so there's no call. Final: 2,788.93 ÷ 4,198.56 = 0.6642587, which is below 0.75, so the barrier is broken. Payment = $100,000 × 0.6642587 = **$66,425.87\*\*, which is above the \$1,000 floor. Annual: 0.6642587^(1/7.0274) − 1 = **−5.66%**.

**Example 2 (some coupons, principal back).** Coupon runs:

| Obs       | Paid?  | Count                  |
| --------- | ------ | ---------------------- |
| 1–15      | ✅      | 15                     |
| 16–47     | ❌      | 32 missed              |
| 48–65     | ✅      | 18                     |
| 66        | ❌      | 1 missed               |
| 67–69     | ✅      | 3                      |
| 70–81     | ❌      | 12 missed              |
| 82–84     | ✅      | 3                      |
| **Total** | <br /> | **39 paid**, 45 missed |

39 × $700 = **$27,300\*\*. Final 3,463.81 = 82.50%, which is at least 75%, so you get $100,000** back. Near miss: **obs 47** = 3,148.42, which is **$0.50 of index level below 3,148.92 (−25.01191%), so no coupon.

**Example 3 (early call).** Obs 1 = 4,472.05 is *above* the autocall level (106.5%) but **does not call**, because obs 1–11 are in the no-call period ("N/A"). Obs 12 = 5,105.25 is at least 4,408.49, so the notes are called and \*\*$100,000 is paid Sept 27, 2027**. All 12 returns are at least −25%, so 12 × $700 = **\$8,400**.

**Example 4 (every coupon, principal back).** The lowest level is obs 34 = 3,211.90 (−23.50%), still above 3,148.92, so **all 84 coupons** are paid: 84 × $700 = **$58,800\*\*. The highest level from obs 12 onward is obs 83 = 4,345.51 (103.5%), below 4,408.49, so there's no call. Final 3,621.26 = 86.25%, so **\$100,000**.

### How TD's annual return is calculated

TD's figure is an **IRR on actual dates (Act/365)**: −$100,000 on Sep 25, 2026, then each $700 on its Coupon Date, then the final payment on its date. The phrase "assuming that the Coupons paid are reinvested at such rate" (pp.8–11) is the IRR assumption.

* With no coupons (Ex 1), IRR is simply (end ÷ start)^(1/years) − 1.

* With every coupon (Ex 4), the IRR is about (1.007)^12 − 1 = 8.73%. The first coupon period is longer (32 days), which brings it down to 8.70%.

* If coupons sit in cash instead, the return is lower (Ex 4: 6.80%), because the 8.70% assumes each coupon keeps earning 8.70%.

Excel: `=XIRR(cashflows, dates)` reproduces TD's figure.

### TD's rounding in the tables

* Ex 4, obs 84: TD shows −13.75000%; the exact value from the level is −13.74995%. TD likely chose the return first and rounded the level. **It doesn't affect any payment.** All other 263 rows match to 5 decimals.

* The autocall level is printed as 4,408.49, but the exact value is 4,408.488. That only matters for a level between those two numbers.

* The examples' "Closing Levels" are levels of the **AR index**, which already includes the 200-point decrement. You don't subtract anything extra.

## Test cases for the Day 3 Excel sheet

Feed in the `closing_level` column and compare against the other columns.

| Case | What it tests                                                                     | Must equal                                          |
| ---- | --------------------------------------------------------------------------------- | --------------------------------------------------- |
| Ex 1 | Barrier breach and loss formula; zero coupons                                     | 0 coupons, MRP **\$66,425.87**, IRR −5.66%          |
| Ex 2 | Coupon on/off switching; **obs 47 near miss** (3,148.42 must give \$0); no memory | 39 coupons = \*\*$27,300**, MRP $100,000, IRR 3.98% |
| Ex 3 | No-call period (obs 1 above 105% must **not** call); stop after the call          | Called at obs 12, \$8,400 coupons, IRR 8.68%        |
| Ex 4 | Lowest level just above threshold; high but not called                            | 84 coupons = \$58,800, IRR 8.70%                    |

Sketch of the core formulas (row *i*, `L0` named cell):

```
Return     = L_i / L0 - 1
Coupon     = IF(AND(alive, Return >= -0.25), 100000*0.007, 0)
Called     = AND(alive, i >= 12, L_i >= 1.05*L0)
alive(i+1) = AND(alive(i), NOT(Called(i)))
MRP@84     = IF(alive, IF(L_84 >= 0.75*L0, 100000, MAX(100000*L_84/L0, 1000)), "")
```

Use **≥**, not >, for both tests. Floating point is safe here: a level exactly at 3,148.92 gives a return of exactly −0.25 and passes.
