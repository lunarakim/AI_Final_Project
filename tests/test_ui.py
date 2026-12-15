"""Tests for the UI helpers (ui/) and a headless run of app.py with Streamlit AppTest."""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import pytest
from streamlit.testing.v1 import AppTest

from ui import integration, stubs
from ui.data_source import DEMO_NAME, load_demo, load_uploaded
from ui.formatting import EMPTY, format_metric, metric_label

APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")


# --- formatting --------------------------------------------------------------------------

@pytest.mark.parametrize(
    "metric, value, expected",
    [
        ("ctr", 0.025, "2.50%"),
        ("conversion_rate", 0.2, "20.00%"),
        ("roas", 3.5, "3.50x"),
        ("ad_spend", 1234.5, "1,234.50"),
        ("cpa", 22.4, "22.40"),
        ("clicks", 10500, "10,500"),
        ("roas", None, EMPTY),
        ("cpa", math.nan, EMPTY),
    ],
)
def test_format_metric(metric, value, expected):
    assert format_metric(metric, value) == expected


def test_metric_label():
    assert metric_label("roas") == "ROAS"
    assert metric_label("conversion_rate") == "Conversion rate"
    assert metric_label("unknown_metric") == "Unknown metric"


# --- data source -------------------------------------------------------------------------

def test_load_demo_is_valid():
    loaded = load_demo()
    assert loaded.ok
    assert loaded.source_name == DEMO_NAME
    assert len(loaded.validation.clean_df) == 1167


def test_load_uploaded_bad_extension():
    loaded = load_uploaded("notes.txt", b"hello")
    assert not loaded.ok
    assert "unsupported format" in loaded.load_error


def test_load_uploaded_with_validation_errors():
    loaded = load_uploaded("bad.csv", b"date,campaign\n2026-01-01,A\n")
    assert loaded.load_error is None
    assert not loaded.ok
    assert "missing required columns" in loaded.validation.errors[0]


# --- integration and stubs ----------------------------------------------------------------

def test_import_or_none_returns_none_only_for_missing_module():
    assert integration._import_or_none("analytics.module_that_does_not_exist") is None
    assert integration._import_or_none("data.schema") is not None


def test_stub_flags_match_repository():
    analytics_present = all(
        (Path(__file__).resolve().parents[1] / "analytics" / f"{name}.py").exists()
        for name in ["kpi", "recommendations", "charts"]
    )
    agent_present = (Path(__file__).resolve().parents[1] / "agent" / "agent.py").exists()
    assert integration.ANALYTICS_IS_STUB == (not analytics_present)
    assert integration.AGENT_IS_STUB == (not agent_present)


def test_stubs_follow_contract_shapes(sample_df):
    kpis = stubs.calculate_kpis(sample_df)
    assert kpis["ad_spend"] == 560.0 and kpis["roas"] is None  # stub does not calculate KPIs
    assert list(stubs.kpis_by(sample_df, "channel").columns)[:2] == ["channel", "impressions"]
    assert stubs.generate_recommendations(sample_df) == []
    assert isinstance(stubs.kpi_trend_line(sample_df, "roas"), go.Figure)
    response = stubs.ask_agent("Which channel is best?", sample_df)
    assert response.status == "error"
    assert stubs.STUB_LABEL in response.answer


def test_chart_whitelist():
    assert set(integration.CHART_FUNCTIONS) == {"spend_revenue_over_time", "kpi_by_group_bar", "kpi_trend_line"}


# --- full app, headless ------------------------------------------------------------------

@pytest.fixture
def app() -> AppTest:
    return AppTest.from_file(APP_PATH, default_timeout=60).run()


def test_app_starts_with_demo_data(app):
    assert not app.exception, app.exception
    assert app.title[0].value == "📊 StatMind AI"
    assert len(app.tabs) == 4
    assert any("synthetic demo data" in info.value for info in app.info)
    labels = [metric.label for metric in app.metric]
    assert {"Ad spend", "Revenue", "ROAS", "CTR"} <= set(labels)


def test_app_shows_stub_warning_when_modules_missing(app):
    if not (integration.ANALYTICS_IS_STUB or integration.AGENT_IS_STUB):
        pytest.skip("all modules are merged — no stubs expected")
    assert any(stubs.STUB_LABEL in warning.value for warning in app.warning)


def test_app_filters_by_channel(app):
    app.sidebar.multiselect[0].set_value(["Email"]).run()
    assert not app.exception
    rows_metric = next(m for m in app.metric if m.label == "Rows")
    assert rows_metric.value != "1,167"


def test_app_chat_answers_question(app):
    app.chat_input[0].set_value("Which channel has the highest ROAS?").run()
    assert not app.exception
    messages = app.chat_message
    assert len(messages) == 2
    assert messages[0].markdown[0].value == "Which channel has the highest ROAS?"


def test_app_upload_mode_shows_welcome():
    at = AppTest.from_file(APP_PATH, default_timeout=60).run()
    at.sidebar.radio[0].set_value("Upload my file").run()
    assert not at.exception
    assert any("upload a CSV" in info.value for info in at.info)


@pytest.mark.parametrize(
    "metric, value, expected",
    [("ad_spend", 160335.92, "160.3K"), ("impressions", 10_727_159, "10.73M"),
     ("conversions", 5155, "5,155"), ("roas", 12345.0, "12345.00x"), ("ctr", 0.5, "50.00%")],
)
def test_format_metric_compact(metric, value, expected):
    assert format_metric(metric, value, compact=True) == expected
