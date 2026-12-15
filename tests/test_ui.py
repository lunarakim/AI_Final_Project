"""Tests for the UI helpers (ui/) and a headless run of app.py with Streamlit AppTest.

The real Gemini API is never called here: app tests replace `ask_agent` with a fake,
and the "no API key" test hides any real key.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import pytest
from streamlit.testing.v1 import AppTest

import agent.agent
import analytics.kpi
from agent import llm_client
from ui import integration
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


# --- integration with analytics/ and agent/ ------------------------------------------------

def test_stubs_are_removed():
    assert importlib.util.find_spec("ui.stubs") is None
    assert not hasattr(integration, "ANALYTICS_IS_STUB")


def test_integration_uses_real_modules():
    assert integration.calculate_kpis is analytics.kpi.calculate_kpis
    assert integration.ask_agent is agent.agent.ask_agent
    assert integration.AgentResponse is agent.agent.AgentResponse


def test_integration_kpis_match_hand_calculation(sample_df, sample_expected):
    kpis = integration.calculate_kpis(sample_df)
    for metric, expected in sample_expected["total"].items():
        assert kpis[metric] == pytest.approx(expected), metric
    table = integration.kpis_by(sample_df, "channel").set_index("channel")
    assert table.loc["Google Ads", "roas"] == pytest.approx(3.375)
    assert math.isnan(table.loc["Instagram", "cpa"])  # zero conversions -> no CPA


def test_formatting_of_real_kpis(sample_df):
    kpis = integration.calculate_kpis(sample_df)
    assert format_metric("ctr", kpis["ctr"]) == "2.81%"   # 295 / 10500, a fraction shown as percent
    assert format_metric("roas", kpis["roas"]) == "2.95x"  # 1650 / 560


def test_chart_whitelist():
    assert set(integration.CHART_FUNCTIONS) == {"spend_revenue_over_time", "kpi_by_group_bar", "kpi_trend_line"}


# --- full app, headless ------------------------------------------------------------------

@pytest.fixture
def app() -> AppTest:
    return AppTest.from_file(APP_PATH, default_timeout=60).run()


def test_app_starts_with_demo_data(app):
    assert not app.exception, app.exception
    assert app.title[0].value == "📊 StatMind AI"
    assert [tab.label for tab in app.tabs] == ["📈 Overview", "🔀 Compare periods", "🤖 AI Marketing Assistant",
                                           "💡 Recommendations", "🗂️ Data"]
    assert any("synthetic demo data" in info.value for info in app.info)
    labels = [metric.label for metric in app.metric]
    assert {"Ad spend", "Revenue", "ROAS", "CTR"} <= set(labels)


def test_app_has_no_stub_labels(app):
    texts = [w.value for w in app.warning] + [i.value for i in app.info] + [c.value for c in app.caption]
    assert not any("STUB" in text or "ЗАГЛУШКА" in text for text in texts)


def test_app_shows_real_recommendations(app):
    # The demo data contain Brand Awareness with ROAS 0.38 (data/DATASET.md): revenue below ad spend.
    headings = [m.value for m in app.markdown if m.value.startswith("#### ")]
    assert any("Brand Awareness" in h and "revenue below ad spend" in h for h in headings)


def test_app_filters_by_channel(app):
    app.sidebar.multiselect[0].set_value(["Email"]).run()
    assert not app.exception
    rows_metric = next(m for m in app.metric if m.label == "Rows")
    assert rows_metric.value != "1,167"


def _fake_agent(answer: str, status: str = "ok", tool_calls: list | None = None):
    """A stand-in for agent.ask_agent that records its arguments and never calls Gemini."""
    calls = []

    def fake(question, df, history=None):
        calls.append({"question": question, "rows": len(df), "history": history})
        return integration.AgentResponse(answer, status, tool_calls or [])

    return fake, calls


def test_app_chat_shows_agent_answer_and_tools(monkeypatch):
    tool_call = {"name": "rank_by_metric", "args": {"group_by": "channel", "metric": "roas"},
                 "result": {"ok": True, "tool": "rank_by_metric", "result": [{"channel": "Email", "roas": 8.98}]}}
    fake, calls = _fake_agent("Максимум · Email · ROAS — 8.98×", tool_calls=[tool_call])
    monkeypatch.setattr(integration, "ask_agent", fake)

    at = AppTest.from_file(APP_PATH, default_timeout=60).run()
    at.chat_input[0].set_value("Which channel has the highest ROAS?").run()
    assert not at.exception
    assert calls[0]["question"] == "Which channel has the highest ROAS?"
    assert calls[0]["rows"] == 1167 and calls[0]["history"] == []
    messages = at.chat_message
    assert len(messages) == 2
    assert messages[0].markdown[0].value == "Which channel has the highest ROAS?"
    assert "Email" in messages[1].markdown[0].value
    assert any("Tools used (1)" in e.label for e in at.expander)


def test_app_chat_sends_history_and_filtered_rows(monkeypatch):
    fake, calls = _fake_agent("ok")
    monkeypatch.setattr(integration, "ask_agent", fake)
    at = AppTest.from_file(APP_PATH, default_timeout=60).run()
    at.sidebar.multiselect[0].set_value(["Email"]).run()
    at.chat_input[0].set_value("first").run()
    at.chat_input[0].set_value("second").run()
    assert calls[1]["rows"] < 1167  # the agent sees only the filtered data
    assert calls[1]["history"] == [{"role": "user", "content": "first"}, {"role": "assistant", "content": "ok"}]


def test_app_chat_shows_agent_error_as_error(monkeypatch):
    fake, _ = _fake_agent("Gemini unavailable. Check the API key, quota and connection.", status="error")
    monkeypatch.setattr(integration, "ask_agent", fake)
    at = AppTest.from_file(APP_PATH, default_timeout=60).run()
    at.chat_input[0].set_value("Which channel is best?").run()
    assert not at.exception
    assert any("Gemini unavailable" in e.value for e in at.error)


def test_app_chat_survives_agent_crash(monkeypatch):
    def broken(question, df, history=None):
        raise RuntimeError("secret internal details")

    monkeypatch.setattr(integration, "ask_agent", broken)
    at = AppTest.from_file(APP_PATH, default_timeout=60).run()
    at.chat_input[0].set_value("Which channel is best?").run()
    assert not at.exception
    errors = [e.value for e in at.error]
    assert any("something went wrong" in e for e in errors)
    assert not any("secret internal details" in e for e in errors)  # no raw errors for the user


def test_real_agent_without_api_key_gives_friendly_error(monkeypatch, tmp_path, sample_df):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(llm_client, "_ENV_FILE", tmp_path / "missing.env")  # hide a real local .env
    response = integration.ask_agent("Какой канал лучший?", sample_df)
    assert response.status == "error"
    assert "GEMINI_API_KEY" in response.answer


def test_app_upload_mode_shows_welcome():
    at = AppTest.from_file(APP_PATH, default_timeout=60).run()
    at.sidebar.radio(key="data_source").set_value("upload").run()
    assert not at.exception
    assert any("upload a CSV" in info.value for info in at.info)


@pytest.mark.parametrize(
    "metric, value, expected",
    [("ad_spend", 160335.92, "160.3K"), ("impressions", 10_727_159, "10.73M"),
     ("conversions", 5155, "5,155"), ("roas", 12345.0, "12345.00x"), ("ctr", 0.5, "50.00%")],
)
def test_format_metric_compact(metric, value, expected):
    assert format_metric(metric, value, compact=True) == expected
