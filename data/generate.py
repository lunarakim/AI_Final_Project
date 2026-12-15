"""Synthetic demo dataset for StatMind AI (CONTRACT.md section 4).

THE DATA IS SYNTHETIC. It is produced by this script with a fixed random seed and does not
describe any real company. It contains planted patterns (documented in data/DATASET.md)
so we know the correct answers when we evaluate the AI agent.

Run:  python -m data.generate     -> writes data/demo_marketing_data.csv

How one row is made (one campaign on one channel on one day):
    ad_spend    = base daily budget x time trend x random noise
    clicks      = ad_spend / cost per click (CPC)
    impressions = clicks / click-through rate (CTR)
    conversions = random binomial draw: each click converts with probability "conversion rate"
    revenue     = conversions x average order value (AOV)
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from data.schema import REQUIRED_COLUMNS

DEFAULT_SEED = 42
START_DATE = date(2026, 9, 1)
END_DATE = date(2026, 11, 30)
OUTPUT_PATH = Path(__file__).with_name("demo_marketing_data.csv")

# Channel settings: average cost per click, click-through rate, conversion-rate multiplier.
CHANNELS = {
    "Google Ads": {"cpc": 1.20, "ctr": 0.045, "cr_factor": 1.30},
    "Facebook":   {"cpc": 0.90, "ctr": 0.018, "cr_factor": 1.00},
    "Instagram":  {"cpc": 1.00, "ctr": 0.015, "cr_factor": 0.90},
    "TikTok":     {"cpc": 0.55, "ctr": 0.012, "cr_factor": 0.45},
    "Email":      {"cpc": 0.40, "ctr": 0.110, "cr_factor": 1.00},
}

# Campaign settings: base conversion rate and average order value (same currency as ad_spend).
CAMPAIGNS = {
    "Autumn Sale":     {"cr": 0.035, "aov": 80.0},
    "Retargeting":     {"cr": 0.070, "aov": 75.0},
    "Brand Awareness": {"cr": 0.008, "aov": 60.0},
    "New Collection":  {"cr": 0.025, "aov": 90.0},
    "Black Friday":    {"cr": 0.060, "aov": 70.0},
    "Newsletter":      {"cr": 0.050, "aov": 55.0},
}

# Which campaign runs on which channel: (campaign, channel, base daily budget, first day, last day).
PLACEMENTS = [
    ("Autumn Sale", "Google Ads", 300.0, START_DATE, END_DATE),
    ("Autumn Sale", "Facebook", 225.0, START_DATE, END_DATE),
    ("Autumn Sale", "Instagram", 175.0, START_DATE, END_DATE),
    ("Autumn Sale", "TikTok", 100.0, START_DATE, END_DATE),
    ("Retargeting", "Google Ads", 100.0, START_DATE, END_DATE),
    ("Retargeting", "Facebook", 87.5, START_DATE, END_DATE),
    ("Retargeting", "Email", 15.0, START_DATE, END_DATE),
    ("Brand Awareness", "Facebook", 150.0, START_DATE, END_DATE),
    ("Brand Awareness", "Instagram", 150.0, START_DATE, END_DATE),
    ("Brand Awareness", "TikTok", 75.0, START_DATE, END_DATE),
    ("New Collection", "Instagram", 125.0, date(2026, 10, 1), END_DATE),
    ("New Collection", "Facebook", 125.0, date(2026, 10, 1), END_DATE),
    ("Black Friday", "Google Ads", 500.0, date(2026, 11, 20), END_DATE),
    ("Black Friday", "Facebook", 375.0, date(2026, 11, 20), END_DATE),
    ("Black Friday", "Instagram", 300.0, date(2026, 11, 20), END_DATE),
    ("Black Friday", "Email", 25.0, date(2026, 11, 20), END_DATE),
    ("Newsletter", "Email", 20.0, START_DATE, END_DATE),
]

# Planted patterns (see data/DATASET.md).
TIKTOK_SPEND_GROWTH = 1.5                 # TikTok budget grows linearly to 2.5x by the end
TIKTOK_CR_DECLINE = 0.55                  # ... while its conversion rate falls by 55%
FACEBOOK_CR_DECLINE_START = date(2026, 10, 15)
FACEBOOK_CR_DECLINE = 0.40                # Facebook conversion rate falls by 40% over 30 days
FACEBOOK_CR_DECLINE_DAYS = 30
INSTAGRAM_DIP_WEEK = (date(2026, 11, 9), date(2026, 11, 15))  # Monday-Sunday
INSTAGRAM_DIP_CR = 0.25                   # conversion rate x0.25 in that week
INSTAGRAM_DIP_CPC = 1.30                  # clicks cost 30% more in that week
WEEKEND_SPEND = 0.85


def generate_demo_dataset(seed: int = DEFAULT_SEED) -> pd.DataFrame:
    """Return the synthetic dataset in the validated schema (same seed -> identical data)."""
    rng = np.random.default_rng(seed)
    days = pd.date_range(START_DATE, END_DATE, freq="D")
    total_days = len(days) - 1
    rows = []

    for day in days:
        progress = (day - days[0]).days / total_days        # 0.0 on the first day, 1.0 on the last
        is_weekend = day.dayofweek >= 5
        in_dip_week = INSTAGRAM_DIP_WEEK[0] <= day.date() <= INSTAGRAM_DIP_WEEK[1]

        for campaign, channel, budget, first_day, last_day in PLACEMENTS:
            if not first_day <= day.date() <= last_day:
                continue
            ch, cp = CHANNELS[channel], CAMPAIGNS[campaign]

            spend = budget * (WEEKEND_SPEND if is_weekend else 1.0)
            cpc = ch["cpc"]
            conversion_rate = cp["cr"] * ch["cr_factor"]

            if channel == "TikTok":
                spend *= 1 + TIKTOK_SPEND_GROWTH * progress
                conversion_rate *= 1 - TIKTOK_CR_DECLINE * progress
            if channel == "Facebook":
                days_after = (day.date() - FACEBOOK_CR_DECLINE_START).days
                share = min(max(days_after / FACEBOOK_CR_DECLINE_DAYS, 0.0), 1.0)
                conversion_rate *= 1 - FACEBOOK_CR_DECLINE * share
            if channel == "Instagram" and in_dip_week:
                conversion_rate *= INSTAGRAM_DIP_CR
                cpc *= INSTAGRAM_DIP_CPC

            spend = round(spend * rng.lognormal(0, 0.12), 2)
            clicks = int(spend / (cpc * rng.lognormal(0, 0.08)))
            impressions = int(clicks / (ch["ctr"] * rng.lognormal(0, 0.10)))
            conversions = int(rng.binomial(clicks, min(conversion_rate, 1.0)))
            revenue = round(conversions * cp["aov"] * rng.lognormal(0, 0.10), 2)

            rows.append((day, campaign, channel, impressions, clicks, spend, conversions, revenue))

    df = pd.DataFrame(rows, columns=["date", "campaign", "channel", "impressions", "clicks",
                                     "ad_spend", "conversions", "revenue"])
    df = df[REQUIRED_COLUMNS]
    df["date"] = df["date"].astype("datetime64[ns]")
    for col in ["impressions", "clicks", "conversions"]:
        df[col] = df[col].astype("int64")
    for col in ["ad_spend", "revenue"]:
        df[col] = df[col].astype("float64")
    return df.sort_values(["date", "channel", "campaign"], kind="stable").reset_index(drop=True)


def main() -> None:
    df = generate_demo_dataset()
    df.to_csv(OUTPUT_PATH, index=False, date_format="%Y-%m-%d")
    print(f"SYNTHETIC demo dataset written to {OUTPUT_PATH} ({len(df)} rows, seed={DEFAULT_SEED}).")


if __name__ == "__main__":
    main()
