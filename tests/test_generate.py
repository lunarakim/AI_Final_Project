"""Tests for data/generate.py: reproducibility, schema and the planted patterns from data/DATASET.md.

KPIs are calculated here with plain pandas sums, independently of the analytics module.
"""

from __future__ import annotations

import pandas as pd
import pytest

from data.generate import OUTPUT_PATH, generate_demo_dataset
from data.loader import load_marketing_data
from data.schema import REQUIRED_COLUMNS
from data.validator import validate_marketing_data


@pytest.fixture(scope="module")
def demo() -> pd.DataFrame:
    return generate_demo_dataset()


def totals(df: pd.DataFrame, by) -> pd.DataFrame:
    """Sum the base metrics per group and calculate KPIs from the sums."""
    t = df.groupby(by)[["impressions", "clicks", "ad_spend", "conversions", "revenue"]].sum()
    t["roas"] = t["revenue"] / t["ad_spend"]
    t["conversion_rate"] = t["conversions"] / t["clicks"]
    t["cpa"] = t["ad_spend"] / t["conversions"]
    return t


def with_month(df):
    return df.assign(month=df["date"].dt.month)


def with_week(df):
    return df.assign(week=df["date"].dt.to_period("W-SUN").dt.start_time)


# --- reproducibility and schema ------------------------------------------------------

def test_same_seed_same_data(demo):
    pd.testing.assert_frame_equal(demo, generate_demo_dataset(42))


def test_other_seed_other_data(demo):
    assert not demo.equals(generate_demo_dataset(7))


def test_passes_validation_without_warnings(demo):
    result = validate_marketing_data(demo)
    assert result.is_valid, result.errors
    assert result.warnings == []
    pd.testing.assert_frame_equal(result.clean_df, demo)


def test_basic_shape(demo):
    assert list(demo.columns) == REQUIRED_COLUMNS
    assert len(demo) == 1167
    assert demo["date"].min() == pd.Timestamp("2026-09-01")
    assert demo["date"].max() == pd.Timestamp("2026-11-30")
    assert set(demo["channel"]) == {"Google Ads", "Facebook", "Instagram", "TikTok", "Email"}
    assert set(demo["campaign"]) == {"Autumn Sale", "Retargeting", "Brand Awareness",
                                     "New Collection", "Black Friday", "Newsletter"}


def test_committed_csv_matches_generator(demo):
    """data/demo_marketing_data.csv must be regenerated if the generator changes."""
    result = validate_marketing_data(load_marketing_data(OUTPUT_PATH))
    assert result.is_valid
    pd.testing.assert_frame_equal(result.clean_df, demo, check_exact=False, rtol=0, atol=1e-9)


def test_campaign_dates(demo):
    new_collection = demo[demo["campaign"] == "New Collection"]["date"]
    black_friday = demo[demo["campaign"] == "Black Friday"]["date"]
    assert new_collection.min() == pd.Timestamp("2026-10-01")
    assert black_friday.min() == pd.Timestamp("2026-11-20")


# --- planted patterns (data/DATASET.md) ----------------------------------------------

def test_totals(demo):
    assert demo["ad_spend"].sum() == pytest.approx(160335.92, abs=0.01)
    assert demo["revenue"].sum() == pytest.approx(394624.95, abs=0.01)


def test_channel_ranking_by_roas(demo):
    roas = totals(demo, "channel")["roas"].sort_values(ascending=False)
    assert roas.index.tolist() == ["Email", "Google Ads", "Facebook", "Instagram", "TikTok"]
    assert roas["Email"] == pytest.approx(8.98, abs=0.01)
    assert roas["Google Ads"] == pytest.approx(3.75, abs=0.01)
    assert roas["TikTok"] == pytest.approx(0.98, abs=0.01)


def test_campaign_efficiency(demo):
    t = totals(demo, "campaign")
    assert t["roas"].idxmax() == "Newsletter"
    assert t["roas"].idxmin() == "Brand Awareness"
    assert t["cpa"].idxmax() == "Brand Awareness"
    assert t.loc["Brand Awareness", "roas"] < 1  # returns less than it costs


def test_spend_grows_each_month(demo):
    monthly = totals(with_month(demo), "month")
    assert monthly["ad_spend"].is_monotonic_increasing
    assert monthly["roas"].is_monotonic_decreasing


def test_tiktok_more_spend_lower_roas(demo):
    tiktok = totals(with_month(demo[demo["channel"] == "TikTok"]), "month")
    assert tiktok["ad_spend"].is_monotonic_increasing
    assert tiktok["roas"].is_monotonic_decreasing
    assert tiktok["conversion_rate"].is_monotonic_decreasing


def test_facebook_conversion_rate_falls(demo):
    facebook = totals(with_month(demo[demo["channel"] == "Facebook"]), "month")
    assert facebook.loc[11, "conversion_rate"] < 0.8 * facebook.loc[9, "conversion_rate"]


def test_lowest_roas_week_and_main_contributor(demo):
    weekly = totals(with_week(demo), "week")
    full_weeks = weekly.drop([pd.Timestamp("2026-08-31"), pd.Timestamp("2026-11-30")])  # partial weeks
    assert full_weeks["roas"].idxmin() == pd.Timestamp("2026-11-09")
    assert full_weeks.loc[pd.Timestamp("2026-11-09"), "roas"] == pytest.approx(1.81, abs=0.01)

    two_weeks = with_week(demo)
    by_channel = totals(two_weeks, ["week", "channel"])["roas"].unstack("week")
    change = by_channel[pd.Timestamp("2026-11-09")] - by_channel[pd.Timestamp("2026-11-02")]
    paid = change.drop("Email")  # Email has a tiny budget
    assert paid.idxmin() == "Instagram"


def test_black_friday_week_has_highest_revenue(demo):
    weekly = totals(with_week(demo), "week")
    assert weekly["revenue"].idxmax() == pd.Timestamp("2026-11-23")
