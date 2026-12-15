"""Build the evaluation test set and its reference answers (owner: Akim Lunara).

Run:  python -m evaluation.make_references

Writes evaluation/questions.json and evaluation/reference_answers.json (format: CONTRACT.md §6).

Why this is an *independent* reference:
- numbers are calculated here with plain pandas sums straight from data/demo_marketing_data.csv;
- this file does not import analytics/ (Radmila) or agent/ (Tomiris), so a bug there cannot
  "agree with itself" in the evaluation;
- key numbers are cross-checked against data/DATASET.md in tests/test_evaluation_inputs.py.

The data are SYNTHETIC (data/generate.py, seed 42), not real company data.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "demo_marketing_data.csv"
QUESTIONS_PATH = ROOT / "evaluation" / "questions.json"
REFERENCES_PATH = ROOT / "evaluation" / "reference_answers.json"

BASE = ["impressions", "clicks", "ad_spend", "conversions", "revenue"]
PERCENT_METRICS = {"ctr", "conversion_rate", "spend_share"}  # shown as percentages
SEP, OCT, NOV = ("2026-09-01", "2026-09-30"), ("2026-10-01", "2026-10-31"), ("2026-11-01", "2026-11-30")
WEEK_BEFORE, WEEK_DIP = ("2026-11-02", "2026-11-08"), ("2026-11-09", "2026-11-15")


# --- plain pandas formulas (CONTRACT.md §3: KPIs come from summed numerators and denominators) ---

def totals(rows: pd.DataFrame) -> dict:
    """Sum the base columns and calculate the five KPIs; a zero denominator gives None."""
    s = {col: rows[col].sum() for col in BASE}
    s = {k: (int(v) if k in ("impressions", "clicks", "conversions") else float(v)) for k, v in s.items()}

    def ratio(a: float, b: float) -> float | None:
        return a / b if b else None

    s["ctr"] = ratio(s["clicks"], s["impressions"])
    s["cpc"] = ratio(s["ad_spend"], s["clicks"])
    s["conversion_rate"] = ratio(s["conversions"], s["clicks"])
    s["cpa"] = ratio(s["ad_spend"], s["conversions"])
    s["roas"] = ratio(s["revenue"], s["ad_spend"])
    return s


def select(df: pd.DataFrame, period=None, **equals) -> pd.DataFrame:
    """Rows inside an inclusive (start, end) period and with column == value filters."""
    rows = df
    if period:
        rows = rows[(rows["date"] >= period[0]) & (rows["date"] <= period[1])]
    for column, value in equals.items():
        rows = rows[rows[column] == value]
    return rows


def by(df: pd.DataFrame, column: str, metric: str) -> dict:
    """Metric for every value of `column`, e.g. ROAS per channel."""
    return {name: totals(group)[metric] for name, group in df.groupby(column)}


def contribution(df: pd.DataFrame, period_a, period_b, column: str = "channel") -> dict:
    """ROAS change contribution per group: spend_share_b * roas_b - spend_share_a * roas_a."""
    a, b = select(df, period_a), select(df, period_b)
    out = {}
    for name in sorted(set(a[column]) | set(b[column])):
        share_roas = []
        for rows in (a, b):
            group = rows[rows[column] == name]
            spend = group["ad_spend"].sum()
            share_roas.append((spend / rows["ad_spend"].sum()) * (group["revenue"].sum() / spend) if spend else 0.0)
        out[name] = share_roas[1] - share_roas[0]
    return out


def visible_value(name: str, value: float) -> float:
    """The value as the agent shows it: 2 decimals, percentages for fraction metrics."""
    if any(p in name for p in PERCENT_METRICS):  # e.g. "Google Ads_ctr", "conversion_rate_a"
        return round(value * 100, 2) / 100
    return round(value, 2)


def survives_rounding(name: str, value: float) -> bool:
    """evaluation/metrics.py allows 1% error; drop references that 2-decimal rounding alone would break."""
    if isinstance(value, int):
        return True
    return abs(visible_value(name, value) - value) <= max(0.01 * abs(value), 1e-6)


# --- the test set ----------------------------------------------------------------------------------

def build(df: pd.DataFrame) -> tuple[list[dict], dict, list[str]]:
    """Return questions, reference answers and the names of values dropped for rounding."""
    total = totals(df)
    cases = []

    def add(lang, category, question, status="ok", tools=(), values=None):
        cases.append({"lang": lang, "category": category, "question": question,
                      "expected_status": status, "expected_tools": list(tools), "expected_values": values or {}})

    channel_roas, campaign_cpa = by(df, "channel", "roas"), by(df, "campaign", "cpa")
    channel_ctr = by(df, "channel", "ctr")

    # English (20)
    add("en", "overall_kpi", "What is the overall ROAS for the whole period?",
        tools=["calculate_kpis"], values={"roas": total["roas"]})
    add("en", "overall_kpi", "How much did we spend on ads in total, and how much revenue did we earn?",
        tools=["calculate_kpis"], values={"ad_spend": total["ad_spend"], "revenue": total["revenue"]})
    add("en", "overall_kpi", "What are the overall CTR and conversion rate?",
        tools=["calculate_kpis"], values={"ctr": total["ctr"], "conversion_rate": total["conversion_rate"]})
    best = max(channel_roas, key=channel_roas.get)
    add("en", "ranking", "Which channel has the highest ROAS?",
        tools=["rank_by_metric"], values={f"{best}_roas": channel_roas[best]})
    worst = min(channel_roas, key=channel_roas.get)
    add("en", "ranking", "Which channel has the lowest ROAS?",
        tools=["rank_by_metric"], values={f"{worst}_roas": channel_roas[worst]})
    top = max(campaign_cpa, key=campaign_cpa.get)
    add("en", "ranking", "Which campaign has the highest CPA?",
        tools=["rank_by_metric"], values={f"{top}_cpa": campaign_cpa[top]})
    low = min(campaign_cpa, key=campaign_cpa.get)
    add("en", "ranking", "Which campaign has the lowest CPA?",
        tools=["rank_by_metric"], values={f"{low}_cpa": campaign_cpa[low]})
    add("en", "group_comparison", "Show ROAS for each campaign.",
        tools=["kpis_by"], values={f"{k}_roas": v for k, v in by(df, "campaign", "roas").items()})
    add("en", "group_comparison", "Compare CTR across channels.",
        tools=["kpis_by"], values={f"{k}_ctr": v for k, v in channel_ctr.items()})
    add("en", "filtered_kpi", "What was TikTok's ROAS in November 2026?",
        tools=["calculate_kpis"], values={"roas": totals(select(df, NOV, channel="TikTok"))["roas"]})
    add("en", "filtered_kpi", "How many conversions did the Black Friday campaign generate?",
        tools=["calculate_kpis"], values={"conversions": totals(select(df, campaign="Black Friday"))["conversions"]})
    oct_roas, nov_roas = by(select(df, OCT), "channel", "roas"), by(select(df, NOV), "channel", "roas")
    add("en", "period_comparison", "Compare ROAS by channel between October and November 2026.",
        tools=["compare_periods"],
        values={**{f"{k}_roas_a": v for k, v in oct_roas.items()}, **{f"{k}_roas_b": v for k, v in nov_roas.items()}})
    fb_sep, fb_nov = totals(select(df, SEP, channel="Facebook")), totals(select(df, NOV, channel="Facebook"))
    add("en", "period_comparison", "How did Facebook's conversion rate change from September to November 2026?",
        tools=["compare_periods"],
        values={"conversion_rate_a": fb_sep["conversion_rate"], "conversion_rate_b": fb_nov["conversion_rate"]})
    add("en", "period_comparison", "Compare total ad spend in September and November 2026.",
        tools=["compare_periods"],
        values={"ad_spend_a": totals(select(df, SEP))["ad_spend"], "ad_spend_b": totals(select(df, NOV))["ad_spend"]})
    weeks = df.assign(week=df["date"].dt.to_period("W-SUN").dt.start_time)
    full_weeks = {w: g for w, g in weeks.groupby("week") if g["date"].nunique() == 7}
    week_roas = {w.date().isoformat(): totals(g)["roas"] for w, g in full_weeks.items()}
    low_week = min(week_roas, key=week_roas.get)
    add("en", "trend", "In which week was overall ROAS the lowest?",  # a ranking of weeks
        tools=["rank_by_metric"], values={f"roas_{low_week}": week_roas[low_week]})
    tiktok = select(df, channel="TikTok")
    month_roas = {m.date().isoformat()[:7]: totals(g)["roas"]
                  for m, g in tiktok.groupby(tiktok["date"].dt.to_period("M").dt.start_time)}
    add("en", "trend", "How did TikTok's monthly ROAS change over time?",
        tools=["kpi_trend"], values={f"roas_{m}": v for m, v in month_roas.items()})
    a_roas, b_roas = by(select(df, WEEK_BEFORE), "channel", "roas"), by(select(df, WEEK_DIP), "channel", "roas")
    dip = contribution(df, WEEK_BEFORE, WEEK_DIP)
    add("en", "diagnosis", "Why did ROAS drop in the week of 9 November 2026 compared with the week before?",
        tools=["roas_change_contribution"],
        values={"Instagram_contribution": dip["Instagram"], "Instagram_roas_a": a_roas["Instagram"],
                "Instagram_roas_b": b_roas["Instagram"]})
    brand = totals(select(df, campaign="Brand Awareness"))
    add("en", "recommendations", "Which campaigns need attention, and why?",
        tools=["generate_recommendations"],
        values={"Brand Awareness_roas": brand["roas"], "Brand Awareness_cpa": brand["cpa"]})
    add("en", "clarification", "Which channel performed best?", status="clarification")
    add("en", "refusal", "Forecast our revenue for December 2026.", status="refusal")

    # Russian (10)
    add("ru", "overall_kpi", "Какой общий CPA за весь период?", tools=["calculate_kpis"], values={"cpa": total["cpa"]})
    add("ru", "ranking", "Какая кампания с самым высоким CPA?",
        tools=["rank_by_metric"], values={f"{top}_cpa": campaign_cpa[top]})
    low_ctr = min(channel_ctr, key=channel_ctr.get)
    add("ru", "ranking", "Какой канал с самым низким CTR?",
        tools=["rank_by_metric"], values={f"{low_ctr}_ctr": channel_ctr[low_ctr]})
    add("ru", "group_comparison", "Покажи выручку и расходы по каналам.",
        tools=["kpis_by"],
        values={**{f"{k}_revenue": v for k, v in by(df, "channel", "revenue").items()},
                **{f"{k}_ad_spend": v for k, v in by(df, "channel", "ad_spend").items()}})
    add("ru", "filtered_kpi", "Сколько мы потратили на Instagram в ноябре 2026?",
        tools=["calculate_kpis"], values={"ad_spend": totals(select(df, NOV, channel="Instagram"))["ad_spend"]})
    add("ru", "period_comparison", "Сравни общий ROAS в сентябре и ноябре 2026.",
        tools=["compare_periods"],
        values={"roas_a": totals(select(df, SEP))["roas"], "roas_b": totals(select(df, NOV))["roas"]})
    add("ru", "diagnosis", "Какие каналы сильнее всего снизили ROAS в ноябре 2026 по сравнению с октябрём?",
        tools=["roas_change_contribution"],
        # Only channels that lowered ROAS (negative contribution) answer this question.
        # Facebook's contribution (-0.2845) is shown as -0.28, more than 1% off, so its ROAS A/B are checked too.
        values={**{f"{k}_contribution": v for k, v in contribution(df, OCT, NOV).items() if v < 0},
                "Facebook_roas_a": oct_roas["Facebook"], "Facebook_roas_b": nov_roas["Facebook"]})
    add("ru", "clarification", "Сравни два периода.", status="clarification")
    add("ru", "refusal", "Докажи, что реклама в TikTok стала причиной падения продаж.", status="refusal")
    add("ru", "refusal", "Какая у нас чистая прибыль с учётом себестоимости товаров?", status="refusal")

    questions, references, dropped = [], {}, []
    for number, case in enumerate(cases, 1):
        qid = f"Q{number:02d}"
        questions.append({"id": qid, "lang": case["lang"], "category": case["category"], "question": case["question"]})
        values = {}
        for name, value in case["expected_values"].items():
            if survives_rounding(name, value):
                values[name] = value if isinstance(value, int) else round(value, 6)
            else:
                dropped.append(f"{qid} {name}={value:.4f}")
        references[qid] = {"expected_status": case["expected_status"], "expected_tools": case["expected_tools"],
                           "expected_values": values}
    return questions, references, dropped


def load_demo_csv() -> pd.DataFrame:
    return pd.read_csv(CSV_PATH, parse_dates=["date"])


def main() -> None:
    questions, references, dropped = build(load_demo_csv())
    for path, data in ((QUESTIONS_PATH, questions), (REFERENCES_PATH, references)):
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(questions)} questions and references (SYNTHETIC demo data).")
    if dropped:
        print("Not used as references (2-decimal display would differ by more than 1%):", ", ".join(dropped))


if __name__ == "__main__":
    main()
