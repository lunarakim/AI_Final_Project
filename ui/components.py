"""Streamlit building blocks of the StatMind AI interface.

Each function draws one part of the page. app.py decides the order.
Analytics and agent functions come only from ui/integration.py (Radmila's analytics/ and Tomiris's agent/).
All texts come from ui/i18n.py, so the page works in English and Russian.
"""

from __future__ import annotations

import math
from datetime import date

import pandas as pd
import streamlit as st

from data.filters import filter_data
from data.schema import OPTIONAL_COLUMN_DEFAULTS, REQUIRED_COLUMNS
from data.summary import describe_dataset
from data.validator import ValidationResult, suggest_column_mapping
from ui import integration, periods, style
from ui.formatting import METRIC_LABELS, format_metric, metric_help, metric_label
from ui.i18n import CHANNEL_EXAMPLE, EXAMPLES, LANGUAGES, lang, t

KPI_CARDS = [["ad_spend", "revenue", "roas", "conversions"], ["ctr", "cpc", "conversion_rate", "cpa"]]
CHART_METRICS = ["roas", "ad_spend", "revenue", "conversions", "ctr", "cpc", "conversion_rate", "cpa"]
COMPARE_CARDS = ["revenue", "ad_spend", "roas", "cpa", "conversion_rate"]
FREQUENCIES = ["D", "W", "M"]
GROUPS = ["channel", "campaign"]
# Which direction is good: CPA and CPC should go down; spend is neither good nor bad.
DELTA_COLORS = {"cpa": "inverse", "cpc": "inverse", "ad_spend": "off"}
SEVERITY_ICONS = {"high": "🔴", "medium": "🟠", "low": "🟢"}


def _missing(value) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value))


def choice(widget, label: str, options: list, name: str, default=None, **kwargs):
    """A selectbox/radio whose choice survives a language switch.

    Translated option names make Streamlit treat the widget as new, so each language gets its own
    widget key ("freq_overview", "freq_overview_ru") and the chosen value is kept in "_choice_<name>".
    """
    key = name if lang() == "en" else f"{name}_{lang()}"
    store = f"_choice_{name}"
    if key not in st.session_state:
        saved = st.session_state.get(store, default)
        st.session_state[key] = saved if saved in options else options[0]
    format_func = kwargs.pop("format_func", str)
    names = {option: format_func(option) for option in options}  # fixed for this run and language
    value = widget(label, options, key=key, format_func=names.__getitem__, **kwargs)
    st.session_state[store] = value
    return value


def _current_choice(name: str, default=None):
    """The value a choice() widget will have in this run, before the widget is drawn."""
    key = name if lang() == "en" else f"{name}_{lang()}"
    return st.session_state.get(key, st.session_state.get(f"_choice_{name}", default))


def format_change_pct(value) -> str | None:
    """Relative change (a fraction) for the arrow under a KPI: 0.052 -> "+5.2%". None if unknown."""
    if _missing(value):
        return None
    return f"{value * 100:+.1f}%"


# --- header, language and notices -----------------------------------------------------------

def render_language() -> None:
    """Language switch at the top of the sidebar; stores "en" or "ru" in st.session_state["lang"]."""
    st.sidebar.selectbox(t("language"), list(LANGUAGES), format_func=LANGUAGES.get, key="lang")


def render_header() -> None:
    style.apply_theme()
    with st.container(key="hero"):  # styled as a pink banner in ui/style.py
        st.html(f'<p class="hero-script">{t("hero_script")}</p>')
        st.title("📊 StatMind AI")
        st.markdown(t("hero_text"))
        chips = "".join(f"<span>{chip.replace('&', '&amp;')}</span>" for chip in t("chips").split("|"))
        st.html(f'<div class="hero-chips">{chips}</div>')


def render_footer() -> None:
    st.html(
        f'<div class="statmind-footer"><div class="script">{t("footer_script")}</div>'
        "<small>Akim Lunara · Rustamova Radmila · Doshchanova Tomiris — CSS4007 Artificial Intelligence, "
        "Narxoz University</small><div class=\"wordmark\">STATMIND</div></div>"
    )


def _chart(fig) -> None:
    """Show an analytics chart in the pink theme."""
    st.plotly_chart(style.style_figure(fig), width="stretch")


def render_welcome() -> None:
    st.info(t("welcome"))
    render_expected_format()


def render_expected_format() -> None:
    with st.expander(t("format_title")):
        st.markdown(t("format_text", columns=", ".join(f"`{c}`" for c in REQUIRED_COLUMNS)))
        example = pd.DataFrame([
            ["2026-09-01", "Autumn Sale", "Google Ads", 6500, 290, 310.50, 17, 1360.00],
            ["2026-09-01", "Autumn Sale", "Facebook", 12100, 211, 192.45, 4, 293.83],
        ], columns=REQUIRED_COLUMNS)
        st.dataframe(example, hide_index=True, width="stretch")


def render_demo_notice() -> None:
    st.info(t("demo_notice"))


def render_no_rows() -> None:
    st.warning(t("no_rows"))


# --- data problems -------------------------------------------------------------------------

def render_load_error(source_name: str, message: str) -> None:
    st.error(t("load_error", message=message))
    render_expected_format()


NOT_IN_FILE = ""   # option value for "this field is not in my file"


def mapping_changes(chosen: dict[str, str | None], suggestion: dict[str, str | None]) -> dict | None:
    """The user's column choice if it differs from the automatic one, else None (nothing to re-check)."""
    return None if chosen == suggestion else chosen


def render_column_mapping(columns: list[str], file_key: str) -> dict[str, str | None] | None:
    """The "Match columns" panel: one dropdown per field, pre-filled with the recognised file column.

    Opens by itself when a required number or date column was not recognised. Returns the user's
    choice ({our column: file column or None}) only if it differs from the automatic matching.
    """
    suggestion = suggest_column_mapping(columns)
    needed = [col for col in REQUIRED_COLUMNS if col not in OPTIONAL_COLUMN_DEFAULTS]
    unknown = [col for col in needed if suggestion[col] is None]
    # What the user has chosen so far, read before the dropdowns are drawn, so the title is up to date.
    current = {col: _current_choice(f"map_{file_key}_{col}", suggestion[col] or NOT_IN_FILE) or None
               for col in REQUIRED_COLUMNS}
    still_unknown = [col for col in needed if current[col] is None]
    if still_unknown:
        title = t("map_title_missing", count=len(still_unknown))
    else:
        title = t("map_title_user") if current != suggestion else t("map_title_ok")
    chosen: dict[str, str | None] = {}
    with st.expander(title, expanded=bool(unknown)):
        st.caption(t("map_help"))
        options = [NOT_IN_FILE] + list(columns)
        for row_start in range(0, len(REQUIRED_COLUMNS), 4):
            fields = REQUIRED_COLUMNS[row_start:row_start + 4]
            for column, field_name in zip(st.columns(4), fields):
                with column:
                    value = choice(
                        st.selectbox, t(f"field_{field_name}"), options, f"map_{file_key}_{field_name}",
                        default=suggestion[field_name] or NOT_IN_FILE,
                        format_func=lambda option: t("map_none") if option == NOT_IN_FILE else option,
                    )
                chosen[field_name] = value or None
    return mapping_changes(chosen, suggestion)


def render_validation(result: ValidationResult) -> None:
    if result.errors:
        st.error(t("validation_errors") + "\n\n" + "\n".join(f"- {e}" for e in result.errors))
        render_expected_format()
    if result.warnings:
        with st.expander(t("validation_notes", count=len(result.warnings)), expanded=not result.errors):
            for warning in result.warnings:
                st.markdown(f"- {warning}")


# --- sidebar filters -------------------------------------------------------------------------

def render_filters(df: pd.DataFrame) -> dict:
    """Draw filters in the sidebar and return arguments for data.filters.filter_data."""
    st.sidebar.header(t("filters"))
    first, last = df["date"].min().date(), df["date"].max().date()
    preset = choice(st.sidebar.selectbox, t("period_preset"), periods.PRESETS, "period_preset",
                    format_func=lambda p: t(f"preset_{p}"))
    chosen = periods.preset_range(preset, first, last)
    if chosen is None:  # custom dates
        picked = st.sidebar.date_input(t("dates"), value=(first, last), min_value=first, max_value=last,
                                       key="custom_dates")
        chosen = periods.as_range(picked, (first, last))
    else:
        st.sidebar.caption(f"{chosen[0]} → {chosen[1]}")

    channels = st.sidebar.multiselect(t("channels"), sorted(df["channel"].unique()), placeholder=t("all_channels"),
                                      key="channels")
    campaigns = st.sidebar.multiselect(t("campaigns"), sorted(df["campaign"].unique()),
                                       placeholder=t("all_campaigns"), key="campaigns")
    return {"start_date": chosen[0], "end_date": chosen[1], "channels": channels, "campaigns": campaigns}


# --- overview tab ------------------------------------------------------------------------------

def kpi_changes(scope: pd.DataFrame, start: date, end: date) -> tuple[dict, tuple[date, date] | None]:
    """Relative change of every KPI versus the previous period of the same length.

    `scope` has the channel/campaign filters but all dates. Returns ({metric: fraction}, previous period),
    or ({}, None) when the data do not cover the previous period. The numbers come from
    analytics.compare.compare_periods (Radmila); the UI only chooses the dates.
    """
    if scope.empty:
        return {}, None
    previous = periods.previous_period(start, end, scope["date"].min().date())
    if previous is None:
        return {}, None
    table = integration.compare_periods(scope, previous, (start, end))
    if table.empty:
        return {}, None
    row = table.iloc[0]
    return {metric: row.get(f"{metric}_change_pct") for metric in METRIC_LABELS}, previous


def render_kpi_cards(df: pd.DataFrame, scope: pd.DataFrame | None = None, period: tuple | None = None) -> None:
    kpis = integration.calculate_kpis(df)
    changes, previous = kpi_changes(scope, *period) if scope is not None and period else ({}, None)
    for row in KPI_CARDS:
        for column, metric in zip(st.columns(len(row)), row):
            with column, st.container(border=True, key=f"kpi_{metric}"):
                st.metric(
                    metric_label(metric),
                    format_metric(metric, kpis.get(metric), compact=True),
                    delta=format_change_pct(changes.get(metric)),
                    delta_color=DELTA_COLORS.get(metric, "normal"),
                    help=metric_help(metric) or t("exact_value", value=format_metric(metric, kpis.get(metric))),
                )
    if previous:
        days = (previous[1] - previous[0]).days + 1
        st.caption(t("delta_caption", days=days, start=previous[0], end=previous[1]))
    elif scope is not None:
        st.caption(t("delta_none"))


def render_charts(df: pd.DataFrame) -> None:
    st.subheader(t("chart_spend"))
    freq = choice(st.radio, t("granularity"), FREQUENCIES, "freq_overview", default="W", horizontal=True,
                  format_func=lambda f: t(f"freq_{f}"))
    _chart(integration.spend_revenue_over_time(df, freq=freq))

    left, right = st.columns(2)
    with left:
        st.subheader(t("compare_groups"))
        metric = choice(st.selectbox, t("metric"), CHART_METRICS, "bar_metric", format_func=metric_label)
        group = choice(st.radio, t("group_by"), GROUPS, "bar_group", horizontal=True,
                       format_func=lambda g: t(f"group_{g}"))
        _chart(integration.kpi_by_group_bar(df, metric, group))
    with right:
        st.subheader(t("kpi_trend"))
        trend_metric = choice(st.selectbox, t("metric"), CHART_METRICS, "trend_metric", format_func=metric_label)
        split = choice(st.radio, t("split_by"), ["none", *GROUPS], "trend_group", horizontal=True,
                       format_func=lambda g: t(f"group_{g}"))
        _chart(integration.kpi_trend_line(df, trend_metric, freq="W", group_by=None if split == "none" else split))


def _formatted(table: pd.DataFrame) -> pd.DataFrame:
    shown = table.copy()
    for column in shown.columns:
        if column in METRIC_LABELS:
            shown[column] = shown[column].map(lambda v, c=column: format_metric(c, v))
    return shown.rename(columns=metric_label)


def render_kpi_table(df: pd.DataFrame) -> None:
    st.subheader(t("kpi_table"))
    table = integration.kpis_by(df, "channel")
    if table.empty:
        st.caption(t("no_data"))
        return
    st.dataframe(_formatted(table), hide_index=True, width="stretch")


# --- compare tab -------------------------------------------------------------------------------

def render_comparison(scope: pd.DataFrame) -> None:
    """Two periods side by side: headline KPIs, change by group and what moved total ROAS."""
    st.subheader(t("cmp_title"))
    st.caption(t("cmp_caption"))
    first, last = scope["date"].min().date(), scope["date"].max().date()
    default_a, default_b = periods.default_comparison(first, last)

    col_a, col_b = st.columns(2)
    period_a = periods.as_range(col_a.date_input(t("period_a"), value=default_a, min_value=first,
                                                 max_value=last, key="cmp_a"), default_a)
    period_b = periods.as_range(col_b.date_input(t("period_b"), value=default_b, min_value=first,
                                                 max_value=last, key="cmp_b"), default_b)
    group = choice(st.radio, t("cmp_group"), GROUPS, "cmp_group", horizontal=True,
                   format_func=lambda g: t(f"group_{g}"))

    for name, (start, end) in (("A", period_a), ("B", period_b)):
        if filter_data(scope, start_date=start, end_date=end).empty:
            st.warning(t("cmp_empty", name=name))
            return
    try:
        total = integration.compare_periods(scope, period_a, period_b).iloc[0]
        by_group = integration.compare_periods(scope, period_a, period_b, group_by=group)
        drivers = integration.roas_change_contribution(scope, period_a, period_b, group_by=group)
    except ValueError as error:
        st.warning(t("cmp_invalid", error=error))
        return

    for column, metric in zip(st.columns(len(COMPARE_CARDS)), COMPARE_CARDS):
        with column, st.container(border=True, key=f"kpi_cmp_{metric}"):
            st.metric(
                metric_label(metric),
                format_metric(metric, total[f"{metric}_b"], compact=True),
                delta=format_change_pct(total[f"{metric}_change_pct"]),
                delta_color=DELTA_COLORS.get(metric, "normal"),
                help=t("cmp_card_help", a=format_metric(metric, total[f"{metric}_a"]),
                       b=format_metric(metric, total[f"{metric}_b"])),
            )

    st.subheader(t("cmp_by_group", group=t(f"group_{group}").lower()))
    metric = choice(st.selectbox, t("cmp_metric"), CHART_METRICS, "cmp_metric", format_func=metric_label)
    table = by_group[[group, f"{metric}_a", f"{metric}_b", f"{metric}_change", f"{metric}_change_pct"]]
    table = table.sort_values(f"{metric}_change", na_position="last")
    shown = pd.DataFrame({
        t(f"group_{group}"): table[group],
        t("col_a"): table[f"{metric}_a"].map(lambda v: format_metric(metric, v)),
        t("col_b"): table[f"{metric}_b"].map(lambda v: format_metric(metric, v)),
        t("col_change"): table[f"{metric}_change"].map(lambda v: format_metric(metric, v)),
        t("col_change_pct"): table[f"{metric}_change_pct"].map(lambda v: format_change_pct(v) or "—"),
    })
    st.dataframe(shown, hide_index=True, width="stretch")

    st.subheader(t("drivers_title"))
    st.caption(t("drivers_caption", total=format_metric("roas", total["roas_change"])))
    drivers = drivers.sort_values("contribution")
    st.bar_chart(drivers, x=group, y="contribution", horizontal=True, color=style.ROSE, height=260,
                 sort="contribution", x_label="", y_label=t("col_contribution"))
    st.dataframe(pd.DataFrame({
        t(f"group_{group}"): drivers[group],
        t("col_roas_a"): drivers["roas_a"].map(lambda v: format_metric("roas", v)),
        t("col_roas_b"): drivers["roas_b"].map(lambda v: format_metric("roas", v)),
        t("col_share_a"): drivers["spend_share_a"].map(lambda v: format_metric("ctr", v)),
        t("col_share_b"): drivers["spend_share_b"].map(lambda v: format_metric("ctr", v)),
        t("col_contribution"): drivers["contribution"].map(lambda v: "—" if _missing(v) else f"{v:+.2f}"),
    }), hide_index=True, width="stretch")


# --- recommendations tab -------------------------------------------------------------------------

def render_recommendations(df: pd.DataFrame) -> None:
    st.subheader(t("tab_recommendations").split(" ", 1)[1])
    st.caption(t("rec_caption"))
    items = integration.generate_recommendations(df)
    if not items:
        st.success(t("rec_none"))
        return
    for number, item in enumerate(items):
        with st.container(border=True, key=f"rec_{number}"):
            icon = SEVERITY_ICONS.get(item.get("severity"), "•")
            st.markdown(f"#### {icon} {item.get('title', '')}")
            st.markdown(item.get("message", ""))
            if item.get("evidence"):
                with st.expander(t("rec_numbers")):
                    st.json(item["evidence"])


# --- data tab ------------------------------------------------------------------------------------

def render_data_preview(df: pd.DataFrame, source_name: str) -> None:
    info = describe_dataset(df)
    cols = st.columns(4)
    cols[0].metric(t("rows"), f"{info['rows']:,}")
    days = (df["date"].max() - df["date"].min()).days + 1
    cols[1].metric(t("days"), days, help=f"{info['start_date']} → {info['end_date']}")
    cols[2].metric(t("channels"), len(info["channels"]))
    cols[3].metric(t("campaigns"), len(info["campaigns"]))
    st.caption(t("source_line", source=source_name, start=info["start_date"], end=info["end_date"]))
    st.dataframe(
        df, hide_index=True, width="stretch", height=420,
        column_config={"date": st.column_config.DateColumn("date", format="YYYY-MM-DD")},
    )
    st.download_button(
        t("download_data"),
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
            st.caption(t("unknown_chart", name=chart.get("type")))
            continue
        try:
            _chart(draw(df, **chart.get("args", {})))
        except (TypeError, ValueError) as error:
            st.caption(t("chart_failed", error=error))

    if response.tool_calls:
        with st.expander(t("tools_used", count=len(response.tool_calls))):
            for call in response.tool_calls:
                st.markdown(f"**{call.get('name')}**")
                st.json({"args": call.get("args"), "result": call.get("result")}, expanded=False)


def ask_assistant(question: str, df: pd.DataFrame, history: list[dict]):
    """Call the agent; it should never raise, but the UI protects itself anyway."""
    try:
        return integration.ask_agent(question, df, history=history)
    except Exception:  # noqa: BLE001 — the user must see a message, not a traceback
        return integration.AgentResponse(answer=t("chat_error"), status="error")


def example_questions(df: pd.DataFrame) -> list[str]:
    """Example questions in the interface language; one is about the channel if only one is selected."""
    examples = list(EXAMPLES[lang()])
    channels = df["channel"].unique()
    if len(channels) == 1:
        examples[0] = CHANNEL_EXAMPLE[lang()].format(channel=channels[0])
    return examples


def conversation_markdown(messages: list[dict]) -> str:
    """The chat as a Markdown document for the download button."""
    lines = ["# StatMind AI — chat", ""]
    for message in messages:
        who = t("chat_you") if message["role"] == "user" else t("chat_assistant")
        lines += [f"**{who}:** {message['content']}", ""]
        response = message.get("response")
        if response is not None and response.tool_calls:
            names = ", ".join(str(call.get("name")) for call in response.tool_calls)
            lines += [f"_{t('chat_tools_line', tools=names)}_", ""]
    return "\n".join(lines)


def _clear_chat() -> None:
    st.session_state["messages"] = []


def _render_chat_toolbar(place, messages: list[dict]) -> None:
    if not messages:
        return
    left, right = place.columns(2)
    left.button(t("chat_clear"), on_click=_clear_chat, width="stretch", key="chat_clear")
    right.download_button(t("chat_download"), conversation_markdown(messages).encode("utf-8"),
                          file_name="statmind_chat.md", mime="text/markdown", width="stretch",
                          key="chat_download")


def render_assistant(df: pd.DataFrame) -> None:
    st.subheader(t("assistant_title"))
    st.caption(t("assistant_caption"))
    messages = st.session_state.setdefault("messages", [])

    st.markdown(t("try_example"))
    example_columns = st.columns(2)  # 2 x 2 grid, so long questions are not cut off
    for index, example in enumerate(example_questions(df)):
        if example_columns[index % 2].button(example, width="stretch", key=f"example_{index}"):
            st.session_state["pending_question"] = example

    toolbar = st.container()  # filled at the end, so the download includes the newest answer
    # Messages go into this container, so they always appear above the input box.
    chat = st.container()
    with chat:
        for message in messages:
            with st.chat_message(message["role"]):
                if message["role"] == "assistant" and message.get("response") is not None:
                    render_agent_response(message["response"], df)
                else:
                    st.markdown(message["content"])

    question = st.chat_input(t("chat_placeholder"))
    question = question or st.session_state.pop("pending_question", None)
    if question:
        history = [{"role": m["role"], "content": m["content"]} for m in messages]
        messages.append({"role": "user", "content": question})
        with chat:
            with st.chat_message("user"):
                st.markdown(question)
            with st.chat_message("assistant"):
                with st.spinner(t("chat_spinner")):
                    response = ask_assistant(question, df, history)
                render_agent_response(response, df)
        messages.append({"role": "assistant", "content": response.answer, "response": response})
    _render_chat_toolbar(toolbar, messages)
