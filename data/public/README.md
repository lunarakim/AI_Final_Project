# Public dataset: independent test on real e-commerce data

These files are **derived from real, anonymised data** — not synthetic and not created by this project.

## Source and licence

Anderson, Anthony (2024). *Multi-Region Marketing Mix Modelling (MMM) Dataset for Several eCommerce Brands.*
figshare. Dataset. https://doi.org/10.6084/m9.figshare.25314841.v3 — licence **CC BY 4.0**.

The original file (`conjura_mmm_data.csv`, 36.7 MB, 132,759 rows, 93 anonymised shops, 2019–2024) is **not**
stored in this repository. Download it from the DOI above (MD5 `84fc8f323644b2a5fc21d0cd1a4af985`).

## What was changed

`data/public_conjura.py` converts two shops into the StatMind AI schema
(`python -m data.public_conjura <path to conjura_mmm_data.csv>`):

| File | Shop (anonymous id) | Currency | Days |
|---|---|---|---|
| `conjura_shop_a_beauty_gbp.csv` | Beauty & Fitness, `79d11f29…` | GBP | 1,711 (2019-09-27 – 2024-06-02) |
| `conjura_shop_b_apparel_usd.csv` | Apparel, `cab85a01…` | USD | 1,033 (2020-09-01 – 2023-06-30) |

One row per day:

- `channel` = "All paid channels": spend, clicks and impressions summed over Google, Meta and TikTok
  (an empty cell in the original means the channel was not used that day and counts as 0).
- `campaign` = "Whole shop".
- `conversions` = all web orders; `revenue` = merchandise value before discount − discount.

## Limitations — read before using the numbers

- The original data have **no attribution of sales to channels**. Per-channel ROAS or CPA cannot be
  calculated, so the files contain one combined channel.
- Orders and revenue include sales that did not come from ads (organic, email, direct). ROAS here is a
  **blended** "revenue / all ad spend" ratio (often called MER), much higher than a channel-attributed ROAS;
  conversion rate = orders / paid clicks is overstated.

## Test results (15 Dec 2026)

- **Shop A** passes validation. KPIs match a plain-pandas calculation (ROAS 31.4173, CPA 6.4246).
  The real Gemini agent (`gemini-3.1-flash-lite`) answered 5 of 5 numeric questions correctly
  (overall ROAS, April vs May 2024 ROAS, October vs November 2023 revenue, CPA in 2023, best month of 2023);
  for "ROAS of Facebook ads" it refused; for "which channel has the highest ROAS" it named the only
  channel without explaining that the data have no channel breakdown.
- **Shop B** is rejected by the validator ("conversions are greater than clicks" in 12 rows). The rows are
  the first days of September 2020, when ads were almost off, and **16–17 December 2020**, where the original
  data record 426,403 and 330,833 orders in one day (the median day has 258), so these two days hold 72% of
  all the shop's orders — an anomaly in the source data. The file is kept as a real example of data the validator should stop.
