# StatMind AI — Technical Contract (v1.0, 15 Dec 2026)

This file is the **single source of truth** for how the three modules talk to each other.
Every team member and every coding agent (Claude Code, Codex, OpenCode, Copilot) must follow it.

- If your code needs something that is not in this contract, **do not invent a new interface silently**.
  Propose a change in a PR that edits `CONTRACT.md` and adds an entry to `DECISIONS.md`.
  A contract change needs agreement from all three members.
- Python 3.11+. Use type hints and `from __future__ import annotations`.
- Function names, argument names and return keys below are **fixed**. Internal helper functions are free.

---

## 1. Ownership

| Area | Owner | Branch | Files |
|---|---|---|---|
| Data, UI, integration | Akim Lunara | `lunara/data-ui` | `data/`, `app.py`, `ui/`, `tests/conftest.py`, `tests/test_loader.py`, `tests/test_validator.py`, `tests/test_filters.py`, `tests/test_generate.py`, `tests/test_summary.py`, `evaluation/questions.json`, `evaluation/reference_answers.json` |
| Analytics engine | Rustamova Radmila | `radmila/analytics` | `analytics/`, `tests/test_kpi.py`, `tests/test_compare.py`, `tests/test_trends.py`, `tests/test_recommendations.py`, `tests/test_charts.py` |
| AI agent, evaluation | Doshchanova Tomiris | `tomiris/agent` | `agent/`, `evaluation/run.py`, `evaluation/metrics.py`, `tests/test_tools.py`, `tests/test_agent.py` |
| Shared docs | everyone | via PR | `README.md`, `PLAN.md`, `AGENTS.md`, `CONTRACT.md`, `DECISIONS.md`, `REFLECTION.md`, `requirements.txt` |

Do not edit files owned by another member. If you find a bug there, tell the owner or open an issue.

## 2. Module dependencies

```text
app.py / ui/  ──►  data/      (load, validate, filter, summary)
              ──►  analytics/ (KPI, comparisons, trends, charts, recommendations)
              ──►  agent/     (ask_agent)

agent/        ──►  analytics/ and data/ (only through agent/tools.py)
analytics/    ──►  data/schema.py (constants only)
data/         ──►  nothing from this project
```

- `analytics/` must not import `streamlit` or call Gemini.
- `agent/` must not import `streamlit`.
- `data/` must not import `analytics/` or `agent/`.
- No circular imports.

## 3. Data schema (`data/schema.py`, owner: Lunara)

A **validated DataFrame** is the only kind of data passed between modules. It has exactly these columns
(extra columns from the user's file are dropped by the validator):

| Column | dtype after validation | Rule |
|---|---|---|
| `date` | `datetime64[ns]` (no time part, no timezone) | required, parseable date |
| `campaign` | `str` (object) | required, non-empty, whitespace stripped |
| `channel` | `str` (object) | required, non-empty, whitespace stripped |
| `impressions` | `int64` | ≥ 0 |
| `clicks` | `int64` | ≥ 0 and ≤ `impressions` |
| `ad_spend` | `float64` | ≥ 0, same currency as `revenue` |
| `conversions` | `int64` | ≥ 0 and ≤ `clicks` |
| `revenue` | `float64` | ≥ 0 (attributed revenue) |

Rows are sorted by `date`, then `channel`, then `campaign`, with a fresh `RangeIndex`.
One row = one campaign on one channel on one day (duplicates of this key produce a validation warning).

Constants exported by `data/schema.py`:

```python
REQUIRED_COLUMNS = ["date", "campaign", "channel", "impressions", "clicks", "ad_spend", "conversions", "revenue"]
TEXT_COLUMNS     = ["campaign", "channel"]
INTEGER_COLUMNS  = ["impressions", "clicks", "conversions"]
MONEY_COLUMNS    = ["ad_spend", "revenue"]
BASE_METRICS     = ["impressions", "clicks", "ad_spend", "conversions", "revenue"]
KPI_NAMES        = ["ctr", "cpc", "conversion_rate", "cpa", "roas"]
ALL_METRICS      = BASE_METRICS + KPI_NAMES
GROUP_BY_OPTIONS = ["channel", "campaign", "date", "week", "month"]
```

### KPI definitions (agreed by everyone)

| KPI | Formula | Unit returned by code | How the UI shows it |
|---|---|---|---|
| `ctr` | clicks / impressions | fraction, e.g. `0.025` | `2.50%` |
| `cpc` | ad_spend / clicks | money | `1.25` |
| `conversion_rate` | conversions / clicks | fraction, e.g. `0.04` | `4.00%` |
| `cpa` | ad_spend / conversions | money | `31.20` |
| `roas` | revenue / ad_spend | ratio, e.g. `3.5` | `3.50x` |

- Group / period KPIs are calculated from **summed** numerators and denominators, never as an average of row ratios.
- Zero denominator → `None` in dicts and JSON, `NaN` in DataFrames. Never `inf`, never an exception.
- Time buckets: `week` = week starting **Monday**, labelled by the Monday date; `month` = first day of the month.
  Both are `datetime64` values, computed from `date` inside analytics functions.

## 4. Data module (owner: Lunara)

### `data/loader.py`

```python
class DataLoadError(Exception):
    """Raised with a message that can be shown to the user as is."""

SUPPORTED_EXTENSIONS = (".csv", ".xlsx")

def load_marketing_data(source) -> pd.DataFrame
```

- `source`: a file path (`str` / `pathlib.Path`) or a Streamlit `UploadedFile` (any object with `.name` and `.read()`/`.getvalue()`).
- Returns the **raw** table (no type conversion). It is not validated yet.
- Raises `DataLoadError` for: unsupported extension, empty file, unreadable / corrupted file, file without rows.

### `data/validator.py`

```python
@dataclass
class ValidationResult:
    is_valid: bool
    errors: list[str]          # blocking problems, plain language
    warnings: list[str]        # non-blocking problems, plain language
    clean_df: pd.DataFrame | None   # validated DataFrame (schema above) if is_valid, else None

def validate_marketing_data(df: pd.DataFrame,
                            column_mapping: dict[str, str | None] | None = None,
                            fill_empty_numbers: bool = False) -> ValidationResult
def suggest_column_mapping(columns) -> dict[str, str | None]
```

- Normalises column names: strip, lowercase, spaces/hyphens → `_` (so `"Ad Spend"` → `ad_spend`).
- _Added 18 Dec (DECISIONS 16), backwards compatible:_ text in brackets and punctuation are ignored and more aliases
  are recognised (`data/schema.py`); `column_mapping` is the user's choice {our column: file column or None};
  missing `campaign` / `channel` become "All campaigns" / "All channels" with a warning; `fill_empty_numbers=True`
  turns empty number cells into 0 with a warning. `clean_df` always has the same 8 columns as before.
- Checks: missing required columns, wrong types, invalid dates, missing values, negative numbers,
  `clicks > impressions`, `conversions > clicks`, duplicate (date, channel, campaign) rows.
- Never raises for bad user data — problems go to `errors` / `warnings`.

### `data/filters.py`

```python
def filter_data(df: pd.DataFrame,
                start_date: date | str | None = None,
                end_date: date | str | None = None,
                channels: list[str] | None = None,
                campaigns: list[str] | None = None) -> pd.DataFrame
```

- Dates are inclusive. `None` or empty list = no filter. Returns a copy with a fresh index (can be empty).

### `data/summary.py`

```python
def describe_dataset(df: pd.DataFrame) -> dict
```

Returns JSON-serialisable dict:
`{"rows": int, "start_date": "YYYY-MM-DD", "end_date": "YYYY-MM-DD", "channels": [str], "campaigns": [str],
  "totals": {"impressions": int, "clicks": int, "ad_spend": float, "conversions": int, "revenue": float}}`.
Empty DataFrame → `rows = 0`, dates `None`, empty lists, zero totals.

### `data/generate.py`

```python
def generate_demo_dataset(seed: int = 42) -> pd.DataFrame   # already in the validated schema
```

- `python -m data.generate` writes `data/demo_marketing_data.csv`.
- The data is **synthetic** and documented in `data/DATASET.md` (planted patterns = ground truth for evaluation).

## 5. Analytics module (owner: Radmila)

All functions take a **validated** DataFrame (may be empty), do not modify it, and raise `ValueError`
with a clear English message for invalid arguments (unknown metric, unknown `group_by`, bad period).

### `analytics/kpi.py`

```python
def calculate_kpis(df: pd.DataFrame) -> dict
```
Returns `{"impressions", "clicks", "ad_spend", "conversions", "revenue", "ctr", "cpc", "conversion_rate", "cpa", "roas"}`.
Base metrics are Python `int` / `float`; KPIs are `float` or `None`.

```python
def kpis_by(df: pd.DataFrame, group_by: str | list[str]) -> pd.DataFrame
```
`group_by` values come from `GROUP_BY_OPTIONS`. Columns: the group column(s), then `BASE_METRICS`, then `KPI_NAMES`.
One row per group, sorted by the group column(s).

### `analytics/compare.py`

```python
def rank_by_metric(df: pd.DataFrame, group_by: str, metric: str,
                   ascending: bool = False, top_n: int | None = None) -> pd.DataFrame
```
Output = `kpis_by(df, group_by)` sorted by `metric`, plus a `rank` column (1 = first). `NaN` values go last.

```python
def compare_periods(df: pd.DataFrame,
                    period_a: tuple[date | str, date | str],
                    period_b: tuple[date | str, date | str],
                    group_by: str | None = None) -> pd.DataFrame
```
Periods are inclusive `(start, end)`. Columns: group column (or a single row with `group = "total"` when `group_by` is `None`),
then for each metric in `ALL_METRICS`: `<metric>_a`, `<metric>_b`, `<metric>_change` (b − a), `<metric>_change_pct` (fraction, `NaN` if a is 0).

### `analytics/trends.py`

```python
def kpi_trend(df: pd.DataFrame, metric: str, freq: str = "W", group_by: str | None = None) -> pd.DataFrame
```
`freq` ∈ `{"D", "W", "M"}`. Columns: `period` (datetime, start of bucket), optional group column, `metric` value column named as the metric.

```python
def roas_change_contribution(df: pd.DataFrame, period_a, period_b, group_by: str = "channel") -> pd.DataFrame
```
Columns: group column, `ad_spend_a`, `ad_spend_b`, `spend_share_a`, `spend_share_b`, `roas_a`, `roas_b`, `contribution`.
Definition: total ROAS = Σ spend_share × roas, so `contribution = spend_share_b × roas_b − spend_share_a × roas_a`
(a group missing in a period counts as 0). The sum of `contribution` equals total ROAS(b) − ROAS(a). Sorted by `contribution` ascending
(largest negative contribution first).

### `analytics/recommendations.py`

```python
def generate_recommendations(df: pd.DataFrame) -> list[dict]
```
Rule-based (no LLM). Each item:
`{"severity": "high" | "medium" | "low", "title": str, "message": str, "evidence": dict}`
— `evidence` holds the numbers that triggered the rule (JSON-serialisable). Sorted high → low.
Thresholds are module constants. Recommendations describe observed patterns, not proven causes.

### `analytics/charts.py`

All return `plotly.graph_objects.Figure` and never call Streamlit.

```python
def spend_revenue_over_time(df: pd.DataFrame, freq: str = "W") -> go.Figure
def kpi_by_group_bar(df: pd.DataFrame, metric: str, group_by: str = "channel") -> go.Figure
def kpi_trend_line(df: pd.DataFrame, metric: str, freq: str = "W", group_by: str | None = None) -> go.Figure
```
Empty DataFrame → an empty figure with a "No data" annotation, not an exception.

## 6. Agent module (owner: Tomiris)

### `agent/llm_client.py`

```python
class LLMUnavailableError(Exception): ...

class LLMClient:
    def __init__(self, api_key: str | None = None, model: str | None = None): ...
```
Reads `GEMINI_API_KEY` and `GEMINI_MODEL` from the environment (`python-dotenv`) when arguments are `None`.
Uses the `google-genai` SDK. Raises `LLMUnavailableError` if the key is missing or the API fails.
The rest of the client interface is internal to `agent/`.

### `agent/tools.py`

```python
TOOL_SCHEMAS: list[dict]     # Gemini function declarations (name, description, JSON-schema parameters)

def dispatch_tool(name: str, args: dict, df: pd.DataFrame) -> dict
```
- Allowed tool names (each wraps one function above):
  `describe_dataset`, `calculate_kpis`, `kpis_by`, `rank_by_metric`, `compare_periods`, `kpi_trend`,
  `roas_change_contribution`, `generate_recommendations`.
- Every tool also accepts optional filter args `start_date`, `end_date`, `channels`, `campaigns` → applied with `data.filters.filter_data`.
- Dates in JSON are `"YYYY-MM-DD"` strings.
- Returns `{"ok": True, "tool": name, "result": <JSON-serialisable>}` or `{"ok": False, "tool": name, "error": str}`.
  DataFrames → list of records, dates → ISO strings, `NaN` → `None`.
- Unknown tool or invalid args → `ok: False`. No `eval`/`exec`, no arbitrary code.

### `agent/agent.py`

```python
@dataclass
class AgentResponse:
    answer: str                                   # text shown to the user
    status: str                                   # "ok" | "clarification" | "refusal" | "error"
    tool_calls: list[dict] = field(default_factory=list)  # [{"name": str, "args": dict, "result": dict}]
    charts: list[dict] = field(default_factory=list)      # [{"type": "kpi_trend_line", "args": {...}}]

def ask_agent(question: str, df: pd.DataFrame, history: list[dict] | None = None) -> AgentResponse
```
- `df` is the DataFrame currently selected in the UI (already validated and filtered).
- `history`: `[{"role": "user" | "assistant", "content": str}, ...]`.
- **Never raises**: a missing API key, quota error or timeout → `status="error"` with a friendly `answer`.
- `charts[i]["type"]` is the name of a function in `analytics/charts.py`; `args` are its arguments except `df`.
  The UI builds the figure itself with the same `df`.
- All numbers in `answer` must come from `tool_calls` results.

### `evaluation/`

- `evaluation/questions.json` (Lunara): `[{"id": "Q01", "lang": "en" | "ru", "category": str, "question": str}]`.
- `evaluation/reference_answers.json` (Lunara): `{"Q01": {"expected_tools": [str], "expected_values": {name: number}, "expected_status": str}}`.
- `python -m evaluation.run` (Tomiris): runs agent + no-tools baseline, caches responses in `evaluation/cache/` (git-ignored), writes metrics.

## 7. Tests

- `pytest` from the repository root runs everything. Tests never call the real Gemini API (mock `LLMClient`).
- Shared fixture `sample_df` lives in `tests/conftest.py` (owner: Lunara). Its hand-calculated totals are documented there;
  analytics tests should use it for exact numerical checks.
- Every public function in this contract has at least one test, including an empty-DataFrame or invalid-input case.

## 8. Temporary stubs (UI only)

Until `analytics/` and `agent/` are merged, the UI may use stubs **only** in `ui/stubs.py`.
Every stub result is visibly labelled "STUB / ЗАГЛУШКА" in the interface. Stubs are deleted in session L4.
