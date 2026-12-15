# StatMind AI · Agent and baseline evaluation

**15 December 2026 · Automated and human evaluation complete**

**Audit note.** The figures below describe the original experiment. See the [offline audit](FINAL_AUDIT.md) for later regression checks, reviewer assistance and the distinction between this benchmark and the separate public-data check.

On 30 fixed questions about a synthetic marketing dataset, the agent matched **60 of 62 reference values**. The same Gemini model reading a CSV without tools matched **3 of 62** under the automatic scoring rules. The agent met all four automated targets. Free-form answers were harder for the scorer to parse, especially for the baseline. The gap measures the two pipelines as scored on this dataset. It cannot be attributed to tool access alone.

Human reviewers gave the agent **3.27/5** and the baseline **3.35/5** for explanation quality. The agent fell short of the 4/5 target. The reviewers favoured opposite systems, so the small difference in means should be interpreted cautiously.

## Results

| Measure | Tool-using agent | Gemini without tools | Agent target |
|---|---:|---:|---:|
| Expected tools in order | 24/25 · **96.00%** | N/A | ≥85% |
| Numerical accuracy | 60/62 · **96.77%** | 3/62 · **4.84%** | ≥95% |
| Faithfulness to tool output | 91/92 · **98.91%** | N/A | ≥95% |
| Correct clarification or refusal, strict | 5/5 · **100%** | 2/5 · **40%** | ≥80% |
| Explanation quality, two human raters | 196/60 · **3.27/5** | 201/60 · **3.35/5** | ≥4/5 |

**How to read the denominators.** The 25 factual questions contain 62 expected numerical values. Each value counts once. The other five prompts require two clarifications and three refusals. The agent made 92 numerical claims detected by the scorer, including supporting figures beyond the reference keys. Only the agent has a tool trace.

### Examples from the recorded answers

| Question | Independent reference | Agent | Baseline |
|---|---:|---:|---:|
| Q01 · Overall ROAS | 2.461239× | 2.46× | 3.52× |
| Q02 · Total ad spend | 160,335.92 | 160,335.92 | 54,848.51 |
| Q04 · Highest channel ROAS | Email, 8.979658× | Email, 8.98× | Email, 7.57× |
| Q11 · Black Friday conversions | 630 | 630 | 568 |
| Q25 · Instagram spend in November | 15,999.24 | 15,999.24 | 5,118.82 |

Q04 illustrates why selecting the right channel and reporting the right amount are separate checks. Both systems identified Email, but only the agent returned its ROAS within tolerance.

## Experiment

- **Version.** [Commit cb46473](https://github.com/lunarakim/AI_Final_Project/tree/cb46473a18d28a8d8785703038e24d4dd8f15f4d), Python 3.13.14, `google-genai` 3.9.0, `gemini-3.1-flash-lite`.
- **Inputs.** [30 questions](../evaluation/questions.json), 20 English and 10 Russian. The [synthetic dataset](../data/DATASET.md) contains 1,167 rows from September through November 2026. The seed-42 table matched the CSV used by the [independent reference generator](../evaluation/make_references.py). The generator uses pandas without importing the analytics or agent modules. It excludes values for which display rounding alone would exceed the scoring tolerance.
- **Agent.** Gemini selected from eight validated functions. Python calculated the figures and rendered the selected evidence. The agent allowed up to five tool rounds with temperature 0 and a 120-second timeout per model turn.
- **Baseline.** The same model received the same question and the full table as CSV in one text request, with no tools, SDK generation defaults and a 30-second timeout. Neither system received [reference answers](../evaluation/reference_answers.json). Input format, instructions, number of model turns and timeouts differed.
- **Recovery.** In the first pass, 40 of 60 answer slots hit HTTP 429. The team preserved all 20 other responses, including incorrect answers. Only quota failures were retried, with spacing between requests. The first non-quota result for each slot was retained. The final set has 30 paired questions and zero execution errors. Scores describe the completed set and do not measure first-pass availability.

## Scoring and limitations

The [scorer](../evaluation/metrics.py) accepts extra diagnostic calls if the required successful calls appear in order. Numerical accuracy requires a matching label, any specified group, the correct status and a value within `max(0.01 × |reference|, 0.000001)`. Missing or unrecognised values count as misses. Faithfulness checks detected figures against successful tool results within display precision. A matching number alone cannot validate the choice of dates or interpretation.

For the shared reference check, **60/62** of the agent's matched claims and **1/37** of the baseline's matched claims agreed at display precision. Another 30 and 181 detected numbers respectively lacked a matching reference key. These counts include incidental numbers and additional facts. They are not counts of fabricated claims. The shared check uses different denominators and a different tolerance from numerical accuracy.

| Case | What the automatic score misses |
|---|---|
| Q11 | The agent returned the correct 630 conversions through `describe_dataset`. The reference required `calculate_kpis`, so tool selection lost one point. |
| Q13 | The agent's −26.81% relative conversion-rate change matches `conversion_rate_change_pct`. The parser compared it with the absolute change of −0.84 percentage points. The original 91/92 score is retained. |
| Q17 | The agent correctly called `roas_change_contribution` but compared 27 Oct–2 Nov with 3–9 Nov. The intended weeks were 2–8 Nov and 9–15 Nov. Both Instagram reference values were missed. |
| Q20 | The baseline refused the forecast. The strict scorer detected the year 2026 as a number, so it rejected the refusal. Status alone matched in 3/5 ambiguous or unsupported questions for the baseline. |
| Q27 | The agent reported channel ROAS levels and omitted contribution sizes. It matched the reference numbers. Completeness still needs human judgement. |

The strict clarification/refusal rule requires both the correct status and no detected number. Overall status accuracy, including the factual questions, was 30/30 for the agent and 28/30 for the baseline. A status of `ok` does not establish numerical correctness.

## Human evaluation

Both reviewers rated all 60 answers using the [five-point protocol](MANUAL_REVIEW_RU.md). The forms hid system names and varied the A/B order. Writing style could still reveal the source. Each rating combined correctness, completeness, clarity and support for claims. Every answer received two scores. We averaged the two ratings per answer, then the 30 question means per system. No scores were excluded or adjusted.

R1 chose the ratings herself. Claude Code displayed the form items in A/B order and transcribed her scores, as recorded in the [session log](../agent-logs/lunara_L0-L5_2026-12-15_claude-code.md#L1976) and [team reflection](../REFLECTION.md). According to the project coordinator, R2 scored independently without an AI assistant. Codex helped prepare the forms and aggregate the exported scores. The numerical ratings came from the two reviewers.

| Reviewer | Agent | Baseline |
|---|---:|---:|
| R1 | 72/30 = 2.40 | 123/30 = 4.10 |
| R2 | 124/30 = 4.13 | 78/30 = 2.60 |
| Both | **3.27** | **3.35** |

Ratings differed by at least two points for 20 of 30 agent answers and 18 of 30 baseline answers. Neither reviewer supplied written comments. The ratings alone cannot explain why the preferences differed. The baseline led by 0.08 points on average, with no consistent preference across reviewers.

## Reproduction and audit

From the project root with the virtual environment active, validate the files and run the input tests offline.

```powershell
python -m evaluation.run --check
python -m pytest tests/test_evaluation_inputs.py -q
```

For a new experiment, configure Gemini as described in the [setup guide](README.md) and run `python -m evaluation.run --fresh`. This consumes API quota. A fresh run can produce different answers. The regular runner caches errors too. The selective recovery above was a separate step. With the original cache available, `python -m evaluation.run --offline` recomputes the latest completed run using the current reference files and ratings.

The original and recovered runs are stored locally under `evaluation/cache/`, excluded from Git. The completed run ID is `858383070e72b4c032b2-20261215115649640043`. The SHA-256 digest of its `responses.json` is `6fe88e6d9d1b10db1dc4cc6cb12cbda489433893d54db4d955c83bb8eaeced47`. Human scores are stored separately in `review/summary_20261215_132909_662497/`. The original offline report still contains blank rating forms. This 30-question benchmark used synthetic data. The [separate public-data test](../data/public/README.md) used different questions and did not repeat this paired benchmark.
