"""Short description of a validated dataset (CONTRACT.md section 4).

Used in the UI ("what is in my file?") and by the agent tool `describe_dataset`.
The result contains only plain Python types, so it can be sent to Gemini as JSON.
"""

from __future__ import annotations

import pandas as pd


def describe_dataset(df: pd.DataFrame) -> dict:
    if df.empty:
        return {
            "rows": 0,
            "start_date": None,
            "end_date": None,
            "channels": [],
            "campaigns": [],
            "totals": {"impressions": 0, "clicks": 0, "ad_spend": 0.0, "conversions": 0, "revenue": 0.0},
        }

    return {
        "rows": int(len(df)),
        "start_date": df["date"].min().strftime("%Y-%m-%d"),
        "end_date": df["date"].max().strftime("%Y-%m-%d"),
        "channels": sorted(df["channel"].unique().tolist()),
        "campaigns": sorted(df["campaign"].unique().tolist()),
        "totals": {
            "impressions": int(df["impressions"].sum()),
            "clicks": int(df["clicks"].sum()),
            "ad_spend": round(float(df["ad_spend"].sum()), 2),
            "conversions": int(df["conversions"].sum()),
            "revenue": round(float(df["revenue"].sum()), 2),
        },
    }
