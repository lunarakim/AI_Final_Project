"""Check calendar aggregation and ROAS decomposition, including zero spend."""

from __future__ import annotations

import pandas as pd
import pytest

from analytics.trends import kpi_trend, roas_change_contribution

A = ("2026-01-05", "2026-01-11")
B = ("2026-01-12", "2026-01-18")


@pytest.mark.parametrize("metric, values", [
    ("ad_spend", [360, 200]), ("revenue", [1000, 650]), ("conversions", [13, 12]),
    ("roas", [1000 / 360, 650 / 200]), ("conversion_rate", [13 / 180, 12 / 115]),
])
def test_weekly_trends(sample_df, metric, values):
    original = sample_df.copy()
    result = kpi_trend(sample_df, metric)
    assert list(result) == ["period", metric]
    assert result.period.tolist() == list(pd.to_datetime([A[0], B[0]]))
    assert result[metric].tolist() == pytest.approx(values)
    pd.testing.assert_frame_equal(sample_df, original)


def test_daily_by_channel(sample_df):
    result = kpi_trend(sample_df, "cpa", "D", "channel")
    assert list(result) == ["period", "channel", "cpa"]
    assert result.set_index(["period", "channel"]).index.is_monotonic_increasing
    assert result.loc[result.channel == "Instagram", "cpa"].isna().all()
    assert result.loc[result.channel == "Google Ads", "cpa"].tolist() == [20, 20, 50]


def test_monthly_campaigns_and_missing_month(sample_df):
    df = sample_df.copy()
    df.loc[df.date >= B[0], "date"] += pd.DateOffset(months=2)
    result = kpi_trend(df, "revenue", "M", "campaign")
    sale = result[result.campaign == "Spring Sale"]
    assert sale.period.tolist() == list(pd.to_datetime(["2026-01-01", "2026-03-01"]))
    assert sale.revenue.tolist() == [1000, 500]


@pytest.mark.parametrize("metric, freq, group", [
    ("profit", "W", None), ("cpa", "Q", None), ("cpa", "M", "region"),
])
def test_invalid_trend_options(empty_df, metric, freq, group):
    with pytest.raises(ValueError, match="metric|freq|group_by"):
        kpi_trend(empty_df, metric, freq, group)


def test_channel_contributions(sample_df):
    original = sample_df.copy()
    result = roas_change_contribution(sample_df, A, B)
    assert list(result) == [
        "channel", "ad_spend_a", "ad_spend_b", "spend_share_a", "spend_share_b",
        "roas_a", "roas_b", "contribution",
    ]
    assert result.contribution.is_monotonic_increasing
    assert result.spend_share_a.sum() == pytest.approx(1)
    assert result.spend_share_b.sum() == pytest.approx(1)
    assert result.contribution.sum() == pytest.approx(3.25 - 1000 / 360)
    channels = result.set_index("channel")
    assert channels.loc["Google Ads", "contribution"] == pytest.approx(200 / 200 - 880 / 360)
    assert channels.loc["Facebook", "contribution"] == pytest.approx(300 / 200 - 120 / 360)
    assert channels.loc["Instagram", "contribution"] == 0
    # Email appears only in B and has revenue but no spend.
    assert channels.loc["Email", "spend_share_a"] == 0
    assert pd.isna(channels.loc["Email", "roas_b"])
    assert channels.loc["Email", "contribution"] == pytest.approx(150 / 200)
    pd.testing.assert_frame_equal(sample_df, original)


def test_disappearing_campaign(sample_df):
    result = roas_change_contribution(sample_df, B, A, "campaign").set_index("campaign")
    assert result.loc["Retargeting", "contribution"] == pytest.approx(-0.75)
    assert result.contribution.sum() == pytest.approx(1000 / 360 - 3.25)


def test_undefined_overall_roas(sample_df):
    # On Jan 13 all groups have zero spend.
    no_spend = ("2026-01-13", "2026-01-13")
    result = roas_change_contribution(sample_df, A, no_spend)
    assert result.contribution.isna().all()
    assert result.spend_share_b.isna().all()
    assert result.roas_b.isna().all()


def test_empty_trends_and_contributions(empty_df):
    trend = kpi_trend(empty_df, "ctr", "D")
    assert trend.empty and list(trend) == ["period", "ctr"]
    assert pd.api.types.is_datetime64_any_dtype(trend.period)
    result = roas_change_contribution(empty_df, A, B)
    assert result.empty and "contribution" in result


def test_invalid_contribution_options(sample_df):
    with pytest.raises(ValueError, match="group_by"):
        roas_change_contribution(sample_df, A, B, None)
    with pytest.raises(ValueError, match="period_a"):
        roas_change_contribution(sample_df, A[::-1], B)
