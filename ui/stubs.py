"""TEMPORARY STUBS / ВРЕМЕННЫЕ ЗАГЛУШКИ (CONTRACT.md section 8).

These functions only stand in for modules that are not merged yet:
- analytics/  (Rustamova Radmila)
- agent/      (Doshchanova Tomiris)

They have the same names and signatures as in CONTRACT.md, but they do NOT calculate KPIs,
draw real charts or answer questions. The UI shows a visible "STUB" label whenever they are used.
This whole file is deleted in session L4 (integration).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd
import plotly.graph_objects as go

from data.schema import BASE_METRICS, KPI_NAMES
from data.summary import describe_dataset

STUB_LABEL = "STUB / ЗАГЛУШКА"


# --- analytics/kpi.py ---------------------------------------------------------------

def calculate_kpis(df: pd.DataFrame) -> dict:
    """STUB: returns the base totals (from data.summary) and None for every KPI."""
    result = dict(describe_dataset(df)["totals"])
    result.update({kpi: None for kpi in KPI_NAMES})
    return result


def kpis_by(df: pd.DataFrame, group_by) -> pd.DataFrame:
    """STUB: returns an empty table with the contract columns."""
    groups = [group_by] if isinstance(group_by, str) else list(group_by)
    return pd.DataFrame(columns=groups + BASE_METRICS + KPI_NAMES)


# --- analytics/recommendations.py ---------------------------------------------------

def generate_recommendations(df: pd.DataFrame) -> list[dict]:
    """STUB: no recommendations until the analytics module is merged."""
    return []


# --- analytics/charts.py --------------------------------------------------------------

def _stub_figure(name: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        text=f"{STUB_LABEL}<br>Chart '{name}' will come from analytics/charts.py",
        showarrow=False, x=0.5, y=0.5, xref="paper", yref="paper", font={"size": 14},
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    fig.update_layout(height=320, margin={"l": 10, "r": 10, "t": 10, "b": 10})
    return fig


def spend_revenue_over_time(df: pd.DataFrame, freq: str = "W") -> go.Figure:
    return _stub_figure("spend_revenue_over_time")


def kpi_by_group_bar(df: pd.DataFrame, metric: str, group_by: str = "channel") -> go.Figure:
    return _stub_figure("kpi_by_group_bar")


def kpi_trend_line(df: pd.DataFrame, metric: str, freq: str = "W", group_by: str | None = None) -> go.Figure:
    return _stub_figure("kpi_trend_line")


# --- agent/agent.py ---------------------------------------------------------------------

@dataclass
class AgentResponse:
    answer: str
    status: str
    tool_calls: list[dict] = field(default_factory=list)
    charts: list[dict] = field(default_factory=list)


def ask_agent(question: str, df: pd.DataFrame, history: list[dict] | None = None) -> AgentResponse:
    """STUB: does not call Gemini and does not answer the question."""
    return AgentResponse(
        answer=(
            f"[{STUB_LABEL}] The AI Marketing Assistant (agent/agent.py) is not connected yet, "
            "so this question was not analysed. It will be answered after the agent module is merged."
        ),
        status="error",
    )
