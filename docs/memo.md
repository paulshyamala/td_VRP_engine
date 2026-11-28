# TD Series 3686F Autocallable Note: Fair Value and Historical Replay

*Paul Shyamala, November 2026*

*Underlying: Solactive Canada Utilities 200 AR Index. Issue price \$100. Term up to 7 years. Valuation as of the Sept 25, 2026 pricing date.*

> **Summary.** The model values the note at \$93.70 per \$100 against TD's estimate of \$96.34; the \$6.30 difference from the issue price reflects the cost of embedded features, hedging and distribution. Historically the note paid about 8.2% to 8.6% a year while invested, about 6 points above the GoC yield at issue, but over the full 7 years, with called cash reinvested at GoC, it returned about 4.2% (XIU) and 3.6% (ZUT) a year against 7.8% and 8.8% for holding the ETF. It suits income investors with a flat-to-rising view who accept capped upside and crash risk.

## 1. What you're buying

The investor lends TD \$100 for up to 7 years, earning \$0.70 a month while the index is at or above 75% of its opening level. Coupons have no memory: a missed month is never paid later. From month 12, a close at or above 105% calls the note at \$100. If the note is never called and the index ends below 75%, principal falls one-for-one with it. The index deducts 200 points a year. In option terms, the note is a TD bond plus contingent coupons, minus a crash put the investor has sold, with an autocall. At the base case the bond floor is worth \$72.93, the coupons \$39.27, the short put −\$14.43 and the autocall −\$4.07 (Exhibit 1).

![Exhibit 1](../figures/fig1_fee_waterfall.png)

*Exhibit 1. Where the \$100 goes at the base case (volatility 14.18%, spread 73bp).*


## 2. Fair value

The base case uses 14.18% volatility (ZUT's 5-year history to the pricing date), TD's 73bp market credit spread and the Government of Canada zero curve for Sept 25, 2026. It gives \$93.70, a fee of \$6.30 per \$100. Across volatilities of 10% to 18% and spreads of 0 to 125bp, the value ranges from \$88.64 to \$102.02.

TD's estimated value of \$96.34 implies a fee of \$3.66. Reaching \$96.34 in this model needs volatility below 13.56% even at a 0bp spread. Of the \$2.64 gap, 69% (\$1.82) comes from discounting at TD's market spread rather than at no spread, and 31% (\$0.82) from the model's higher volatility. Issuers usually value notes at an internal funding rate, so the funding-rate difference explains part of the gap and the volatility assumption the rest.

Higher volatility lowers the value because the investor is short the put and short the contingent coupons: each extra volatility point costs about \$1.19 per \$100.

## 3. The decrement problem

The index deducts 200 points a year, not a percentage. At the opening level that is 4.96% a year, against a 3.57% dividend yield on the target index, so the index's prices must rise about 1.39% a year just for the note's index to stand still. After a 25% fall the same 200 points are 6.61% a year. The drag grows near the barrier because fixed points become a larger percentage as the index falls, pulling it further down just when the investor can least afford it.

## 4. History

One note was replayed for every month with data, rebuilding the index from an ETF's adjusted closes with the same 200-point rule. ZUT, a Canadian utilities ETF, starts only in 2010, so XIU (S\&P/TSX 60) stands in as a broad index back to 1999, covering the 2000–02 and 2008 crashes.

About half the notes were called at month 12 (50% XIU, 47% ZUT); 91% of the 313 XIU notes and all 187 ZUT notes were called at some point. Twenty-five XIU notes matured at par. Three XIU notes lost capital, issued in August 2000, May 2008 and June 2008; no ZUT note did. Mean IRR was 8.19% for XIU and 8.55% for ZUT (median 8.60% for both), against a mean GoC yield at issue of 2.78% and 2.00%.

The ETF comparison points the other way. Over the same 7 years from issue, with a called note's cash reinvested at the GoC yield at issue, the note returned a mean 4.23% (XIU) and 3.58% (ZUT) a year against 7.83% and 8.82% for holding the ETF: a gap of 3.61 and 5.23 points. The note beat holding in 20% and 10% of cases. The IRR and the 7-year return differ because most notes were called early and the cash then earned only the GoC rate: that is the reinvestment risk. The exception is 2007–08, when XIU notes returned 4.58% a year against 4.35% for the ETF and beat it 79% of the time.

Realized volatility averaged 14.05% (XIU) and 14.21% (ZUT), close to the 14.18% priced, so the excess over GoC came from equity growth, not a volatility premium. The risk-neutral model expected 28.7% of notes to end below the 75% barrier; history showed 1.0% (XIU) and 0% (ZUT). The model grows the index at the risk-free rate, below the decrement; real markets grew faster, so most notes were called before they came near the barrier (Exhibit 2, and the [interactive dashboard on Tableau Public](https://public.tableau.com/app/profile/paul.shyamala/viz/TDAutocallableHistoricalReplay/Dashboard1)).

![Exhibit 2](../figures/fig5_replay_irr.png)

*Exhibit 2. Replayed note IRR by proxy, against GoC and 7-year note and ETF returns.*


## 5. Who it suits

The note suits investors who want steady monthly income and expect the utilities index to be flat or rising, because in that case coupons are paid and an early call returns their capital. It also suits those who value protection against moderate falls, and who accept capped upside, reinvestment risk after an early call, TD credit risk and losses in a deep, lasting crash. It suits less well long-horizon investors who can hold the ETF through drawdowns: over most past 7-year windows, holding the ETF earned more, because the note caps the upside and returns cash early.

## 6. Limitations

* Constant volatility ignores the skew, so the model likely overstates the note's value.
* The credit spread is an assumption, which is why a range of spreads is shown.
* Replay windows overlap, giving about 2 independent 7-year windows for ZUT and 3–4 for XIU, so the results are descriptive.
* Proxy data is imperfect: XIU is not a utilities index, ZUT's history is short and its 0.61% MER is assumed.
* The 7-year ETF comparison assumes called cash sits in GoC bonds, a conservative case for the note.
* No secondary-market or early-sale pricing is modelled.
