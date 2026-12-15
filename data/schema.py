"""Shared data schema of StatMind AI (CONTRACT.md section 3).

Every module imports column names from here instead of typing them again,
so a typo in one place cannot break the agreement between modules.
"""

from __future__ import annotations

# Columns that every marketing file must contain (after name normalisation).
REQUIRED_COLUMNS = ["date", "campaign", "channel", "impressions", "clicks", "ad_spend", "conversions", "revenue"]

TEXT_COLUMNS = ["campaign", "channel"]
INTEGER_COLUMNS = ["impressions", "clicks", "conversions"]   # counts: whole numbers >= 0
MONEY_COLUMNS = ["ad_spend", "revenue"]                       # money: decimals >= 0, one currency
NUMERIC_COLUMNS = INTEGER_COLUMNS + MONEY_COLUMNS

BASE_METRICS = ["impressions", "clicks", "ad_spend", "conversions", "revenue"]
KPI_NAMES = ["ctr", "cpc", "conversion_rate", "cpa", "roas"]
ALL_METRICS = BASE_METRICS + KPI_NAMES

GROUP_BY_OPTIONS = ["channel", "campaign", "date", "week", "month"]

# Other common names for our columns (already normalised: lowercase, "_" instead of spaces).
COLUMN_ALIASES = {
    "day": "date",
    "campaign_name": "campaign",
    "source": "channel",
    "impression": "impressions",
    "click": "clicks",
    "spend": "ad_spend",
    "cost": "ad_spend",
    "ad_cost": "ad_spend",
    "amount_spent": "ad_spend",
    "adspend": "ad_spend",
    "conversion": "conversions",
    "purchases": "conversions",
    "sales": "revenue",
    "conversion_value": "revenue",
}
