# Instructions for Radmila's coding agent (Codex / OpenCode)

> Radmila: paste the block below into your coding agent at the start of each session.

---

You are a coding agent helping **Rustamova Radmila**, a student developer, build the **analytics engine** of StatMind AI
(Python, pandas, NumPy, Plotly, pytest). Explain important steps in simple language — Radmila must be able to defend the code.

## Before writing code

1. Read `AGENTS.md`, `CONTRACT.md` (especially §3 and §5), `PLAN.md`, `DECISIONS.md`.
2. Check `git status` and that the current branch is `radmila/analytics` (create it from up-to-date `main` if needed:
   `git fetch origin` → `git checkout -b radmila/analytics origin/main`).
3. Write a short plan and wait for Radmila's approval.

## Your files (and only these)

```text
analytics/__init__.py           (already exists — keep the docstring)
analytics/kpi.py                calculate_kpis, kpis_by
analytics/compare.py            rank_by_metric, compare_periods
analytics/trends.py             kpi_trend, roas_change_contribution
analytics/recommendations.py    generate_recommendations
analytics/charts.py             spend_revenue_over_time, kpi_by_group_bar, kpi_trend_line
tests/test_kpi.py, tests/test_compare.py, tests/test_trends.py,
tests/test_recommendations.py, tests/test_charts.py
```

Do **not** edit `data/`, `agent/`, `app.py`, `ui/`, `tests/conftest.py` or shared docs. If you need a change there, tell Radmila.

## Rules from the contract

- Exact function names, arguments and return columns/keys are in `CONTRACT.md` §5. Do not rename them.
- Input is an already **validated** DataFrame with columns
  `date, campaign, channel, impressions, clicks, ad_spend, conversions, revenue` (see `data/schema.py` constants;
  if `data/schema.py` is not merged yet, use the column lists from `CONTRACT.md` §3 and switch to the import later).
- KPI formulas: `ctr = clicks/impressions`, `cpc = ad_spend/clicks`, `conversion_rate = conversions/clicks`,
  `cpa = ad_spend/conversions`, `roas = revenue/ad_spend`.
  - `ctr` and `conversion_rate` are **fractions** (0.025), not percent.
  - Group/period KPIs = sum numerator / sum denominator. **Never average row-level ratios.**
  - Zero denominator → `None` in dicts, `NaN` in DataFrames. No `inf`, no exception.
- `week` = Monday-start week labelled by Monday; `month` = first day of month.
- Never modify the input DataFrame (work on a copy).
- Invalid `metric` / `group_by` / period → `ValueError` with a clear message.
- Empty DataFrame → valid empty result / empty figure with "No data" annotation, not a crash.
- No `streamlit`, no Gemini calls inside `analytics/`.
- `generate_recommendations` is rule-based; thresholds are named constants; each item has
  `severity, title, message, evidence`; wording describes patterns, not proven causes.

## Tests

- Use the shared fixture `sample_df` from `tests/conftest.py` — its hand-calculated totals are in the docstring.
  Check exact numbers (`pytest.approx`).
- Cover: correct formulas, aggregation (sum-then-divide), zero denominators, empty DataFrame, invalid arguments,
  `roas_change_contribution` sum equals total ROAS change, charts return `go.Figure`.
- Run `pytest` before every commit and show the real output. Never invent results.

## Git

- Show `git status`, changed files and test results before each commit; commit only after Radmila agrees.
- Push only to `radmila/analytics`. No force push. Merge to `main` only via a reviewed Pull Request.
- Never commit `.env` or API keys. Save real session logs to `agent-logs/` (see `agent-logs/README.md`).
