"""One place where the UI gets the analytics and agent functions.

If Radmila's `analytics` modules or Tomiris's `agent` module are not in the repository yet,
the UI falls back to `ui/stubs.py` and sets ANALYTICS_IS_STUB / AGENT_IS_STUB = True,
so the interface can show a clear "STUB" warning.

Only a *missing module* switches to stubs. If a real module exists but has a bug
(for example it imports a package that is not installed), the error is raised, not hidden.
"""

from __future__ import annotations

import importlib
from types import ModuleType

from ui import stubs


def _import_or_none(module_name: str) -> ModuleType | None:
    try:
        return importlib.import_module(module_name)
    except ModuleNotFoundError as error:
        if error.name == module_name:     # the module file itself does not exist yet
            return None
        raise                             # something inside the real module is broken


def _load_analytics():
    kpi = _import_or_none("analytics.kpi")
    recommendations = _import_or_none("analytics.recommendations")
    charts = _import_or_none("analytics.charts")
    if kpi and recommendations and charts:
        return False, kpi, recommendations, charts
    return True, stubs, stubs, stubs


def _load_agent():
    agent = _import_or_none("agent.agent")
    if agent:
        return False, agent
    return True, stubs


ANALYTICS_IS_STUB, _kpi, _recommendations, _charts = _load_analytics()
AGENT_IS_STUB, _agent = _load_agent()

calculate_kpis = _kpi.calculate_kpis
kpis_by = _kpi.kpis_by
generate_recommendations = _recommendations.generate_recommendations
spend_revenue_over_time = _charts.spend_revenue_over_time
kpi_by_group_bar = _charts.kpi_by_group_bar
kpi_trend_line = _charts.kpi_trend_line
ask_agent = _agent.ask_agent
AgentResponse = _agent.AgentResponse

# Charts the agent is allowed to request (AgentResponse.charts[i]["type"]).
CHART_FUNCTIONS = {
    "spend_revenue_over_time": spend_revenue_over_time,
    "kpi_by_group_bar": kpi_by_group_bar,
    "kpi_trend_line": kpi_trend_line,
}
