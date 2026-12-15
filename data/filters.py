"""Filtering validated data by dates, channels and campaigns (CONTRACT.md section 4).

Used by the Streamlit sidebar filters and by the agent tools, so both see the same rows.
"""

from __future__ import annotations

from datetime import date

import pandas as pd


def filter_data(
    df: pd.DataFrame,
    start_date: date | str | None = None,
    end_date: date | str | None = None,
    channels: list[str] | None = None,
    campaigns: list[str] | None = None,
) -> pd.DataFrame:
    """Return only the rows that match all filters.

    Dates are inclusive. None or an empty list means "no filter".
    Raises ValueError if a date cannot be understood.
    """
    mask = pd.Series(True, index=df.index)

    if start_date is not None:
        mask &= df["date"] >= _to_day(start_date, "start_date")
    if end_date is not None:
        mask &= df["date"] <= _to_day(end_date, "end_date")
    if channels:
        mask &= df["channel"].isin(channels)
    if campaigns:
        mask &= df["campaign"].isin(campaigns)

    return df.loc[mask].reset_index(drop=True)


def _to_day(value, name: str) -> pd.Timestamp:
    try:
        return pd.Timestamp(value).normalize()
    except (ValueError, TypeError):
        raise ValueError(f"{name} '{value}' is not a valid date. Use the format YYYY-MM-DD.") from None
