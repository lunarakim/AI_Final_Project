"""Date ranges for the period filter, the KPI change arrows and the comparison tab.

Pure functions on `datetime.date`, no Streamlit, so they are easy to test.
"""

from __future__ import annotations

from datetime import date, timedelta

PRESETS = ["all", "last7", "last30", "last_month", "custom"]
Range = tuple[date, date]


def preset_range(preset: str, first: date, last: date) -> Range | None:
    """Dates for a preset inside the data (first..last). "custom" returns None (the user picks dates)."""
    if preset == "all":
        return first, last
    if preset == "last7":
        return max(first, last - timedelta(days=6)), last
    if preset == "last30":
        return max(first, last - timedelta(days=29)), last
    if preset == "last_month":
        return max(first, last.replace(day=1)), last
    if preset == "custom":
        return None
    raise ValueError(f"Unknown period preset: {preset}")


def previous_period(start: date, end: date, first: date) -> Range | None:
    """The same number of days right before `start`, or None if the data do not cover it fully."""
    if end < start:
        return None
    days = (end - start).days + 1
    prev_end = start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=days - 1)
    if prev_start < first:
        return None
    return prev_start, prev_end


def default_comparison(first: date, last: date) -> tuple[Range, Range]:
    """Default periods for the comparison tab: the month before the last month vs the last month.

    If the data cover less than two months, the period is split into two halves.
    """
    month_start = last.replace(day=1)
    if month_start > first:
        a_end = month_start - timedelta(days=1)
        return (max(first, a_end.replace(day=1)), a_end), (month_start, last)
    if first == last:
        return (first, last), (first, last)
    middle = first + (last - first) // 2
    return (first, middle), (middle + timedelta(days=1), last)


def as_range(picked, fallback: Range) -> Range:
    """Turn a Streamlit date_input value into (start, end).

    While the user is choosing, date_input may return one date or an empty tuple.
    """
    if isinstance(picked, date):
        return picked, picked
    picked = tuple(picked or ())
    if not picked:
        return fallback
    return picked[0], picked[1] if len(picked) > 1 else picked[0]
