# Decisions log

Format: date — decision — reason — who decided.

## 15 Dec 2026 (session L0, Lunara with Claude Code)

1. **Interfaces are fixed in `CONTRACT.md`.** — Three members work in parallel with 5 days left; a written contract
   prevents incompatible code. — Lunara (proposal; Radmila and Tomiris to confirm).
2. **CTR and conversion rate are returned as fractions** (0.025), the UI formats them as percent. — README table said
   "× 100%", the proposal said a plain ratio; fractions avoid double multiplication in code and tests. — Lunara.
3. **Zero denominator → `None` (dict/JSON) or `NaN` (DataFrame).** — Proposal says "zero denominators return N/A"; `None`
   is valid JSON for the agent. — Lunara.
4. **Recommendations are rule-based, in `analytics/recommendations.py` (Radmila).** — Recommendations must be based on
   calculated numbers; the agent may explain them but does not invent them. — Lunara.
5. **Branches:** `lunara/data-ui`, `radmila/analytics`, `tomiris/agent`; merge to `main` only via reviewed PR. — Lunara.
6. **Gemini SDK: `google-genai`**, model name configurable via `GEMINI_MODEL` in `.env`. — The older
   `google-generativeai` package is deprecated; a configurable model protects against model changes. — Lunara.
7. **Helper modules `data/filters.py` and `data/summary.py` added to Lunara's area.** — Both the UI filters and the agent
   tools need the same filtering and dataset summary; one implementation avoids duplicates. — Lunara.
8. **Evaluation questions and reference answers are prepared by Lunara**, the harness by Tomiris. — The README requires
   reference answers from a member who did not implement the analytics tools. — Lunara.
9. **Deadline changed to 20 Dec 2026**; README roadmap dates (16 Nov / 6 Dec) are outdated and will be updated in L5. — Lunara.
10. **pandas pinned to `>=2.2,<3.0`.** — A fresh install would pick pandas 3.x, which changes the default string dtype
    and copy semantics; keeping 2.x gives all three members the same behaviour as the contract describes. — Lunara.
11. **Stubs removed in L4; `.env.example` uses `gemini-3.1-flash-lite`.** — `analytics/` and `agent/` are merged, so
    `ui/integration.py` imports them directly and `ui/stubs.py` is deleted. The example model now matches the default
    Tomiris tested in `agent/llm_client.py`; the old value would have overridden it. — Lunara.
12. **Evaluation references are calculated independently.** — `evaluation/make_references.py` builds the 30 questions
    (20 en, 10 ru: 25 factual, 2 clarification, 3 refusal) and their reference values with plain pandas sums from
    the demo CSV, without importing `analytics/` or `agent/`. Values that 2-decimal display would move by more than
    the 1% tolerance of `evaluation/metrics.py` are left out. — Lunara.
13. **No public dataset; evaluation on synthetic data only.** _(Replaced by decision 15.)_ — The proposal planned an independent test on a small
    public marketing dataset. With the 20 Dec deadline it was not added; README (Data, Limitations) and REFLECTION state
    this honestly instead of claiming it. — Lunara.
14. **`jsonschema` added to `requirements.txt`.** — `agent/tools.py` imports it to validate tool arguments, but it was
    only installed indirectly through Streamlit's dependency `altair`; listing it explicitly protects a fresh install. — Lunara.
15. **Independent test on a public dataset after all (replaces 13).** — Conjura MMM dataset (Anderson, 2024,
    figshare, CC BY 4.0): real, anonymised daily data for 93 shops. Sales are not attributed to channels, so
    `data/public_conjura.py` makes one combined "All paid channels" row per day and the README explains that ROAS
    there is a blended ratio. Two shops are kept in `data/public/`; the 36.7 MB original is not committed. — Lunara.

## 18 Dec 2026 (flexible file import, Lunara with Claude Code)

16. **Flexible import of real marketing files, without guessing numbers.** — Real exports (Google Ads, Meta, TikTok,
    Russian Excel tables) name columns differently, so many files were rejected before the agent could be asked
    anything. Changes are only in Lunara's area (`data/`, `ui/`); `analytics/`, `agent/` and the evaluation are
    untouched, so the evaluation results stay valid. — Lunara.
    - More column names are recognised (`Amount spent (USD)`, `Impr.`, `Link clicks`, `Purchases conversion value`,
      `Дата`, `Расход, ₸`, `Выручка`…); text in brackets, punctuation and case are ignored. Only names with one clear
      meaning are listed.
    - A **Match columns** panel lets the user choose which file column holds each value. It is pre-filled with what
      was recognised and opens by itself when something is missing. The user decides; the app never guesses.
    - `campaign` and `channel` may be missing: the whole file is then one campaign / channel with a visible label
      ("All campaigns", "All channels") and a warning. Only labels are added, never numbers.
    - **Count empty number cells as 0** is an option that is off by default. When it is on, every filled cell is
      listed in the notes. We rejected filling gaps with a median or mean: KPIs are calculated from sums, so an
      invented spend or revenue would change ROAS and CPA while looking reliable.
    - `validate_marketing_data` got two optional keyword arguments (`column_mapping`, `fill_empty_numbers`); calls
      without them work as before, so the contract for other modules did not change.
## Mistakes made by AI coding agents and how we caught them

Real cases from the sessions in `agent-logs/` and the individual sections of `REFLECTION.md`. In every case the
mistake was caught by a check, not by trusting the agent's own summary.

| # | Agent mistake | How it was caught | Fix |
|---|---|---|---|
| 1 | The validator stopped after number errors and skipped the logic checks (clicks ≤ impressions, conversions ≤ clicks). | Checking the validator with rows that mix bad numbers and broken logic (L1). | All checks run and report together; `test_logic_errors_reported_even_if_other_rows_have_bad_numbers`. |
| 2 | After integration, a UI test would have called the real Gemini API as soon as a key was present in `.env`. | Reviewing the UI tests while replacing the stubs during L4 integration; no test failed. | The agent is replaced by a fake in all UI tests. |
| 3 | `.env.example` named a different model from the one Tomiris tested, so copying it would have overridden her default. | Comparing `.env.example` with `agent/llm_client.py` (L4). | Example updated to `gemini-3.1-flash-lite` (decision 11). |
| 4 | `jsonschema` was imported by `agent/tools.py` but missing from `requirements.txt`; it only worked because another package installed it. | Checking every import against `requirements.txt` (L5). | Added explicitly (decision 14). |
| 5 | Two of Lunara's reference answers were wrong (Q15 expected a different tool; Q27 expected a channel whose ROAS went up). | Scoring real agent answers against the references and reading every mismatch. | References fixed, agent unchanged. |
| 6 | The first synthetic dataset did not show the planted TikTok trend because random noise was too large. | Tests that check the planted patterns in `data/DATASET.md` (L2). | Budgets scaled so the pattern is stable; generator stays reproducible (seed 42). |
| 7 | After switching between English and Russian, radio buttons lost their selected option. | Clicking through the running app in a browser; tests had passed. | One helper keeps choices per language; a test switches the language and back. |
| 8 | Theme CSS used selectors that did not exist in Streamlit 1.68, so the styles silently did nothing. | Visual check in the browser and inspection of the page structure. | Selectors replaced; style tests added. |
| 9 | A ROAS warning fired for exactly 1.5 because `1.65 / 1.10 = 1.4999999999999998` (Radmila). | Tests with values on the boundary. | Small tolerance in the comparison. |
| 10 | A one-day last week looked like a sudden fall on weekly charts (Radmila). | Looking at the dashboard, not at the numbers. | Hatched bars for incomplete periods; days shown in the tooltip. |
| 11 | "Worst CPA" made the assistant ask for dates instead of ranking campaigns (Tomiris). | Live questions after integration (T7). | Ranking direction clarified in the instructions; tested in English and Russian. |
| 12 | In evaluation question Q17 the agent used the right tool but the wrong calendar week (Tomiris). | Independent reference values in the 30-question evaluation. | Kept as a recorded miss (numerical accuracy 60/62); reported in `agent/EVALUATION.md`. |
| 13 | On phones the chart toolbar covered chart titles and the title block filled the first screen. | Final audit of the app at 375 px width. | Compact title block and no chart toolbar below 640 px. |
| 14 | The CSV separator detection (written in L1 with `csv.Sniffer`) chose the comma for Russian Excel files separated by `;` whose column names contain a comma (`Расход, ₸`), so the whole file became one column. All unit tests passed. | Uploading a Russian-style test file in the browser while testing flexible import (18 Dec). | The separator that splits every line into the same number of columns (the most columns) is chosen; `test_semicolon_file_with_commas_in_column_names`. |