"""Gemini declarations and the only entry point to approved analytics tools."""

from __future__ import annotations

from datetime import date
from importlib import import_module
import math

import numpy as np
import pandas as pd
from jsonschema import Draft202012Validator, FormatChecker

from data.filters import filter_data
from data.schema import ALL_METRICS, GROUP_BY_OPTIONS, REQUIRED_COLUMNS

_DATE = {"type": "string", "format": "date", "description": "Inclusive date, YYYY-MM-DD."}
_NAMES = {"type": "array", "items": {"type": "string", "pattern": r"\S"},
          "description": "Exact names from describe_dataset. Empty means all."}
_FILTERS = {"start_date": _DATE, "end_date": _DATE, "channels": _NAMES, "campaigns": _NAMES}
_GROUP = {"type": "string", "enum": GROUP_BY_OPTIONS}
_METRIC = {"type": "string", "enum": ALL_METRICS}
_PERIOD = {"type": "array", "items": _DATE, "minItems": 2, "maxItems": 2,
           "description": "Inclusive [start, end] in YYYY-MM-DD format."}
_PERIODS = {"period_a": _PERIOD, "period_b": _PERIOD, "group_by": _GROUP}


def _tool(name: str, description: str, fields: dict, required: tuple = ()) -> dict:
    """Share filter definitions across all declarations."""
    return {
        "name": name, "description": description,
        "parameters": {
            "type": "object", "properties": {**_FILTERS, **fields},
            "required": list(required),
        },
    }


TOOL_SCHEMAS: list[dict] = [
    _tool("describe_dataset", "Inspect date coverage, campaign and channel names and row count.", {}),
    _tool("calculate_kpis", "Get counts, spend, revenue and KPIs for the selected filters. Rates are fractions.", {}),
    _tool("kpis_by", "Compare totals and KPIs across one or more grouping fields.", {
        "group_by": {"anyOf": [_GROUP, {"type": "array", "items": _GROUP, "minItems": 1}]},
    }, ("group_by",)),
    _tool("rank_by_metric", "Rank groups by one metric, highest first by default.", {
        "group_by": _GROUP, "metric": _METRIC,
        "ascending": {"type": "boolean", "description": "True for lowest first, e.g. lowest CPA."},
        "top_n": {"type": "integer", "minimum": 1, "description": "Omit for all groups."},
    }, ("group_by", "metric")),
    _tool("compare_periods", "Compare all metrics from A to B, optionally by group.",
          _PERIODS, ("period_a", "period_b")),
    _tool("kpi_trend", "Get a daily, weekly (default), or monthly metric series.", {
        "metric": _METRIC, "freq": {"type": "string", "enum": ["D", "W", "M"]},
        "group_by": _GROUP,
    }, ("metric",)),
    _tool("roas_change_contribution", "Break down ROAS change from A to B by group (default channel).",
          _PERIODS, ("period_a", "period_b")),
    _tool("generate_recommendations", "Get rule-based recommendations and supporting evidence.", {}),
]

# Resolve only fixed module paths, and only when the requested tool is needed.
_MODULES = {
    "describe_dataset": "data.summary",
    "calculate_kpis": "analytics.kpi",
    "kpis_by": "analytics.kpi",
    "rank_by_metric": "analytics.compare",
    "compare_periods": "analytics.compare",
    "kpi_trend": "analytics.trends",
    "roas_change_contribution": "analytics.trends",
    "generate_recommendations": "analytics.recommendations",
}
_VALIDATORS = {
    tool["name"]: Draft202012Validator(
        {**tool["parameters"], "additionalProperties": False}, format_checker=FormatChecker()
    ) for tool in TOOL_SCHEMAS
}


def _argument_error(name: str, args: dict) -> str | None:
    """Validate JSON types first, then constraints spanning several values."""
    if not isinstance(args, dict) or not all(isinstance(k, str) for k in args):
        return "Передайте параметры инструмента в виде объекта JSON."
    error = next(_VALIDATORS[name].iter_errors(args), None)
    if error:
        if error.validator == "required":
            missing = [key for key in error.validator_value if key not in args]
            return "Добавьте обязательные параметры: " + ", ".join(missing)
        if error.path:
            field = error.path[0]
            hints = {
                "metric": "Выберите показатель из списка: " + ", ".join(ALL_METRICS),
                "group_by": "Выберите поле группировки: " + ", ".join(GROUP_BY_OPTIONS),
                "top_n": "Укажите положительное целое число.",
                "ascending": "Укажите true для сортировки по возрастанию или false по убыванию.",
                "freq": "Выберите D (день), W (неделя) или M (месяц).",
                "channels": "Передайте список названий каналов.",
                "campaigns": "Передайте список названий кампаний.",
                "period_a": "Укажите две даты в формате ГГГГ-ММ-ДД.",
                "period_b": "Укажите две даты в формате ГГГГ-ММ-ДД.",
            }
            hint = hints.get(field, "Укажите дату в формате ГГГГ-ММ-ДД.")
            return f"Проверьте параметр {field}. {hint}"
        return "Уберите параметры, которых нет в описании инструмента."
    groups = args.get("group_by")
    if isinstance(groups, list) and len(groups) != len(set(groups)):
        return "Укажите каждое поле группировки только один раз."
    if "top_n" in args and type(args["top_n"]) is not int:
        return "Укажите целое число для top_n."
    if "start_date" in args and "end_date" in args and args["start_date"] > args["end_date"]:
        return "Дата начала фильтра должна быть не позже даты окончания."
    for key in ("period_a", "period_b"):
        if key in args and args[key][0] > args[key][1]:
            return f"В {key} укажите сначала дату начала, затем дату окончания."
    return None


def _json_value(value):
    """Preserve numbers and convert missing values and day labels to JSON."""
    if isinstance(value, pd.DataFrame):
        value = value.to_dict(orient="records")
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def dispatch_tool(name: str, args: dict, df: pd.DataFrame) -> dict:
    """Validate a tool request, filter the current selection and call one function."""
    failure = {"ok": False, "tool": name if isinstance(name, str) else ""}
    if not isinstance(name, str) or name not in _MODULES:
        return {**failure, "error": "Выберите инструмент из доступного списка."}
    problem = _argument_error(name, args)
    if problem:
        return {**failure, "error": problem}
    if not isinstance(df, pd.DataFrame) or not set(REQUIRED_COLUMNS).issubset(df.columns):
        return {**failure, "error": "Загрузите проверенную таблицу с обязательными столбцами."}
    filters = {key: args[key] for key in _FILTERS if key in args}
    params = {key: val for key, val in args.items() if key not in _FILTERS}
    for key in ("period_a", "period_b"):
        if key in params:
            params[key] = tuple(params[key])
    try:
        function = getattr(import_module(_MODULES[name]), name)
    except (ImportError, AttributeError):
        return {**failure, "error": "Модуль аналитики недоступен. Проверьте установку проекта."}
    try:
        result = function(filter_data(df, **filters), **params)
        return {"ok": True, "tool": name, "result": _json_value(result)}
    except (ValueError, TypeError, KeyError, OverflowError):
        return {**failure, "error": "Не удалось выполнить расчёт. Проверьте данные и параметры."}
