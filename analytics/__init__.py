"""Analytics engine: KPIs, comparisons, trends, recommendations and charts.

Owner: Rustamova Radmila. Interface: CONTRACT.md section 5.

Integration examples for the synthetic demo. Run from the repository root with
`python -m doctest analytics/__init__.py`. In the app, use the validated and
filtered DataFrame already selected in the UI.

>>> import pandas as pd
>>> df = pd.read_csv("data/demo_marketing_data.csv", parse_dates=["date"])

Dashboard (Lunara). The chart functions return Plotly figures for st.plotly_chart.

>>> from analytics.kpi import calculate_kpis, kpis_by
>>> from analytics.charts import spend_revenue_over_time, kpi_by_group_bar, kpi_trend_line
>>> totals = calculate_kpis(df)
>>> f"{totals['ctr']:.2%}"
'1.75%'
>>> by_channel = kpis_by(df, "channel")
>>> overview = spend_revenue_over_time(df, freq="M")
>>> bars = kpi_by_group_bar(df, "roas", group_by="campaign")
>>> lines = kpi_trend_line(df, "conversion_rate", freq="W", group_by="channel")
>>> len(overview.data), len(bars.data[0].y), len(lines.data)
(2, 6, 5)

Agent tools (Tomiris). Keep tool results numeric until formatting the answer.

>>> from analytics.compare import rank_by_metric, compare_periods
>>> from analytics.trends import kpi_trend, roas_change_contribution
>>> from analytics.recommendations import generate_recommendations
>>> a, b = ("2026-11-02", "2026-11-08"), ("2026-11-09", "2026-11-15")
>>> rank_by_metric(df, "channel", "roas", top_n=1).iloc[0]["channel"]
'Email'
>>> change = compare_periods(df, a, b)
>>> trend = kpi_trend(df, "revenue", "M")
>>> parts = roas_change_contribution(df, a, b, "channel")
>>> parts.iloc[0]["channel"]
'Instagram'
>>> advice = generate_recommendations(df)
>>> len(advice)
3
"""
