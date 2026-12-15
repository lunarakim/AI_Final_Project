"""Check the approved campaign thresholds and the evidence behind each flag."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from analytics.recommendations import generate_recommendations


def _campaigns(sample_df, rows):
    """Build synthetic cases with known totals, enough clicks and one row per campaign."""
    df = sample_df.iloc[:len(rows)].copy()
    df["impressions"] = 1000
    df["clicks"] = 100
    df[["campaign", "ad_spend", "conversions", "revenue"]] = pd.DataFrame(
        rows, index=df.index, columns=["campaign", "ad_spend", "conversions", "revenue"]
    )
    return df


def test_no_conversions_and_zero_spend_campaign(sample_df):
    original = sample_df.copy()
    items = generate_recommendations(sample_df)
    assert len(items) == 2
    assert all(set(item) == {"severity", "title", "message", "evidence"} for item in items)
    assert all(item["severity"] == "high" for item in items)
    assert all(item["evidence"]["campaign"] == "Brand Awareness" for item in items)
    assert items[0]["evidence"]["conversions"] == 0
    assert items[0]["evidence"]["ad_spend"] == 60
    assert "cpa" not in items[0]["evidence"]
    assert items[1]["evidence"]["roas"] == 0
    assert items[1]["evidence"]["benchmark_roas"] == pytest.approx(1500 / 560)
    json.dumps(items, allow_nan=False)
    pd.testing.assert_frame_equal(sample_df, original)


def test_relative_flags_use_pooled_paid_totals(sample_df):
    df = _campaigns(sample_df, [
        ("A", 120.0, 4, 180.0), ("B", 80.0, 6, 320.0), ("Free", 0.0, 50, 900.0),
    ])
    items = generate_recommendations(df)
    assert len(items) == 2
    assert all(item["evidence"]["campaign"] == "A" for item in items)
    by_cost, by_return = [item["evidence"] for item in items]
    assert by_cost["cpa"] == 30
    assert by_cost["benchmark_cpa"] == 20
    assert by_cost["cpa_limit"] == 25
    assert by_return["roas"] == 1.5
    assert by_return["benchmark_roas"] == 2.5
    assert by_return["roas_limit"] == 1.875
    json.dumps(items, allow_nan=False)


def test_exact_thresholds_do_not_trigger(sample_df):
    df = _campaigns(sample_df, [("A", 100.0, 4, 150.0), ("B", 100.0, 6, 250.0)])
    # Pooled CPA = 20 and ROAS = 2. A is exactly 25% above and below respectively.
    assert generate_recommendations(df) == []
    assert generate_recommendations(_campaigns(sample_df, [("C", 20.0, 1, 20.0)])) == []


def test_strongest_alert_first_and_no_duplicate_roas_warning(sample_df):
    df = _campaigns(sample_df, [("A", 120.0, 4, 60.0), ("B", 80.0, 6, 440.0)])
    items = generate_recommendations(df)
    assert [item["severity"] for item in items] == ["high", "medium"]
    assert items[0]["evidence"]["roas"] == 0.5
    assert items[0]["evidence"]["roas_limit"] == 1
    assert items[1]["evidence"]["cpa"] == 30


def test_no_conversions_in_entire_selection(sample_df):
    df = sample_df[sample_df.channel == "Instagram"]
    items = generate_recommendations(df)
    assert items and all("cpa" not in item["evidence"] for item in items)
    json.dumps(items, allow_nan=False)


def test_no_paid_campaigns_or_data(empty_df, sample_df):
    assert generate_recommendations(empty_df) == []
    assert generate_recommendations(sample_df[sample_df.ad_spend == 0]) == []


def test_missing_input_not_treated_as_zero(sample_df):
    with pytest.raises(ValueError, match="campaign"):
        generate_recommendations(sample_df.drop(columns="campaign"))


@pytest.mark.parametrize("spend, revenue_a, revenue_b", [(1.10, 1.65, 2.75), (1.64, 2.46, 4.10)])
def test_decimal_rounding_at_thresholds(sample_df, spend, revenue_a, revenue_b):
    # Same exact 25% boundaries as above, but in decimal currency amounts.
    df = _campaigns(sample_df, [("A", spend, 4, revenue_a), ("B", spend, 6, revenue_b)])
    assert generate_recommendations(df) == []


def test_campaign_thresholds_apply_after_merging_channels(sample_df):
    # One row alone looks inefficient, but the campaign total has ROAS 2 and CPA 10.
    df = _campaigns(sample_df, [
        ("Combined", 40.0, 0, 0.0), ("Combined", 60.0, 10, 200.0),
        ("Other", 100.0, 10, 200.0),
    ])
    df["channel"] = ["Social", "Search", "Search"]
    assert generate_recommendations(df) == []
    single = generate_recommendations(df[df.channel == "Social"])
    assert {item["evidence"]["campaign"] for item in single} == {"Combined"}
    assert all(item["severity"] == "high" for item in single)
