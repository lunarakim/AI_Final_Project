"""R2 comparison checks against the hand-calculated shared dataset."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from analytics.compare import compare_periods, rank_by_metric

A = ("2026-01-05", "2026-01-06")
B = (date(2026, 1, 12), date(2026, 1, 13))
METRICS = [
    "impressions", "clicks", "ad_spend", "conversions", "revenue",
    "ctr", "cpc", "conversion_rate", "cpa", "roas",
]


def test_rank_channels(sample_df, sample_expected):
    original = sample_df.copy()
    ranked = rank_by_metric(sample_df, "channel", "roas")
    assert list(ranked) == ["channel", *METRICS, "rank"]
    assert ranked.channel.tolist() == ["Google Ads", "Facebook", "Instagram", "Email"]
    assert ranked["rank"].tolist() == [1, 2, 3, 4]
    assert ranked.roas.iloc[0] == pytest.approx(sample_expected["by_channel"]["Google Ads"]["roas"])
    assert pd.isna(ranked.roas.iloc[-1])
    pd.testing.assert_frame_equal(sample_df, original)


def test_rank_campaigns_and_limit(sample_df):
    ranked = rank_by_metric(sample_df, "campaign", "cpa", ascending=True, top_n=2)
    assert ranked.campaign.tolist() == ["Retargeting", "Spring Sale"]
    assert ranked.cpa.tolist() == pytest.approx([0, 25])
    assert ranked["rank"].tolist() == [1, 2]
    one = sample_df[sample_df.channel == "Instagram"]
    assert rank_by_metric(one, "channel", "ad_spend", top_n=5).ad_spend.tolist() == [60]


def test_ties_in_group_order(sample_df):
    ranked = rank_by_metric(sample_df, "channel", "cpc", ascending=True)
    assert ranked.channel.tolist() == ["Email", "Facebook", "Instagram", "Google Ads"]


@pytest.mark.parametrize("kwargs", [
    {"metric": "roi"}, {"group_by": "region"}, {"group_by": ["channel"]},
    {"top_n": 0}, {"top_n": -2}, {"top_n": 1.5}, {"top_n": True}, {"ascending": "no"},
])
def test_bad_ranking_inputs(empty_df, kwargs):
    args = {"group_by": "channel", "metric": "cpa", **kwargs}
    with pytest.raises(ValueError, match="metric|group_by|top_n|ascending"):
        rank_by_metric(empty_df, **args)


def test_inclusive_periods_and_change(sample_df):
    original = sample_df.copy()
    result = compare_periods(sample_df, A, B)
    expected_columns = [
        f"{metric}_{part}" for metric in METRICS for part in ("a", "b", "change", "change_pct")
    ]
    assert list(result) == ["group", *expected_columns]
    assert result.group.tolist() == ["total"]
    row = result.iloc[0]
    for metric, (before, after) in {
        "impressions": (7000, 3500), "clicks": (180, 115), "ad_spend": (360, 200),
        "conversions": (13, 12), "revenue": (1000, 650), "roas": (1000 / 360, 650 / 200),
        "ctr": (180 / 7000, 115 / 3500), "conversion_rate": (13 / 180, 12 / 115),
        "cpc": (360 / 180, 200 / 115), "cpa": (360 / 13, 200 / 12),
    }.items():
        assert row[f"{metric}_a"] == pytest.approx(before)
        assert row[f"{metric}_b"] == pytest.approx(after)
        assert row[f"{metric}_change"] == pytest.approx(after - before)
        assert row[f"{metric}_change_pct"] == pytest.approx((after - before) / before)
    pd.testing.assert_frame_equal(sample_df, original)


def test_new_and_missing_groups_are_not_observed_zeros(sample_df):
    result = compare_periods(sample_df, A, B, "channel").set_index("channel")
    assert pd.isna(result.loc["Email", "revenue_a"])
    assert result.loc["Email", "revenue_b"] == 150
    assert pd.isna(result.loc["Email", "revenue_change"])
    assert result.loc["Instagram", "revenue_change"] == 0
    assert pd.isna(result.loc["Instagram", "revenue_change_pct"])
    assert pd.isna(result.loc["Instagram", "cpa_change"])
    reverse = compare_periods(sample_df, B, A, "campaign").set_index("campaign")
    assert pd.isna(reverse.loc["Retargeting", "clicks_b"])
    assert reverse.loc["Spring Sale", "revenue_change"] == 500


def test_single_day_and_unobserved_period(sample_df):
    result = compare_periods(sample_df, ("2026-01-05", "2026-01-05"), ("2027-01-01", "2027-01-02"))
    assert result.revenue_a.iloc[0] == 520
    assert pd.isna(result.revenue_b.iloc[0])
    assert pd.isna(result.revenue_change_pct.iloc[0])


def test_empty_comparison_and_ranking(empty_df):
    assert rank_by_metric(empty_df, "channel", "roas").empty
    assert list(compare_periods(empty_df, A, B, "campaign"))[0] == "campaign"
    total = compare_periods(empty_df, A, B)
    assert total.empty and list(total)[0] == "group"
    assert len(total.columns) == 41


@pytest.mark.parametrize("bad", [
    None, "2026-01-01", (), ("2026-01-01",), (None, "2026-01-01"),
    ("2026-02-29", "2026-03-01"), ("2026-01-06", "2026-01-05"), (pd.NaT, pd.NaT),
])
def test_bad_periods(sample_df, bad):
    with pytest.raises(ValueError, match="period_a"):
        compare_periods(sample_df, bad, B)
    with pytest.raises(ValueError, match="period_b"):
        compare_periods(sample_df, A, bad)


def test_bad_comparison_group(sample_df):
    with pytest.raises(ValueError, match="group_by"):
        compare_periods(sample_df, A, B, "region")


def test_same_money_split_across_rows_means_no_change(sample_df):
    df = sample_df.iloc[:3].copy()
    df["date"] = pd.to_datetime(["2026-01-05", "2026-01-06", "2026-01-12"])
    df["channel"] = ["A", "A", "B"]
    df["ad_spend"] = [0.10, 0.20, 0.30]
    df["revenue"] = [1.0, 2.0, 3.0]
    df["conversions"] = [1, 1, 2]
    change = compare_periods(df, A, B).iloc[0]
    for metric in ("ad_spend", "cpa", "roas"):
        assert change[f"{metric}_change"] == 0
        assert change[f"{metric}_change_pct"] == 0
    # Both ROAS values are 10. Ties keep the alphabetical group order.
    assert list(rank_by_metric(df, "channel", "roas").channel) == ["A", "B"]


def test_equal_and_overlapping_inclusive_periods(sample_df):
    same = compare_periods(sample_df, list(A), A, "channel")
    assert (same.revenue_change == 0).all()
    assert same.loc[same.channel == "Instagram", "cpa_change_pct"].isna().all()
    overlap = compare_periods(sample_df, A, ("2026-01-06", "2026-01-12")).iloc[0]
    assert overlap.revenue_a == 1000
    assert overlap.revenue_b == 480 + 500
    assert overlap.revenue_change == -20


def test_iso_week_is_not_an_explicit_day(sample_df):
    with pytest.raises(ValueError, match="period_a"):
        compare_periods(sample_df, ("2026-W02", "2026-01-06"), B)


def test_decrease_after_large_totals_stays_negative(sample_df):
    df = sample_df.iloc[:5].copy()
    df["date"] = pd.to_datetime([A[0]] * 3 + [B[0]] * 2)
    df["impressions"] = 2**62
    row = compare_periods(df, A, B)
    assert row.impressions_change.iloc[0] == -(2**62)
    assert row.impressions_change_pct.iloc[0] == pytest.approx(-1 / 3)


def test_unrepresentable_percentage_is_not_infinity(sample_df):
    df = sample_df.iloc[:2].copy()
    df["date"] = pd.to_datetime([A[0], B[0]])
    df["ad_spend"] = [1e-250, 1e250]
    with pytest.raises(ValueError, match="range"):
        compare_periods(df, A, B)
