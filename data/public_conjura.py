"""Convert the public Conjura MMM dataset into the StatMind AI schema (independent test on real data).

Source (CC BY 4.0, attribution required):
    Anderson, Anthony (2024). Multi-Region Marketing Mix Modelling (MMM) Dataset for Several eCommerce Brands.
    figshare. Dataset. https://doi.org/10.6084/m9.figshare.25314841.v3

The original file has one row per shop ("timeseries") and day. Ad spend, clicks and impressions are given per
ad channel (Google, Meta, TikTok), but purchases and revenue only for the whole shop: the data have no
attribution of sales to channels. So the conversion makes ONE row per day:

- channel      = "All paid channels" (spend, clicks, impressions summed over Google, Meta and TikTok;
                 empty cells mean the channel was not used that day and count as 0)
- campaign     = "Whole shop"
- conversions  = all_purchases (all web orders, including orders that did not come from ads)
- revenue      = all_purchases_original_price - all_purchases_gross_discount (net merchandise value)

Consequences, stated in data/public/README.md: ROAS here is a blended "revenue / all ad spend" ratio and
is higher than a channel-attributed ROAS; conversion rate is orders / paid clicks and is overstated;
per-channel ROAS or CPA cannot be calculated from this dataset.

Run:
    python -m data.public_conjura <path to conjura_mmm_data.csv>
The original 36.7 MB file is not stored in the repository; download it from the DOI above.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from data.schema import REQUIRED_COLUMNS

PLATFORMS = ("google_", "meta_", "tiktok_")
CHANNEL = "All paid channels"
CAMPAIGN = "Whole shop"
OUTPUT_DIR = Path(__file__).resolve().parent / "public"

# Two shops chosen for the test: whole-shop series ("All Territories"), one currency, Google + Meta,
# long daily history. Ids are the anonymous ids from the original file.
SHOPS = {
    "conjura_shop_a_beauty_gbp.csv": "79d11f29f8848fc8589385ace51d7a98",
    "conjura_shop_b_apparel_usd.csv": "cab85a013b0f48c01acf562fb8107ee7",
}


def _paid(df: pd.DataFrame, suffix: str) -> list[str]:
    """Paid-channel columns with this suffix, e.g. google_shopping_clicks (not organic/direct clicks)."""
    return [c for c in df.columns if c.startswith(PLATFORMS) and c.endswith(suffix)]


def convert_timeseries(raw: pd.DataFrame, timeseries_id: str) -> pd.DataFrame:
    """One shop's rows from the original file -> StatMind AI schema (one row per day)."""
    raw = raw.rename(columns=str.lower)
    rows = raw[raw["mmm_timeseries_id"] == timeseries_id]
    if rows.empty:
        raise ValueError(f"No rows for timeseries id {timeseries_id}.")
    if rows["currency_code"].nunique() != 1:
        raise ValueError("This timeseries mixes currencies; choose another one.")

    out = pd.DataFrame({
        "date": pd.to_datetime(rows["date_day"]).dt.strftime("%Y-%m-%d"),
        "campaign": CAMPAIGN,
        "channel": CHANNEL,
        "impressions": rows[_paid(rows, "_impressions")].fillna(0).sum(axis=1).round().astype("int64"),
        "clicks": rows[_paid(rows, "_clicks")].fillna(0).sum(axis=1).round().astype("int64"),
        "ad_spend": rows[_paid(rows, "_spend")].fillna(0).sum(axis=1).round(2),
        "conversions": rows["all_purchases"].fillna(0).round().astype("int64"),
        "revenue": (rows["all_purchases_original_price"].fillna(0)
                    - rows["all_purchases_gross_discount"].fillna(0)).round(2),
    })
    return out[REQUIRED_COLUMNS].sort_values("date").reset_index(drop=True)


def main(argv: list[str]) -> None:
    if len(argv) != 1:
        print("Usage: python -m data.public_conjura <path to conjura_mmm_data.csv>")
        raise SystemExit(2)
    raw = pd.read_csv(argv[0], low_memory=False)
    OUTPUT_DIR.mkdir(exist_ok=True)
    for name, timeseries_id in SHOPS.items():
        shop = convert_timeseries(raw, timeseries_id)
        shop.to_csv(OUTPUT_DIR / name, index=False)
        print(f"{name}: {len(shop)} rows, {shop['date'].min()} -> {shop['date'].max()}")


if __name__ == "__main__":
    main(sys.argv[1:])
