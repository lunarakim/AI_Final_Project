# REFLECTION — StatMind AI

Short team reflection on AI-assisted development. Facts can be checked in `agent-logs/`, `DECISIONS.md`,
`agent/EVALUATION.md` and the Git history.

## 1. Results

All planned features are done: CSV/XLSX upload with data checks, five KPIs with comparisons, trends and charts,
a Gemini agent that uses eight tested Python tools, clarification and refusal, 419 offline tests, and a test on two
real shops from a public CC BY 4.0 dataset. The stretch goals (anomaly alerts, PDF report) were not done.

| Metric (30 questions) | Target | Agent | Gemini without tools |
|---|---|---:|---:|
| Tool selection | ≥ 85% | 96.0% | N/A |
| Numerical accuracy | ≥ 95% | 96.8% | 4.8% |
| Faithfulness | ≥ 95% | 98.9% | N/A |
| Clarification or refusal | ≥ 80% | 100% | 40% |
| Explanation quality | ≥ 4/5 | 3.27 | 3.35 |

Tools made the numbers reliable, but correct numbers did not make good explanations: the two blind reviewers
preferred opposite systems, and the agent stayed below the 4/5 target. Fuller, less template-like explanations
are the next step.

## 2. What worked

- **A contract before code.** `CONTRACT.md` fixed files, signatures and ownership on day one. Three people with
  three agents worked in parallel, and the modules connected without changing a signature.
- **Rules for agents in the repository** (`AGENTS.md`): own module only, tests for every function, no real
  Gemini calls in tests, no invented results, no keys in Git.
- **Independent checks.** Planted patterns in the synthetic data, hand calculations and independent reference
  answers caught agent mistakes that passing tests did not (`DECISIONS.md`, "Mistakes made by AI coding agents").

## 3. Individual reflections

### Akim Lunara — data, interface, integration, evaluation references (Claude Code)

I worked in sessions L0–L5 and asked the agent to show `git status`, changed files and test results before every
commit; nothing was pushed or merged without my confirmation. The agent was most useful when it checked its own
work in the running app: in the browser it found cut-off KPI numbers, chat messages under the input box and lost
choices after a language switch, which tests had not shown. Scoring the agent against my reference answers
showed two mistakes in my references (Q15, Q27), so we fixed the references, not the agent. Human decisions were
needed for data formats, ownership, API keys and the 60 quality ratings, which I gave myself. I would agree the
evaluation format on day one and test on real data earlier: the public dataset showed that real exports often
have no revenue per channel.

### Rustamova Radmila — analytics engine (Codex)

I used Codex because its explanations helped me follow the Python code one step at a time. I reviewed each plan
and the test results before approving a commit. Codex noticed that the last week of our data had only one day,
which looked like a sudden fall on weekly charts; we added hatched bars and the number of days. I approved a ROAS
warning that wrongly fired for exactly 1.5 because Python calculated `1.65 / 1.10` as `1.4999999999999998`; boundary
tests reproduced it, and a small tolerance fixed it. Next time I would start with examples I can check by hand:
splitting 0.30 of spend into 0.10 and 0.20 exposed a false ranking difference after 202 tests had passed.

### Doshchanova Tomiris — AI agent and evaluation (Codex)

I split my work into small sessions, reviewed each plan and asked for offline tests before live Gemini checks.
After integration, "Which campaign has the worst CPA?" made the assistant ask for dates; Codex helped me trace it
to the difference between ranking and comparing periods. I decided that Gemini only points to fields in tool
results and Python displays the values, so users can check every number. In the first evaluation pass 40 of 60
answers hit the API quota; we kept every other answer and retried only quota failures. Both numeric misses came
from Q17, where the right function used the wrong week. I would test calendar boundaries earlier and ask
reviewers for a short comment on difficult ratings.

## 4. Honesty notes

- The demo data is synthetic and labelled; `data/public/` is derived from a real public dataset with its source.
- Agent logs are copies or verbatim excerpts of real sessions.
- Test results, evaluation numbers and ratings are reported as obtained.
