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


def test_week_and_month_crossing_new_year(sample_df):
    df = sample_df.iloc[:3].copy()
    df["date"] = pd.to_datetime(["2025-12-31", "2026-01-04", "2026-01-05"])
    df["revenue"] = [5.0, 7.0, 11.0]
    weekly = kpi_trend(df, "revenue", "W")
    assert list(weekly.period) == list(pd.to_datetime(["2025-12-29", "2026-01-05"]))
    assert list(weekly.revenue) == [12, 11]
    assert list(kpi_trend(df, "revenue", "M").revenue) == [5, 18]


@pytest.mark.parametrize("group_by", ["campaign", "channel"])
def test_roas_contributions_reverse_sign_and_cancel(sample_df, group_by):
    forward = roas_change_contribution(sample_df, A, B, group_by).set_index(group_by)
    backward = roas_change_contribution(sample_df, B, A, group_by).set_index(group_by)
    for key in forward.index:
        assert forward.at[key, "contribution"] == pytest.approx(-backward.at[key, "contribution"])
    same = roas_change_contribution(sample_df, A, A, group_by)
    assert (same.contribution == 0).all()


def test_contribution_with_decimal_amounts_across_channels(sample_df):
    df = sample_df.iloc[:3].copy()
    df["date"] = pd.to_datetime([A[0], A[1], B[0]])
    df["channel"] = ["A", "B", "B"]
    df["ad_spend"] = [0.10, 0.20, 0.30]
    df["revenue"] = [0.0, 0.30, 0.30]
    # Both periods have spend and revenue of 0.30. All revenue belongs to B.
    result = roas_change_contribution(df, A, B)
    assert (result.contribution == 0).all()


def test_contribution_requires_finite_total_across_groups(sample_df):
    df = sample_df.iloc[:3].copy()
    df["date"] = pd.to_datetime([A[0], A[1], B[0]])
    df["channel"] = ["A", "B", "B"]
    df["ad_spend"] = [1e308, 1e308, 1.0]
    with pytest.raises(ValueError, match="range"):
        roas_change_contribution(df, A, B)
