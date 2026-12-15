# REFLECTION — StatMind AI

Team reflections on AI-assisted development and on the project results.
Each member writes their own section. Facts below can be checked in `agent-logs/`, `DECISIONS.md` and the Git history.

## 1. Results against the goals

| Goal (from the proposal) | Status |
|---|---|
| CSV/XLSX upload with schema and data-quality checks | Done (`data/`) |
| Five KPIs, channel/campaign/period comparison, trends, charts | Done (`analytics/`) |
| Tool-use agent with clarification and refusal | Done (`agent/`) |
| 30-question evaluation with baseline comparison | Questions, references, runner and blind rating done; final numbers in the evaluation report |
| Unit and numerical tests | Done (`pytest`; the suite never calls the real Gemini API) |
| Independent test on a public dataset | Done on a small scale: 2 real shops from a CC BY 4.0 dataset, 7 agent questions (`data/public/README.md`) |
| Stretch goals (anomaly alerts, PDF report) | Not done |

_Evaluation numbers: to be added from the final evaluation report (Tomiris), together with the team's interpretation._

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

### Rustamova Radmila — analytics engine (Codex)

_To be written by Radmila._

### Doshchanova Tomiris — AI agent and evaluation (Codex)

_To be written by Tomiris._

## 5. Honesty notes

- All data in the project is synthetic and labelled as such.
- Agent logs in `agent-logs/` are copies or verbatim excerpts of real sessions, not reconstructed conversations.
- Test results, evaluation numbers and ratings are reported as they were obtained.
