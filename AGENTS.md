# AGENTS.md — rules for coding agents

These rules apply to every AI coding agent used in this repository (Claude Code, Codex, OpenCode, GitHub Copilot)
and to the humans who run them.

## Read first

1. [`CONTRACT.md`](CONTRACT.md) — file names, function signatures, return values, ownership. **Mandatory.**
2. [`PLAN.md`](PLAN.md) — schedule and sessions.
3. [`DECISIONS.md`](DECISIONS.md) — decisions already made.
4. Personal instructions: [`docs/codex/RADMILA.md`](docs/codex/RADMILA.md), [`docs/codex/TOMIRIS.md`](docs/codex/TOMIRIS.md).

## Project facts

- Python 3.11+, Streamlit, pandas, NumPy, Plotly, Gemini API (`google-genai`), pytest.
- Data schema: `date, campaign, channel, impressions, clicks, ad_spend, conversions, revenue`.
- KPIs: `ctr`, `conversion_rate` are **fractions** (0.025, not 2.5); `cpc`, `cpa` are money; `roas` is a ratio.
  Zero denominator → `None` / `NaN`. Group KPIs come from summed numerators and denominators.

## Rules

1. **Stay in your module.** Only edit files the current member owns (CONTRACT.md §1). Never rewrite or delete another member's code.
2. **Do not change the contract on your own.** If a signature must change, stop and tell the human; the change goes through a PR to `CONTRACT.md` + `DECISIONS.md`.
3. **Plan before code.** For any non-trivial task, write a short plan first and let the human approve it.
4. **Tests.** Every public function gets pytest tests, including empty-data and invalid-input cases.
   Run `pytest` before proposing a commit. Tests must not call the real Gemini API.
5. **Honest results.** Never invent test results, errors, metrics, logs or data. Report failures as they are.
6. **Synthetic data is labelled synthetic.** Never present it as real company data. Public datasets need a source and licence.
7. **Secrets.** Never commit `.env`, API keys, passwords, `.venv/` or caches. Keys are read from environment variables only.
8. **Safety of the agent.** No `eval`, `exec` or arbitrary code execution from LLM output. The LLM only calls whitelisted tools.
9. **User-facing errors** must be understandable for a non-programmer: say what is wrong and how to fix it
   (e.g. "Column `clicks` is missing. Add it to your file.") — no raw tracebacks in the UI.
10. **Git.** Work in your own branch, small commits with clear messages, no force push, no merge to `main` without a reviewed PR
    and the owner's permission. Show `git status`, changed files and test results before committing.
11. **Explain.** The code author must be able to defend it. Keep code simple, add short docstrings, explain important steps
    in plain language to the human.
12. **Logs.** Save real agent session logs (exported transcripts or copied conversations) to `agent-logs/` — see `agent-logs/README.md`.

## Commands

```bash
pip install -r requirements.txt   # install dependencies (inside .venv)
pytest                            # run all tests
python -m data.generate           # create demo dataset
streamlit run app.py              # run the app
python -m evaluation.run          # run evaluation (uses Gemini API)
```
