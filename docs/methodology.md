# Methodology and Detailed Results

The full method, checks and result tables behind the [README](../README.md). All numbers come from the saved files in `data/processed/`.

## Contents

- [Payoff rules](#payoff-rules)
- [Monte Carlo and Black-Scholes validation](#monte-carlo-and-black-scholes-validation)
- [Discount curve](#discount-curve)
- [Credit spread](#credit-spread)
- [Volatility choice](#volatility-choice)
- [Fair value tables](#fair-value-tables)
- [Decomposition](#decomposition)
- [Greeks and the fair value grid](#greeks-and-the-fair-value-grid)
- [From \$93.70 to TD's \$96.34](#from-9370-to-tds-9634)
- [TD's US disclosures](#tds-us-disclosures)
- [Decrement drag](#decrement-drag)
- [Historical replay](#historical-replay)
- [Assumptions and limitations (full list)](#assumptions-and-limitations-full-list)
- [How to run (full order)](#how-to-run-full-order)
- [Repository layout](#repository-layout)

## Payoff rules

The rules are taken from TD's investor summary and pricing supplement and written out in plain English in [rules.md](../rules.md). They were first built as an Excel payoff sheet; [scripts/sheet_sim.py](../scripts/sheet_sim.py) mirrors its formulas and checks TD's four worked examples plus two cases of our own. The payoff code in [src/note.py](../src/note.py) reproduces TD's four worked examples to the cent (totals, coupon counts and end dates), and the vectorized pricer matches it on 1,000 random paths.

## Monte Carlo and Black-Scholes validation

Daily total-return index paths come from geometric Brownian motion on a weekday grid from the strike date to the final valuation date, with 100,000 paths (seed 42). Solactive's formula turns them into the AR index: the 200-point decrement is applied each day (Act/360) and the level is rounded to 2 decimals.

- **Black-Scholes:** with 100,000 daily-step paths (S0 = 100, r = 3%, σ = 15.2%, T = 7 years), the Monte Carlo put prices are within 0.9 standard errors of the exact values: 1.619 vs 1.606 at K = 75, and 6.877 vs 6.845 at K = 100.
- **Convergence:** the RMS error falls like 1/√N (fitted slope −0.51).
- **Risk-neutral check:** on the curve, the mean simulated index level at every valuation date equals the forward level within 3 standard errors.

![Monte Carlo convergence](../figures/fig2_convergence.png)

## Discount curve

Risk-neutral drift and discounting come from the Bank of Canada zero-coupon curve for Sept 25, 2026. TD's credit risk is a spread on discounting only; it does not change how the index moves.

- **Flat-curve regression:** pricing on a flat 3% curve reproduces the flat-rate pricer's prices (93.79 at 0bp, 91.98 at 75bp).
- **Sept 15 check:** TD's \$96.34 is stated as of the pricing supplement date (Sept 15, 2026); repricing on that date's curve changes the fair value by −\$0.01 (93.69 vs 93.70), so the ten days between the two dates do not explain the gap ([scripts/sept15_check.py](../scripts/sept15_check.py)).

![GoC zero curve](../figures/zero_curve.png)

## Credit spread

The 73bp spread comes from TD's own US-dollar fixed-rate senior bonds, which state their re-offer spread over US Treasuries in their pricing term sheets on SEC EDGAR ([scripts/td_spread.py](../scripts/td_spread.py), `data/processed/td_credit_spread.csv`). Four such bonds were priced between June and November 2026:

| Trade date | Term | Coupon | Spread over Treasuries | Used |
|---|---|---|---|---|
| 2026-07-21 | 3.0y | 4.847% | +55bp | |
| 2026-09-21 | 2.0y | 5.198% | +45bp | |
| 2026-09-21 | 5.0y | 5.473% | +65bp | yes ([term sheet](https://www.sec.gov/Archives/edgar/data/947263/000119312526397038/d165159dfwp.htm)) |
| 2026-09-21 | 10.0y | 5.801% | +85bp | yes ([term sheet](https://www.sec.gov/Archives/edgar/data/947263/000119312526397041/d177977dfwp.htm)) |

Interpolating linearly between the 5-year and 10-year bonds of Sept 21, 2026 (four days before the note's pricing date) to the note's 7.03 years gives 73bp. As a cross-check, the ICE BofA US Corporate option-adjusted spreads on Sept 25, 2026 were 69bp for A-rated and 59bp for AA-rated bonds (FRED series BAMLC0A3CA and BAMLC0A2CAA). TD's senior bonds are rated A- (S&P) and A2 (Moody's) in the term sheets, so the A-rated index is the closer comparison; 73bp is close to it.

Three caveats, none adjusted for:
1. USD spreads over US Treasuries stand in for TD's CAD spread over Government of Canada bonds.
2. New-issue spreads include a small new-issue premium over where the bonds later trade.
3. All four bonds are bail-inable. Canadian bail-in rules exclude structured notes such as Series 3686F from bail-in conversion, so the spread that fits this note is slightly lower.

TD's own estimated value uses an internal funding rate below its market spread (see the quotation below), so 0bp is shown as the lower bound for the spread.

## Volatility choice

The base case uses ZUT's volatility over the 5 years ending on the pricing date (Sept 25, 2021 to Sept 25, 2026; 14.18%, daily log returns, √252). Five years covers a full cycle, including the 2022 rate shock that hit rate-sensitive utility stocks. The full-history volatility (15.2%) and the index's own volatility since 2019 (17.8%, which includes the 2020 crash) are kept as stress cases. A lognormal model understates sudden jumps whatever volatility is used, so crash risk is handled through the stress cases and the historical replay, not by raising the base volatility.

On the Solactive factsheet's own windows (30 days to since inception, ending 2026-11-19), the index's volatility is 0.89 to 0.98 of that of an AR index rebuilt from ZUT (typically about 7% lower). ZUT therefore likely overstates the index's volatility slightly, and the base-case fee is, if anything, conservative: at a 7% lower volatility (about 13.2%) the fee would be roughly \$1.2 lower. Daily index history was not used because Solactive's terms restrict storing its data.

## Fair value tables

**Base case:** volatility 14.18% (ZUT's 5 years to the pricing date) and a 73bp credit spread (TD's market spread). GoC zero curve for Sept 25, 2026, 100,000 paths, seed 42. Standard errors are about 0.08. The fee is 6.30% of the issue price, about 0.90% a year.

**Fair value per \$100 at the base volatility (14.18%)**

| Credit spread | 0bp | 50bp | **73bp (market)** | 75bp | 100bp |
|---|---|---|---|---|---|
| Fair value | 95.52 | 94.27 | **93.70** | 93.65 | 93.04 |
| Fee | 4.48 | 5.73 | **6.30** | 6.35 | 6.96 |

**Stress cases at 73bp:** σ 15.2% (ZUT's full history) gives 92.55 (fee 7.45); σ 17.8% (the index's own volatility since 2019) gives 89.92 (fee 10.08).

**Fair value at other volatilities** (`data/processed/fair_value_grid.csv`)

| Credit spread | σ 10.5% | σ 12.0% | σ 15.2% | σ 17.8% |
|---|---|---|---|---|
| 0bp | 101.07 | 98.57 | 94.29 | 91.51 |
| 50bp | 99.56 | 97.18 | 93.09 | 90.42 |
| 75bp | 98.82 | 96.50 | 92.50 | 89.88 |
| 100bp | 98.09 | 95.82 | 91.92 | 89.34 |

**Volatility that reproduces TD's \$96.34**

| Credit spread | 0bp | 50bp | 73bp (market) | 75bp | 100bp |
|---|---|---|---|---|---|
| Implied σ | 13.56% | 12.59% | 12.14% | 12.11% | 11.63% |

## Decomposition

\$ per \$100; all pieces are computed on the same paths.

| Piece | Base (σ 14.18%, 73bp) | Stress (σ 15.2%, 75bp) | TD-matching (σ 12.11%, 75bp) |
|---|---|---|---|
| Bond floor (\$100 at maturity, discounted) | 72.93 | 72.82 | 72.82 |
| + Coupons, if the note could not be called | 39.27 | 38.42 | 41.09 |
| − Short put (loss below 75% at maturity) | 14.43 | 15.42 | 12.26 |
| = Value without the auto-call | 97.77 | 95.82 | 101.65 |
| Lost coupons after a call | −21.30 | −21.33 | −20.95 |
| Principal returned early | +13.07 | +13.32 | +12.57 |
| Losses avoided by being called | +4.16 | +4.68 | +3.07 |
| + Auto-call (sum of the three) | −4.07 | −3.32 | −5.31 |
| **= Fair value** | **93.70** | **92.50** | **96.34** |
| Fee | 6.30 | 7.50 | 3.66 |

The auto-call costs the holder money: the coupons lost after a call are worth more than getting the principal back early plus the losses the call avoids.

**Note statistics** (base case)

- Called early: 64.3%, including 28.8% at the first call date (month 12).
- Coupons paid: 27.7 on average, which is 64% of the coupons scheduled before the note ends.
- Ends below 75% at maturity: 28.7%, with an average loss of \$49 per \$100 on those paths.
- Expected life: 3.6 years.

## Greeks and the fair value grid

Bump-and-reprice at the base case (σ 14.18%, 73bp, GoC curve, 100,000 paths). Each Greek is a central difference of an up and a down reprice using the same random numbers (seed 42), with its standard error taken from the per-path differences ([scripts/greeks.py](../scripts/greeks.py), `data/processed/greeks.csv`). Index bumps move only where the index starts; the note's 75% and 105% levels stay fixed off 4,031.74.

| Greek | Bump | Value | SE | Units |
|---|---|---|---|---|
| Delta | ±0.5% index | +0.830 | 0.014 | \$ per 1% index move |
| Delta | ±1% index | +0.829 | 0.010 | \$ per 1% index move |
| Delta | ±2% index | +0.821 | 0.008 | \$ per 1% index move |
| Gamma | ±1% index | −0.011 | 0.020 | change in delta per 1% move |
| Vega | ±1 vol point | −1.189 | 0.008 | \$ per vol point |
| CS01 | ±10bp spread | −0.0245 | 0.0001 | \$ per 1bp |
| Rho | ±10bp curve | +0.0052 | 0.0005 | \$ per 1bp |

- **Delta (+0.83):** the note gains when the index rises, because coupons, an early call at par and a full return of principal all become more likely. The value is stable across 0.5%, 1% and 2% bumps.
- **Gamma (about 0):** not distinguishable from zero at this precision. The digital coupons and the barrier make second differences noisy.
- **Vega (−1.19):** more volatility lowers the value, because the investor is short the put below 75% and short the digital coupons, both of which become more likely to be lost.
- **CS01 (−0.0245):** a wider TD spread lowers the present value of every cash flow. It matches the direct formula −V × D × 0.0001 = −93.70 × 2.62 years × 0.0001 = −0.0245, where D is the PV-weighted average payment time.
- **Rho (+0.0052):** a higher risk-free curve discounts the cash flows more heavily, but it also raises the risk-neutral drift of the index, making calls more likely and breaches less likely. The drift effect is slightly larger.

Using the same random numbers for the up and down reprices matters: vega with independent seeds (42 up, 43 down) has a standard error of 0.054, about six times the 0.008 above.

**Fair value across volatility and credit spread.** Across 10% to 18% volatility and 0 to 125bp, the fair value ranges from 88.64 to 102.02. Near the base, one vol point is worth about \$1.15 and 25bp of spread about \$0.61. TD's \$96.34 is reached only below the dashed line: volatility under 13.6% at 0bp, 12.2% at the 73bp market spread, and 11.2% at 125bp ([scripts/sensitivity_figures.py](../scripts/sensitivity_figures.py), `data/processed/heatmap_grid.csv`).

![Fair value heatmap](../figures/fig3_fv_heatmap.png)

## From \$93.70 to TD's \$96.34

| Step | \$ | Share of the \$2.64 gap |
|---|---|---|
| Credit spread alone: 73bp → 0bp at σ 14.18% | +1.82 | 69% |
| Volatility alone: σ 14.18% → 12.14% at 73bp | +2.64 | 100% |
| Sequential, step 1: 73bp → 0bp at σ 14.18% | +1.82 | 69% |
| Sequential, step 2: σ 14.18% → 13.56% at 0bp | +0.82 | 31% |

The two "alone" effects overlap, so any split between them is approximate. The sequential path (spread first, then volatility) adds up to the gap. About two-thirds of the difference comes from discounting at TD's market spread; the rest from the volatility assumption.

That two-thirds matches how TD says it computes estimated values. From TD's pricing supplement dated March 10, 2025 ([filing](https://www.sec.gov/Archives/edgar/data/947263/000114036125007830/ef20045143_424b2.htm)):

> "The internal funding rate used in the determination of the estimated value of the Notes generally represents a discount from the credit spreads for our conventional, fixed-rate debt securities and the borrowing rate we would pay for our conventional, fixed-rate debt securities. [...] If the interest rate implied by the credit spreads for our conventional, fixed-rate debt securities, or the borrowing rate we would pay for our conventional, fixed-rate debt securities were to be used, we would expect the economic terms of the Notes to be more favorable to you."

All 20 index filings in the sample below contain the same wording. An estimated value computed at an internal funding rate is therefore higher than one discounted at TD's market credit spread, as this model does at 73bp.

## TD's US disclosures

TD also issues autocallable notes in the US and files their final pricing supplements (form 424B2) with the SEC. Each one states an estimated value per \$1,000. A sample of 24 filings from 2023 to 2026 was collected: 20 linked to indices or ETFs with terms of 3 years or more, and 4 linked to stocks with terms of 2 years or less (see [scripts/edgar_td_notes.py](../scripts/edgar_td_notes.py) and `data/processed/td_us_estimated_values.csv`). In the table, fee = (issue price − estimated value) as a % of principal.

| Group | n | Median fee | Range | Median fee per year | Range per year |
|---|---|---|---|---|---|
| All | 24 | 2.23% | 0.70–7.72% | 0.71% | 0.31–3.84% |
| Index/ETF | 20 | 2.16% | 0.94–6.31% | 0.56% | 0.31–1.97% |
| Term ≥ 5 years | 2 | 4.61% | 3.56–5.66% | 0.92% | 0.71–1.13% |
| Series 3686F, TD's estimate | 1 | 3.66% | | 0.52% | |
| Series 3686F, this model (base case) | 1 | 6.30% | | 0.90% | |
| Series 3686F, stress (σ 15.2%, 73bp) | 1 | 7.45% | | 1.06% | |

On a per-year basis, TD's own figure for Series 3686F (0.52%) is close to the median of its US index notes (0.56%). The base-case 6.30% is at the top of the index/ETF range in total (maximum 6.31%); at 0.90% a year it is inside the per-year range.

The US sample differs from Series 3686F in several ways, so the comparison is indicative only:
- The US notes are mostly worst-of notes on US equity indices and ETFs, with higher coupons.
- Their terms are 3 to 5 years, not 7.
- Most include underwriting discounts of up to \$34 per \$1,000 in the fee; Series 3686F pays no selling commission (only an independent agent fee of up to 0.15%).

![Disclosed fee vs term](../figures/td_fee_vs_term.png)

## Decrement drag

The 200-point decrement is 4.96% a year at the opening level, 1.39 points more than the target index's 3.57% dividend yield. Because it is fixed in points, it grows to 6.61% after a 25% fall and 9.92% after a 50% fall. Even if the index's dividends hold in dollars, so that their yield rises as the index falls, the excess drag grows as 1.39% / (1 − drawdown): 1.85 points at a 25% drawdown and 2.78 at 50%. The decrement never adapts, while dividends can be held, cut or raised. The right panel holds the note's levels fixed and moves only where the index starts. The value falls steeply below 85% of the opening level (\$1.8 to \$2.1 per 1%), and flattens above 100% (\$0.5 to \$0.7 per 1%) as an early call at par caps the upside.

![Decrement drag and fair value vs index start](../figures/fig4_decrement_drag.png)

## Historical replay

The note was replayed on real prices: one note per month, issued on the last trading day on or before the 25th, with the AR index rebuilt from the ETF's adjusted closes using the same daily rule and 200-point decrement ([src/replay.py](../src/replay.py), [scripts/replay_all.py](../scripts/replay_all.py), [scripts/replay_compare.py](../scripts/replay_compare.py)). ZUT (utilities) only starts in 2010. XIU (S&P/TSX 60) stands in as a broad index going back to 1999, so the 2000–02 and 2008 crashes are covered.

Of the finished notes (313 XIU, 187 ZUT), 91% and 100% were called, and about half of all notes at month 12. Only three XIU notes lost money (2000-08, 2008-05 and 2008-06 issues); no ZUT note did. Mean IRRs were 8.2% (XIU) and 8.6% (ZUT), against a mean 7-year GoC yield at issue of 2.8% and 2.0%.

Over the same 7 years from issue, with the note's cash flows reinvested at the GoC 7-year yield at issue, the note returned a mean 4.2% (XIU) and 3.6% (ZUT) a year, against 7.8% and 8.8% for holding the ETF; the note beat holding in 20% and 10% of notes (226 XIU and 118 ZUT notes with a full 7-year window and a GoC yield). The comparison assumes a called note's cash sits in GoC bonds until year 7, so it is a conservative case for the note: investors who roll into a new note would narrow the gap, but early calls also expose them to reinvestment risk. This replaces a comparison over each note's own life, which set a one-year note against a one-year stock return after an early call and ignored what the investor earned on the cash afterwards.

History beat the risk-neutral pricer (64% called, 29% below 75% at maturity) because the pricer grows the index at the risk-free rate, below the 4.96% decrement, while the ETFs actually grew well above it. Realized volatility averaged 14.1% (XIU) and 14.2% (ZUT), close to the 14.18% priced, so the excess return came from equity growth, not a volatility premium. The 14.18% is itself historical, not market-implied.

Replay limitations: the 7-year notes overlap, so there are only about 2 (ZUT) and 3–4 (XIU) independent windows. 2010–2025 was a strong period for Canadian utilities. Notes issued after late 2019 count only if already called. ZUT's MER (0.61%) is assumed; adding it back changes the mean IRR by less than 0.01 points.

The [interactive dashboard on Tableau Public](https://public.tableau.com/app/profile/paul.shyamala/viz/TDAutocallableHistoricalReplay/Dashboard1) filters by XIU or ZUT to show IRR against the GoC yield by issue date, the outcome mix by issue year, and IRR against volatility in the year before issue. It is built from `data/processed/tableau_replay.csv`.

## Assumptions and limitations (full list)

- **Volatility** is the largest single input. The base case uses ZUT's 5-year volatility (14.18%); the ZUT and XUT ETFs stand in for the index, and no implied volatility for the index itself was available in the sources used. The index's own volatility was 17.79% since 2019 but only 10.55% over the last 360 days (Solactive factsheet). Over 2019–2026, an AR index rebuilt from ZUT ended within about 4% of the real one; one rebuilt from XUT ended 14% below.
- **Flat volatility:** a single constant volatility, with no skew, no stochastic volatility and no jumps. Equity skew makes downside moves more likely than GBM assumes, so the short put (14.43 in the base case) is probably understated, and the fair value overstated.
- **Credit spread:** 73bp comes from TD's USD senior bonds. It is a proxy for the right spread, subject to the three caveats under [Credit spread](#credit-spread).
- **Discount curve:** the Government of Canada zero curve is used; dealers typically discount with a CORRA swap curve, which can differ from Government of Canada yields by several basis points.
- **Deterministic rates:** interest rates do not move within a path, and rates are not correlated with the index.
- **Risk-neutral value:** this is the cost of replicating the note, not its expected return. Real-world outcomes depend on the actual drift of utility stocks, which the pricing does not use.
- **No secondary-market or early-sale pricing** is modelled.

## How to run (full order)

Python 3.12. Install the dependencies with `pip install -r requirements.txt`, then run from the repo root. Downloads need network access; SEC EDGAR asks for a contact User-Agent.

1. `python3 src/data.py`, `python3 src/vol.py`, `python3 src/proxy.py`: prices, GoC yields, volatility estimates and the proxy check (fast).
2. `python3 scripts/validate_mc.py`: Black-Scholes validation and Figure 2 (a few minutes).
3. `python3 scripts/show_curve.py`: the GoC zero curve (under a minute).
4. `python3 scripts/td_spread.py` and `python3 scripts/edgar_td_notes.py`: TD's credit spread and US disclosures from SEC EDGAR (network).
5. `python3 scripts/fair_value.py` (slow, about 9 minutes), then `fair_value_0bp.py` and `rebase.py` (slow, several minutes): fair value grid, implied volatility, decomposition and Figure 1.
6. `python3 scripts/sept15_check.py` and `python3 scripts/compare_td.py`: the date check and the TD comparison (about a minute each).
7. `python3 scripts/greeks.py` (a few minutes) and `python3 scripts/sensitivity_figures.py` (slow, about 5 minutes): Greeks, Figures 3 and 4.
8. `python3 scripts/replay_all.py` (about 15 seconds), then `replay_compare.py`, `replay_check.py` and `make_tableau_csv.py` (seconds): the historical replay, Figure 5 and the Tableau CSV.
9. Tests: `python3 -m pytest -q` (about a minute).
10. Memo (needs pandoc and XeLaTeX): `cd docs && pandoc memo.md -f markdown-implicit_figures -o memo.pdf --pdf-engine=xelatex -V fontsize=11pt -V geometry:margin=2cm -H memo_header.tex --lua-filter=pagebreak.lua`

**Figures:** 1 [fig1_fee_waterfall.png](../figures/fig1_fee_waterfall.png) (fee waterfall), 2 [fig2_convergence.png](../figures/fig2_convergence.png) (Monte Carlo convergence), 3 [fig3_fv_heatmap.png](../figures/fig3_fv_heatmap.png) (fair value by volatility and spread), 4 [fig4_decrement_drag.png](../figures/fig4_decrement_drag.png) (decrement drag and index start), 5 [fig5_replay_irr.png](../figures/fig5_replay_irr.png) (replayed IRR), plus [zero_curve.png](../figures/zero_curve.png) and [td_fee_vs_term.png](../figures/td_fee_vs_term.png).

## Repository layout

```
src/            model code: note payoff, schedule, AR index, GBM paths, GoC curve, pricer,
                decomposition, Greeks, implied volatility, data download, historical replay
scripts/        analyses that write data/processed/ and figures/
tests/          pytest suite
data/raw/       downloaded prices, yields and curves (not tracked; recreated on first run)
data/processed/ saved results as CSV
figures/        figures used in the README, this file and the memo
docs/           memo.md / memo.pdf, the pandoc header and filter, index facts, this file
rules.md        the note's rules in plain English; terms.md and examples.md hold TD's terms
                and worked examples, td_example_paths.csv and test_cases/ the example paths
```

`scripts/sheet_sim.py`, `check_paths.py`, `decrement_check.py`, `plot_sample_paths.py` and `price_flat.py` are the first checks of the payoff rules and the flat-rate pricer (σ 15.2%, flat 3% curve). They are kept as records and are not needed for the results above.
