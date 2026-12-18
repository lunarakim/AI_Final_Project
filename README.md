# AI_Final_Project LRT
# StatMind AI: AI-Powered Marketing Analytics Agent

Course project for **CSS4007 Artificial Intelligence** (Narxoz University, section CSS4007-ENG-5).  
Team: Akim Lunara, Rustamova Radmila, Doshchanova Tomiris.

StatMind AI lets a small e-commerce owner or marketing manager upload campaign data and ask questions in plain English or Russian. An LLM agent decides which analysis to run, calls tested Python tools, and answers with verified numbers and a short explanation. It says so when the data cannot answer a question instead of inventing values.

## The problem

Small e-commerce businesses run campaigns across several marketing channels but often have no dedicated analyst. Spreadsheet reports make it hard to compare channels and identify inefficient ad spending. A general chatbot asked to analyse a table may generate incorrect numbers. Our users need reliable, actionable insights without statistical or programming skills.

## What the product does

- Upload a campaign file (CSV or XLSX) or use the built-in synthetic demo dataset, and get automatic schema and data-quality checks with plain-language error messages.
- Interface in English or Russian (switch at the top of the sidebar).
- Filter the data by period (all data, last 7 or 30 days, last month, custom dates), channel and campaign.
- See KPI cards with the change versus the previous period of the same length, charts (spend and revenue
  over time, KPI by channel or campaign, KPI trends) and a KPI table.
- Compare two periods: headline KPIs, the change by channel or campaign, and how much each group moved
  total ROAS (contribution = spend share × ROAS in B − the same in A).
- Get rule-based recommendations with the numbers behind each one.
- Ask the AI Marketing Assistant questions such as:
  - "Which channel has the highest ROAS?"
  - "Why did ROAS drop in the week of 9 November?"
  - "Which campaign has the highest CPA?"
- Every answer shows the tools the agent used and their raw results ("Tools used" panel).
  The conversation can be cleared or downloaded as a Markdown file.
- Supported metrics: CTR, CPC, conversion rate, CPA and ROAS.
- Compare performance across channels, campaigns and time periods, and analyse trends.
- Ambiguous request: the agent asks a clarifying question.
- Question the data cannot answer: the agent clearly explains the limitation.

**Project scope:** The agent focuses on historical marketing campaign performance analysis. It does not establish causal relationships, automatically optimize advertising budgets or integrate with live advertising platforms.

**Stretch goals (not implemented):** Statistical anomaly detection and a downloadable PDF report.

## How it works

The AI feature is a **tool-use agent loop** built on the Gemini API (`agent/agent.py`):

1. The agent reads the user's question and the chat history and plans the analysis.
2. It selects and calls approved Python tools through Gemini function calling. There are eight tools: `describe_dataset`, `calculate_kpis`, `kpis_by`, `rank_by_metric`, `compare_periods`, `kpi_trend`, `roas_change_contribution` and `generate_recommendations`.
3. It reads each tool result and can chain several calls (for example: compare two weeks, then calculate each channel's contribution to the ROAS change). The loop is limited to five rounds of tool calls.
4. The final answer is built only from numbers that tool calls actually returned; the model points to them, it does not type them itself.
5. If the request is ambiguous or unsupported by the data, it asks for clarification or explains why the answer cannot be provided.

All numerical calculations are performed by tested Python code, not by the LLM. The agent cannot execute arbitrary code: it can only call approved tools through a validated tool dispatcher (`agent/tools.py`) using predefined JSON schemas.

```text
User question -> Streamlit app -> Agent (Gemini function calling)
                                     |        ^
                                     v        |
                              Tool dispatcher (validated calls)
                                     |
                                     v
                         Analytics engine (pandas)
                                     |
                                     v
                              Verified numbers
                                     |
                                     v
                              Agent final answer
```

## Marketing KPIs

The analytics engine calculates five key marketing performance indicators:

| Metric | Formula | Description |
|---|---|---|
| CTR (Click-Through Rate) | Clicks / Impressions | Share of impressions that generated clicks |
| CPC (Cost Per Click) | Ad Spend / Clicks | Average advertising cost per click |
| Conversion Rate | Conversions / Clicks | Share of clicks that resulted in conversions |
| CPA (Cost Per Acquisition) | Ad Spend / Conversions | Average advertising cost per conversion |
| ROAS (Return on Ad Spend) | Revenue / Ad Spend | Revenue generated per unit of advertising spending |

**Calculation rules:**

- All KPIs are calculated using Python functions (`analytics/kpi.py`).
- CTR and conversion rate are stored as fractions (0.025) and shown as percentages (2.50%) only in the interface.
- Channel and period KPIs are calculated from aggregated numerators and denominators, not by averaging individual ratios.
- Division by zero gives an empty value (`None` / `NaN`), never an error or an invented number.
- Missing or invalid values are identified during data-quality checks.
- Revenue and advertising spend must use the same currency.
- ROAS is reported as a ratio (for example, 3.5 means 3.5 units of revenue per 1 unit of ad spend).
- The agent does not invent missing values or unsupported explanations.

## Evaluation

We measure the AI feature using **30 fixed test questions** (`evaluation/questions.json`): **20 in English and 10 in Russian**.

| Category | Questions |
|---|---|
| KPI calculation (overall 4, filtered by channel/campaign/period 3) | 7 |
| Ranking of channels and campaigns | 6 |
| Group comparison | 3 |
| Period comparison | 4 |
| Trend analysis | 2 |
| Multi-step diagnosis (ROAS change contribution) | 2 |
| Recommendations | 1 |
| Ambiguous question → clarification | 2 |
| Unanswerable question → refusal | 3 |

Reference answers (`evaluation/reference_answers.json`) were prepared by Akim Lunara, who did not implement the analytics tools. They are calculated by `evaluation/make_references.py` with plain pandas sums straight from the demo CSV, without importing `analytics/` or `agent/`, and key values are cross-checked against the patterns documented in `data/DATASET.md` (`tests/test_evaluation_inputs.py`).

The 30-question evaluation uses the synthetic dataset. In addition, the app and the agent were tested on real, anonymised e-commerce data from a public dataset (see [Public dataset](#public-dataset)).

### Evaluation metrics

Results of the final run (15 Dec 2026, `gemini-3.1-flash-lite`, 30 questions; full report: [`agent/EVALUATION.md`](agent/EVALUATION.md)):

| Metric | Target | Agent with tools | Gemini without tools (baseline) | Target met? |
|---|---|---:|---:|---|
| Tool-selection accuracy | ≥ 85% | 24/25 · **96.0%** | N/A | ✅ |
| Numerical accuracy | ≥ 95% | 60/62 · **96.8%** | 3/62 · 4.8% | ✅ |
| Faithfulness | ≥ 95% | 91/92 · **98.9%** | N/A | ✅ |
| Correct clarification or refusal | ≥ 80% | 5/5 · **100%** | 2/5 · 40% | ✅ |
| Explanation quality (2 blind reviewers) | Average ≥ 4/5 | **3.27/5** | 3.35/5 | ❌ |

**What the numbers say.**

- **The agent met all four automatic targets.** With Python tools it reproduced 60 of 62 reference numbers. The same model reading the CSV as text reproduced 3, for example overall ROAS 3.52× instead of 2.46×. The gap measures the two pipelines as built (input format, instructions and number of model turns also differ), not tool access alone.
- **Both misses come from one question (Q17).** The agent chose the right function but used the wrong calendar weeks. The one tool-selection miss (Q11) still returned the correct number through a different tool.
- **Explanation quality missed the 4/5 target, and the agent did not beat the baseline (3.27 vs 3.35).** The two reviewers preferred opposite systems: reviewer 1 gave the agent 2.40 and the baseline 4.10, and reviewer 2 gave 4.13 and 2.60. The small difference in means should not be over-interpreted. The agent's answers are correct but short and template-like (see [Limitations](#limitations)).
- **Run conditions.** In the first pass, 40 of 60 answers hit the free-tier quota (HTTP 429). Only those were retried; every other answer, including wrong ones, was kept. The final set has 60 answers and no execution errors.

**Metric definitions:**

- **Tool-selection accuracy:** Percentage of test cases in which the agent calls the expected analytical tools in the expected order (extra diagnostic calls are allowed).
- **Numerical accuracy:** Percentage of reference values found in the answer within 1% relative error (a small absolute tolerance for zero values). Reference values that two-decimal display alone would move by more than 1% are not used.
- **Faithfulness:** Percentage of numerical claims in the answer that match the corresponding Python tool outputs within display precision.
- **Correct clarification or refusal:** Percentage of ambiguous or unanswerable questions answered with the expected clarification or refusal and without invented numbers.
- **Explanation quality:** Two team members independently rate each answer from 1 to 5 for correctness, completeness, clarity and absence of unsupported claims. The rating form hides which system produced each answer and shuffles their order.

### Baseline comparison

The baseline uses the **same Gemini model without Python tools**, answering questions from the same data sent as CSV text.

Both systems are evaluated using the same questions, reference answers and applicable evaluation criteria. Tool-selection accuracy applies only to the tool-using agent.

The purpose is to measure whether tool use improves reliability and analytical performance compared with an LLM-only approach.

### Evaluation procedure

1. Generate the synthetic dataset with a fixed seed (`python -m data.generate`).
2. Build the 30 questions and reference answers (`python -m evaluation.make_references`).
3. Check the input files without Gemini (`python -m evaluation.run --check`).
4. Run the agent with tools and the baseline without tools (`python -m evaluation.run`). Responses are cached in `evaluation/cache/` so an interrupted run continues without repeating paid requests.
5. Score answers automatically against the references (`evaluation/metrics.py`).
6. Two reviewers rate explanation quality independently, in blind forms where the system names are hidden and the A/B order is shuffled ([`agent/MANUAL_REVIEW_RU.md`](agent/MANUAL_REVIEW_RU.md)).
7. Review incorrect answers and tool-call failures, and summarise the results.

## Data

### Synthetic dataset

The main dataset is **synthetic**: it is generated by `data/generate.py` with a fixed random seed (42) and is not real company data. The committed file `data/demo_marketing_data.csv` has 1,167 rows covering 1 September – 30 November 2026, 5 channels and 6 campaigns. `data/DATASET.md` explains how rows are generated and lists the planted patterns with their reference values.

**Columns:** `date`, `campaign`, `channel`, `impressions`, `clicks`, `ad_spend`, `conversions`, `revenue`.

Planted patterns, for example:

- Email has the highest ROAS (8.98) and TikTok the lowest (0.98).
- TikTok spend grows while its ROAS falls month by month (1.10 → 1.01 → 0.89).
- Facebook conversion rate declines from mid-October (3.14% in September → 2.30% in November).
- Instagram performance dips in the week of 9 November, which lowers total ROAS that week to 1.81.
- Brand Awareness spends more than it earns (ROAS 0.38, CPA 158.75).

These known patterns provide reference values for evaluating the agent.

### Your own data

Uploaded CSV/XLSX files are checked by `data/validator.py`: required columns, dates in several formats, number formats such as `1 234,50`, negative values, fractional counts, clicks greater than impressions, conversions greater than clicks and duplicate rows. Problems are listed with file row numbers and a hint on how to fix them.

The app accepts files from different companies and ad platforms without editing them first:

| Situation | What the app does |
|---|---|
| Columns are named differently: `Cost`, `Amount spent (USD)`, `Impr.`, `Link clicks`, `Purchases conversion value`, `Дата`, `Расход, ₸`, `Выручка`… | Recognised automatically (case, punctuation and text in brackets are ignored). |
| Some other name, for example `Money spent` | The **🧩 Match columns** panel opens and the user chooses which column holds each value. |
| No `campaign` or `channel` column (whole-shop data) | The file counts as one campaign / channel ("All campaigns", "All channels"), with a warning that comparisons by it are not possible. |
| Empty number cells | An error by default. If the user turns on **Count empty number cells as 0**, they become 0 and every such cell is listed in the notes. |
| Russian Excel CSV (`;` between columns, `,` as decimal mark, Windows-1251) | Read correctly. |

The app never fills missing values with averages or medians: every KPI is calculated from sums, so an invented number would change ROAS and CPA while looking reliable (see DECISIONS.md, decision 16).

### Public dataset

**Multi-Region Marketing Mix Modelling (MMM) Dataset for Several eCommerce Brands** — Anderson, Anthony (2024), figshare, https://doi.org/10.6084/m9.figshare.25314841.v3, licence **CC BY 4.0**. Real, anonymised daily data for 93 shops (2019–2024): ad spend, clicks and impressions for Google, Meta and TikTok, and orders and revenue for the whole shop.

`data/public_conjura.py` converts two shops into our schema (one row per day, all paid channels combined, because the source has no attribution of sales to channels); the derived files, the changes and the test results are in [`data/public/README.md`](data/public/README.md). The original 36.7 MB file is not stored in the repository.

Results in short: shop A passes validation, KPIs match a hand calculation, and the real agent answered 5 of 5 numeric questions correctly; shop B is stopped by the validator because the source data contain two days with about 1,600 times the usual number of orders.

**Data limitations:**

- No personal customer data.
- No live integration with advertising platforms.
- Historical campaign data only.
- No unsupported causal conclusions.

## Setup

Requirements:

- Python 3.11 or newer.
- Gemini API key from [Google AI Studio](https://aistudio.google.com/) (only for the AI assistant and the live evaluation; everything else works without it).
- Python dependencies listed in `requirements.txt`.

### 1. Clone the repository

```bash
git clone https://github.com/lunarakim/AI_Final_Project.git
cd AI_Final_Project
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate the environment:

**macOS / Linux:**

```bash
source .venv/bin/activate
```

**Windows (PowerShell):**

```powershell
.venv\Scripts\Activate.ps1
```

If PowerShell blocks the script, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in the same window first.

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure API access

Create a `.env` file based on `.env.example`:

```bash
cp .env.example .env
```

(`cp` also works in PowerShell; in `cmd` use `copy .env.example .env`.)

Put your Gemini API key into `.env`:

```dotenv
GEMINI_API_KEY=your-key-here
GEMINI_MODEL=gemini-3.1-flash-lite
```

`gemini-3.1-flash-lite` is the model the agent was tested with. Some older models (for example `gemini-2.5-flash-lite`) are no longer available to new users, and some Google projects have no free tier; in both cases the assistant shows an error message instead of an answer.

**Security:** Never commit `.env` files or API keys to GitHub. `.env` is listed in `.gitignore`.

### 5. Generate synthetic data (optional)

The demo CSV is already in the repository. To recreate it byte for byte:

```bash
python -m data.generate
```

### 6. Start the application

```bash
streamlit run app.py
```

The app opens at http://localhost:8501 with the demo dataset; switch to "Upload my file" in the sidebar to analyse your own CSV/XLSX.

### 7. Run unit tests

```bash
pytest
```

Tests never call the real Gemini API: the agent's model calls and the assistant in the UI tests are replaced by fakes.

### 8. Run evaluation

```bash
python -m evaluation.run --check   # validate the questions and references, no Gemini
python -m evaluation.run           # live run: agent + baseline (60 Gemini requests, cached)
python -m evaluation.run --offline # rescore the last complete run without Gemini
python -m evaluation.run --prepare-review  # create two blind HTML review forms for a completed run
python -m evaluation.run --combine-review  # combine the two reviewers' JSON exports, no Gemini
```

The review procedure is described in [`agent/MANUAL_REVIEW_RU.md`](agent/MANUAL_REVIEW_RU.md). The cache with the original run is not in Git, so `--offline` and the review commands need a completed run on your computer.

## LLM provider and limits

The project uses the **Gemini API** through Google AI Studio (`google-genai` SDK). The model is set by `GEMINI_MODEL` (default `gemini-3.1-flash-lite`).

The Gemini model handles:

- User-question interpretation.
- Analytical planning.
- Function calling.
- Multi-step tool coordination.
- Choosing which tool results to present.
- Clarification and refusal decisions.

Python tools handle:

- Data validation.
- KPI calculations.
- Channel and campaign comparisons.
- Period comparisons.
- Trend analysis.
- Numerical results and visualization data.

Errors such as a missing key, a denied project, an unavailable model, a quota limit or a timeout are shown as short messages in English or Russian, never as raw provider errors. Transient server errors are retried once; quota and access errors are not retried. API keys are read from environment variables or `.env` only.

## Repository structure

```text
.
├── app.py                 # Streamlit application (page flow)
├── ui/                    # Interface components, formatting, connection to analytics/ and agent/
├── data/                  # Schema, CSV/XLSX loader, validator, filters, synthetic data generator, demo CSV
│   └── public/            # Files derived from a public CC BY 4.0 dataset (real-data test)
├── analytics/             # KPI calculations, comparisons, trends, recommendations, Plotly charts
├── agent/                 # Gemini client, tool schemas and dispatcher, agent loop, prompts
├── evaluation/            # Test questions, reference answers, evaluation runner and metrics
├── tests/                 # Unit, numerical and interface tests (pytest)
├── agent-logs/            # Records of agentic coding sessions
├── docs/codex/            # Instructions given to teammates' coding agents
├── .streamlit/            # Streamlit theme and upload limit
├── requirements.txt
├── .env.example
├── PLAN.md
├── CONTRACT.md            # Shared technical contract: files, function signatures, ownership
├── AGENTS.md
├── DECISIONS.md
├── REFLECTION.md
└── README.md
```

## Team and responsibilities

| Member | Module |
|---|---|
| Akim Lunara | **Data and application.** Synthetic dataset generator with planted ground truth, CSV/XLSX loading, schema and data-quality checks, Streamlit application and integration, test-question preparation and independent reference answers. |
| Rustamova Radmila | **Analytics engine.** KPI formulas, channel/campaign/period comparisons, trend calculations, recommendations, Plotly visualizations, unit and numerical tests. |
| Doshchanova Tomiris | **AI agent.** Gemini function calling, multi-step tool loop, safe tool dispatcher, clarification and refusal logic, response generation, evaluation runner and metrics. |

**Shared responsibilities:**

- All members participate in the 30-question evaluation.
- All members review incorrect outputs and baseline comparison results.
- All members contribute to the final metrics report.
- Everyone maintains their own commits and agent logs.
- Everyone documents important decisions and reflections.
- Every team member should be able to explain the complete AI pipeline.

## How we built it (agentic development)

The project was developed with agentic coding tools:

- **Claude Code** — Akim Lunara (planning, technical contract, data, interface, integration, evaluation references, documentation).
- **Codex** — Rustamova Radmila (analytics) and Doshchanova Tomiris (agent and evaluation).

OpenCode and GitHub Copilot were listed in the proposal as options but were not used.

Each member worked in their own branch (`lunara/data-ui`, `radmila/analytics`, `tomiris/agent`) and merged into `main` through reviewed pull requests. Before coding, the team fixed a shared technical contract (`CONTRACT.md`), so the three modules could be written in parallel and connected without changes.

The development process is documented in the repository:

- `PLAN.md` — project plan, schedule and definition of done.
- `CONTRACT.md` — file names, function signatures and module ownership.
- `AGENTS.md` and `docs/codex/` — instructions and rules for coding agents.
- `agent-logs/` — records of agentic coding sessions.
- `DECISIONS.md` — important implementation decisions, problems and corrections.
- `REFLECTION.md` — team reflections on AI-assisted development and project results.

## Timeline

The proposal planned a checkpoint on 16 November and the final release on 6 December 2026. The deadline was moved to **20 December 2026** (`DECISIONS.md`, decision 9), and the work followed `PLAN.md`:

1. Technical contract, plan and agent rules (all modules agreed before coding).
2. Data loading and validation, synthetic dataset with planted patterns.
3. Analytics engine and charts; Gemini client, tool dispatcher and agent loop — in parallel.
4. Streamlit interface, first with clearly labelled placeholders, then connected to the real analytics and agent.
5. Test questions with independent reference answers, evaluation runner, baseline comparison and blind two-reviewer rating.
6. Documentation, reflection and the final Git tag `v1.0`.

### Stretch goals

Not implemented:

1. **Statistical anomaly alerts:** Detect unusual campaign performance using predefined statistical methods.
2. **Downloadable PDF report:** Export analytical results, charts and explanations into a PDF document.

## Limitations

- The agent supports a predefined set of marketing analytics operations rather than unrestricted data analysis.
- The agent cannot execute arbitrary Python code.
- The system depends on the accuracy of the uploaded dataset and implemented analytical tools.
- Questions outside the available data or supported analytical operations are handled through clarification or explicit limitations.
- The agent identifies associations and contributions to KPI changes but does not establish causal relationships.
- The 30-question evaluation uses synthetic data, which may produce easier cases than real campaign exports. The real-data test covers two shops and seven questions only, and the public data have no per-channel revenue, so channel-level ROAS was not tested on real data.
- The agent's answers are short and template-like (numbers plus one line of advice), because the final text is built only from verified tool results. Blind reviewers rated explanation quality 3.27/5, below the 4/5 target.
- The evaluation is a single run on one model version; reviewers left no written comments, so the reasons for their different preferences are unknown.
- An answer takes roughly 10–30 seconds; the free Gemini tier has per-minute limits, so many questions in a row can return a quota message.
- The system does not provide real-time advertising optimization or direct integration with advertising platforms.

## Acknowledgements and licences

Main libraries (versions tested; licences from the package metadata):

| Library | Version | Licence |
|---|---|---|
| Streamlit | 1.68.0 | Apache-2.0 |
| pandas | 2.3.3 | BSD-3-Clause |
| NumPy | 2.4.6 | BSD-3-Clause (with bundled MIT/0BSD/Zlib parts) |
| Plotly | 7.2.0 | MIT |
| openpyxl | 3.1.5 | MIT |
| google-genai | 3.9.0 | Apache-2.0 |
| python-dotenv | 1.2.4 | BSD-3-Clause |
| jsonschema | 4.26.0 | MIT |
| pytest | 9.2.0 | MIT |

The Gemini API is used under the Google AI Studio terms of service.

**Data:** the demo dataset is synthetic, generated by this project (`data/generate.py`). `data/public/` contains files derived from the public Conjura MMM dataset by Anthony Anderson (figshare, https://doi.org/10.6084/m9.figshare.25314841.v3), licence CC BY 4.0; changes are described in `data/public/README.md`.

## Project status

**Current stage:** Final release. The application, analytics, agent, tests, evaluation and its results are complete; the results table above comes from the final evaluation report (`agent/EVALUATION.md`).
