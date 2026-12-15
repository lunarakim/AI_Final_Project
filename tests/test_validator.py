"""Tests for data/validator.py."""

from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from data.schema import REQUIRED_COLUMNS
from data.validator import ValidationResult, normalize_column_name, validate_marketing_data


def raw(rows: list[list], columns: list[str] | None = None) -> pd.DataFrame:
    """Build a raw table like the loader returns (values often as text)."""
    return pd.DataFrame(rows, columns=columns or REQUIRED_COLUMNS)


GOOD_ROWS = [
    ["2026-01-06", "Spring Sale", "Google Ads", "1000", "60", "120", "6", "480"],
    ["2026-01-05", "Spring Sale", "Google Ads", 1000, 50, 100.0, 5, 400.0],
    ["2026-01-05", "Spring Sale", "Facebook", 2000, 40, 80.0, 2, 120.0],
]


def check_error(result: ValidationResult, *parts: str):
    assert not result.is_valid
    assert result.clean_df is None
    text = " ".join(result.errors)
    for part in parts:
        assert part in text, f"'{part}' not found in errors: {result.errors}"


# --- valid data ------------------------------------------------------------------

def test_valid_data_types_and_sorting():
    result = validate_marketing_data(raw(GOOD_ROWS))
    assert result.is_valid, result.errors
    assert result.errors == []
    df = result.clean_df
    assert list(df.columns) == REQUIRED_COLUMNS
    assert str(df["date"].dtype) == "datetime64[ns]"
    for col in ["impressions", "clicks", "conversions"]:
        assert df[col].dtype == np.int64
    for col in ["ad_spend", "revenue"]:
        assert df[col].dtype == np.float64
    # sorted by date, then channel, then campaign; fresh index
    assert df["channel"].tolist() == ["Facebook", "Google Ads", "Google Ads"]
    assert df["date"].dt.day.tolist() == [5, 5, 6]
    assert df.index.tolist() == [0, 1, 2]


def test_shared_fixture_is_valid(sample_df):
    result = validate_marketing_data(sample_df)
    assert result.is_valid, result.errors
    pd.testing.assert_frame_equal(result.clean_df, sample_df)


def test_input_is_not_modified():
    table = raw(GOOD_ROWS)
    before = table.copy()
    validate_marketing_data(table)
    pd.testing.assert_frame_equal(table, before)


@pytest.mark.parametrize(
    "name, expected",
    [(" Date ", "date"), ("Ad Spend", "ad_spend"), ("AD-SPEND", "ad_spend"), ("Cost", "ad_spend"),
     ("Clicks", "clicks"), ("Campaign Name", "campaign")],
)
def test_normalize_column_name(name, expected):
    assert normalize_column_name(name) == expected


def test_column_names_are_normalised():
    columns = ["Date", "Campaign", "Channel", "Impressions", "Clicks", "Ad Spend", "Conversions", "Revenue"]
    result = validate_marketing_data(raw(GOOD_ROWS, columns))
    assert result.is_valid, result.errors
    assert list(result.clean_df.columns) == REQUIRED_COLUMNS


def test_extra_columns_are_dropped_with_warning():
    table = raw(GOOD_ROWS)
    table["notes"] = "x"
    result = validate_marketing_data(table)
    assert result.is_valid
    assert "notes" not in result.clean_df.columns
    assert any("notes" in w for w in result.warnings)


def test_text_is_stripped():
    rows = [["2026-01-05", "  Spring Sale ", " Facebook", 10, 1, 1.0, 0, 0.0]]
    df = validate_marketing_data(raw(rows)).clean_df
    assert df.loc[0, "campaign"] == "Spring Sale"
    assert df.loc[0, "channel"] == "Facebook"


@pytest.mark.parametrize("value", ["05.01.2026", "2026/01/05", "2026-01-05 00:00:00", "05-01-2026"])
def test_date_formats(value):
    rows = [[value, "A", "B", 10, 1, 1.0, 0, 0.0]]
    result = validate_marketing_data(raw(rows))
    assert result.is_valid, result.errors
    assert result.clean_df.loc[0, "date"] == pd.Timestamp("2026-01-05")


def test_date_objects_from_excel_lose_time():
    rows = [[datetime(2026, 1, 5, 14, 30), "A", "B", 10, 1, 1.0, 0, 0.0]]
    result = validate_marketing_data(raw(rows))
    assert result.clean_df.loc[0, "date"] == pd.Timestamp("2026-01-05")


def test_ambiguous_slash_dates_give_warning():
    rows = [["03/04/2026", "A", "B", 10, 1, 1.0, 0, 0.0]]
    result = validate_marketing_data(raw(rows))
    assert result.is_valid
    assert result.clean_df.loc[0, "date"] == pd.Timestamp("2026-04-03")  # day/month/year
    assert any("03/04/2026" in w for w in result.warnings)


def test_us_dates_when_day_is_above_12():
    rows = [["01/25/2026", "A", "B", 10, 1, 1.0, 0, 0.0], ["01/26/2026", "A", "B", 10, 1, 1.0, 0, 0.0]]
    result = validate_marketing_data(raw(rows))
    assert result.is_valid, result.errors
    assert result.clean_df["date"].dt.day.tolist() == [25, 26]


@pytest.mark.parametrize(
    "text, expected",
    [("1 200,50", 1200.5), ("$1,200", 1200.0), ("12,5", 12.5), ("1,200.75", 1200.75), ("₸ 300", 300.0)],
)
def test_number_formats(text, expected):
    rows = [["2026-01-05", "A", "B", 5000, 100, text, 1, 10.0]]
    result = validate_marketing_data(raw(rows))
    assert result.is_valid, result.errors
    assert result.clean_df.loc[0, "ad_spend"] == pytest.approx(expected)


def test_blank_rows_are_skipped_with_warning():
    rows = GOOD_ROWS + [[None] * 8, [" "] * 8]
    result = validate_marketing_data(raw(rows))
    assert result.is_valid, result.errors
    assert len(result.clean_df) == 3
    assert any("empty row" in w for w in result.warnings)


def test_duplicates_give_warning():
    rows = [GOOD_ROWS[1], GOOD_ROWS[1]]
    result = validate_marketing_data(raw(rows))
    assert result.is_valid
    assert any("more than once" in w for w in result.warnings)


def test_revenue_without_conversions_gives_warning():
    rows = [["2026-01-05", "A", "B", 10, 1, 1.0, 0, 50.0]]
    result = validate_marketing_data(raw(rows))
    assert result.is_valid
    assert any("conversions are 0" in w for w in result.warnings)


# --- errors ----------------------------------------------------------------------

def test_not_a_dataframe():
    check_error(validate_marketing_data(None), "could not be read")


def test_missing_columns_listed():
    table = raw(GOOD_ROWS).drop(columns=["clicks", "revenue"])
    check_error(validate_marketing_data(table), "missing required columns: clicks, revenue")


def test_duplicated_columns():
    table = raw(GOOD_ROWS)
    table["Cost"] = 1  # becomes a second 'ad_spend'
    check_error(validate_marketing_data(table), "more than once: ad_spend")


def test_no_data_rows():
    check_error(validate_marketing_data(raw([])), "no data rows")


def test_invalid_date_with_row_number():
    rows = [GOOD_ROWS[0], ["31.02.2026", "A", "B", 10, 1, 1.0, 0, 0.0], ["hello", "A", "B", 10, 1, 1.0, 0, 0.0]]
    check_error(validate_marketing_data(raw(rows)), "'date'", "rows 3, 4", "not valid dates")


def test_missing_values():
    rows = [["2026-01-05", None, "B", 10, None, 1.0, 0, 0.0]]
    check_error(validate_marketing_data(raw(rows)), "'campaign' has empty cells in row 2", "'clicks' has empty cells")


def test_missing_date():
    rows = [[None, "A", "B", 10, 1, 1.0, 0, 0.0]]
    check_error(validate_marketing_data(raw(rows)), "'date' has empty cells")


def test_text_instead_of_number():
    rows = [["2026-01-05", "A", "B", 10, 1, "abc", 0, 0.0]]
    check_error(validate_marketing_data(raw(rows)), "'ad_spend' has values that are not numbers", "'abc'")


def test_negative_numbers():
    rows = [["2026-01-05", "A", "B", 10, 1, -5.0, 0, 0.0]]
    check_error(validate_marketing_data(raw(rows)), "'ad_spend' has negative values in row 2")


def test_fractional_counts():
    rows = [["2026-01-05", "A", "B", 10, 2.5, 1.0, 0, 0.0]]
    check_error(validate_marketing_data(raw(rows)), "'clicks' must contain whole numbers", "2.5")


def test_clicks_greater_than_impressions():
    rows = [["2026-01-05", "A", "B", 10, 20, 1.0, 0, 0.0]]
    check_error(validate_marketing_data(raw(rows)), "Clicks are greater than impressions in row 2")


def test_conversions_greater_than_clicks():
    rows = [["2026-01-05", "A", "B", 100, 5, 1.0, 9, 0.0]]
    check_error(validate_marketing_data(raw(rows)), "Conversions are greater than clicks in row 2")


def test_all_problems_reported_together():
    rows = [["bad", "A", "B", -1, 1, "x", 0, 0.0]]
    result = validate_marketing_data(raw(rows))
    assert len(result.errors) >= 3  # date + negative impressions + not a number


def test_logic_errors_reported_even_if_other_rows_have_bad_numbers():
    rows = [["2026-01-05", "A", "B", 100, 200, 1.0, 0, 0.0],   # row 2: clicks > impressions
            ["2026-01-06", "A", "B", 10, 1, -5.0, 0, 0.0]]     # row 3: negative spend
    check_error(validate_marketing_data(raw(rows)),
                "Clicks are greater than impressions in row 2", "'ad_spend' has negative values in row 3")


def test_long_row_lists_are_shortened():
    rows = [["2026-01-05", "A", "B", 10, 1, -1.0, 0, 0.0]] * 8
    result = validate_marketing_data(raw(rows))
    assert any("rows 2, 3, 4, 5, 6 and 3 more" in e for e in result.errors)
