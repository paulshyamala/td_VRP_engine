"""The base-case volatility and credit spread, kept in one place.

BASE_SIGMA: annualized volatility of ZUT.TO (daily log returns, sample stdev,
times sqrt(252)) over the 5 years ending on the pricing date, 2021-09-25 to
2026-09-25 (1,255 trading days); vol.vol_to_pricing_date() recomputes it. The
5-year window covers a full cycle, including the 2022 rate shock. The
full-history vol (15.2%) and the index's since-2019 vol (17.8%) are kept as
stress cases.

BASE_SPREAD: TD's 7-year market credit spread, 73bp. Interpolated linearly in
term between TD's fixed-rate USD senior bonds priced on 2026-09-21 (5.02y at
T+65bp and 10.02y at T+85bp), from the pricing term sheets on SEC EDGAR; see
scripts/td_spread.py and data/processed/td_credit_spread.csv. Not adjusted
for: USD used as a proxy for CAD, the new-issue premium, and the fact that
those bonds are bail-inable while structured notes are not.
"""
BASE_SIGMA = 0.14183
BASE_SPREAD = 0.0073

STRESS_SIGMAS = [0.152, 0.178]
