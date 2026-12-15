"""Campaign checks based on the current selection, with supporting figures."""

from __future__ import annotations

from math import isclose

import pandas as pd

from .kpi import calculate_kpis, kpis_by

HIGH_CPA_FACTOR = 1.25
LOW_ROAS_FACTOR = 0.75
AD_SPEND_COVERAGE = 1.0
_PRIORITY = {"high": 0, "medium": 1, "low": 2}


def _below(value: float, limit: float) -> bool:
    """Ignore tiny floating-point errors at an exact threshold (e.g. 1.65 / 1.10)."""
    return value < limit and not isclose(value, limit, rel_tol=1e-12)


def generate_recommendations(df: pd.DataFrame) -> list[dict]:
    """Flag observations for review, using pooled KPIs of campaigns with positive spend."""
    campaigns = kpis_by(df, "campaign")
    paid = campaigns.loc[campaigns["ad_spend"] > 0]
    if paid.empty:
        return []

    # Use pooled spend, conversions and revenue rather than averaging campaign ratios.
    benchmark = calculate_kpis(paid)
    cpa_limit = benchmark["cpa"] * HIGH_CPA_FACTOR if benchmark["cpa"] is not None else None
    roas_limit = benchmark["roas"] * LOW_ROAS_FACTOR

    items = []
    for row in paid.itertuples(index=False):
        facts = {
            "campaign": row.campaign,
            "ad_spend": row.ad_spend,
            "conversions": row.conversions,
            "revenue": row.revenue,
        }
        if row.conversions == 0:
            items.append({
                "severity": "high",
                "title": f"{row.campaign} — spend without conversions",
                "message": (
                    f"Spend was {row.ad_spend:,.2f} with no recorded conversions. "
                    "Check tracking and the conversion window before assessing CPA."
                ),
                "evidence": facts,
            })
        elif cpa_limit is not None and _below(cpa_limit, row.cpa):
            items.append({
                "severity": "medium",
                "title": f"{row.campaign} — high CPA",
                "message": (
                    f"CPA was {row.cpa:,.2f} versus {benchmark['cpa']:,.2f} across paid campaigns. "
                    "Compare cost per click and conversion rate by channel."
                ),
                "evidence": {
                    **facts, "cpa": row.cpa, "benchmark_cpa": benchmark["cpa"],
                    "cpa_limit": cpa_limit,
                },
            })

        # Show the stronger ROAS warning only once when both conditions apply.
        below_spend = _below(row.roas, AD_SPEND_COVERAGE)
        if below_spend or _below(row.roas, roas_limit):
            if below_spend:
                title = "revenue below ad spend"
                message = (
                    f"Attributed revenue was {row.revenue:,.2f} on spend of {row.ad_spend:,.2f}. "
                    "Check revenue attribution and campaign goals before changing the budget."
                )
            else:
                title = "low ROAS"
                message = (
                    f"ROAS was {row.roas:.2f}x versus {benchmark['roas']:.2f}x across paid campaigns. "
                    "Compare channels and review order values and conversion rates."
                )
            items.append({
                "severity": "high" if below_spend else "medium",
                "title": f"{row.campaign} — {title}",
                "message": message,
                "evidence": {
                    **facts, "roas": row.roas, "benchmark_roas": benchmark["roas"],
                    "roas_limit": AD_SPEND_COVERAGE if below_spend else roas_limit,
                },
            })

    return sorted(items, key=lambda item: _PRIORITY[item["severity"]])
