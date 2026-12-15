"""Offline scoring of visible answers. Dates and tool arguments are not KPI claims."""

from __future__ import annotations

import math
import re
from statistics import mean

from agent.agent import _display
from data.schema import ALL_METRICS

_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_NUMBER = re.compile(r"(?<![\w.])[+\-−]?\d+(?:[.,]\d+)?(?:\s*(?:%|pp\b|п\.п\.))?")
_FIELDS = set(ALL_METRICS) | {"rows", "contribution", "spend_share", "rank",
                              "benchmark_cpa", "benchmark_roas", "cpa_limit", "roas_limit"}
_LABELS = {}
for _base in _FIELDS:
    for _suffix in ("", "_a", "_b", "_change", "_change_pct"):
        _key = _base + _suffix
        for _label in (_key, _key.replace("_", " "), *(
            _display(_key, 0, en).split(" — ")[0] for en in (True, False)
        )):
            _LABELS.setdefault(_label.casefold(), _key)


def _normal(text: str) -> str:
    return re.sub(r"[\W_]+", " ", text.casefold()).strip()


def _claims(answer: str) -> list[dict]:
    """Keep unlabelled numbers for review, never silently count them as correct."""
    claims = []
    for line in answer.splitlines():
        clean = _DATE.sub("", line)
        pos = 0
        for match in _NUMBER.finditer(clean):
            label = clean[pos:match.start()].strip(" *:—=\t").casefold()
            keys = [k for k in _LABELS if label == k or label.endswith((" " + k, "·" + k))]
            key = _LABELS[max(keys, key=len)] if keys else None
            token = match.group().replace(",", ".").replace("−", "-")
            scale = 100 if token.endswith(("%", "pp", "п.п.")) else 1
            if key and key.endswith("_change") and token.endswith("%") and not key.startswith(
                    ("ctr_", "conversion_rate_", "spend_share_")):
                key += "_pct"
            value = float(token.removesuffix("п.п.").removesuffix("pp").removesuffix("%")) / scale
            if math.isfinite(value):
                claims.append({"key": key, "value": value, "scale": scale, "line": line})
            pos = match.end()
    return claims


def _matches(name: str, claim: dict) -> bool:
    """Match the metric and optional group qualifiers in a reference key."""
    key = claim["key"]
    if not key:
        return False
    name = _normal(name)
    if name == _normal(key):
        return True
    for metric in (_normal(key), _normal(_display(key, 0, True).split(" — ")[0])):
        if name.startswith(metric + " ") or name.endswith(" " + metric):
            group = name.removeprefix(metric).removesuffix(metric).strip()
            return bool(group) and f" {group} " in f" {_normal(claim['line'])} "
    return False


def _evidence(trace: list[dict]):
    """Read only successful results, excluding prompts, filters and failed requests."""
    for call in trace:
        result = call["result"]
        if not result["ok"]:
            continue
        data = result["result"]
        for row in data if isinstance(data, list) else [data]:
            yield {**row, **row.get("totals", {}), **row.get("evidence", {})}


def _supported(claim: dict, rows: list[dict]) -> bool:
    key = claim["key"]
    for row in rows:
        value = row.get(key)
        if type(value) not in (int, float):
            continue
        if any(str(row[k]).casefold() not in claim["line"].casefold()
               for k in ("channel", "campaign", "period", "week", "month", "date") if row.get(k)):
            continue
        # The UI rounds to two decimals after converting fractions to percentages.
        if abs(value - claim["value"]) <= 0.005 / claim["scale"] + 1e-12:
            return True
    return False


def _ordered(expected: list[str], actual: list[str]) -> bool:
    """Allow extra diagnostic calls, but require each expected call in order."""
    remaining = iter(actual)
    return all(name in remaining for name in expected)


def score_response(response: dict, reference: dict, *, baseline: bool = False) -> dict:
    """Score a single case without passing reference answers to either model."""
    if not response or not reference:
        raise ValueError("Нужны ответ и эталон.")
    status = response["status"]
    if status not in {"ok", "clarification", "refusal", "error"}:
        raise ValueError("Неизвестный статус ответа.")
    expected = reference["expected_status"]
    tools = reference["expected_tools"]
    trace = response["tool_calls"]
    used = [call["name"] for call in trace if call["result"]["ok"]]
    claims = _claims(response["answer"]) if status != "error" else []
    rows = list(_evidence(trace))
    matched = {}
    available = list(claims) if status == expected == "ok" else []
    for name, target in reference["expected_values"].items():
        # Relative tolerance 1%; absolute floor for zero and near-zero values.
        tolerance = max(0.01 * abs(target), 1e-6)
        hit = next((c for c in available if _matches(name, c)
                    and abs(c["value"] - target) <= tolerance), None)
        matched[name] = hit is not None
        if hit:
            available.remove(hit)
    for claim in claims:
        # Use the same evidence for the comparison. Only the agent also has a trace.
        candidates = [v for k, v in reference["expected_values"].items() if _matches(k, claim)]
        claim["reference_match"] = (
            any(abs(v - claim["value"]) <= 0.005 / claim["scale"] + 1e-12 for v in candidates)
            if candidates else None
        )
        claim["supported"] = None if baseline else _supported(claim, rows)
    return {
        "tool_selection": None if baseline or not tools else _ordered(tools, used),
        "numerical": matched, "claims": claims,
        "clarification_refusal": (status == expected and not claims
                                  if expected in {"clarification", "refusal"} else None),
        "status_correct": status == expected,
    }


def summarize(scores: list[dict], ratings: list[dict]) -> dict:
    """Report denominators and missing reviews separately from actual scores."""
    def rate(values):
        checked = [v for v in values if v is not None]
        return {"correct": sum(checked), "total": len(checked),
                "fraction": sum(checked) / len(checked) if checked else None}

    claims = [c for s in scores for c in s["claims"]]
    pairs = []
    for row in ratings:
        pair = [row["reviewer_1"], row["reviewer_2"]]
        if any(v is not None and (type(v) is not int or not 1 <= v <= 5) for v in pair):
            raise ValueError("Оценка эксперта должна быть целым числом от 1 до 5.")
        if None not in pair:
            pairs.append(mean(pair))
    return {
        "automatic": {
            "tool_selection": rate(s["tool_selection"] for s in scores),
            "numerical_accuracy": rate(v for s in scores for v in s["numerical"].values()),
            "faithfulness": rate(c["supported"] for c in claims),
            "reference_faithfulness": rate(c["reference_match"] for c in claims),
            "claims_pending_review": sum(c["reference_match"] is None for c in claims),
            "clarification_refusal": rate(s["clarification_refusal"] for s in scores),
            "status_accuracy": rate(s["status_correct"] for s in scores),
        },
        "manual": {"reviewed_twice": len(pairs), "total": len(scores),
                   "explanation_quality": mean(pairs) if pairs and len(pairs) == len(scores) else None},
    }
