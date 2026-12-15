"""Offline tool tests with real filters and mocked analytics."""

from __future__ import annotations

import json
from copy import deepcopy
from unittest.mock import Mock

import numpy as np
import pandas as pd
import pytest
from google.genai import types
from jsonschema import Draft202012Validator

from agent import tools
from agent.tools import TOOL_SCHEMAS, dispatch_tool

PERIODS = {"period_a": ["2026-01-05", "2026-01-06"], "period_b": ["2026-01-12", "2026-01-13"]}
RANK = {"group_by": "channel", "metric": "roas"}
CASES = [
    ("calculate_kpis", "analytics.kpi", {}),
    ("kpis_by", "analytics.kpi", {"group_by": ["campaign", "channel"]}),
    ("rank_by_metric", "analytics.compare", {**RANK, "ascending": False, "top_n": 1}),
    ("compare_periods", "analytics.compare", PERIODS),
    ("kpi_trend", "analytics.trends", {"metric": "clicks", "freq": "D"}),
    ("roas_change_contribution", "analytics.trends", {**PERIODS, "group_by": "campaign"}),
    ("generate_recommendations", "analytics.recommendations", {}),
]


def test_declarations():
    expected = {"describe_dataset", *(name for name, _, _ in CASES)}
    assert len(TOOL_SCHEMAS) == len(expected) == 8
    assert {s["name"] for s in TOOL_SCHEMAS} == expected
    declarations = types.Tool(function_declarations=TOOL_SCHEMAS).function_declarations
    assert {item.name for item in declarations} == expected
    for schema in TOOL_SCHEMAS:
        Draft202012Validator.check_schema(schema["parameters"])
        assert {"channels", "campaigns", "start_date", "end_date"} <= schema["parameters"]["properties"].keys()


def test_real_summary(sample_df, sample_expected):
    reply = dispatch_tool("describe_dataset", {}, sample_df)
    assert reply["ok"] and reply["tool"] == "describe_dataset"
    assert reply["result"]["rows"] == len(sample_df)
    assert reply["result"]["totals"]["revenue"] == sample_expected["total"]["revenue"]
    assert dispatch_tool("describe_dataset", {"channels": ["Email"]}, sample_df)["result"]["rows"] == 1
    json.dumps(reply, allow_nan=False)


def test_empty_summary(empty_df):
    reply = dispatch_tool("describe_dataset", {}, empty_df)
    assert reply["ok"] and reply["result"]["rows"] == 0
    assert reply["result"]["start_date"] is None


@pytest.fixture
def loader(monkeypatch):
    mock = Mock()
    monkeypatch.setattr(tools, "import_module", mock)
    return mock


@pytest.mark.parametrize("name,module,params", CASES)
@pytest.mark.parametrize("empty", [False, True])
def test_routes_and_filters(name, module, params, empty, sample_df, loader):
    function = getattr(loader.return_value, name)
    function.return_value = []
    args = {**params, "start_date": "2026-01-05", "end_date": "2026-01-06",
            "channels": ["Google Ads", "Instagram"], "campaigns": ["Spring Sale"]}
    before = deepcopy(args)
    original = sample_df.copy()
    df = sample_df.iloc[:0] if empty else sample_df
    assert dispatch_tool(name, args, df) == {"ok": True, "tool": name, "result": []}
    loader.assert_called_once_with(module)
    function.assert_called_once()
    assert function.call_args.args[0]["clicks"].tolist() == ([] if empty else [50, 60])
    assert function.call_args.kwargs == {
        k: tuple(v) if k in PERIODS else v for k, v in params.items()
    }
    assert args == before
    pd.testing.assert_frame_equal(original, sample_df)


def test_json_results(loader, sample_df):
    loader.return_value.kpi_trend.return_value = pd.DataFrame({
        "period": [pd.Timestamp("2026-01-05"), pd.NaT], "roas": [np.nan, np.inf],
    })
    result = dispatch_tool("kpi_trend", {"metric": "roas"}, sample_df)["result"]
    assert result == [{"period": "2026-01-05", "roas": None}, {"period": None, "roas": None}]
    loader.return_value.generate_recommendations.return_value = [
        {"evidence": {"clicks": np.int64(3), "ctr": np.float64(0.025), "cpa": pd.NA}}
    ]
    reply = dispatch_tool("generate_recommendations", {}, sample_df)
    assert json.loads(json.dumps(reply, allow_nan=False))["result"][0]["evidence"] == {
        "clicks": 3, "ctr": 0.025, "cpa": None,
    }


@pytest.mark.parametrize("name,args", [
    ("os.system", {}), ("__import__", {}), ([], {}), ("describe_dataset", None),
    ("calculate_kpis", {"sql": "SELECT 1"}), ("calculate_kpis", {"channels": "Email"}),
    ("describe_dataset", {"campaigns": [" "]}), ("describe_dataset", {"channels": [1]}),
    ("calculate_kpis", {"start_date": "2026-02-29"}),
    ("calculate_kpis", {"start_date": "2026-01-01", "end_date": "2025-12-31"}),
    ("kpis_by", {}), ("kpis_by", {"group_by": []}), ("kpis_by", {"group_by": "unknown"}),
    ("kpis_by", {"group_by": ["channel", "channel"]}),
    ("rank_by_metric", {**RANK, "top_n": True}), ("rank_by_metric", {**RANK, "top_n": 0}),
    ("rank_by_metric", {**RANK, "ascending": "false"}),
    ("kpi_trend", {"metric": "profit"}), ("kpi_trend", {"metric": "ctr", "freq": "Y"}),
    ("compare_periods", {**PERIODS, "period_a": PERIODS["period_a"][::-1]}),
    ("roas_change_contribution", {**PERIODS, "period_b": ["2026-01-01"]}),
    ("generate_recommendations", {"code": "print(1)"}),
])
def test_invalid_request_never_loads_tools(name, args, loader, sample_df):
    reply = dispatch_tool(name, args, sample_df)
    assert reply["ok"] is False and reply["error"] and "result" not in reply
    loader.assert_not_called()


def test_metric_error_suggests_available_metrics(sample_df):
    reply = dispatch_tool("kpi_trend", {"metric": "profit"}, sample_df)
    assert "roas" in reply["error"] and "ГГГГ" not in reply["error"]


def test_invalid_table(loader):
    assert not dispatch_tool("calculate_kpis", {}, pd.DataFrame())["ok"]
    loader.assert_not_called()


def test_safe_errors(loader, sample_df):
    loader.return_value.calculate_kpis.side_effect = ValueError("private details")
    reply = dispatch_tool("calculate_kpis", {}, sample_df)
    assert not reply["ok"] and "private" not in reply["error"]
    loader.side_effect = ModuleNotFoundError("private details")
    reply = dispatch_tool("calculate_kpis", {}, sample_df)
    assert not reply["ok"] and "private" not in reply["error"]


def test_real_analytics_integration(sample_df, sample_expected):
    """Exercise all eight routes with actual analytics and hand-checked inputs."""
    original = sample_df.copy()
    results = {}
    for name, _, args in [("describe_dataset", "data.summary", {}), *CASES]:
        reply = dispatch_tool(name, args, sample_df)
        assert reply["ok"], reply
        results[name] = json.loads(json.dumps(reply["result"], allow_nan=False))
    assert results["describe_dataset"]["rows"] == 8
    assert results["calculate_kpis"] == pytest.approx(sample_expected["total"])
    assert len(results["kpis_by"]) == 4
    winner, = results["rank_by_metric"]
    assert winner["channel"] == "Google Ads" and winner["roas"] == pytest.approx(3.375)
    change = 650 / 200 - 1000 / 360
    assert results["compare_periods"][0]["roas_change"] == pytest.approx(change)
    assert results["kpi_trend"][0] == {"period": "2026-01-05", "clicks": 90}
    contributions = results["roas_change_contribution"]
    assert sum(row["contribution"] for row in contributions) == pytest.approx(change)
    assert any(item["evidence"]["campaign"] == "Brand Awareness"
               for item in results["generate_recommendations"])
    pd.testing.assert_frame_equal(original, sample_df)
