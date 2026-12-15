"""R1 checks against the shared hand-calculated sample and small edge cases."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from analytics.kpi import calculate_kpis, kpis_by

BASE = ["impressions", "clicks", "ad_spend", "conversions", "revenue"]
KPI = ["ctr", "cpc", "conversion_rate", "cpa", "roas"]


def test_total(sample_df, sample_expected):
    original = sample_df.copy()
    result = calculate_kpis(sample_df)
    assert result == pytest.approx(sample_expected["total"])
    for key in BASE + KPI:
        expected_type = int if key in ("impressions", "clicks", "conversions") else float
        assert type(result[key]) is expected_type
    json.dumps(result, allow_nan=False)
    pd.testing.assert_frame_equal(sample_df, original)


def test_weighted_ratios(sample_df):
    # Spring Sale has 150 Google clicks and 90 Facebook clicks.
    sale = sample_df[sample_df.campaign == "Spring Sale"]
    expected = dict(ctr=240/7000, cpc=500/240, conversion_rate=20/240,
                    cpa=25, roas=3.0)
    grouped = kpis_by(sample_df, "campaign").set_index("campaign")
    for key, value in expected.items():
        assert calculate_kpis(sale)[key] == pytest.approx(value)
        assert grouped.loc["Spring Sale", key] == pytest.approx(value)


def test_channels(sample_df, sample_expected):
    result = kpis_by(sample_df, "channel")
    assert list(result) == ["channel", *BASE, *KPI]
    assert result.channel.tolist() == sorted(sample_expected["by_channel"])
    for record in result.to_dict("records"):
        for key, value in sample_expected["by_channel"][record["channel"]].items():
            if value is None:
                assert pd.isna(record[key])
            else:
                assert record[key] == pytest.approx(value)


def test_week_and_channel(sample_df):
    original = sample_df.copy()
    result = kpis_by(sample_df, ["week", "channel"])
    assert list(result) == ["week", "channel", *BASE, *KPI]
    assert result.set_index(["week", "channel"]).index.is_monotonic_increasing
    google = result[result.channel == "Google Ads"]
    assert google.roas.tolist() == pytest.approx([4, 2])
    pd.testing.assert_frame_equal(sample_df, original)


def test_weeks(sample_df, sample_expected):
    result = kpis_by(sample_df, "week").set_index("week")
    assert list(result.index) == list(pd.to_datetime(list(sample_expected["by_week"])))
    for week, values in sample_expected["by_week"].items():
        for key, expected in values.items():
            assert result.loc[week, key] == pytest.approx(expected)


def test_calendar_boundaries(sample_df):
    df = sample_df.iloc[:3].copy()
    df["date"] = pd.to_datetime(["2026-01-31", "2026-02-01", "2026-02-02"])
    assert kpis_by(df, "date").date.tolist() == df.date.tolist()
    assert kpis_by(df, "week").week.tolist() == list(pd.to_datetime(["2026-01-26", "2026-02-02"]))
    assert kpis_by(df, "month").month.tolist() == list(pd.to_datetime(["2026-01-01", "2026-02-01"]))


def test_zero_denominators(sample_df):
    zeros = sample_df[sample_df.impressions == 0]
    result = calculate_kpis(zeros)
    assert all(result[key] is None for key in KPI)
    assert kpis_by(zeros, "channel")[KPI].isna().all().all()
    email = calculate_kpis(sample_df[sample_df.channel == "Email"])
    assert email["roas"] is None
    assert email["cpa"] == 0.0
    assert email["conversion_rate"] == pytest.approx(0.2)


def test_empty(empty_df):
    result = calculate_kpis(empty_df)
    assert result == {**dict.fromkeys(BASE, 0), **dict.fromkeys(KPI, None)}
    grouped = kpis_by(empty_df, ["month", "campaign"])
    assert grouped.empty
    assert list(grouped) == ["month", "campaign", *BASE, *KPI]


@pytest.mark.parametrize("keys", ["unknown", [], ["channel", "channel"], None, ["date", "bad"]])
def test_invalid_groups(sample_df, keys):
    with pytest.raises(ValueError, match="group_by"):
        kpis_by(sample_df, keys)


@pytest.mark.parametrize("missing_column", [True, False])
def test_missing_revenue(sample_df, missing_column):
    if missing_column:
        sample_df = sample_df.drop(columns="revenue")
    else:
        sample_df.loc[0, "revenue"] = float("nan")
    with pytest.raises(ValueError, match="revenue"):
        calculate_kpis(sample_df)
    with pytest.raises(ValueError, match="revenue"):
        kpis_by(sample_df, "channel")
