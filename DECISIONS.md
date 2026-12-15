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