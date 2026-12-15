# REFLECTION — StatMind AI

Team reflections on AI-assisted development and on the project results.
Each member writes their own section. Facts below can be checked in `agent-logs/`, `DECISIONS.md` and the Git history.

## 1. Results against the goals

| Goal (from the proposal) | Status |
|---|---|
| CSV/XLSX upload with schema and data-quality checks | Done (`data/`) |
| Five KPIs, channel/campaign/period comparison, trends, charts | Done (`analytics/`) |
| Tool-use agent with clarification and refusal | Done (`agent/`) |
| 30-question evaluation with baseline comparison | Done: agent met 4 of 5 targets; explanation quality 3.27/5 missed the 4/5 target (`agent/EVALUATION.md`) |
| Unit and numerical tests | Done (`pytest`; the suite never calls the real Gemini API) |
| Independent test on a public dataset | Done on a small scale: 2 real shops from a CC BY 4.0 dataset, 7 agent questions (`data/public/README.md`) |
| Stretch goals (anomaly alerts, PDF report) | Not done |

**Evaluation results** (30 questions, `gemini-3.1-flash-lite`, full report in `agent/EVALUATION.md`):

| Metric | Target | Agent | Baseline (Gemini without tools) |
|---|---|---:|---:|
| Tool-selection accuracy | ≥ 85% | 96.0% | N/A |
| Numerical accuracy | ≥ 95% | 96.8% | 4.8% |
| Faithfulness | ≥ 95% | 98.9% | N/A |
| Correct clarification or refusal | ≥ 80% | 100% | 40% |
| Explanation quality | ≥ 4/5 | 3.27/5 | 3.35/5 |

**Our interpretation.** Tools did what we built them for: the numbers became reliable (60 of 62 reference values against 3 of 62 without tools), and the agent asked for clarification or refused exactly when it should. Correct numbers alone did not make the answers good explanations. The two blind reviewers disagreed strongly (one preferred the agent, the other the baseline), and the agent's average stayed below our 4/5 target. The next step would be fuller, less template-like explanations built on the same verified numbers.

## 2. What worked in the way we used AI coding agents

- **A shared contract before any code.** `CONTRACT.md` fixed file names, function signatures, return formats and ownership on the first day. Three members with three different agents (Claude Code, Codex, Codex) then worked in parallel, and the interface connected to the real analytics and agent without changing a single signature.
- **Rules for the agents in the repository** (`AGENTS.md`, `docs/codex/`): stay in your own module, write tests for every public function, never call the real Gemini API in tests, never invent results, never commit keys. The same rules applied to every tool.
- **Small branches and reviewed pull requests.** Each member worked in their own branch and merged into `main` through pull requests.
- **Checking AI output against independent numbers.** The synthetic dataset has planted patterns with documented values (`data/DATASET.md`); KPIs, charts, agent answers and evaluation references were all compared with them.

## 3. Problems and what we learned

_Each member adds their own examples in their section below._

## 4. Individual reflections

### Akim Lunara — data, interface, integration, evaluation references (Claude Code)

_Draft prepared together with Claude Code from the session log; reviewed and edited by Lunara._

**What I asked the agent to do and how.** I worked in sessions L0–L5 (contract and plan, loader and validator, synthetic data, Streamlit interface, integration, documentation) plus the evaluation questions. Before every commit the agent had to show `git status`, the changed files and the test results, and nothing was committed, pushed or merged without my confirmation.

**Where the agent helped most.**
- It turned the course requirements into a contract and a plan that the whole team could follow.
- It checked its own work in the running app, not only in tests: in the browser it found truncated KPI numbers, cut-off example buttons and chat messages appearing under the input box, and fixed them.
- It found problems that tests alone did not show:
  - the validator skipped logic checks when there were other number errors;
  - after integration, the chat test would have called the real Gemini API as soon as an API key was added;
  - `.env.example` named a model that would have overridden the model Tomiris tested;
  - `jsonschema` was used by the agent but missing from `requirements.txt`.
- When the agent's answers were scored against my reference answers, two mistakes turned out to be **in my references**, not in the agent (Q15 expected a different tool; Q27 expected a channel whose ROAS went up). We fixed the references, not the agent.

**Where a human decision was needed.**
- Choices the agent could not make: CTR as a fraction or a percentage, who owns recommendations, branch names, whether to use a public dataset.
- Anything with an API key: I added keys to `.env` myself. My own Google project had no free Gemini tier (error 403), so for testing I used Tomiris's key.
- The explanation-quality rating: I rated all 60 answers myself; the agent only showed the answers and copied my scores into the file, without saying which answer came from which system.

**What went wrong or took longer than expected.**
- The first version of the synthetic data did not show the planted TikTok trend because of random noise; budgets had to be scaled up before the pattern was stable.
- A model name copied together with an API key (`gemini-2.5-flash-lite`) was no longer available to new users, and the assistant failed until the model line was changed.
- The interface first used labelled placeholders for analytics and the agent. This let me build and test the whole page early, but it meant one more integration step.

**What I would do differently.**
- Agree on the evaluation format (reviewer forms, output files) as part of the contract on day one, together with the code that produces it.
- Test on a real or public dataset early, not only on synthetic data. When we finally did (two shops from a public dataset), the validator caught an anomaly in the source data, and we learned that real exports often have no per-channel revenue at all — something our synthetic data never showed.

### Rustamova Radmila - analytics engine (Codex)

**How I used Codex.** I chose paid access to Codex because its explanations helped me follow the Python code and work through a lot of information one step at a time. I asked it to build the KPI calculations, comparisons, trends, recommendations and Plotly charts. I reviewed each plan and asked to see the test results before approving a commit.

**Where it helped most.** The last week in our synthetic dataset contained only one day, 30 November. On a weekly chart, that short bar could easily look like a sudden fall in revenue. Codex spotted this while checking the dashboard. We added stripes to bars for incomplete periods and showed the number of days in the tooltip.

**A decision I made and a mistake we caught.** I approved a warning for campaigns whose ROAS was more than 25% below the benchmark for paid campaigns. With a benchmark of 2, a ROAS of exactly 1.5 should pass. The first version flagged it because Python calculated `1.65 / 1.10` as `1.4999999999999998`. Two tests reproduced the rounding problem for ROAS and CPA. Both passed after Codex added a small tolerance to the comparisons.

**What I would do differently.** I would start with examples where I know the answer by hand. One test I would include from day one is whether splitting 0.30 of ad spend into 0.10 and 0.20 changes the ranking of two otherwise identical channels. That example exposed a false difference even after 202 tests had passed.

### Doshchanova Tomiris — AI agent and evaluation (Codex)

_Draft prepared with Codex from my development logs and the recorded evaluation._

**What I asked the agent to do and how.** I split my work into small sessions. I asked Codex to build the Gemini client, connect eight approved analytics functions, and test how the assistant handles missing information. Before each implementation session I reviewed the plan. I asked for offline tests first, then checked the system with live Gemini requests on our synthetic data.

**Where the agent helped most.** After integration, the question “Which campaign has the worst CPA?” made the assistant ask for dates. Codex helped me reproduce the problem and trace it to the distinction between ranking campaigns and comparing periods. We clarified the instructions and tried both English and Russian questions. On the full demo dataset, “worst CPA” and “highest CPA” both returned Brand Awareness at 158.75. Asking why CPA had worsened still required comparison dates.

**Where a human decision was needed.** I wanted users to be able to check the numbers behind an answer. Gemini selects a tool and points to fields in its result. Python checks those references and displays the values. For the evaluation, two reviewers scored the answers with system names hidden. I kept both sets of scores even when the reviewers disagreed. The agent averaged 3.27/5 for explanation quality and the baseline averaged 3.35/5. We missed our target of 4/5. Without written comments, I cannot say why the reviewers preferred different systems.

**What went wrong or took longer than expected.** In the first evaluation pass, 40 of the 60 answer slots hit the API quota. We kept the other 20 responses, including wrong answers, and retried only the quota failures with pauses. The agent matched 60 of 62 reference numbers. Both misses came from Q17. It used the right function but treated 9 November as the end of the week instead of the start. Checking the calculation alone would have missed that mistake.

**What I would do differently.** I would test calendar boundaries and ambiguous wording earlier. I would also have the reviewers practise on a few separate examples before scoring independently and ask for a short explanation of each difficult rating. That would help us distinguish a factual error from an explanation that was accurate but hard to use.

_Copied without changes from `agent/REFLECTION_TOMIRIS.md` (Tomiris, T8)._

## 5. Honesty notes

- The demo data is synthetic and labelled as such. The files in `data/public/` are derived from a real public dataset (CC BY 4.0) and say so, with the source.
- Agent logs in `agent-logs/` are copies or verbatim excerpts of real sessions, not reconstructed conversations.
- Test results, evaluation numbers and ratings are reported as they were obtained.
