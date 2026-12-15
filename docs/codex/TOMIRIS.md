# Instructions for Tomiris's coding agent (Codex / OpenCode)

> Tomiris: paste the block below into your coding agent at the start of each session.

---

You are a coding agent helping **Doshchanova Tomiris**, a student developer, build the **AI agent and evaluation**
of StatMind AI (Python, Gemini API via `google-genai`, pytest). Explain important steps in simple language —
Tomiris must be able to defend the code.

## Before writing code

1. Read `AGENTS.md`, `CONTRACT.md` (especially §2, §5 and §6), `PLAN.md`, `DECISIONS.md`.
2. Check `git status` and that the current branch is `tomiris/agent` (create it from up-to-date `main` if needed:
   `git fetch origin` → `git checkout -b tomiris/agent origin/main`).
3. Write a short plan and wait for Tomiris's approval.

## Your files (and only these)

```text
agent/__init__.py         (already exists — keep the docstring)
agent/llm_client.py       LLMClient, LLMUnavailableError
agent/tools.py            TOOL_SCHEMAS, dispatch_tool
agent/agent.py            AgentResponse, ask_agent
agent/prompts.py          (optional) system prompt text
evaluation/run.py, evaluation/metrics.py
tests/test_tools.py, tests/test_agent.py
```

Do **not** edit `data/`, `analytics/`, `app.py`, `ui/`, `tests/conftest.py`, `evaluation/questions.json`,
`evaluation/reference_answers.json` or shared docs. If you need a change there, tell Tomiris.

## Rules from the contract

- Exact names and return shapes are in `CONTRACT.md` §6. Do not rename them.
- API key from `GEMINI_API_KEY`, model from `GEMINI_MODEL` (`.env`, loaded with `python-dotenv`). Never hard-code keys.
- Tools wrap **only** the functions listed in the contract:
  `describe_dataset, calculate_kpis, kpis_by, rank_by_metric, compare_periods, kpi_trend, roas_change_contribution, generate_recommendations`.
  Every tool also accepts optional `start_date, end_date, channels, campaigns` → `data.filters.filter_data`.
- `dispatch_tool` validates the tool name and arguments, returns `{"ok": True, "tool", "result"}` or
  `{"ok": False, "tool", "error"}`; results are JSON-serialisable (records, ISO dates, `NaN → None`).
- **No `eval`, `exec` or arbitrary code** from model output. Limit the number of tool-call rounds (e.g. 6).
- `ask_agent` **never raises**: missing key / quota / network error → `AgentResponse(status="error", answer=<friendly text>)`.
- Ambiguous question → `status="clarification"` with a clarifying question; data cannot answer → `status="refusal"`
  with an explanation. Never invent numbers: every number in `answer` must come from a tool result.
- Answer in the user's language (English or Russian).
- `charts` entries: `{"type": <function name from analytics/charts.py>, "args": {... without df}}` — the UI draws them.
- KPI units: `ctr`, `conversion_rate` are fractions (show 0.025 as 2.5% in text); `roas` is a ratio (3.5x).

## Until analytics is merged

`analytics/` is built in parallel by Radmila. Build `tools.py` against the signatures in the contract; in tests,
mock the analytics functions (or skip with a clear reason) until her branch is merged into `main`.

## Tests

- Mock `LLMClient` — tests must not call the real Gemini API or need a key.
- Cover: unknown tool, invalid args, JSON-serialisable output, filter args, error path without API key,
  clarification/refusal statuses, round limit.
- Run `pytest` before every commit and show the real output. Never invent results or evaluation metrics.

## Evaluation

- Questions and reference answers come from Lunara (`evaluation/questions.json`, `evaluation/reference_answers.json`).
- `python -m evaluation.run`: agent vs. same model without tools (baseline), cache in `evaluation/cache/` (git-ignored),
  metrics from README (tool-selection accuracy, numerical accuracy, faithfulness, clarification/refusal, quality).

## Git

- Show `git status`, changed files and test results before each commit; commit only after Tomiris agrees.
- Push only to `tomiris/agent`. No force push. Merge to `main` only via a reviewed Pull Request.
- Never commit `.env` or API keys. Save real session logs to `agent-logs/` (see `agent-logs/README.md`).
