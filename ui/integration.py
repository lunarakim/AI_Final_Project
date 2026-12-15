"""One place where the UI gets the analytics and agent functions (CONTRACT.md).

- `analytics/` (Rustamova Radmila): KPIs, period comparison, ROAS contributions, recommendations and Plotly charts.
- `agent/` (Doshchanova Tomiris): the AI Marketing Assistant.

The rest of the UI imports these names only from here, so if a module is renamed,
only this file changes. The temporary stubs from session L3 were removed in session L4.
"""

from __future__ import annotations

from agent.agent import AgentResponse, ask_agent
from analytics.charts import kpi_by_group_bar, kpi_trend_line, spend_revenue_over_time
from analytics.compare import compare_periods
from analytics.kpi import calculate_kpis, kpis_by
from analytics.recommendations import generate_recommendations
from analytics.trends import roas_change_contribution

__all__ = [
    "AgentResponse", "ask_agent", "calculate_kpis", "kpis_by", "generate_recommendations",
    "compare_periods", "roas_change_contribution",
    "spend_revenue_over_time", "kpi_by_group_bar", "kpi_trend_line", "CHART_FUNCTIONS",
]

# Charts the agent is allowed to request (AgentResponse.charts[i]["type"]).
# Any other name is ignored by the UI, so the LLM cannot run arbitrary code.
CHART_FUNCTIONS = {
    "spend_revenue_over_time": spend_revenue_over_time,
    "kpi_by_group_bar": kpi_by_group_bar,
    "kpi_trend_line": kpi_trend_line,
}
