"""Turning numbers into text for the interface.

Analytics functions return raw numbers (CTR = 0.025, ROAS = 3.5). Only the UI decides how to show them:
CTR -> "2.50%", ROAS -> "3.50x", ad spend -> "1,234.56". None (zero denominator) -> "—".
"""

from __future__ import annotations

import math

METRIC_LABELS = {
    "impressions": "Impressions",
    "clicks": "Clicks",
    "ad_spend": "Ad spend",
    "conversions": "Conversions",
    "revenue": "Revenue",
    "ctr": "CTR",
    "cpc": "CPC",
    "conversion_rate": "Conversion rate",
    "cpa": "CPA",
    "roas": "ROAS",
}

METRIC_HELP = {
    "ctr": "Click-through rate = clicks / impressions",
    "cpc": "Cost per click = ad spend / clicks",
    "conversion_rate": "Conversion rate = conversions / clicks",
    "cpa": "Cost per acquisition = ad spend / conversions",
    "roas": "Return on ad spend = revenue / ad spend",
}

_PERCENT = {"ctr", "conversion_rate"}
_MONEY = {"ad_spend", "revenue", "cpc", "cpa"}
_RATIO = {"roas"}
_COUNT = {"impressions", "clicks", "conversions"}

EMPTY = "—"


def format_metric(metric: str, value, compact: bool = False) -> str:
    """Format one metric value for display.

    compact=True shortens big money/count values for small KPI cards: 160335.92 -> "160.3K".
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return EMPTY
    if compact and metric in (_MONEY | _COUNT) and abs(value) >= 10_000:
        if abs(value) >= 1_000_000:
            return f"{value / 1_000_000:.2f}M"
        return f"{value / 1_000:.1f}K"
    if metric in _PERCENT:
        return f"{value * 100:.2f}%"
    if metric in _RATIO:
        return f"{value:.2f}x"
    if metric in _MONEY:
        return f"{value:,.2f}"
    if metric in _COUNT:
        return f"{int(value):,}"
    return f"{value:,.2f}"


def metric_label(metric: str) -> str:
    return METRIC_LABELS.get(metric, metric.replace("_", " ").capitalize())
