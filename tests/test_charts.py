"""Check the values behind Plotly figures, not only their type."""

from __future__ import annotations

import json

import pandas as pd
import plotly.graph_objects as go
import pytest

from analytics.charts import kpi_by_group_bar, kpi_trend_line, spend_revenue_over_time
from data.schema import ALL_METRICS


@pytest.mark.parametrize("draw, args", [
    (spend_revenue_over_time, ()),
    (kpi_by_group_bar, ("ctr", "campaign")),
    (kpi_trend_line, ("roas", "M", "channel")),
])
def test_empty_figure_is_explicit(empty_df, draw, args):
    fig = draw(empty_df, *args)
    assert isinstance(fig, go.Figure)
    assert not fig.data
    assert [item.text for item in fig.layout.annotations] == ["No data"]


def test_weekly_spend_and_revenue(sample_df, sample_expected):
    fig = spend_revenue_over_time(sample_df)
    assert isinstance(fig, go.Figure)
    assert fig.layout.barmode == "group"
    assert [trace.name for trace in fig.data] == ["Ad spend", "Revenue"]
    weeks = sample_expected["by_week"]
    for trace, metric in zip(fig.data, ("ad_spend", "revenue")):
        assert trace.type == "bar"
        assert list(trace.x) == list(pd.to_datetime(list(weeks)))
        assert list(trace.y) == pytest.approx([row[metric] for row in weeks.values()])
        # Two observed dates per week, regardless of the number of campaigns.
        assert list(trace.customdata) == [2, 2]
        assert list(trace.marker.pattern.shape) == ["/", "/"]


def test_complete_week_and_one_day(sample_df):
    df = sample_df.copy()
    df["date"] = pd.date_range("2026-01-05", periods=8)
    trace = spend_revenue_over_time(df).data[0]
    assert list(trace.customdata) == [7, 1]
    assert list(trace.marker.pattern.shape) == ["", "/"]
    daily = spend_revenue_over_time(df, "D")
    assert list(daily.data[0].y) == df.ad_spend.tolist()
    assert not daily.layout.annotations


def test_monthly_spend_and_revenue(sample_df):
    fig = spend_revenue_over_time(sample_df, "M")
    assert list(fig.data[0].x) == [pd.Timestamp("2026-01-01")]
    assert list(fig.data[0].y) == [560]
    assert list(fig.data[1].y) == [1650]


@pytest.mark.parametrize("metric", ALL_METRICS)
def test_values_by_channel(sample_df, sample_expected, metric):
    fig = kpi_by_group_bar(sample_df, metric)
    assert isinstance(fig, go.Figure)
    trace = fig.data[0]
    assert trace.orientation == "h"
    assert set(trace.y) == set(sample_expected["by_channel"])
    for channel, value in zip(trace.y, trace.x):
        expected = sample_expected["by_channel"][channel][metric]
        if expected is None:
            assert value is None
            assert any(a.y == channel and a.text == "N/A" for a in fig.layout.annotations)
        else:
            assert value == pytest.approx(expected)


def test_campaign_efficiency_and_scale(sample_df):
    fig = kpi_by_group_bar(sample_df, "roas", "campaign")
    trace = fig.data[0]
    assert list(trace.y) == ["Spring Sale", "Brand Awareness", "Retargeting"]
    assert list(trace.x) == [3, 0, None]
    assert list(trace.text) == ["3.00×", "0.00×", ""]
    assert list(trace.customdata[0]) == [500, 1500, 20]
    conversions = kpi_by_group_bar(sample_df, "conversions", "campaign").data[0]
    assert dict(zip(conversions.y, conversions.x)) == {
        "Spring Sale": 20, "Retargeting": 5, "Brand Awareness": 0,
    }


def test_rate_labels_keep_raw_fractions(sample_df):
    trace = kpi_by_group_bar(sample_df, "ctr").data[0]
    google = list(trace.y).index("Google Ads")
    assert trace.x[google] == pytest.approx(0.05)
    assert trace.text[google] == "5.00%"
    trend = kpi_trend_line(sample_df, "conversion_rate")
    assert trend.layout.yaxis.tickformat.endswith("%")
    assert list(trend.data[0].y) == pytest.approx([13 / 180, 12 / 115])


def test_weekly_trend_by_channel(sample_df):
    fig = kpi_trend_line(sample_df, "roas", "W", "channel")
    assert isinstance(fig, go.Figure)
    traces = {trace.name: trace for trace in fig.data}
    assert set(traces) == set(sample_df.channel)
    assert list(traces["Google Ads"].y) == [4, 2]
    assert list(traces["Email"].y) == [None]
    assert fig.layout.yaxis.ticksuffix == "×"
    assert "markers" in traces["Email"].mode


def test_missing_month_breaks_line(sample_df):
    df = sample_df.copy()
    df.loc[df.date >= "2026-01-12", "date"] += pd.DateOffset(months=2)
    grouped = kpi_trend_line(df, "revenue", "M", "campaign")
    sale = next(t for t in grouped.data if t.name == "Spring Sale")
    assert list(sale.y) == [1000, None, 500]
    total = kpi_trend_line(df, "revenue", "M").data[0]
    assert list(total.x) == list(pd.date_range("2026-01-01", periods=3, freq="MS"))
    assert list(total.y) == [1000, None, 650]
    assert not total.connectgaps


def test_zero_spend_is_not_zero_roas(sample_df):
    email = sample_df[sample_df.channel == "Email"]
    fig = kpi_trend_line(email, "roas", "D")
    assert list(fig.data[0].y) == [None]
    assert fig.layout.annotations[0].text == "N/A"
    assert list(kpi_by_group_bar(email, "ad_spend").data[0].x) == [0.0]


def test_figures_serialize_without_mutating_input(sample_df):
    original = sample_df.copy()
    for fig in (
        spend_revenue_over_time(sample_df),
        kpi_by_group_bar(sample_df, "cpa"),
        kpi_trend_line(sample_df, "ctr", "D", "campaign"),
    ):
        assert json.loads(fig.to_json())["data"]
    pd.testing.assert_frame_equal(sample_df, original)


@pytest.mark.parametrize("draw, args, field", [
    (spend_revenue_over_time, ("Q",), "freq"),
    (kpi_by_group_bar, ("profit",), "metric"),
    (kpi_by_group_bar, ("clicks", "region"), "group_by"),
    (kpi_trend_line, ("roi",), "metric"),
    (kpi_trend_line, ("ctr", "Y"), "freq"),
    (kpi_trend_line, ("ctr", "M", "source"), "group_by"),
])
def test_invalid_arguments_even_for_empty_input(empty_df, draw, args, field):
    with pytest.raises(ValueError, match=field):
        draw(empty_df, *args)


def test_leap_month_counts_unique_observed_days(sample_df):
    dates = pd.date_range("2024-02-01", "2024-03-01")
    df = sample_df.iloc[[0] * len(dates)].copy().reset_index(drop=True)
    df["date"] = dates
    duplicate_day = df.iloc[[0]].assign(channel="Other")
    df = pd.concat([df, duplicate_day], ignore_index=True)
    fig = spend_revenue_over_time(df, "M")
    assert list(fig.data[0].customdata) == [29, 1]
    assert list(fig.data[0].marker.pattern.shape) == ["", "/"]
    assert list(fig.data[0].y) == [30 * df.ad_spend.iloc[0], df.ad_spend.iloc[0]]


def test_undefined_cpa_and_zero_conversion_rate_are_distinct(sample_df):
    df = sample_df[sample_df.channel == "Instagram"]
    conversion = kpi_by_group_bar(df, "conversion_rate")
    assert list(conversion.data[0].text) == ["0.00%"]
    cpa = kpi_by_group_bar(df, "cpa")
    assert cpa.layout.annotations[0].text == "N/A"
    assert list(cpa.data[0].x) == [None]
