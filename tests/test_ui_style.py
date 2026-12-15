"""Tests for ui/style.py: the pink theme only changes colours, never the chart data."""

import pandas as pd
import plotly.graph_objects as go

from analytics.charts import kpi_by_group_bar, kpi_trend_line, spend_revenue_over_time
from ui import style

DEMO = pd.read_csv("data/demo_marketing_data.csv", parse_dates=["date"])


def test_css_has_all_colours_filled_in():
    assert "__" not in style.CSS  # every placeholder was replaced
    assert style.ROSE in style.CSS and style.PLUM in style.CSS
    assert style.CSS.strip().startswith("<style>") and style.CSS.strip().endswith("</style>")


def test_phone_layout_rules_exist():
    # Below 640 px the title block is compact and the chart toolbar does not cover chart titles.
    phone = style.CSS.split("@media (max-width: 640px)", 1)[1]
    assert ".st-key-hero h1" in phone and ".modebar-container { display: none; }" in phone


def test_known_colours_are_mapped_and_unknown_kept():
    fig = go.Figure([go.Bar(x=[1, 2], y=[3, 4], marker_color="#4f46e5"),
                     go.Scatter(x=[1], y=[1], line_color="#123456")])
    styled = style.style_figure(fig)
    assert styled.data[0].marker.color == style.ROSE
    assert styled.data[1].line.color == "#123456"


def test_list_of_colours_is_mapped():
    fig = go.Figure([go.Bar(x=[1, 2], y=[3, 4], marker_color=["#0B887D", "#4F46E5"])])
    assert list(style.style_figure(fig).data[0].marker.color) == [style.SKY, style.ROSE]


def test_real_charts_keep_their_data_and_get_theme():
    for fig in (spend_revenue_over_time(DEMO, freq="W"), kpi_by_group_bar(DEMO, "roas", "channel"),
                kpi_trend_line(DEMO, "roas", freq="W", group_by="channel")):
        before = [(list(t.x), list(t.y)) for t in fig.data]
        styled = style.style_figure(fig)
        assert [(list(t.x), list(t.y)) for t in styled.data] == before
        assert styled.layout.paper_bgcolor == "rgba(0,0,0,0)"
        old = {c.upper() for c in style.CHART_COLORS}
        for trace in styled.data:
            colours = [getattr(trace.marker, "color", None), getattr(getattr(trace, "line", None), "color", None)]
            for colour in colours:
                values = colour if isinstance(colour, (list, tuple)) else [colour]
                assert not any(isinstance(v, str) and v.upper() in old for v in values)


def test_empty_figure_is_fine():
    styled = style.style_figure(go.Figure())
    assert len(styled.data) == 0
    assert list(styled.layout.colorway) == list(style.CHART_COLORS.values())
