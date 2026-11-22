"""Checks that the base-case constants match the data they come from."""
import pandas as pd
import pytest

from base_case import BASE_SIGMA, BASE_SPREAD
from data import cache_path
from vol import vol_to_pricing_date

ROOT_CSV = cache_path("ZUT.TO").parent.parent / "processed" / "td_credit_spread.csv"


@pytest.mark.skipif(not cache_path("ZUT.TO").exists(), reason="ZUT.TO prices not downloaded")
def test_base_sigma_is_5y_zut_vol():
    assert vol_to_pricing_date() == pytest.approx(BASE_SIGMA, abs=5e-6)


@pytest.mark.skipif(not ROOT_CSV.exists(), reason="run scripts/td_spread.py first")
def test_base_spread_matches_td_bonds():
    table = pd.read_csv(ROOT_CSV)
    estimate = table.loc[table["kind"] == "estimate_7y", "spread_bp"].iloc[0]
    assert BASE_SPREAD == pytest.approx(estimate / 10000, abs=1e-12)
