"""Plotly figures for the dashboard and agent. All KPIs come from the analytics engine."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from data.schema import INTEGER_COLUMNS, TEXT_COLUMNS

from .compare import rank_by_metric
from .trends import kpi_trend

_COLORS = ("#4F46E5", "#0B887D", "#CA631C", "#2563AA", "#BC4278", "#76519D")
_FREQUENCY = {"D": "Daily", "W": "Weekly", "M": "Monthly"}
_CALENDAR = {"D": "D", "W": "W-MON", "M": "MS"}
_LABELS = {"ctr": "CTR", "cpc": "CPC", "cpa": "CPA", "roas": "ROAS"}
_PERCENT = {"ctr", "conversion_rate"}


def _label(metric: str) -> str:
    return _LABELS.get(metric, metric.replace("_", " ").capitalize())


def _format(metric: str) -> str:
    if metric in _PERCENT:
        return ".2%"
    return ",.0f" if metric in INTEGER_COLUMNS else ",.2f"


def _figure(title: str, height: int = 360) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(
        template="plotly_white", height=height, margin=dict(l=14, r=22, t=52, b=14),
        title=dict(text=title, x=0.02, font_size=16),
        font=dict(family="Arial, sans-serif", color="#27354A", size=12),
        legend=dict(orientation="h", y=-0.16, yanchor="top", x=0),
        hoverlabel=dict(namelength=-1), colorway=list(_COLORS),
    )
    fig.update_xaxes(automargin=True, showgrid=False)
    fig.update_yaxes(automargin=True, gridcolor="#E6EAF2", zeroline=False, rangemode="tozero")
    return fig


def _no_data(title: str) -> go.Figure:
    fig = _figure(title)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    fig.add_annotation(text="No data", x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False)
    return fig


def _time_axis(fig: go.Figure, dates: pd.Series, freq: str) -> None:
    """Label observed periods only, including when a filter leaves a single date."""
    periods = dates.drop_duplicates().sort_values()
    ticks = periods.iloc[::max(1, (len(periods) + 4) // 5)]
    fig.update_xaxes(
        type="date", tickmode="array", tickvals=ticks.tolist(),
        tickformat="%b %Y" if freq == "M" else "%d %b\n%Y",
        hoverformat="%b %Y" if freq == "M" else "%d %b %Y",
    )
    fig.update_layout(hovermode="x unified")


def spend_revenue_over_time(df: pd.DataFrame, freq: str = "W") -> go.Figure:
    """Show spend and attributed revenue side by side on the same monetary scale."""
    spend = kpi_trend(df, "ad_spend", freq)
    title = f"{_FREQUENCY[freq]} ad spend and revenue"
    if spend.empty:
        return _no_data(title)

    revenue = kpi_trend(df, "revenue", freq)
    fig = _figure(title, height=335)
    # A short week or month can make totals look unusually small.
    period = df["date"].drop_duplicates().dt.to_period("W-SUN" if freq == "W" else freq)
    observed = period.value_counts().sort_index()
    expected = observed.index.days_in_month if freq == "M" else (7 if freq == "W" else 1)
    partial = observed < expected
    if partial.any():
        fig.update_layout(margin_t=72)
        fig.add_annotation(
            text="Hatched bars show periods with missing days", showarrow=False,
            x=0, y=1, xref="paper", yref="paper", xanchor="left", yanchor="bottom", yshift=6,
            font=dict(color="#53647A", size=11),
        )
    for series, metric, color in [(spend, "ad_spend", _COLORS[0]), (revenue, "revenue", _COLORS[1])]:
        fig.add_bar(
            x=series["period"].tolist(), y=series[metric].tolist(), name=_label(metric),
            marker_color=color, marker_pattern_shape=["/" if short else "" for short in partial],
            customdata=observed.tolist(),
            hovertemplate="%{y:,.2f} · Days recorded: %{customdata}<extra>%{fullData.name}</extra>",
        )
    fig.update_layout(barmode="group", bargap=0.24, bargroupgap=0.08)
    _time_axis(fig, spend["period"], freq)
    return fig


def kpi_by_group_bar(df: pd.DataFrame, metric: str, group_by: str = "channel") -> go.Figure:
    """Compare groups. Keep undefined ratios distinct from measured zeros."""
    groups = rank_by_metric(df, group_by, metric, ascending=metric in ("cpc", "cpa"))
    title = f"{_label(metric)} by {group_by}"
    if groups.empty:
        return _no_data(title)

    if group_by not in TEXT_COLUMNS:
        groups = groups.sort_values(group_by)
        names = groups[group_by].dt.strftime("%Y-%m-%d").tolist()
    else:
        names = groups[group_by].tolist()

    values = [None if pd.isna(x) else x for x in groups[metric]]
    suffix = "×" if metric == "roas" else ""
    labels = [format(x, _format(metric)) + suffix if x is not None else "" for x in values]
    fig = _figure(title, height=max(360, 42 * len(names) + 80))
    details = {"ad_spend": "Ad spend", "revenue": "Revenue", "conversions": "Conversions"}
    details.pop(metric, None)
    hover = "<b>%{y}</b><br>" + _label(metric) + " · %{text}"
    for i, (key, label) in enumerate(details.items()):
        hover += "<br>" + label + " · %{customdata[" + str(i) + "]:" + _format(key) + "}"
    fig.add_bar(
        y=names, x=values, orientation="h", name=_label(metric),
        marker_color=_COLORS[1] if metric == "revenue" else _COLORS[0],
        text=labels, textposition="outside", cliponaxis=False, textfont_size=12,
        customdata=groups[list(details)].values.tolist(), hovertemplate=hover + "<extra></extra>",
    )
    # Missing bars still need a visible row so the user knows why a group is absent.
    for name, value in zip(names, values):
        if value is None:
            fig.add_annotation(x=0, y=name, text="N/A", xanchor="left", showarrow=False)
    maximum = max((x for x in values if x is not None), default=0)
    fig.update_xaxes(visible=False, range=[0, 1.35 * maximum if maximum else 1])
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=names,
                     autorange="reversed", showgrid=False, ticksuffix="  ")
    fig.update_layout(bargap=0.38, showlegend=False)
    return fig


def kpi_trend_line(
    df: pd.DataFrame, metric: str, freq: str = "W", group_by: str | None = None,
) -> go.Figure:
    """Draw one line per group. Missing periods and undefined ratios break the line."""
    trend = kpi_trend(df, metric, freq, group_by)
    title = f"{_FREQUENCY[freq]} {_LABELS.get(metric, metric.replace('_', ' '))}"
    if trend.empty:
        return _no_data(title)

    fig = _figure(title)
    series = trend.groupby(group_by, sort=True) if group_by else [(_label(metric), trend)]
    suffix = "×" if metric == "roas" else ""
    for i, (name, rows) in enumerate(series):
        values = rows.set_index("period")[metric].asfreq(_CALENDAR[freq])
        fig.add_scatter(
            x=values.index.tolist(), y=[None if pd.isna(v) else v for v in values],
            mode="lines+markers", name=str(name), connectgaps=False,
            line=dict(color=_COLORS[i % len(_COLORS)], width=2.5), marker_size=6,
            hovertemplate="%{y:" + _format(metric) + "}" + suffix + "<extra>%{fullData.name}</extra>",
        )

    _time_axis(fig, trend["period"], freq)
    fig.update_yaxes(tickformat=".1%" if metric in _PERCENT else None, ticksuffix=suffix)
    fig.update_layout(showlegend=group_by is not None)
    if trend[metric].isna().all():
        fig.add_annotation(text="N/A", x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False)
    return fig
