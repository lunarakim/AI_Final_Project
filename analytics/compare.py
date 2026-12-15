"""Rank marketing results and compare two inclusive date ranges."""

from __future__ import annotations

from datetime import date, datetime

import pandas as pd

from data.schema import ALL_METRICS, GROUP_BY_OPTIONS, INTEGER_COLUMNS

from .kpi import calculate_kpis, kpis_by

_Period = tuple[date | str, date | str]


def _check_metric(metric: str) -> None:
    if not isinstance(metric, str) or metric not in ALL_METRICS:
        raise ValueError("Choose a metric from: " + ", ".join(ALL_METRICS))


def _check_group(group_by: str) -> None:
    if not isinstance(group_by, str) or group_by not in GROUP_BY_OPTIONS:
        raise ValueError("Choose one group_by field from: " + ", ".join(GROUP_BY_OPTIONS))


def rank_by_metric(
    df: pd.DataFrame, group_by: str, metric: str,
    ascending: bool = False, top_n: int | None = None,
) -> pd.DataFrame:
    """Rank totals or KPIs. Ties keep group order, undefined values come last."""
    _check_metric(metric)
    _check_group(group_by)
    if not isinstance(ascending, bool):
        raise ValueError("Set ascending to True or False.")
    if top_n is not None and (type(top_n) is not int or top_n < 1):
        raise ValueError("Choose a positive integer for top_n or leave it unset.")

    ranked = kpis_by(df, group_by).sort_values(
        metric, ascending=ascending, kind="stable", na_position="last", ignore_index=True
    )
    ranked["rank"] = range(1, len(ranked) + 1)
    return ranked.head(top_n) if top_n is not None else ranked


def _parse_day(value: date | str) -> date:
    if isinstance(value, str):
        day = date.fromisoformat(value)
        if day.isoformat() != value:
            raise ValueError("Use YYYY-MM-DD.")
        return day
    if isinstance(value, datetime) and pd.notna(value):
        return value.date()
    if type(value) is date:
        return value
    raise ValueError("Expected a date.")


def _select_period(df: pd.DataFrame, period: _Period, name: str) -> pd.DataFrame:
    if not isinstance(period, (tuple, list)) or len(period) != 2:
        raise ValueError(f"Provide a start and end date for {name}.")
    try:
        start, end = map(_parse_day, period)
    except ValueError as exc:
        raise ValueError(f"Use valid dates in YYYY-MM-DD format for {name}.") from exc
    if start > end:
        raise ValueError(f"The start of {name} must be on or before its end.")
    if df.empty:
        return df
    return df.loc[df["date"].dt.date.between(start, end)]


def _summary(rows: pd.DataFrame, group_by: str | None) -> pd.DataFrame:
    if group_by is not None:
        return kpis_by(rows, group_by).set_index(group_by)
    if rows.empty:
        return pd.DataFrame(columns=ALL_METRICS).rename_axis("group")
    return pd.DataFrame([calculate_kpis(rows)], index=["total"]).rename_axis("group")


def compare_periods(
    df: pd.DataFrame, period_a: _Period, period_b: _Period, group_by: str | None = None,
) -> pd.DataFrame:
    """Compare B to A. Missing observations stay unknown. Relative changes are fractions."""
    if group_by is not None:
        _check_group(group_by)
    a = _summary(_select_period(df, period_a, "period_a"), group_by)
    b = _summary(_select_period(df, period_b, "period_b"), group_by)
    # Keep groups observed in either period, without treating missing data as real zeros.
    a, b = a.align(b, join="outer", axis=0)
    columns = {}
    for metric in ALL_METRICS:
        if metric in INTEGER_COLUMNS:
            # A large count can be stored as unsigned. Subtract as Python integers
            # so a decrease cannot wrap around to a huge positive number.
            before, after = a[metric], b[metric]
            change = (after.astype(object) - before.astype(object)).infer_objects()
        else:
            before, after = pd.to_numeric(a[metric]), pd.to_numeric(b[metric])
            change = after - before
        denominator = before.astype(float)
        relative = change.astype(float) / denominator.where(denominator != 0)
        if relative.isin([float("inf"), float("-inf")]).any():
            raise ValueError(f"Relative change in '{metric}' is out of range. Check the values.")
        columns[f"{metric}_a"] = before
        columns[f"{metric}_b"] = after
        columns[f"{metric}_change"] = change
        columns[f"{metric}_change_pct"] = relative
    return pd.DataFrame(columns).reset_index()
