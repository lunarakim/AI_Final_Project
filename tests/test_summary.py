"""Tests for data/summary.py."""

from __future__ import annotations

import json

from data.summary import describe_dataset


def test_describe_sample(sample_df, sample_expected):
    info = describe_dataset(sample_df)
    total = sample_expected["total"]
    assert info["rows"] == 8
    assert info["start_date"] == "2026-01-05"
    assert info["end_date"] == "2026-01-13"
    assert info["channels"] == ["Email", "Facebook", "Google Ads", "Instagram"]
    assert info["campaigns"] == ["Brand Awareness", "Retargeting", "Spring Sale"]
    for key in ["impressions", "clicks", "ad_spend", "conversions", "revenue"]:
        assert info["totals"][key] == total[key]


def test_result_is_json_serialisable(sample_df):
    json.dumps(describe_dataset(sample_df))  # must not raise (no numpy types inside)


def test_empty_dataset(empty_df):
    info = describe_dataset(empty_df)
    assert info["rows"] == 0
    assert info["start_date"] is None
    assert info["channels"] == []
    assert info["totals"]["ad_spend"] == 0.0
    json.dumps(info)
