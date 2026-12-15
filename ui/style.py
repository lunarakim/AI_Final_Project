"""Visual style of the StatMind AI interface: a soft pink "cloud" theme.

Only looks are changed here — colours, fonts, rounded cards, buttons and chart colours.
The page structure stays in app.py and ui/components.py.

- `apply_theme()` adds the page CSS once per run.
- `style_figure(fig)` recolours a Plotly chart from analytics/charts.py into the same palette.
  It works on a copy of the colours the chart already has, so Radmila's chart code is not changed.
"""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

# Palette ----------------------------------------------------------------------------------------
ROSE = "#E0628F"        # main accent: buttons, active tab, spend
ROSE_DARK = "#C2456F"   # hover, headings accent
BLUSH = "#FCE4EE"       # soft card background
PETAL = "#FFF5F9"       # page background
PLUM = "#3A2330"        # text
SKY = "#7E93B5"         # cloudy blue: revenue, second series
GRID = "#F4D9E4"

# analytics/charts.py colour (by position) -> pink theme colour
CHART_COLORS = {
    "#4F46E5": ROSE,
    "#0B887D": SKY,
    "#CA631C": "#B07CC6",   # lavender
    "#2563AA": "#F29BB9",   # light pink
    "#BC4278": "#9C3E5E",   # berry
    "#76519D": "#8FB3C9",   # pale blue
}
CHART_FONT = "Montserrat, 'Segoe UI', Arial, sans-serif"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@400;500;600;700;800&family=Caveat:wght@500;700&display=swap');

:root {
  --rose: __ROSE__; --rose-dark: __ROSE_DARK__; --blush: __BLUSH__; --petal: __PETAL__;
  --plum: __PLUM__; --sky: __SKY__;
  --script: 'Caveat', 'Segoe Script', 'Brush Script MT', cursive;
  --sans: 'Montserrat', 'Segoe UI', Arial, sans-serif;
}

/* Page: a sky that turns pink towards the bottom, with soft cloud spots */
.stApp {
  background:
    radial-gradient(ellipse 55% 28% at 12% 4%, rgba(255,255,255,.85), transparent 70%),
    radial-gradient(ellipse 45% 22% at 88% 10%, rgba(255,255,255,.7), transparent 70%),
    radial-gradient(ellipse 70% 30% at 50% 100%, rgba(248,196,214,.55), transparent 70%),
    linear-gradient(180deg, #ECEEF6 0%, #F8E6EE 32%, var(--petal) 60%, #FFFFFF 100%);
  background-attachment: fixed;
  color: var(--plum);
}
html, body, .stApp, .stMarkdown, button, input, textarea { font-family: var(--sans); }
[data-testid="stHeader"] { background: rgba(255,245,249,.72); backdrop-filter: blur(10px); }
.block-container { padding-top: 2.2rem; max-width: 1280px; }

/* Headings */
h1, h2, h3 { color: var(--plum); font-weight: 800; letter-spacing: .01em; }
[data-testid="stMainBlockContainer"] h3 {
  text-transform: uppercase; font-size: 1.05rem; letter-spacing: .06em; padding-top: .6rem;
}
[data-testid="stMainBlockContainer"] h3::before {
  content: ""; display: inline-block; width: .55rem; height: .55rem; margin-right: .55rem;
  border-radius: 50%; background: var(--rose); vertical-align: middle;
}

/* Hero banner */
.st-key-hero {
  position: relative; overflow: hidden; border-radius: 28px; padding: 2.1rem 2.4rem 1.8rem;
  background:
    radial-gradient(ellipse 40% 60% at 92% 110%, rgba(255,255,255,.55), transparent 70%),
    radial-gradient(ellipse 35% 50% at 70% -20%, rgba(255,255,255,.45), transparent 70%),
    linear-gradient(120deg, #F7B9CD 0%, var(--rose) 55%, #CF4E7C 100%);
  box-shadow: 0 18px 40px -18px rgba(194,69,111,.55);
  margin-bottom: 1.2rem;
}
.st-key-hero h1 { color: #fff; font-size: 2.9rem; font-weight: 800; letter-spacing: .02em; margin: 0; padding: 0; }
.st-key-hero p { color: rgba(255,255,255,.95); font-size: 1.02rem; max-width: 760px; }
.st-key-hero .hero-script {
  font-family: var(--script); font-size: 1.7rem; color: #fff; opacity: .95; margin: 0 0 -.3rem;
}
.st-key-hero .hero-chips span {
  display: inline-block; margin: .5rem .45rem 0 0; padding: .28rem .85rem; border-radius: 999px;
  background: rgba(255,255,255,.22); border: 1px solid rgba(255,255,255,.55); color: #fff;
  font-size: .82rem; font-weight: 600; backdrop-filter: blur(4px);
}

/* Cards: KPI and recommendation containers (keys set in ui/components.py) */
[class*="st-key-kpi_"], [class*="st-key-rec_"] {
  background: rgba(255,255,255,.88); border: 1px solid #F6CFDD !important; border-radius: 20px !important;
  box-shadow: 0 10px 26px -18px rgba(194,69,111,.45);
}
[class*="st-key-rec_"] h4 { color: var(--plum); }
[data-testid="stMetric"] { padding: .15rem .2rem; }
[data-testid="stMetricLabel"] p {
  color: var(--rose-dark); font-weight: 700; text-transform: uppercase; font-size: .74rem; letter-spacing: .07em;
}
[data-testid="stMetricValue"] { color: var(--plum); font-weight: 800; font-size: clamp(1.35rem, 2.3vw, 2.1rem); }

/* Tabs as pills */
[role="tablist"] {
  gap: .35rem; background: rgba(255,255,255,.78); padding: .35rem; border-radius: 999px; border: 1px solid #F6CFDD;
  width: fit-content; max-width: 100%; height: auto !important; box-shadow: 0 8px 22px -16px rgba(194,69,111,.5);
}
[role="tablist"] .react-aria-SelectionIndicator { display: none !important; }
[data-testid="stTab"] {
  border-radius: 999px; padding: .45rem 1.05rem; font-weight: 600; border: none !important; box-shadow: none !important;
}
[data-testid="stTab"] p { font-weight: 600; }
[data-testid="stTab"][aria-selected="true"] { background: var(--rose); }
[data-testid="stTab"][aria-selected="true"] p { color: #fff !important; }
[data-testid="stTab"]:not([aria-selected="true"]):hover { background: var(--blush); }
/* Buttons */
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
  border-radius: 999px; border: 1.5px solid var(--rose); background: #fff; color: var(--rose-dark);
  font-weight: 600; transition: all .15s ease;
}
.stButton > button:hover, .stDownloadButton > button:hover {
  background: var(--rose); color: #fff; border-color: var(--rose);
  box-shadow: 0 8px 18px -10px rgba(194,69,111,.8);
}
.stDownloadButton > button { background: var(--rose); color: #fff; }

/* Sidebar */
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #FFFFFF 0%, var(--blush) 55%, #F9CFDE 100%);
  border-right: 1px solid #F6CFDD;
}
[data-testid="stSidebar"] h2 {
  font-family: var(--script); font-size: 1.9rem; font-weight: 700; color: var(--rose-dark); text-transform: none;
}

/* Inputs */
[data-baseweb="select"] > div, [data-baseweb="input"] > div, .stDateInput > div > div { border-radius: 14px; }
[data-baseweb="tag"] { background: var(--rose) !important; border-radius: 999px !important; }

/* Chat */
[data-testid="stChatMessage"] {
  background: rgba(255,255,255,.88); border: 1px solid #F6CFDD; border-radius: 20px; padding: .9rem 1rem;
}
[data-testid="stChatInput"] > div { border-radius: 999px; border: 1.5px solid #F2B5CB; background: #fff; }

/* Notices, expanders, tables */
[data-testid="stAlert"] { border-radius: 16px; }
[data-testid="stAlertContentInfo"] { background: rgba(255,255,255,.8); border: 1px solid #F2B5CB; border-left: 5px solid var(--rose); border-radius: 16px; color: var(--plum); padding: .85rem 1.1rem; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) { background: transparent; }
[data-testid="stAlertContentInfo"] p, [data-testid="stAlertContentInfo"] strong { color: var(--plum); }
[data-testid="stExpander"] details { border-radius: 16px; border-color: #F6CFDD; background: rgba(255,255,255,.75); }
[data-testid="stDataFrame"] { border-radius: 16px; overflow: hidden; border: 1px solid #F6CFDD; }
[data-testid="stPlotlyChart"] {
  background: rgba(255,255,255,.88); border-radius: 20px; padding: .5rem .4rem; border: 1px solid #F6CFDD;
}

/* Narrow screens: KPI labels wrap instead of being cut, KPI rows become 2 x 2 */
[data-testid="stMetricLabel"] p, [data-testid="stMetricLabel"] div { white-space: normal !important; overflow: visible; text-overflow: clip; }
@media (max-width: 1100px) {
  [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [class*="st-key-kpi_"]) { flex-wrap: wrap; }
  [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [class*="st-key-kpi_"]) > [data-testid="stColumn"] {
    flex: 1 1 calc(50% - 1rem) !important; min-width: calc(50% - 1rem) !important;
  }
  .st-key-hero h1 { font-size: 2.2rem; }
}
/* Phones: a compact hero, and no chart toolbar over the chart titles (zoom tools are not usable there anyway). */
@media (max-width: 640px) {
  .st-key-hero { padding: 1.3rem 1.2rem 1.1rem; }
  .st-key-hero h1 { font-size: 1.7rem; white-space: nowrap; }
  .st-key-hero .hero-script { font-size: 1.25rem; }
  .st-key-hero p { font-size: .92rem; }
  .js-plotly-plot .modebar-container { display: none; }
}

/* Footer wordmark */
.statmind-footer {
  margin-top: 3rem; padding: 1.6rem 2rem 0; border-radius: 28px 28px 0 0; overflow: hidden;
  background: linear-gradient(120deg, #EE8FB0, var(--rose)); color: #fff;
}
.statmind-footer .script { font-family: var(--script); font-size: 1.5rem; }
.statmind-footer small { opacity: .9; }
.statmind-footer .wordmark {
  font-weight: 800; font-size: clamp(3rem, 11vw, 9rem); line-height: .8; letter-spacing: .04em;
  color: rgba(255,255,255,.28); margin-top: .6rem; white-space: nowrap;
}
</style>
"""
for _name, _value in {"ROSE_DARK": ROSE_DARK, "ROSE": ROSE, "BLUSH": BLUSH, "PETAL": PETAL, "PLUM": PLUM, "SKY": SKY}.items():
    CSS = CSS.replace(f"__{_name}__", _value)


def apply_theme() -> None:
    """Add the page CSS. Called once at the top of every run."""
    st.html(CSS)


def _recolor(value):
    if isinstance(value, str):
        return CHART_COLORS.get(value.upper(), value)
    if isinstance(value, (list, tuple)):
        return [_recolor(v) for v in value]
    return value


def style_figure(fig: go.Figure) -> go.Figure:
    """Return the chart in the pink theme: palette, font, transparent background, soft grid.

    Only colours and fonts change; data, titles and hover texts stay as analytics/charts.py made them.
    """
    for trace in fig.data:
        marker = getattr(trace, "marker", None)
        if marker is not None and marker.color is not None:
            marker.color = _recolor(marker.color)
        line = getattr(trace, "line", None)
        if line is not None and line.color is not None:
            line.color = _recolor(line.color)
    fig.update_layout(
        colorway=[CHART_COLORS.get(c.upper(), c) for c in (fig.layout.colorway or [])] or list(CHART_COLORS.values()),
        font=dict(family=CHART_FONT, color=PLUM),
        title_font=dict(family=CHART_FONT, color=PLUM),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=ROSE, font_color=PLUM),
    )
    fig.update_yaxes(gridcolor=GRID)
    for annotation in fig.layout.annotations or []:
        annotation.font.color = "#8A6475"
    return fig
