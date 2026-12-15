"""Streamlit building blocks of the StatMind AI interface.

Each function draws one part of the page. app.py decides the order.
Analytics and agent functions come only from ui/integration.py (real modules or labelled stubs).
"""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from data.schema import REQUIRED_COLUMNS
from data.summary import describe_dataset
from data.validator import ValidationResult
from ui import integration
from ui.formatting import METRIC_HELP, METRIC_LABELS, format_metric, metric_label
from ui.stubs import STUB_LABEL

KPI_CARDS = [["ad_spend", "revenue", "roas", "conversions"], ["ctr", "cpc", "conversion_rate", "cpa"]]
CHART_METRICS = ["roas", "ad_spend", "revenue", "conversions", "ctr", "cpc", "conversion_rate", "cpa"]
FREQUENCIES = {"Day": "D", "Week": "W", "Month": "M"}
GROUPS = {"Channel": "channel", "Campaign": "campaign"}
EXAMPLE_QUESTIONS = [
    "Which channel has the highest ROAS?",
    "Which campaign has the worst CPA?",
    "Why did ROAS drop in the week of 9 November?",
    "Какой канал самый неэффективный?",
]
SEVERITY_ICONS = {"high": "🔴", "medium": "🟠", "low": "🟢"}


# --- header and notices ------------------------------------------------------------------

def render_header() -> None:
    st.title("📊 StatMind AI")
    st.markdown(
        "**AI-powered marketing analytics agent.** Upload your campaign data, see your KPIs and charts, "
        "get data-based recommendations and ask questions in English or Russian. "
        "All numbers are calculated by tested Python code — the AI only explains them."
    )


def render_stub_notice() -> None:
    parts = []
    if integration.ANALYTICS_IS_STUB:
        parts.append("KPIs, charts and recommendations (`analytics/`, Rustamova Radmila)")
    if integration.AGENT_IS_STUB:
        parts.append("the AI Marketing Assistant (`agent/`, Doshchanova Tomiris)")
    if parts:
        st.warning(
            f"**{STUB_LABEL}.** These parts are not connected yet and show placeholders only: "
            + "; ".join(parts) + ". They will work after the modules are merged."
        )


def render_welcome() -> None:
    st.info("👈 Choose the demo dataset or upload a CSV / Excel file in the sidebar to start.")
    render_expected_format()


def render_expected_format() -> None:
    with st.expander("What should my file look like?"):
        st.markdown(
            "One row = one campaign on one channel on one day. Required columns: "
            + ", ".join(f"`{c}`" for c in REQUIRED_COLUMNS) + ". Money columns must use one currency."
        )
        example = pd.DataFrame([
            ["2026-09-01", "Autumn Sale", "Google Ads", 6500, 290, 310.50, 17, 1360.00],
            ["2026-09-01", "Autumn Sale", "Facebook", 12100, 211, 192.45, 4, 293.83],
        ], columns=REQUIRED_COLUMNS)
        st.dataframe(example, hide_index=True, width="stretch")


# --- data problems -------------------------------------------------------------------------

def render_load_error(source_name: str, message: str) -> None:
    st.error(f"**We could not read your file.** {message}")
    render_expected_format()


def render_validation(result: ValidationResult) -> None:
    if result.errors:
        st.error(
            "**Your file has problems that need to be fixed before analysis:**\n\n"
            + "\n".join(f"- {e}" for e in result.errors)
        )
        render_expected_format()
    if result.warnings:
        with st.expander(f"⚠️ {len(result.warnings)} note(s) about your data", expanded=not result.errors):
            for warning in result.warnings:
                st.markdown(f"- {warning}")


# --- sidebar filters -------------------------------------------------------------------------

def render_filters(df: pd.DataFrame) -> dict:
    """Draw filters in the sidebar and return arguments for data.filters.filter_data."""
    st.sidebar.header("Filters")
    first, last = df["date"].min().date(), df["date"].max().date()
    picked = st.sidebar.date_input("Period", value=(first, last), min_value=first, max_value=last)
    if isinstance(picked, date):
        picked = (picked,)
    start = picked[0] if len(picked) > 0 else first
    end = picked[1] if len(picked) > 1 else start  # while the user is choosing the second date

    channels = st.sidebar.multiselect("Channels", sorted(df["channel"].unique()), placeholder="All channels")
    campaigns = st.sidebar.multiselect("Campaigns", sorted(df["campaign"].unique()), placeholder="All campaigns")
    return {"start_date": start, "end_date": end, "channels": channels, "campaigns": campaigns}


# --- overview tab ------------------------------------------------------------------------------

def render_kpi_cards(df: pd.DataFrame) -> None:
    kpis = integration.calculate_kpis(df)
    for row in KPI_CARDS:
        for column, metric in zip(st.columns(len(row)), row):
            with column, st.container(border=True):
                st.metric(
                    metric_label(metric),
                    format_metric(metric, kpis.get(metric), compact=True),
                    help=METRIC_HELP.get(metric, f"Exact value: {format_metric(metric, kpis.get(metric))}"),
                )
    if integration.ANALYTICS_IS_STUB:
        st.caption(f"{STUB_LABEL}: KPI formulas (CTR, CPC, conversion rate, CPA, ROAS) will come from `analytics/kpi.py`. "
                   "Totals above are simple sums of the filtered rows.")


def render_charts(df: pd.DataFrame) -> None:
    st.subheader("Spend and revenue over time")
    freq = st.radio("Granularity", list(FREQUENCIES), index=1, horizontal=True, key="freq_overview")
    st.plotly_chart(integration.spend_revenue_over_time(df, freq=FREQUENCIES[freq]), width="stretch")

    left, right = st.columns(2)
    with left:
        st.subheader("Compare groups")
        metric = st.selectbox("Metric", CHART_METRICS, format_func=metric_label, key="bar_metric")
        group = st.radio("Group by", list(GROUPS), horizontal=True, key="bar_group")
        st.plotly_chart(integration.kpi_by_group_bar(df, metric, GROUPS[group]), width="stretch")
    with right:
        st.subheader("KPI trend")
        trend_metric = st.selectbox("Metric", CHART_METRICS, format_func=metric_label, key="trend_metric")
        split = st.radio("Split by", ["None", *GROUPS], horizontal=True, key="trend_group")
        st.plotly_chart(
            integration.kpi_trend_line(df, trend_metric, freq="W", group_by=GROUPS.get(split)),
            width="stretch",
        )


def render_kpi_table(df: pd.DataFrame) -> None:
    st.subheader("KPIs by channel")
    table = integration.kpis_by(df, "channel")
    if table.empty:
        st.caption(f"{STUB_LABEL}: the table will come from `analytics/kpi.py` (kpis_by)."
                   if integration.ANALYTICS_IS_STUB else "No data for the selected filters.")
        return
    shown = table.copy()
    for column in shown.columns:
        if column in METRIC_LABELS:
            shown[column] = shown[column].map(lambda v, c=column: format_metric(c, v))
    st.dataframe(shown.rename(columns=metric_label), hide_index=True, width="stretch")


# --- recommendations tab -------------------------------------------------------------------------

def render_recommendations(df: pd.DataFrame) -> None:
    st.subheader("Recommendations")
    st.caption("Rule-based recommendations calculated from your data. They describe observed patterns, not proven causes.")
    if integration.ANALYTICS_IS_STUB:
        st.info(f"**{STUB_LABEL}.** Recommendations will come from `analytics/recommendations.py` after it is merged.")
        return
    items = integration.generate_recommendations(df)
    if not items:
        st.success("No problems found for the selected data.")
        return
    for item in items:
        with st.container(border=True):
            icon = SEVERITY_ICONS.get(item.get("severity"), "•")
            st.markdown(f"#### {icon} {item.get('title', '')}")
            st.markdown(item.get("message", ""))
            if item.get("evidence"):
                with st.expander("Numbers behind this recommendation"):
                    st.json(item["evidence"])


# --- data tab ------------------------------------------------------------------------------------

def render_data_preview(df: pd.DataFrame, source_name: str) -> None:
    info = describe_dataset(df)
    cols = st.columns(4)
    cols[0].metric("Rows", f"{info['rows']:,}")
    days = (df["date"].max() - df["date"].min()).days + 1
    cols[1].metric("Days", days, help=f"{info['start_date']} → {info['end_date']}")
    cols[2].metric("Channels", len(info["channels"]))
    cols[3].metric("Campaigns", len(info["campaigns"]))
    st.caption(
        f"Source: {source_name}. Period: {info['start_date']} → {info['end_date']}. "
        "Rows below are filtered by the sidebar filters."
    )
    st.dataframe(
        df, hide_index=True, width="stretch", height=420,
        column_config={"date": st.column_config.DateColumn("date", format="YYYY-MM-DD")},
    )
    st.download_button(
        "⬇️ Download filtered data (CSV)",
        df.to_csv(index=False, date_format="%Y-%m-%d").encode("utf-8"),
        file_name="statmind_filtered_data.csv",
        mime="text/csv",
    )


# --- AI assistant tab ----------------------------------------------------------------------------

STATUS_STYLE = {"clarification": st.info, "refusal": st.warning, "error": st.error}


def render_agent_response(response, df: pd.DataFrame) -> None:
    show = STATUS_STYLE.get(response.status)
    if show:
        show(response.answer)
    else:
        st.markdown(response.answer)

    for chart in response.charts or []:
        draw = integration.CHART_FUNCTIONS.get(chart.get("type"))
        if draw is None:
            st.caption(f"The assistant asked for an unknown chart type: {chart.get('type')}")
            continue
        try:
            st.plotly_chart(draw(df, **chart.get("args", {})), width="stretch")
        except (TypeError, ValueError) as error:
            st.caption(f"This chart could not be drawn: {error}")

    if response.tool_calls:
        with st.expander(f"🔧 Tools used ({len(response.tool_calls)}) — where the numbers come from"):
            for call in response.tool_calls:
                st.markdown(f"**{call.get('name')}**")
                st.json({"args": call.get("args"), "result": call.get("result")}, expanded=False)


def ask_assistant(question: str, df: pd.DataFrame, history: list[dict]):
    """Call the agent; it should never raise, but the UI protects itself anyway."""
    try:
        return integration.ask_agent(question, df, history=history)
    except Exception:  # noqa: BLE001 — the user must see a message, not a traceback
        return integration.AgentResponse(
            answer="Sorry, something went wrong while answering. Please try again or rephrase the question.",
            status="error",
        )


def render_assistant(df: pd.DataFrame) -> None:
    st.subheader("🤖 AI Marketing Assistant")
    st.caption(
        "Ask about your filtered data in English or Russian. The assistant uses approved Python tools for every number; "
        "if the data cannot answer, it says so instead of guessing."
    )
    messages = st.session_state.setdefault("messages", [])

    st.markdown("**Try an example:**")
    example_columns = st.columns(2)  # 2 x 2 grid, so long questions are not cut off
    for index, example in enumerate(EXAMPLE_QUESTIONS):
        if example_columns[index % 2].button(example, width="stretch", key=f"example_{index}"):
            st.session_state["pending_question"] = example

    # Messages go into this container, so they always appear above the input box.
    chat = st.container()
    with chat:
        for message in messages:
            with st.chat_message(message["role"]):
                if message["role"] == "assistant" and message.get("response") is not None:
                    render_agent_response(message["response"], df)
                else:
                    st.markdown(message["content"])

    question = st.chat_input("Ask a question about your campaigns…")
    question = question or st.session_state.pop("pending_question", None)
    if not question:
        return

    history = [{"role": m["role"], "content": m["content"]} for m in messages]
    messages.append({"role": "user", "content": question})
    with chat:
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("Analysing your data…"):
                response = ask_assistant(question, df, history)
            render_agent_response(response, df)
    messages.append({"role": "assistant", "content": response.answer, "response": response})
