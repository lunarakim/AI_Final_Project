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

# Other common names for our columns, already normalised by data.validator.normalize_column_name
# (lowercase, text in brackets removed, spaces and punctuation -> "_"), e.g. "Amount spent (USD)" -> "amount_spent".
# They cover typical exports of Google Ads, Meta (Facebook/Instagram) Ads, TikTok Ads and Russian-language tables.
# Only names with one clear meaning are listed; any other name is matched by the user in the app.
COLUMN_ALIASES = {
    # date
    "day": "date", "date_start": "date", "reporting_starts": "date", "report_date": "date",
    "дата": "date", "день": "date",
    # campaign
    "campaign_name": "campaign", "ad_campaign": "campaign", "campaign_title": "campaign",
    "кампания": "campaign", "название_кампании": "campaign", "рекламная_кампания": "campaign",
    # channel
    "source": "channel", "platform": "channel", "network": "channel", "ad_network": "channel",
    "канал": "channel", "источник": "channel", "площадка": "channel", "платформа": "channel",
    # impressions
    "impression": "impressions", "impr": "impressions", "imps": "impressions",
    "показы": "impressions",
    # clicks
    "click": "clicks", "link_clicks": "clicks", "clicks_all": "clicks",
    "клики": "clicks", "переходы": "clicks",
    # ad_spend
    "spend": "ad_spend", "cost": "ad_spend", "ad_cost": "ad_spend", "amount_spent": "ad_spend",
    "adspend": "ad_spend", "spent": "ad_spend", "media_cost": "ad_spend", "total_cost": "ad_spend",
    "расход": "ad_spend", "расходы": "ad_spend", "затраты": "ad_spend",
    # conversions
    "conversion": "conversions", "purchases": "conversions", "conv": "conversions", "orders": "conversions",
    "конверсии": "conversions", "заказы": "conversions", "покупки": "conversions",
    # revenue
    "sales": "revenue", "conversion_value": "revenue", "conv_value": "revenue", "purchase_value": "revenue",
    "purchases_conversion_value": "revenue", "total_conversion_value": "revenue", "income": "revenue",
    "выручка": "revenue", "доход": "revenue", "доходы": "revenue",
}

# Columns that may be missing from a file. The whole file then counts as one campaign / one channel,
# and the user is told so. Numbers are never filled in like this: a missing number column is an error.
OPTIONAL_COLUMN_DEFAULTS = {"campaign": "All campaigns", "channel": "All channels"}
