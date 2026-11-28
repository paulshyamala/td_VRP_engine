# TD Autocallable Note: Pricing Engine and Historical Replay

A Monte Carlo pricer for TD's Canada Utilities 200 AR Index-Linked Autocallable Coupon Notes, Series 3686F (Fundserv TDN7464). It values the note on market inputs, explains the gap to TD's estimated value, and replays the note on 27 years of real prices.

## Key results

- **\$93.70 fair value** per \$100 against TD's estimate of \$96.34: a fee of 6.30% vs the 3.66% TD's figure implies.
- **\$2.64 gap:** 69% comes from TD's funding rate (discounting below its market spread) and 31% from volatility; TD's value needs volatility below 13.56% even at a 0bp spread.
- **4.96% a year decrement:** the fixed 200 points grow to 6.61% of the index after a 25% fall.
- **500 finished monthly issues since 1999:** 3 capital losses, all XIU issues from 2000 and 2008; mean IRR about 8.2% to 8.6% against a 2.0% to 2.8% GoC yield at issue.
- **4.2% / 3.6% a year over 7 years** (XIU / ZUT, called cash reinvested at GoC) against 7.8% / 8.8% for holding the ETF: the note beat holding in 20% / 10% of cases, and in 79% of the 2007–08 issues.

**[Memo (PDF)](docs/memo.pdf)** · **[Tableau dashboard](https://public.tableau.com/app/profile/paul.shyamala/viz/TDAutocallableHistoricalReplay/Dashboard1)** · **[Full methodology](docs/methodology.md)**

## Contents

- [Objective](#objective)
- [Data](#data)
- [Method](#method)
- [Results](#results)
- [Conclusions](#conclusions)
- [Limitations](#limitations)
- [How to run](#how-to-run)
- [License](#license)

## Objective

Value Series 3686F, a 7-year autocallable note on a utilities index with a fixed 200-point annual decrement, using market inputs; explain why the result differs from TD's estimated value; and test how notes like it would have paid out on real prices since 1999.

## Data

All inputs are public; the source documents themselves are not stored in this repo.

| Source | What it gives |
|---|---|
| [TD investor summary](https://notes.tdsecurities.com/api/v1/notes/file/17398/investor_summary/EN) and pricing supplement (Sept 15, 2026) | Note terms, valuation and coupon dates, TD's \$96.34 estimated value |
| [Solactive index guideline](https://www.solactive.com/downloads/Guideline-Solactive-Canada-Utilities-200-AR-Index.pdf) and factsheet ([figures used](docs/index_facts.md)) | Index formula, decrement, index volatility; opening level 4,031.74 from https://notes.tdsecurities.com |
| Bank of Canada zero-coupon curve and Valet API | GoC zero curve for Sept 25, 2026; GoC 7-year benchmark yields |
| Yahoo Finance (yfinance) | Adjusted closes for ZUT, XIU and XUT |
| SEC EDGAR, The Toronto-Dominion Bank (CIK 947263), forms 424B2 and FWP | TD's USD senior bond spreads; estimated values on its US autocallable notes |
| FRED series BAMLC0A3CA and BAMLC0A2CAA | ICE BofA US Corporate A and AA spreads, as a cross-check |

## Method

1. **Rules:** TD's terms written out in [rules.md](rules.md); the payoff code reproduces TD's four worked examples to the cent.
2. **Index:** total-return paths turned into the AR index with Solactive's formula (200 points a year, Act/360, rounded daily).
3. **Paths:** daily geometric Brownian motion, validated against Black-Scholes (within 0.9 standard errors).
4. **Discounting:** GoC zero curve, plus TD's credit spread on discounting only.
5. **Fair value:** bond floor + contingent coupons − short put + auto-call, all on the same paths.
6. **Sensitivities:** bump-and-reprice Greeks with common random numbers, a volatility × spread grid, and the volatility that matches \$96.34.
7. **Replay:** one note per month on XIU (from 1999) and ZUT (from 2010) adjusted closes, with IRR against the GoC 7-year yield at issue.
8. **ETF comparison:** the note's 7-year return, with called cash reinvested at GoC, against holding the ETF.

```mermaid
flowchart LR
    A[TD documents<br/>rules.md] --> B[Payoff code]
    C[GBM paths<br/>+ 200-point decrement] --> D[Monte Carlo pricer]
    B --> D
    E[GoC curve<br/>+ TD spread] --> D
    D --> F[Fair value, decomposition,<br/>Greeks, implied vol]
    G[ETF prices<br/>XIU, ZUT] --> H[Historical replay]
    B --> H
    H --> I[IRR vs GoC<br/>7-year return vs ETF]
```

| Input | Base case | Why |
|---|---|---|
| Volatility | 14.18% | ZUT's 5-year history to the pricing date; covers the 2022 rate shock |
| Credit spread | 73bp | TD's USD senior bonds, interpolated to 7 years |
| Discount curve | GoC zero curve, Sept 25, 2026 | The note's pricing date |
| Simulation | 100,000 paths, seed 42 | Standard errors about \$0.08 |
| Decrement | 200 points a year, Act/360 | Solactive's index formula |

## Results

### Fair value and fee

At the base case the note is worth \$93.70, a fee of 6.30% of the issue price (about 0.90% a year). The bond floor is worth \$72.93, the coupons \$39.27, the short put −\$14.43 and the auto-call −\$4.07. The auto-call costs the holder money: the coupons lost after a call are worth more than getting the principal back early plus the losses the call avoids. A lower credit spread raises the value, but even at 0bp it stays below TD's \$96.34; matching it needs volatility of 13.56% at 0bp or 12.14% at the 73bp market spread.

| Credit spread | 0bp | 50bp | **73bp (market)** | 100bp |
|---|---|---|---|---|
| Fair value | 95.52 | 94.27 | **93.70** | 93.04 |
| Fee | 4.48 | 5.73 | **6.30** | 6.96 |

![Fee waterfall](figures/fig1_fee_waterfall.png)

### Sensitivities

- **Vega −1.19:** each extra volatility point costs \$1.19, because the investor is short the put and the contingent coupons.
- **CS01 −0.0245:** each basis point of TD spread costs about 2.5 cents.
- **Delta +0.83:** the note gains about \$0.83 per 1% rise in the index.

Across 10% to 18% volatility and 0 to 125bp, the value ranges from \$88.64 to \$102.02. TD's \$96.34 is reached only below the dashed line: volatility under 13.6% at 0bp, 12.2% at 73bp and 11.2% at 125bp. The decrement adds a drag that grows as the index falls: 4.96% a year at the opening level, 1.39 points above the target index's 3.57% dividend yield, and 6.61% after a 25% fall ([decrement chart](figures/fig4_decrement_drag.png)).

![Fair value heatmap](figures/fig3_fv_heatmap.png)

### Historical replay

Of 500 finished notes (313 XIU, 187 ZUT), 91% and 100% were called, about half at month 12. Three XIU notes lost capital (2000-08, 2008-05 and 2008-06 issues); no ZUT note did. Mean IRRs were 8.2% (XIU) and 8.6% (ZUT) against a GoC yield at issue of 2.8% and 2.0%. Over the same 7 years, with called cash reinvested at GoC, the note returned 4.2% and 3.6% a year against 7.8% and 8.8% for holding the ETF, beating it in 20% and 10% of notes; the exception is 2007–08, when XIU notes beat the ETF 79% of the time. Realized volatility (14.1% and 14.2%) was close to the 14.18% priced, so the excess over GoC came from equity growth, not a volatility premium. The risk-neutral model expected 64% of notes to be called and 29% to end below the barrier; history was kinder because the model grows the index at the risk-free rate, below the 4.96% decrement, while the ETFs grew well above it.

![Historical replay](figures/fig5_replay_irr.png)

Explore the replay by proxy and issue year in the [Tableau dashboard](https://public.tableau.com/app/profile/paul.shyamala/viz/TDAutocallableHistoricalReplay/Dashboard1).

## Conclusions

On market inputs the note is worth \$93.70 per \$100; the \$6.30 difference from the issue price reflects the cost of embedded features, hedging and distribution, and most of the gap to TD's \$96.34 comes from TD's funding rate. Historically the note paid well above GoC bonds but trailed holding the ETF in most 7-year windows, winning mainly when issued just before a crash. It suits income investors with a flat-to-rising view who accept capped upside, reinvestment risk, TD credit risk and losses in a deep, lasting crash.

## Limitations

- Constant volatility ignores the skew, so the model likely overstates the note's value.
- The credit spread is an assumption, which is why a range of spreads is shown.
- Replay windows overlap (about 2 independent 7-year windows for ZUT, 3–4 for XIU), so the results are descriptive.
- Proxy data is imperfect: XIU is not a utilities index, ZUT's history is short and its 0.61% MER is assumed.
- The 7-year ETF comparison assumes called cash sits in GoC bonds, a conservative case for the note.
- No secondary-market or early-sale pricing is modelled.

The full list is in [docs/methodology.md](docs/methodology.md#assumptions-and-limitations-full-list).

## How to run

Python 3.12, from the repo root; downloads need network access.

```
pip install -r requirements.txt
python3 src/data.py                    # prices and GoC yields (fast)
python3 scripts/fair_value.py          # slow, about 9 min; then fair_value_0bp.py and rebase.py (several min)
python3 scripts/greeks.py              # a few min; sensitivity_figures.py is slow, about 5 min
python3 scripts/replay_all.py          # about 15 s; then replay_compare.py and make_tableau_csv.py
python3 -m pytest -q                   # about 1 min
cd docs && pandoc memo.md -f markdown-implicit_figures -o memo.pdf --pdf-engine=xelatex -V fontsize=11pt -V geometry:margin=2cm -H memo_header.tex --lua-filter=pagebreak.lua
```

## License

MIT; see [LICENSE](LICENSE).
