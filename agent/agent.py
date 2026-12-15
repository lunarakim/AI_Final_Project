"""Bounded Gemini planning loop and evidence-based answers for Streamlit."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

import pandas as pd
from google.genai import types

from agent.llm_client import LLMClient, LLMUnavailableError
from agent.prompts import SYSTEM_PROMPT
from agent.tools import TOOL_SCHEMAS, dispatch_tool

_MAX_ROUNDS = 5
_NAMES = {tool["name"] for tool in TOOL_SCHEMAS}
_MONTHS = {
    word: i for names in (
        "january february march april may june july august september october november december",
        "января февраля марта апреля мая июня июля августа сентября октября ноября декабря",
    ) for i, word in enumerate(names.split(), 1)
}


def _week_pair(question: str) -> dict | None:
    """Resolve a single explicit week anchor compared with the preceding week."""
    text = question.casefold()
    if not re.search(r"\b(?:(?:previous|prior|preceding) week|week before|предыдущ\w+ недел\w+)\b", text):
        return None
    anchors = re.findall(r"\b(?:\d{4}-\d\d-\d\d|\d{1,2} (?:"
                         + "|".join(_MONTHS) + r") \d{4})\b", text)
    if len(anchors) != 1:
        return None
    anchor = anchors[0]
    if not re.search(r"\b(?:week (?:of|starting|beginning)|недел\w+ (?:с|от))\s+" + re.escape(anchor), text):
        return None
    if "-" in anchor:
        day = date.fromisoformat(anchor)
    else:
        number, month, year = anchor.split()
        day = date(int(year), _MONTHS[month], int(number))
    monday = day - timedelta(days=day.weekday())
    return {name: [(monday + timedelta(days=i)).isoformat() for i in offsets]
            for name, offsets in (("period_a", (-7, -1)), ("period_b", (0, 6)))}


@dataclass
class AgentResponse:
    """Display text and the evidence used during this question."""

    answer: str
    status: str
    tool_calls: list[dict] = field(default_factory=list)
    charts: list[dict] = field(default_factory=list)


_QUESTIONS = {
    "metric": ("По какому показателю сравнить результаты — ROAS, CPA или конверсия?",
               "Which metric should I compare — ROAS, CPA or conversion rate?"),
    "period": ("Какие даты или периоды сравнить?", "Which dates or periods should I compare?"),
    "group": ("Сравнить кампании или каналы?", "Should I compare campaigns or channels?"),
    "scope": ("Уточните показатель и период анализа.", "Please specify a metric and date range."),
}
_LIMITS = {
    "causal": ("По этой таблице нельзя доказать причину. Для проверки гипотезы нужен контролируемый эксперимент.",
               "This table cannot establish causation. Test the hypothesis with a controlled experiment."),
    "forecast": ("Для прогноза нужна проверенная модель прогнозирования.",
                 "A forecast requires a validated forecasting model."),
    "scope": ("Я могу анализировать только загруженные маркетинговые данные.",
              "I can only analyse the uploaded marketing data."),
    "missing": ("Недостаточно данных. Проверьте период, фильтры и наличие нужных показателей.",
                "Insufficient data. Check the period, filters and available metrics."),
    "profit": ("Выручки и рекламных расходов недостаточно для чистой прибыли. Нужны себестоимость и остальные расходы.",
               "Net profit requires cost of goods sold and other expenses in addition to revenue and ad spend."),
}
_LABELS = {
    "ad_spend": ("расходы", "ad spend"), "revenue": ("выручка", "revenue"),
    "clicks": ("клики", "clicks"), "impressions": ("показы", "impressions"),
    "conversions": ("конверсии", "conversions"), "conversion_rate": ("конверсия", "conversion rate"),
    "rows": ("строки", "rows"), "contribution": ("вклад в изменение ROAS", "ROAS contribution"),
    "start_date": ("начало", "start"), "end_date": ("конец", "end"),
    "campaigns": ("кампании", "campaigns"), "channels": ("каналы", "channels"),
    "spend_share": ("доля расходов", "spend share"),
}


def _display(key: str, value, en: bool) -> str:
    """Render percentages only for fractions and relative changes."""
    base, suffix = key, ""
    for tail, label in (("_change_pct", ("изменение", "change")),
                        ("_change", ("разница", "difference")), ("_a", ("A", "A")), ("_b", ("B", "B"))):
        if key.endswith(tail):
            base, suffix = key[:-len(tail)], " " + label[en]
            break
    title = _LABELS.get(base, (base.upper(), base.upper()))[en] + suffix
    if isinstance(value, list):
        shown = ", ".join(value)
    elif isinstance(value, str):
        shown = value
    elif key.endswith("_change") and base in {"ctr", "conversion_rate", "spend_share"}:
        shown = f"{value * 100:.2f}" + (" pp" if en else " п.п.")
    elif key.endswith("_change_pct") or base in {"ctr", "conversion_rate", "spend_share"}:
        if key.endswith("_change_pct"):
            title = _LABELS.get(base, (base.upper(), base.upper()))[en] + (
                " relative change" if en else " относительное изменение")
        shown = f"{value:.2%}"
    elif isinstance(value, int):
        shown = str(value)
    else:
        shown = f"{value:.2f}" + ("×" if base == "roas" else "")
    return f"{title} — {shown}"


def _fact(fact: dict, call: dict, en: bool) -> tuple[str, list[str]]:
    """Resolve references against one successful result, never model-supplied text."""
    row = fact.get("row", 0)
    if type(row) is not int or row < 0:
        raise ValueError
    data = call["result"]["result"]
    record = (data if isinstance(data, list) else [data])[row]
    if record.get("rows") == 0:
        raise LookupError
    if call["name"] == "generate_recommendations":
        record = record["evidence"]
    if call["name"] == "describe_dataset":
        record = {**record, **record["totals"]}
    keys = fact["fields"]
    if not isinstance(keys, list) or not keys:
        raise ValueError
    dimensions = ("period", "date", "week", "month", "channel", "campaign")
    labels = [str(record[k]) for k in dimensions if record.get(k) is not None]
    if call["name"] == "roas_change_contribution":
        # A group's ROAS and its contribution to aggregate ROAS can move in opposite directions.
        keys = list(dict.fromkeys([*keys, "contribution", "spend_share_a", "spend_share_b"]))
        if row == 0 and record["contribution"] is not None and record["contribution"] < 0:
            labels.insert(0, "Largest negative contribution" if en else "Наибольший отрицательный вклад")
    args = call["args"]
    # Only label filters with names actually returned by the data tool.
    for key in ("channels", "campaigns"):
        if args.get(key) and record.get(key) and key not in keys:
            labels.append(", ".join(record[key]))
    if call["name"] == "rank_by_metric":
        if record.get(args["metric"]) is None:
            raise LookupError
        if args["metric"] not in keys:
            raise ValueError
        if row == 0:
            labels.insert(0, ("Minimum" if en else "Минимум") if args.get("ascending")
                          else ("Maximum" if en else "Максимум"))
    values = []
    for key in keys:
        # Gemini may explicitly select a label that we already render above.
        if key in dimensions and key in record:
            continue
        value = record[key]
        if value is None and call["name"] == "roas_change_contribution" and key in {"roas_a", "roas_b"}:
            values.append(_display(key, "N/A" if en else "нет значения", en))
            continue
        if value is None:
            raise LookupError
        if not isinstance(value, (int, float)) and key not in {"start_date", "end_date", "campaigns", "channels"}:
            raise ValueError
        values.append(_display(key, value, en))
    if not values:
        raise ValueError
    if call["name"] == "generate_recommendations":
        if record.get("conversions") == 0 and record.get("ad_spend", 0) > 0:
            values.append("Check conversion tracking before evaluating CPA." if en else
                          "Есть расходы без конверсий. Проверьте отслеживание конверсий до оценки CPA.")
        elif "cpa" in record:
            values.append("Compare click cost and conversion rate by channel." if en else
                          "Сравните стоимость клика и конверсию по каналам.")
        elif "roas" in record:
            values.append("Check revenue attribution and campaign goals." if en else
                          "Проверьте атрибуцию выручки и цели кампании.")
    return " · ".join(labels + values), keys


def _advice(keys: set[str], en: bool) -> str:
    """Explain the chosen metric without claiming a cause."""
    if "contribution" in keys:
        return ("Contribution measures the effect on overall ROAS in points. It depends on both the group's "
                "ROAS and its share of spend. Check both before changing budgets. This does not prove a cause."
                if en else "Вклад измеряется в пунктах общего ROAS. Он зависит и от ROAS группы, и от её доли "
                "расходов. Перед изменением бюджета проверьте оба показателя. Расчёт не доказывает причину.")
    if any("roas" in key for key in keys):
        return ("ROAS measures revenue per unit of ad spend. Check margins before changing budgets."
                if en else "ROAS показывает выручку на единицу расходов. Перед изменением бюджета проверьте маржу.")
    if any(key.startswith(("cpa", "conversion_rate", "cpc")) for key in keys):
        return ("Compare click costs and conversion rates to assess acquisition efficiency."
                if en else "Чтобы оценить эффективность привлечения, сравните стоимость клика и конверсию.")
    if "ctr" in keys:
        return ("CTR is the share of impressions that led to clicks. Check conversion rates too."
                if en else "CTR показывает долю показов с кликом. Сопоставьте её с конверсией.")
    return ""


def _period_header(args: dict, df: pd.DataFrame, trace: list[dict], en: bool) -> str:
    """Label A and B with observed dates inside both the filters and period bounds."""
    spans = []
    for side in ("A", "B"):
        start, end = args["period_" + side.lower()]
        filters = {k: args[k] for k in ("channels", "campaigns") if k in args}
        filters["start_date"] = max(start, args.get("start_date", start))
        filters["end_date"] = min(end, args.get("end_date", end))
        result = dispatch_tool("describe_dataset", filters, df)
        trace.append({"name": "describe_dataset", "args": filters, "result": result})
        if not result["ok"] or not result["result"]["rows"]:
            raise LookupError
        summary = result["result"]
        spans.append(f"{side} ({summary['start_date']} – {summary['end_date']})")
    return ("Observed dates: " if en else "Даты в данных за периоды ") + " · ".join(spans)


def _filtered_total(call: dict, fields: list[str], trace: list[dict], df: pd.DataFrame) -> dict:
    """Ground a filtered total in the KPI result and verify the scope has actual rows."""
    args = call["args"]
    if not args or call["name"] not in {"calculate_kpis", "describe_dataset"}:
        return call
    summary = call["result"]["result"]
    if call["name"] == "describe_dataset" and not set(fields) <= summary["totals"].keys():
        return call
    results = {c["name"]: c["result"]["result"] for c in trace
               if c["args"] == args and c["result"]["ok"]}
    for name in ("describe_dataset", "calculate_kpis"):
        if name not in results:
            response = dispatch_tool(name, args, df)
            trace.append({"name": name, "args": args, "result": response})
            if not response["ok"]:
                raise ValueError
            results[name] = response["result"]
        if name == "describe_dataset" and not results[name]["rows"]:
            raise LookupError
    coverage = results["describe_dataset"]
    # Combine for rendering only. Each tool keeps its own original result in the trace.
    row = {**results["calculate_kpis"], "channels": coverage["channels"], "campaigns": coverage["campaigns"]}
    return {"name": "calculate_kpis", "args": args, "result": {"ok": True, "result": row}}


def _finish(text: str, trace: list[dict], en: bool, df: pd.DataFrame) -> AgentResponse:
    """Only validated evidence references can produce a successful answer."""
    plan = json.loads(text.strip().removeprefix("```json").removesuffix("```"))
    status = plan["status"]
    if status == "clarification":
        return AgentResponse(_QUESTIONS.get(plan.get("reason"), _QUESTIONS["scope"])[en], status, trace)
    if status == "refusal":
        return AgentResponse(_LIMITS.get(plan.get("reason"), _LIMITS["missing"])[en], status, trace)
    if status != "ok" or not trace or not plan.get("facts"):
        raise ValueError
    lines, keys = [], set()
    previous = None
    model_calls = list(trace)
    for fact in plan["facts"]:
        index = fact["call"]
        if type(index) is not int or index < 0:
            raise ValueError
        source = _filtered_total(model_calls[index], fact["fields"], trace, df)
        line, fields = _fact(fact, source, en)
        args = source["args"]
        if "period_a" in args and args != previous:
            lines.append(_period_header(args, df, trace, en))
        previous = args
        lines.append(line)
        keys.update(fields)
    return AgentResponse(("\n\n".join(lines) + "\n\n" + _advice(keys, en)).strip(), "ok", trace)


def _run(question: str, df: pd.DataFrame, history: list[dict], trace: list[dict], en: bool) -> AgentResponse:
    """Preserve full model turns and pair each call with its own response."""
    contents = []
    for message in history:
        role = {"user": "user", "assistant": "model"}[message["role"]]
        if not isinstance(message["content"], str):
            raise ValueError
        contents.append(types.Content(role=role, parts=[types.Part(text=message["content"])]))
    contents.append(types.Content(role="user", parts=[types.Part(text=question)]))
    try:
        weeks = _week_pair(question)
    except (ValueError, OverflowError):
        return AgentResponse(_QUESTIONS["period"][en], "clarification")
    instructions = SYSTEM_PROMPT
    if weeks:
        instructions += "\nUse these inclusive calendar weeks for this comparison: " + json.dumps(weeks)
    client = LLMClient()
    for step in range(_MAX_ROUNDS + 1):
        turn = client._agent_turn(list(contents), instructions, TOOL_SCHEMAS)
        parts = turn.parts or []
        calls = [part.function_call for part in parts if part.function_call]
        if not calls:
            text = "".join(part.text or "" for part in parts if not part.thought)
            return _finish(text, trace, en, df)
        if step == _MAX_ROUNDS or len(calls) > len(_NAMES):
            return AgentResponse("Analysis limit reached. Narrow the question." if en else
                                 "Достигнут лимит анализа. Уточните вопрос.", "error", trace)
        replies = []
        for call in calls:
            if call.name not in _NAMES:
                return AgentResponse(_LIMITS["scope"][en], "refusal", trace)
            args = call.args or {}
            if weeks and call.name in {"compare_periods", "roas_change_contribution"}:
                # Preserve UI and group filters and the model's original signed turn.
                args = {**args, **weeks}
            result = dispatch_tool(call.name, args, df)
            trace.append({"name": call.name, "args": args if result["ok"] else {}, "result": result})
            payload = {**result, "call_index": len(trace) - 1}
            if result["ok"] and "period_a" in args:
                payload["applied_periods"] = {k: args[k] for k in ("period_a", "period_b")}
            replies.append(types.Part(function_response=types.FunctionResponse(
                name=call.name, id=call.id, response=payload
            )))
        contents.extend([turn, types.Content(role="user", parts=replies)])


def ask_agent(question: str, df: pd.DataFrame, history: list[dict] | None = None) -> AgentResponse:
    """Answer a question about the current UI selection without raising into Streamlit."""
    trace = []
    if not isinstance(question, str) or not question.strip():
        return AgentResponse("Введите вопрос о маркетинговых данных.", "clarification")
    en = not bool(re.search("[а-яё]", question, re.I))
    if not isinstance(df, pd.DataFrame) or df.empty:
        return AgentResponse(_LIMITS["missing"][en], "refusal")
    try:
        return _run(question, df, history or [], trace, en)
    except LLMUnavailableError as exc:
        return AgentResponse(exc.english if en else str(exc), "error", trace)
    except LookupError:
        return AgentResponse(_LIMITS["missing"][en], "refusal", trace)
    except Exception:
        # UI boundary: never show raw provider exceptions or unverified model output.
        return AgentResponse("Could not verify the answer. Rephrase the question." if en else
                             "Не удалось проверить ответ. Переформулируйте вопрос.", "error", trace)
