"""Calendar trends and each group's contribution to the change in overall ROAS."""

from __future__ import annotations

from math import isfinite

import pandas as pd

from .compare import _Period, _check_group, _check_metric, compare_periods
from .kpi import _decimal_amounts, kpis_by

_BUCKETS = {"D": "date", "W": "week", "M": "month"}


def kpi_trend(
    df: pd.DataFrame, metric: str, freq: str = "W", group_by: str | None = None,
) -> pd.DataFrame:
    """Aggregate each observed day, Monday-start week or calendar month."""
    _check_metric(metric)
    if not isinstance(freq, str) or freq not in _BUCKETS:
        raise ValueError("Choose freq D (day), W (week) or M (month).")
    if group_by is not None:
        _check_group(group_by)

    bucket = _BUCKETS[freq]
    keys = [bucket]
    if group_by is not None and group_by != bucket:
        keys.append(group_by)
    totals = kpis_by(df, keys)
    trend = pd.DataFrame({"period": pd.to_datetime(totals[bucket])})
    if group_by is not None:
        trend[group_by] = totals[group_by]
    trend[metric] = pd.to_numeric(totals[metric])
    return trend


def roas_change_contribution(
    df: pd.DataFrame, period_a: _Period, period_b: _Period, group_by: str = "channel",
) -> pd.DataFrame:
    """Split the overall ROAS change into additive contributions, lowest first.

    A group's spend share times its ROAS simplifies to revenue / total spend.
    This also counts revenue from a zero-spend group without inventing its ROAS.
    If a whole period has no spend, the change is undefined.
    """
    _check_group(group_by)
    comparison = compare_periods(df, period_a, period_b, group_by)
    result = comparison[[group_by, "ad_spend_a", "ad_spend_b", "roas_a", "roas_b"]].copy()
    weighted = {}
    for side in ("a", "b"):
        spend = comparison[f"ad_spend_{side}"].fillna(0.0)
        revenue = comparison[f"revenue_{side}"].fillna(0.0)
        total = float(_decimal_amounts(spend).sum())
        if not isfinite(total):
            raise ValueError("Total spend is out of range. Check ad spend in both periods.")
        result[f"ad_spend_{side}"] = spend
        result[f"spend_share_{side}"] = spend / total if total else float("nan")
        weighted[side] = revenue / total if total else float("nan")
        if total and weighted[side].eq(float("inf")).any():
            raise ValueError("ROAS contribution is out of range. Check revenue and spend.")

    result["contribution"] = weighted["b"] - weighted["a"]
    columns = [
        group_by, "ad_spend_a", "ad_spend_b", "spend_share_a", "spend_share_b",
        "roas_a", "roas_b", "contribution",
    ]
    return result[columns].sort_values("contribution", kind="stable", ignore_index=True)
