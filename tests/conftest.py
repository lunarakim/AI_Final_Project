"""Shared pytest fixtures for all modules (owner: Akim Lunara, see CONTRACT.md section 7).

`sample_df` is a tiny, hand-made dataset in the *validated* schema. Its totals were calculated by hand
so analytics and agent tests can check exact numbers. Do not change these rows without updating
`sample_expected` and telling the whole team.

Rows (date, campaign, channel, impressions, clicks, ad_spend, conversions, revenue):

    1  2026-01-05  Spring Sale      Google Ads  1000  50  100.0  5  400.0
    2  2026-01-05  Spring Sale      Facebook    2000  40   80.0  2  120.0
    3  2026-01-06  Brand Awareness  Instagram   3000  30   60.0  0    0.0   <- conversions = 0 -> CPA is None
    4  2026-01-06  Spring Sale      Google Ads  1000  60  120.0  6  480.0
    5  2026-01-12  Spring Sale      Google Ads  1000  40  100.0  2  200.0
    6  2026-01-12  Spring Sale      Facebook    2000  50  100.0  5  300.0
    7  2026-01-13  Brand Awareness  Instagram      0   0    0.0  0    0.0   <- all zeros
    8  2026-01-13  Retargeting      Email        500  25    0.0  5  150.0   <- ad_spend = 0 -> ROAS is None

Week starting Monday 2026-01-05: rows 1-4. Week starting Monday 2026-01-12: rows 5-8.
"""

from __future__ import annotations

import pandas as pd
import pytest

_ROWS = [
    ("2026-01-05", "Spring Sale", "Google Ads", 1000, 50, 100.0, 5, 400.0),
    ("2026-01-05", "Spring Sale", "Facebook", 2000, 40, 80.0, 2, 120.0),
    ("2026-01-06", "Brand Awareness", "Instagram", 3000, 30, 60.0, 0, 0.0),
    ("2026-01-06", "Spring Sale", "Google Ads", 1000, 60, 120.0, 6, 480.0),
    ("2026-01-12", "Spring Sale", "Google Ads", 1000, 40, 100.0, 2, 200.0),
    ("2026-01-12", "Spring Sale", "Facebook", 2000, 50, 100.0, 5, 300.0),
    ("2026-01-13", "Brand Awareness", "Instagram", 0, 0, 0.0, 0, 0.0),
    ("2026-01-13", "Retargeting", "Email", 500, 25, 0.0, 5, 150.0),
]

_COLUMNS = ["date", "campaign", "channel", "impressions", "clicks", "ad_spend", "conversions", "revenue"]


@pytest.fixture
def sample_df() -> pd.DataFrame:
    """Small validated DataFrame (a fresh copy for every test)."""
    df = pd.DataFrame(_ROWS, columns=_COLUMNS)
    df["date"] = pd.to_datetime(df["date"])
    for col in ["impressions", "clicks", "conversions"]:
        df[col] = df[col].astype("int64")
    for col in ["ad_spend", "revenue"]:
        df[col] = df[col].astype("float64")
    return df.sort_values(["date", "channel", "campaign"]).reset_index(drop=True)


@pytest.fixture
def empty_df(sample_df: pd.DataFrame) -> pd.DataFrame:
    """Validated schema with zero rows."""
    return sample_df.iloc[0:0].copy()


@pytest.fixture
def sample_expected() -> dict:
    """Hand-calculated expected values for `sample_df` (None = zero denominator)."""
    return {
        "total": {
            "impressions": 10500, "clicks": 295, "ad_spend": 560.0, "conversions": 25, "revenue": 1650.0,
            "ctr": 295 / 10500, "cpc": 560 / 295, "conversion_rate": 25 / 295, "cpa": 560 / 25, "roas": 1650 / 560,
        },
        "by_channel": {
            "Google Ads": {"impressions": 3000, "clicks": 150, "ad_spend": 320.0, "conversions": 13, "revenue": 1080.0,
                           "ctr": 0.05, "cpc": 320 / 150, "conversion_rate": 13 / 150, "cpa": 320 / 13, "roas": 3.375},
            "Facebook": {"impressions": 4000, "clicks": 90, "ad_spend": 180.0, "conversions": 7, "revenue": 420.0,
                         "ctr": 0.0225, "cpc": 2.0, "conversion_rate": 7 / 90, "cpa": 180 / 7, "roas": 420 / 180},
            "Instagram": {"impressions": 3000, "clicks": 30, "ad_spend": 60.0, "conversions": 0, "revenue": 0.0,
                          "ctr": 0.01, "cpc": 2.0, "conversion_rate": 0.0, "cpa": None, "roas": 0.0},
            "Email": {"impressions": 500, "clicks": 25, "ad_spend": 0.0, "conversions": 5, "revenue": 150.0,
                      "ctr": 0.05, "cpc": 0.0, "conversion_rate": 0.2, "cpa": 0.0, "roas": None},
        },
        "by_week": {
            "2026-01-05": {"ad_spend": 360.0, "revenue": 1000.0, "roas": 1000 / 360},
            "2026-01-12": {"ad_spend": 200.0, "revenue": 650.0, "roas": 3.25},
        },
    }
