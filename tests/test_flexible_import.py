"""Tests for flexible file import: more column names, optional campaign/channel,
the "Match columns" panel and the "Count empty number cells as 0" option.

All files here are tiny synthetic tables written in the tests. The real Gemini API is never called.
"""

from __future__ import annotations

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from analytics.kpi import calculate_kpis
from data.schema import OPTIONAL_COLUMN_DEFAULTS, REQUIRED_COLUMNS
from data.validator import normalize_column_name, suggest_column_mapping, validate_marketing_data
from ui import components
from ui.data_source import load_uploaded

ROWS = [
    ["2026-10-01", "Autumn", "Facebook", 1000, 50, 120.5, 5, 400.0],
    ["2026-10-02", "Autumn", "Facebook", 900, 40, 100.0, 3, 250.0],
]


def table(columns: list[str], rows: list[list] = ROWS) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=columns)


# --- 1. more column names ---------------------------------------------------------------------

@pytest.mark.parametrize("name, expected", [
    ("Amount spent (USD)", "ad_spend"), ("Spent", "ad_spend"), ("Расход, ₸", "ad_spend"), ("Затраты", "ad_spend"),
    ("Impr.", "impressions"), ("Показы", "impressions"),
    ("Link clicks", "clicks"), ("Clicks (all)", "clicks"), ("Клики", "clicks"),
    ("Purchases conversion value", "revenue"), ("Conv. value", "revenue"), ("Выручка", "revenue"),
    ("Reporting starts", "date"), ("Дата", "date"), ("Platform", "channel"), ("Канал", "channel"),
    ("Кампания", "campaign"), ("Orders", "conversions"), ("Конверсии", "conversions"),
])
def test_more_column_names_are_recognised(name, expected):
    assert normalize_column_name(name) == expected


def test_old_names_still_work():
    assert normalize_column_name(" Ad Spend ") == "ad_spend"
    assert normalize_column_name("AD-SPEND") == "ad_spend"
    assert normalize_column_name("my notes") == "my_notes"   # unknown names are only cleaned up


def test_russian_table_is_valid():
    columns = ["Дата", "Кампания", "Канал", "Показы", "Клики", "Расход", "Конверсии", "Выручка"]
    result = validate_marketing_data(table(columns))
    assert result.is_valid, result.errors
    assert list(result.clean_df.columns) == REQUIRED_COLUMNS
    assert result.clean_df["ad_spend"].sum() == pytest.approx(220.5)


def test_meta_ads_export_is_valid():
    columns = ["Reporting starts", "Campaign name", "Platform", "Impressions", "Link clicks",
               "Amount spent (USD)", "Purchases", "Purchases conversion value"]
    result = validate_marketing_data(table(columns))
    assert result.is_valid, result.errors


def test_suggest_column_mapping():
    suggestion = suggest_column_mapping(["Day", "Spent money", "Clicks", "Cost", "Spend"])
    assert suggestion["date"] == "Day"
    assert suggestion["clicks"] == "Clicks"
    assert suggestion["ad_spend"] == "Cost"            # the first recognised column wins
    assert suggestion["impressions"] is None
    assert set(suggestion) == set(REQUIRED_COLUMNS)


# --- 2. optional campaign / channel ---------------------------------------------------------

def test_missing_campaign_and_channel_get_labels_and_warnings():
    data = table(REQUIRED_COLUMNS).drop(columns=["campaign", "channel"])
    result = validate_marketing_data(data)
    assert result.is_valid, result.errors
    assert set(result.clean_df["campaign"]) == {OPTIONAL_COLUMN_DEFAULTS["campaign"]}
    assert set(result.clean_df["channel"]) == {OPTIONAL_COLUMN_DEFAULTS["channel"]}
    assert any("no 'campaign' column" in w for w in result.warnings)
    assert any("no 'channel' column" in w for w in result.warnings)


def test_labels_do_not_change_the_numbers():
    full = validate_marketing_data(table(REQUIRED_COLUMNS)).clean_df
    short = validate_marketing_data(table(REQUIRED_COLUMNS).drop(columns=["channel"])).clean_df
    assert calculate_kpis(short) == calculate_kpis(full)


def test_missing_number_column_is_still_an_error():
    data = table(REQUIRED_COLUMNS).drop(columns=["revenue"])
    result = validate_marketing_data(data)
    assert not result.is_valid
    assert "missing required columns: revenue" in result.errors[0]
    assert "Match columns" in result.errors[0]


def test_blank_row_is_skipped_when_channel_is_missing():
    rows = [[r[0], *r[3:]] for r in ROWS] + [[None] * 6]
    data = table(["date", "impressions", "clicks", "ad_spend", "conversions", "revenue"], rows)
    result = validate_marketing_data(data)
    assert result.is_valid, result.errors
    assert len(result.clean_df) == 2


# --- 3. column matching chosen by the user --------------------------------------------------------

UNUSUAL = ["Day", "Campaign", "Shows", "Clicks", "Spent money", "Conversions", "Revenue"]


def test_unusual_names_need_matching():
    result = validate_marketing_data(table(UNUSUAL, [r[:2] + r[3:] for r in ROWS]))
    assert not result.is_valid
    assert "impressions, ad_spend" in result.errors[0]


def test_user_mapping_makes_file_valid():
    data = table(UNUSUAL, [r[:2] + r[3:] for r in ROWS])
    result = validate_marketing_data(data, column_mapping={"impressions": "Shows", "ad_spend": "Spent money"})
    assert result.is_valid, result.errors
    assert result.clean_df["impressions"].tolist() == [1000, 900]
    assert result.clean_df["ad_spend"].sum() == pytest.approx(220.5)


def test_user_choice_wins_over_recognised_name():
    data = table(REQUIRED_COLUMNS)
    data["Total spend"] = [1.0, 2.0]   # the user says this is the real spend, not 'ad_spend'
    result = validate_marketing_data(data, column_mapping={"ad_spend": "Total spend"})
    assert result.is_valid, result.errors
    assert result.clean_df["ad_spend"].tolist() == [1.0, 2.0]
    assert any("ad_spend" in w and "ignored" in w for w in result.warnings)


def test_user_can_say_channel_is_not_in_file():
    data = table(REQUIRED_COLUMNS)
    result = validate_marketing_data(data, column_mapping={"channel": None})
    assert result.is_valid, result.errors
    assert set(result.clean_df["channel"]) == {"All channels"}


@pytest.mark.parametrize("mapping, message", [
    ({"ad_spend": "clicks", "clicks": "clicks"}, "chosen for more than one field: clicks"),
    ({"ad_spend": "No such column"}, "not in the file: No such column"),
    ({"budget": "ad_spend"}, "Unknown column in the matching: budget"),
])
def test_wrong_mapping_gives_clear_error(mapping, message):
    result = validate_marketing_data(table(REQUIRED_COLUMNS), column_mapping=mapping)
    assert not result.is_valid
    assert message in result.errors[0]


def test_mapping_does_not_modify_input():
    data = table(UNUSUAL, [r[:2] + r[3:] for r in ROWS])
    before = data.copy()
    validate_marketing_data(data, column_mapping={"impressions": "Shows", "ad_spend": "Spent money"})
    pd.testing.assert_frame_equal(data, before)


# --- 4. empty number cells as 0 (only when the user turns it on) -------------------------------

GAPS = [ROWS[0], ["2026-10-02", "Autumn", "Facebook", 900, None, None, 0, None]]


def test_empty_numbers_are_errors_by_default():
    result = validate_marketing_data(table(REQUIRED_COLUMNS, GAPS))
    assert not result.is_valid
    assert any("'clicks' has empty cells in row 3" in e and "Count empty number cells as 0" in e
               for e in result.errors)


def test_empty_numbers_become_zero_when_user_chooses():
    result = validate_marketing_data(table(REQUIRED_COLUMNS, GAPS), fill_empty_numbers=True)
    assert result.is_valid, result.errors
    row = result.clean_df.iloc[1]
    assert (row["clicks"], row["ad_spend"], row["revenue"]) == (0, 0.0, 0.0)
    assert sum("counted as 0" in w for w in result.warnings) == 3
    assert any("'ad_spend' had empty cells in row 3" in w for w in result.warnings)


def test_fill_option_never_fills_text_or_dates():
    rows = [ROWS[0], [None, None, "Facebook", 900, 40, 100.0, 3, 250.0]]
    result = validate_marketing_data(table(REQUIRED_COLUMNS, rows), fill_empty_numbers=True)
    assert not result.is_valid
    text = " ".join(result.errors)
    assert "'campaign' has empty cells" in text and "'date' has empty cells" in text


def test_fill_option_keeps_logic_checks():
    rows = [ROWS[0], ["2026-10-02", "Autumn", "Facebook", None, 40, 100.0, 3, 250.0]]   # 40 clicks, 0 impressions
    result = validate_marketing_data(table(REQUIRED_COLUMNS, rows), fill_empty_numbers=True)
    assert not result.is_valid
    assert any("Clicks are greater than impressions" in e for e in result.errors)


# --- the app side: ui/data_source.py and ui/components.py -------------------------------------

def _csv(columns: list[str], rows: list[list]) -> bytes:
    return table(columns, rows).to_csv(index=False).encode("utf-8")


def test_load_uploaded_passes_user_choices():
    content = _csv(UNUSUAL, [r[:2] + r[3:] for r in ROWS])
    plain = load_uploaded("odd.csv", content)
    assert not plain.ok
    assert plain.columns == UNUSUAL
    matched = load_uploaded("odd.csv", content, {"impressions": "Shows", "ad_spend": "Spent money"})
    assert matched.ok
    filled = load_uploaded("gaps.csv", _csv(REQUIRED_COLUMNS, GAPS), fill_empty_numbers=True)
    assert filled.ok


def test_mapping_changes():
    auto = {"date": "Day", "ad_spend": None}
    assert components.mapping_changes(dict(auto), auto) is None
    assert components.mapping_changes({"date": "Day", "ad_spend": "Spent"}, auto) == {"date": "Day", "ad_spend": "Spent"}


def _mapping_panel():
    from ui import components

    result = components.render_column_mapping(
        ["Day", "Campaign", "Shows", "Clicks", "Spent money", "Conversions", "Revenue"], file_key="t")
    import streamlit as st

    st.session_state["mapping_result"] = result


def test_mapping_panel_prefills_and_returns_choice():
    at = AppTest.from_function(_mapping_panel, default_timeout=60).run()
    assert not at.exception
    assert "2 field(s) not recognised" in at.expander[0].label
    assert at.selectbox(key="map_t_date").value == "Day"
    assert at.selectbox(key="map_t_impressions").value == ""        # "not in my file"
    assert at.session_state["mapping_result"] is None               # nothing changed yet
    at.selectbox(key="map_t_impressions").set_value("Shows").run()
    at.selectbox(key="map_t_ad_spend").set_value("Spent money").run()
    assert at.session_state["mapping_result"]["impressions"] == "Shows"
    assert at.session_state["mapping_result"]["ad_spend"] == "Spent money"
    assert "matched by you" in at.expander[0].label


def test_upload_mode_shows_fill_option():
    at = AppTest.from_file(str(__import__("pathlib").Path(__file__).resolve().parents[1] / "app.py"),
                           default_timeout=60).run()
    at.sidebar.radio(key="data_source").set_value("upload").run()
    assert not at.exception
    assert at.sidebar.checkbox(key="fill_empty").value is False


# --- separator detection for Russian Excel files (found while testing in the browser) ------------

def test_semicolon_file_with_commas_in_column_names():
    from data.loader import load_marketing_data
    import io

    text = ("Дата;Кампания;Канал;Показы;Клики;Расход, ₸;Конверсии;Выручка, ₸\n"
            "01.10.2026;Autumn;Facebook;1000;50;120,5;5;400,25\n"
            "02.10.2026;Autumn;Facebook;900;40;100,75;3;250,5\n")
    buffer = io.BytesIO(text.encode("utf-8-sig"))
    buffer.name = "ru.csv"
    raw = load_marketing_data(buffer)
    assert len(raw.columns) == 8
    result = validate_marketing_data(raw)
    assert result.is_valid, result.errors
    assert result.clean_df["ad_spend"].sum() == pytest.approx(221.25)


def test_comma_file_with_quoted_commas_still_works():
    from data.loader import load_marketing_data
    import io

    text = ('date,campaign,channel,impressions,clicks,ad_spend,conversions,revenue\n'
            '2026-10-01,"Sale, autumn",Facebook,1000,50,120.5,5,400\n'
            '2026-10-02,Winter,Facebook,900,40,100,3,250\n')
    buffer = io.BytesIO(text.encode("utf-8"))
    buffer.name = "quoted.csv"
    raw = load_marketing_data(buffer)
    assert list(raw["campaign"]) == ["Sale, autumn", "Winter"]
