"""Marketing totals and ratios for validated data (CONTRACT.md, sections 3 and 5)."""

from __future__ import annotations

import pandas as pd

# Local until data/schema.py is merged.
_BASE = ["impressions", "clicks", "ad_spend", "conversions", "revenue"]
_GROUPS = ("channel", "campaign", "date", "week", "month")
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


def calculate_kpis(df: pd.DataFrame) -> dict:
    """Sum first. CTR and conversion rate are fractions. Undefined ratios are None."""
    if len(df):
        _check_columns(df, _BASE)
    result = {}
    for name in _BASE:
        cast = float if name in ("ad_spend", "revenue") else int
        result[name] = cast(df[name].sum()) if len(df) else cast(0)
    for metric, (num, den) in _RATIOS.items():
        result[metric] = result[num] / result[den] if result[den] else None
    return result


def kpis_by(df: pd.DataFrame, group_by: str | list[str]) -> pd.DataFrame:
    """Return sorted totals and ratios per group, with NaN for undefined ratios."""
    keys = [group_by] if isinstance(group_by, str) else group_by
    if (not isinstance(keys, list) or not keys
            or any(not isinstance(k, str) or k not in _GROUPS for k in keys)
            or len(set(keys)) != len(keys)):
        raise ValueError("Choose unique group_by fields from: " + ", ".join(_GROUPS))

    if not len(df):
        return pd.DataFrame(columns=[*keys, *_BASE, *_RATIOS])

    source = ["date" if k in ("week", "month") else k for k in keys]
    _check_columns(df, _BASE + source)
    data = df.copy()
    if "week" in keys:
        data["week"] = data["date"].dt.to_period("W-SUN").dt.start_time
    if "month" in keys:
        data["month"] = data["date"].dt.to_period("M").dt.start_time

    totals = data.groupby(keys, as_index=False, sort=True, observed=True)[_BASE].sum()
    for metric, (num, den) in _RATIOS.items():
        totals[metric] = totals[num] / totals[den].where(totals[den] != 0)
    return totals
