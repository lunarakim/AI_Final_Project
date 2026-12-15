"""Tests for data/public_conjura.py (conversion of the public Conjura MMM dataset) and the derived files."""

from pathlib import Path

import pandas as pd
import pytest

from data.public_conjura import CAMPAIGN, CHANNEL, SHOPS, convert_timeseries
from data.schema import REQUIRED_COLUMNS
from data.validator import validate_marketing_data
from ui import integration

PUBLIC = Path(__file__).resolve().parents[1] / "data" / "public"


def _raw() -> pd.DataFrame:
    """Two days of one shop in the original upper-case layout, plus another shop that must be ignored."""
    return pd.DataFrame({
        "MMM_TIMESERIES_ID": ["s1", "s1", "other"],
        "CURRENCY_CODE": ["GBP", "GBP", "USD"],
        "DATE_DAY": ["2024-01-02", "2024-01-01", "2024-01-01"],
        "ALL_PURCHASES": [10, 4, 99],
        "ALL_PURCHASES_ORIGINAL_PRICE": [500.0, 200.0, 1.0],
        "ALL_PURCHASES_GROSS_DISCOUNT": [50.0, None, 0.0],
        "GOOGLE_PAID_SEARCH_SPEND": [20.0, 10.0, 1.0],
        "META_FACEBOOK_SPEND": [None, 5.5, 1.0],
        "TIKTOK_SPEND": [None, None, 1.0],
        "GOOGLE_PAID_SEARCH_CLICKS": [30, 20, 1],
        "META_FACEBOOK_CLICKS": [None, 10, 1],
        "GOOGLE_PAID_SEARCH_IMPRESSIONS": [1000, 800, 1],
        "META_FACEBOOK_IMPRESSIONS": [None, 400, 1],
        "DIRECT_CLICKS": [500, 500, 500],          # non-paid traffic must NOT be counted as ad clicks
        "ORGANIC_SEARCH_CLICKS": [300, 300, 300],
    })


def test_convert_sums_paid_channels_and_keeps_shop_totals():
    out = convert_timeseries(_raw(), "s1")
    assert list(out.columns) == REQUIRED_COLUMNS
    assert list(out["date"]) == ["2024-01-01", "2024-01-02"]  # sorted by date
    first = out.iloc[0]
    assert (first["channel"], first["campaign"]) == (CHANNEL, CAMPAIGN)
    assert first["ad_spend"] == pytest.approx(15.5)            # 10 + 5.5, missing TikTok counts as 0
    assert first["clicks"] == 30 and first["impressions"] == 1200  # direct/organic clicks excluded
    assert first["conversions"] == 4
    assert first["revenue"] == pytest.approx(200.0)            # missing discount counts as 0
    second = out.iloc[1]
    assert second["revenue"] == pytest.approx(450.0)           # 500 - 50
    assert second["ad_spend"] == pytest.approx(20.0)


def test_convert_unknown_id_is_an_error():
    with pytest.raises(ValueError, match="No rows"):
        convert_timeseries(_raw(), "missing")


def test_convert_rejects_mixed_currency():
    raw = _raw()
    raw.loc[1, "CURRENCY_CODE"] = "EUR"
    with pytest.raises(ValueError, match="currencies"):
        convert_timeseries(raw, "s1")


@pytest.mark.parametrize("name", list(SHOPS))
def test_derived_files_exist_and_follow_schema(name):
    df = pd.read_csv(PUBLIC / name)
    assert list(df.columns) == REQUIRED_COLUMNS
    assert df["date"].is_unique and df["channel"].eq(CHANNEL).all()


def test_shop_a_passes_validation_and_matches_hand_calculation():
    raw = pd.read_csv(PUBLIC / "conjura_shop_a_beauty_gbp.csv")
    result = validate_marketing_data(raw)
    assert result.is_valid, result.errors
    kpis = integration.calculate_kpis(result.clean_df)
    assert kpis["roas"] == pytest.approx(raw["revenue"].sum() / raw["ad_spend"].sum())
    assert kpis["roas"] == pytest.approx(31.4173, abs=1e-4)
    assert kpis["cpa"] == pytest.approx(6.4246, abs=1e-4)


def test_shop_b_is_stopped_by_the_validator():
    # Source anomaly: 16-17 Dec 2020 have 426,403 and 330,833 orders with almost no ad clicks.
    result = validate_marketing_data(pd.read_csv(PUBLIC / "conjura_shop_b_apparel_usd.csv"))
    assert not result.is_valid
    assert any("Conversions are greater than clicks" in e for e in result.errors)
