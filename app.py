"""StatMind AI — Streamlit web application.

Run:  streamlit run app.py

Page flow:
1. Sidebar: language (English / Russian), then the demo dataset or an uploaded CSV/XLSX file.
2. The file is loaded (data/loader.py) and checked (data/validator.py); problems are shown in plain language.
   For an uploaded file the "Match columns" panel shows which file column is used for each field,
   and the user can change it (e.g. when the file calls ad spend "Spent money").
3. Sidebar filters (period, channels, campaigns) -> data/filters.py.
4. Tabs: Overview (KPI cards with change vs the previous period, charts), Compare periods,
   AI Marketing Assistant, Recommendations, Data preview.
"""

from __future__ import annotations

import hashlib

import streamlit as st

from data.filters import filter_data
from ui import components
from ui.data_source import DEMO_NAME, LoadedData, load_demo, load_uploaded
from ui.i18n import t

st.set_page_config(page_title="StatMind AI", page_icon="🌸", layout="wide")


@st.cache_data(show_spinner=False)
def cached_upload(name: str, content: bytes, mapping: tuple | None = None, fill_empty: bool = False) -> LoadedData:
    """`mapping` is the user's column choice as a tuple of (our column, file column) pairs, so it can be cached."""
    return load_uploaded(name, content, dict(mapping) if mapping else None, fill_empty)


@st.cache_data(show_spinner=False)
def cached_demo() -> LoadedData:
    return load_demo()


def choose_data() -> LoadedData | None:
    st.sidebar.header(t("data"))
    source = components.choice(st.sidebar.radio, t("data_source"), ["demo", "upload"], "data_source",
                               format_func=lambda s: t(f"source_{s}"))
    if source == "demo":
        st.sidebar.caption(t("demo_caption"))
        with st.spinner(t("spinner_demo")):
            return cached_demo()
    uploaded = st.sidebar.file_uploader("📄 CSV / XLSX", type=["csv", "xlsx"], key="upload_file")
    fill_empty = st.sidebar.checkbox(t("fill_empty"), key="fill_empty", help=t("fill_empty_help"))
    if uploaded is None:
        return None
    name, content = uploaded.name, uploaded.getvalue()
    with st.spinner(t("spinner_file")):
        loaded = cached_upload(name, content, None, fill_empty)   # columns recognised by their names
    if loaded.load_error or not loaded.columns:
        return loaded
    # The user can check and change how the file's columns were matched (ui/components.py).
    mapping = components.render_column_mapping(loaded.columns, file_key=hashlib.sha1(content).hexdigest()[:12])
    if mapping is None:
        return loaded
    with st.spinner(t("spinner_file")):
        return cached_upload(name, content, tuple(sorted(mapping.items())), fill_empty)


def reset_chat_if_data_changed(loaded: LoadedData) -> None:
    """A new file means a new conversation: old answers were about other data."""
    key = (loaded.source_name, None if loaded.validation is None or loaded.validation.clean_df is None
           else len(loaded.validation.clean_df))
    if st.session_state.get("data_key") != key:
        st.session_state["data_key"] = key
        st.session_state["messages"] = []


def main() -> None:
    components.render_language()
    components.render_header()
    loaded = choose_data()

    if loaded is None:
        components.render_welcome()
        return
    if loaded.load_error:
        components.render_load_error(loaded.source_name, loaded.load_error)
        return

    components.render_validation(loaded.validation)
    if not loaded.ok:
        return

    reset_chat_if_data_changed(loaded)
    if loaded.source_name == DEMO_NAME:
        components.render_demo_notice()

    df = loaded.validation.clean_df
    filters = components.render_filters(df)
    filtered = filter_data(df, **filters)
    # Same channels and campaigns, all dates: used for "change vs previous period" and the Compare tab.
    scope = filter_data(df, channels=filters["channels"], campaigns=filters["campaigns"])
    if filtered.empty:
        components.render_no_rows()
        return

    overview, compare, assistant, recommendations, data_tab = st.tabs(
        [t("tab_overview"), t("tab_compare"), t("tab_assistant"), t("tab_recommendations"), t("tab_data")]
    )
    with overview:
        components.render_kpi_cards(filtered, scope, (filters["start_date"], filters["end_date"]))
        components.render_charts(filtered)
        components.render_kpi_table(filtered)
    with compare:
        components.render_comparison(scope)
    with assistant:
        components.render_assistant(filtered)
    with recommendations:
        components.render_recommendations(filtered)
    with data_tab:
        components.render_data_preview(filtered, loaded.source_name)


main()
components.render_footer()
