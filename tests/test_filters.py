"""Tests for data/filters.py."""

from __future__ import annotations

from datetime import date

import pytest

from data.filters import filter_data


def test_no_filters_returns_everything(sample_df):
    result = filter_data(sample_df)
    assert len(result) == len(sample_df)
    assert result is not sample_df  # a copy, not the same object


def test_dates_are_inclusive(sample_df):
    result = filter_data(sample_df, start_date="2026-01-06", end_date="2026-01-12")
    assert sorted(result["date"].dt.day.unique().tolist()) == [6, 12]
    assert len(result) == 4


def test_date_objects_accepted(sample_df):
    result = filter_data(sample_df, start_date=date(2026, 1, 13))
    assert len(result) == 2


def test_channels_and_campaigns(sample_df):
    result = filter_data(sample_df, channels=["Google Ads", "Facebook"], campaigns=["Spring Sale"])
    assert set(result["channel"]) == {"Google Ads", "Facebook"}
    assert len(result) == 5


def test_empty_list_means_no_filter(sample_df):
    assert len(filter_data(sample_df, channels=[], campaigns=[])) == len(sample_df)


def test_result_can_be_empty(sample_df):
    assert filter_data(sample_df, channels=["TikTok"]).empty
    assert filter_data(sample_df, start_date="2026-02-01", end_date="2026-01-01").empty


def test_index_is_reset_and_input_unchanged(sample_df):
    before = sample_df.copy()
    result = filter_data(sample_df, channels=["Email"])
    assert result.index.tolist() == [0]
    assert sample_df.equals(before)


def test_invalid_date_raises_clear_error(sample_df):
    with pytest.raises(ValueError, match="start_date 'yesterday' is not a valid date"):
        filter_data(sample_df, start_date="yesterday")
