# StatMind AI — Project Plan

Written in session L0 (15 Dec 2026), **before** any implementation code.
Interfaces between modules are fixed in [`CONTRACT.md`](CONTRACT.md). Decisions are logged in [`DECISIONS.md`](DECISIONS.md).

## 1. Goal

A Streamlit web app where a small e-commerce owner uploads marketing campaign data (CSV/XLSX), sees KPIs and charts,
gets rule-based recommendations and asks an AI Marketing Assistant (Gemini + tested Python tools) questions in English or Russian.
All numbers are calculated by Python, never invented by the LLM.

## 2. Current status (15 Dec 2026)

- Repository contains `README.md` and the proposal (`StatMind_AI_Final_Proposal.docx`). No code yet.
- The README roadmap (checkpoint 16 Nov, release 6 Dec) is out of date. **Real deadline: 20 Dec 2026.**
  The schedule below is compressed to 5 working days, so the three modules must be built **in parallel** against the contract.

## 3. Team and branches

| Member | Responsibility | Branch |
|---|---|---|
| Akim Lunara | Data loading, validation, demo dataset, Streamlit UI, integration, evaluation questions & reference answers | `lunara/data-ui` |
| Rustamova Radmila | KPI calculations, comparisons, trends, recommendations, Plotly charts, analytics tests | `radmila/analytics` |
| Doshchanova Tomiris | Gemini client, tools & dispatcher, agent loop, clarification/refusal, evaluation harness & baseline | `tomiris/agent` |

Instructions for Radmila's and Tomiris's coding agents: [`docs/codex/RADMILA.md`](docs/codex/RADMILA.md), [`docs/codex/TOMIRIS.md`](docs/codex/TOMIRIS.md).

## 4. Schedule

| Date | Lunara | Radmila | Tomiris |
|---|---|---|---|
| Tue 15 Dec | **L0** foundation + contract → PR to `main` | Read contract, create branch | Read contract, create branch, check Gemini key/quota |
| Wed 16 Dec | **L1** loader + validator + tests; **L2** demo dataset | `kpi.py`, `compare.py` + tests | `llm_client.py`, `tools.py` + tests (mocked) |
| Thu 17 Dec | **L3** Streamlit UI with labelled stubs; evaluation questions | `trends.py`, `recommendations.py`, `charts.py` + tests | `agent.py` loop, clarification/refusal, tests |
| Fri 18 Dec | **L4** integration after analytics & agent are merged; reference answers | Fix review comments, merge to `main` | Merge to `main`, `evaluation/run.py`, run evaluation |
| Sat 19 Dec | **L5** README, REFLECTION, defence questions | Metrics review, reflection | Metrics report, reflection |
| Sun 20 Dec | Buffer, tag `v1.0`, submission | | |

## 5. Lunara's sessions

- **L0 — Foundation.** PLAN.md, CONTRACT.md, AGENTS.md, DECISIONS.md, `.gitignore`, `.env.example`, `requirements.txt`,
  `pytest.ini`, folder skeleton, shared test fixture, instructions for teammates' agents. *No module code.*
- **L1 — Loading and validation.** `data/schema.py`, `data/loader.py`, `data/validator.py`, `data/filters.py`, `data/summary.py`
  and tests. Error messages understandable for a non-programmer.
- **L2 — Dataset.** `data/generate.py` (fixed seed) → `data/demo_marketing_data.csv`, documented in `data/DATASET.md` as
  **synthetic**. Several channels, campaigns and months with planted patterns: best/worst ROAS channel, efficient vs.
  inefficient campaigns, growing spend, falling conversion rate, a measurable ROAS drop in one week.
  If a public dataset is added, its source and licence go to README.
- **L3 — Interface.** `app.py` + `ui/`: product title and description, CSV/XLSX upload, demo-data button, data preview,
  date/campaign/channel filters, KPI cards, charts, AI Marketing Assistant chat, recommendations, friendly errors.
  Stubs only in `ui/stubs.py`, visibly labelled.
- **L4 — Integration.** Pull merged `main`, connect real `analytics/` and `agent/`, delete stubs, test the full scenario:
  upload → KPIs → charts → question → answer.
- **L5 — Documentation and defence.** README setup/run instructions, REFLECTION material, module explanations,
  likely teacher questions.

## 6. Git workflow

1. Everyone works only in their own branch and only in their own files (see CONTRACT.md §1).
2. Before each commit: `git status`, list of changed files, `pytest` results.
3. Merge to `main` only through a Pull Request reviewed by at least one teammate. No force push.
4. Merge order: L0 foundation → analytics → agent → Lunara's data/UI → integration (L4).
5. After something is merged to `main`, others update with `git fetch` + `git merge origin/main` into their branch.
6. Never commit `.env`, API keys, `.venv/`, evaluation cache.

## 7. Definition of done

- `pytest` passes on `main`.
- `streamlit run app.py` works with the demo dataset and with an uploaded CSV/XLSX.
- Agent answers the checkpoint question "Which channel has the highest ROAS?" with numbers from a tool call.
- 30-question evaluation run, metrics filled in README.
- README, DECISIONS.md, REFLECTION.md, `agent-logs/` filled with real data. Git tag `v1.0`.

## 8. Risks

| Risk | Mitigation |
|---|---|
| Only 5 days left | Parallel work against a fixed contract; UI stubs until merge |
| Gemini quota / model changes | Model name in `.env`; evaluation cache; friendly error in UI |
| Interface mismatch between modules | CONTRACT.md + shared `sample_df` fixture + tests |
| Merge conflicts | Strict file ownership; small PRs |
