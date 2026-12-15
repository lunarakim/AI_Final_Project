"""Marketing totals and ratios for validated data (CONTRACT.md, sections 3 and 5)."""

from __future__ import annotations

from decimal import Decimal
from math import isfinite

import numpy as np
import pandas as pd

from data.schema import (
    ALL_METRICS, BASE_METRICS, GROUP_BY_OPTIONS, INTEGER_COLUMNS, KPI_NAMES, MONEY_COLUMNS,
)

_RATIOS = {
    "ctr": ("clicks", "impressions"),
    "cpc": ("ad_spend", "clicks"),
    "conversion_rate": ("conversions", "clicks"),
    "cpa": ("ad_spend", "conversions"),
    "roas": ("revenue", "ad_spend"),
}


def _check_columns(df: pd.DataFrame, columns: list[str]) -> None:
    """Prevent pandas from silently skipping missing values when summing."""
    for name in columns:
        if name not in df:
            raise ValueError(f"Column '{name}' is missing. Add it to your data.")
        if df[name].isna().any():
            raise ValueError(f"Column '{name}' contains missing values. Check your data.")


def _decimal_amounts(values: pd.Series) -> pd.Series:
    """Keep fractions of a cent until after summing, e.g. 0.10 + 0.20 equals 0.30."""
    if not np.isfinite(values).all():
        raise ValueError(f"Use finite amounts in '{values.name}'.")
    return values.astype(str).map(Decimal)


def _for_sums(df: pd.DataFrame) -> pd.DataFrame:
    """Prepare non-empty data without changing the caller's columns."""
    _check_columns(df, BASE_METRICS)
    data = df.copy()
    for name in MONEY_COLUMNS:
        data[name] = _decimal_amounts(data[name])
    for name in INTEGER_COLUMNS:
        # Switch to Python integers only if a sum could overflow signed int64.
        if data[name].max() > np.iinfo("int64").max // len(data):
            data[name] = data[name].astype(object)
    return data


def calculate_kpis(df: pd.DataFrame) -> dict:
    """Sum first. CTR and conversion rate are fractions. Undefined ratios are None."""
    data = _for_sums(df) if len(df) else df
    result = {}
    for name in BASE_METRICS:
        cast = float if name in MONEY_COLUMNS else int
        result[name] = cast(data[name].sum()) if len(data) else cast(0)
        if not isfinite(result[name]):
            raise ValueError(f"Total '{name}' is out of range. Check your amounts.")
    for metric in KPI_NAMES:
        num, den = _RATIOS[metric]
        result[metric] = result[num] / result[den] if result[den] else None
        if result[metric] is not None and not isfinite(result[metric]):
            raise ValueError(f"'{metric}' is out of range. Check '{num}' and '{den}'.")
    return result


def kpis_by(df: pd.DataFrame, group_by: str | list[str]) -> pd.DataFrame:
    """Return sorted totals and ratios per group, with NaN for undefined ratios."""
    keys = [group_by] if isinstance(group_by, str) else group_by
    if (not isinstance(keys, list) or not keys
            or any(not isinstance(k, str) or k not in GROUP_BY_OPTIONS for k in keys)
            or len(set(keys)) != len(keys)):
        raise ValueError("Choose unique group_by fields from: " + ", ".join(GROUP_BY_OPTIONS))

    if not len(df):
        return pd.DataFrame(columns=[*keys, *ALL_METRICS])

    source = ["date" if k in ("week", "month") else k for k in keys]
    _check_columns(df, source)
    data = _for_sums(df)
    if "week" in keys:
        data["week"] = data["date"].dt.to_period("W-SUN").dt.start_time
    if "month" in keys:
        data["month"] = data["date"].dt.to_period("M").dt.start_time

    totals = data.groupby(keys, as_index=False, sort=True, observed=True)[BASE_METRICS].sum()
    totals[MONEY_COLUMNS] = totals[MONEY_COLUMNS].astype(float)
    if not np.isfinite(totals[MONEY_COLUMNS]).all().all():
        raise ValueError("A group total is out of range. Check ad spend and revenue.")
    for metric in KPI_NAMES:
        num, den = _RATIOS[metric]
        denominator = totals[den].astype(float)
        totals[metric] = totals[num].astype(float) / denominator.where(denominator != 0)
        if np.isinf(totals[metric]).any():
            raise ValueError(f"'{metric}' is out of range. Check '{num}' and '{den}'.")
    return totals
