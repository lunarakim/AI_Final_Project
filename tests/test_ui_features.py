"""Tests for the interface features: period presets, KPI change arrows, the Compare tab,
English / Russian texts and the chat toolbar. The real Gemini API is never called.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from analytics.compare import compare_periods
from analytics.trends import roas_change_contribution
from ui import components, i18n, integration, periods

APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")
DEMO = pd.read_csv(Path(__file__).resolve().parents[1] / "data" / "demo_marketing_data.csv", parse_dates=["date"])
FIRST, LAST = date(2026, 9, 1), date(2026, 11, 30)


# --- ui/periods.py ------------------------------------------------------------------------------

@pytest.mark.parametrize("preset, expected", [
    ("all", (FIRST, LAST)),
    ("last7", (date(2026, 11, 24), LAST)),
    ("last30", (date(2026, 11, 1), LAST)),
    ("last_month", (date(2026, 11, 1), LAST)),
    ("custom", None),
])
def test_preset_range(preset, expected):
    assert periods.preset_range(preset, FIRST, LAST) == expected


def test_preset_range_stays_inside_short_data():
    assert periods.preset_range("last30", date(2026, 11, 25), LAST) == (date(2026, 11, 25), LAST)


def test_unknown_preset_is_an_error():
    with pytest.raises(ValueError):
        periods.preset_range("yesterday", FIRST, LAST)


def test_previous_period():
    assert periods.previous_period(date(2026, 11, 1), LAST, FIRST) == (date(2026, 10, 2), date(2026, 10, 31))
    assert periods.previous_period(FIRST, LAST, FIRST) is None          # nothing before the data
    assert periods.previous_period(LAST, date(2026, 11, 1), FIRST) is None  # end before start


def test_default_comparison():
    assert periods.default_comparison(FIRST, LAST) == (
        (date(2026, 10, 1), date(2026, 10, 31)), (date(2026, 11, 1), LAST))
    # Less than two months of data: two halves
    assert periods.default_comparison(date(2026, 11, 1), date(2026, 11, 10)) == (
        (date(2026, 11, 1), date(2026, 11, 5)), (date(2026, 11, 6), date(2026, 11, 10)))
    one_day = date(2026, 11, 1)
    assert periods.default_comparison(one_day, one_day) == ((one_day, one_day), (one_day, one_day))


def test_as_range():
    fallback = (FIRST, LAST)
    assert periods.as_range(FIRST, fallback) == (FIRST, FIRST)
    assert periods.as_range((FIRST,), fallback) == (FIRST, FIRST)
    assert periods.as_range((), fallback) == fallback
    assert periods.as_range((FIRST, LAST), fallback) == (FIRST, LAST)


# --- KPI changes ----------------------------------------------------------------------------------

def test_kpi_changes_come_from_compare_periods():
    changes, previous = components.kpi_changes(DEMO, date(2026, 11, 1), LAST)
    assert previous == (date(2026, 10, 2), date(2026, 10, 31))
    expected = compare_periods(DEMO, previous, (date(2026, 11, 1), LAST)).iloc[0]
    assert changes["roas"] == pytest.approx(expected["roas_change_pct"])
    assert changes["ad_spend"] > 0  # November spends more than October (data/DATASET.md)


def test_kpi_changes_without_previous_period():
    assert components.kpi_changes(DEMO, FIRST, LAST) == ({}, None)
    assert components.kpi_changes(DEMO.iloc[0:0], FIRST, LAST) == ({}, None)


@pytest.mark.parametrize("value, expected", [(0.052, "+5.2%"), (-0.1, "-10.0%"), (0.0, "+0.0%"),
                                             (None, None), (float("nan"), None)])
def test_format_change_pct(value, expected):
    assert components.format_change_pct(value) == expected


# --- texts ------------------------------------------------------------------------------------------

def test_every_text_has_both_languages():
    for key, (english, russian) in i18n.TEXT.items():
        assert english.strip() and russian.strip(), key
        assert english.count("{") == russian.count("{"), key  # same placeholders


def test_t_defaults_to_english_outside_the_app():
    assert i18n.t("tab_compare") == "🔀 Compare periods"
    assert i18n.t("cmp_empty", name="A").startswith("Period A")


def test_example_questions_follow_the_channel_filter():
    assert components.example_questions(DEMO)[0] == "Which channel has the highest ROAS?"
    email = DEMO[DEMO["channel"] == "Email"]
    assert "Email" in components.example_questions(email)[0]


def test_conversation_markdown_lists_tools():
    response = integration.AgentResponse("Email", "ok", [{"name": "rank_by_metric", "args": {}, "result": {}}])
    text = components.conversation_markdown([
        {"role": "user", "content": "Best channel?"},
        {"role": "assistant", "content": "Email", "response": response},
    ])
    assert "**You:** Best channel?" in text and "**Assistant:** Email" in text
    assert "rank_by_metric" in text


# --- the full app, headless ----------------------------------------------------------------------

def _app() -> AppTest:
    return AppTest.from_file(APP_PATH, default_timeout=60).run()


def test_full_period_has_no_change_arrows_but_a_tip():
    at = _app()
    assert not at.exception
    overview = at.tabs[0]
    assert all(m.delta in (None, "") for m in overview.metric if m.label in ("ROAS", "Revenue"))
    assert any("shorter period" in c.value for c in at.caption)


def test_last_month_shows_change_arrows():
    at = _app()
    at.sidebar.selectbox(key="period_preset").set_value("last_month").run()
    assert not at.exception
    roas = next(m for m in at.tabs[0].metric if m.label == "ROAS")
    expected = compare_periods(DEMO, (date(2026, 10, 2), date(2026, 10, 31)),
                               (date(2026, 11, 1), LAST)).iloc[0]["roas_change_pct"]
    assert roas.delta == components.format_change_pct(expected)
    assert any("previous 30 days" in c.value for c in at.caption)


def test_compare_tab_shows_drivers_of_roas_change():
    at = _app()
    assert not at.exception
    tables = [d.value for d in at.dataframe]
    drivers = next(t for t in tables if "Contribution" in t.columns)
    expected = roas_change_contribution(DEMO, (date(2026, 10, 1), date(2026, 10, 31)), (date(2026, 11, 1), LAST))
    worst = expected.sort_values("contribution").iloc[0]
    assert drivers.iloc[0]["Channel"] == worst["channel"] == "Facebook"
    assert drivers.iloc[0]["Contribution"] == f"{worst['contribution']:+.2f}"


def test_compare_tab_handles_single_days_and_filters():
    at = _app()
    at.date_input(key="cmp_a").set_value((date(2026, 11, 1), date(2026, 11, 1)))
    at.sidebar.multiselect[0].set_value(["Email"]).run()
    assert not at.exception
    assert not any("has no rows" in w.value for w in at.warning)


def _comparison_with_gap():
    """A tiny file with rows only on 1 and 30 September, drawn by the Compare tab alone."""
    import pandas as pd

    from ui import components

    df = pd.DataFrame({
        "date": pd.to_datetime(["2026-09-01", "2026-09-30"]), "campaign": ["A", "A"], "channel": ["Email", "Email"],
        "impressions": [1000, 1000], "clicks": [50, 40], "ad_spend": [10.0, 10.0],
        "conversions": [5, 4], "revenue": [50.0, 30.0],
    })
    components.render_comparison(df)


def test_compare_tab_warns_about_empty_period():
    at = AppTest.from_function(_comparison_with_gap, default_timeout=60).run()
    assert not at.exception
    assert not at.warning  # default halves: 1–15 and 16–30 September both have a row
    at.date_input(key="cmp_b").set_value((date(2026, 9, 10), date(2026, 9, 12))).run()
    assert not at.exception
    assert any("Period B has no rows" in w.value for w in at.warning)


def test_russian_interface():
    at = _app()
    at.sidebar.selectbox(key="lang").set_value("ru").run()
    assert not at.exception
    assert [tab.label for tab in at.tabs] == ["📈 Обзор", "🔀 Сравнение периодов", "🤖 AI-ассистент",
                                              "💡 Рекомендации", "🗂️ Данные"]
    labels = {m.label for m in at.metric}
    assert {"Расходы", "Выручка", "ROAS", "Конверсия"} <= labels
    assert any("synthetic demo data" in i.value for i in at.info)


def test_chat_toolbar_clears_conversation(monkeypatch):
    def fake(question, df, history=None):
        return integration.AgentResponse("ok", "ok", [])

    monkeypatch.setattr(integration, "ask_agent", fake)
    at = _app()
    assert not any(b.key == "chat_clear" for b in at.button)  # no toolbar for an empty chat
    at.chat_input[0].set_value("first").run()
    assert len(at.chat_message) == 2
    at.button(key="chat_clear").click().run()
    assert not at.exception
    assert len(at.chat_message) == 0
    assert at.session_state["messages"] == []


def test_choices_survive_language_switch():
    at = _app()
    at.radio(key="freq_overview").set_value("M").run()
    at.sidebar.multiselect(key="channels").set_value(["Email"]).run()
    at.selectbox(key="lang").set_value("ru").run()
    assert not at.exception
    assert at.radio(key="freq_overview_ru").value == "M"
    assert at.sidebar.multiselect(key="channels").value == ["Email"]
    at.radio(key="trend_group_ru").set_value("campaign").run()
    at.selectbox(key="lang").set_value("en").run()
    assert not at.exception
    assert at.radio(key="trend_group").value == "campaign"
    assert at.radio(key="freq_overview").value == "M"