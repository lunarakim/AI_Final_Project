# StatMind AI · Final offline audit

**Decision.** The published scores reproduce from the original files. Four automated targets passed. Explanation quality fell short. The fixes below passed offline checks. No fresh Gemini request, human re-rating or new benchmark was run. The published results must not be attributed to the revised code.

## Scope and evidence

| Snapshot | What it establishes |
|---|---|
| [T5 benchmark](EVALUATION.md) at `cb46473` | Recorded live Gemini answers and tool traces on 30 synthetic questions, followed by two ratings per answer. |
| [Release v1.0](https://github.com/lunarakim/AI_Final_Project/tree/v1.0) at `61c4c86` | Starting point for this audit. All 418 tests passed before edits. |
| Local changes on `tomiris/agent` | 434 tests passed. The ten-question [defence walkthrough](DEFENSE_EN.md) uses scripted model turns and actual Python calculations. No new model accuracy is claimed. |

The synthetic table from seed 42 matched the reference CSV (1,167 rows and eight columns). All 46 archived tool calls were replayed with their **original** arguments and matched their recorded results. This checks the calculations even when the original arguments were wrong. The [input tests](../tests/test_evaluation_inputs.py) and `python -m evaluation.run --check` validate the dataset and reference files.

### Eight-tool checklist

| Tool | Check |
|---|---|
| `describe_dataset` | Inclusive filters, group names, date coverage and empty selections. |
| `calculate_kpis` | Pooled totals, filtered conversions, real zeros versus no matching rows. |
| `kpis_by` | Campaign/channel combinations and consistent grouped results. |
| `rank_by_metric` | Highest and lowest, stable ranking, missing ratios excluded as winners. |
| `compare_periods` | Inclusive A/B windows, percentage points and relative changes. |
| `kpi_trend` | Day, Monday-based week and month aggregation, ISO dates and JSON-safe nulls. |
| `roas_change_contribution` | Contributions sum to the overall ROAS change when both periods have spend. Missing group ROAS remains undefined. |
| `generate_recommendations` | Rule-based evidence, including spend without conversions. |

### Reliability and safety

- The installed Google Gen AI SDK was 3.9.0. The configured default is `gemini-3.1-flash-lite`. Offline tests exercise client construction, complete model turns, function IDs, signatures and disabled automatic execution. Current account access, quota and latency were not checked live.
- The dispatcher uses fixed module paths and validates allowed parameters. The model receives only tool results, history and conversation context during agent operation. The baseline receives the synthetic CSV. Neither mode should be used with sensitive material without permission. Traces include business data and are visible in the UI.
- Tests cover malformed input, missing keys, English and Russian responses, timeouts, access denied, quota exhaustion and retry limits. HTTP 429 and authentication failures do not trigger an immediate retry. A transient service failure gets at most one SDK retry. Technical exceptions stay out of the answer.
- English and Russian clarification, forecast refusal, unsupported causal claims and missing cost data were checked through saved examples or scripted turns. The model still chooses a response status. Offline checks cannot guarantee every future wording will elicit the right decision.
- A local scan of 153 distinct file blobs reachable from the fetched Git refs at audit start found no match for the configured key or the checked API token and private-key patterns. The tracked tree excludes local secrets and the evaluation cache. Pattern matching cannot prove absence of every possible secret.

## Findings and changes

| Case | Reproduction and correction | Remaining boundary |
|---|---|---|
| Q11 | The summary alone returned 630 Black Friday conversions. Instructions now request `calculate_kpis` for totals. If a filtered summary alone supplies the selected totals, Python obtains the KPI result with the same filters and keeps both calls in the trace. The answer still shows 630. | A local follow-up is distinct from a model-selected call. The current tool metric counts successful trace entries, including application follow-ups. It does not isolate planner accuracy. |
| Q17 | The recorded call used 27 Oct–2 Nov and 3–9 Nov. An explicit dated week and its preceding week now resolve to Monday–Sunday before comparison. For 9 November 2026 this gives 2–8 and 9–15 November. Overall ROAS fell from 2.17× to 1.81×. Instagram contributed −0.32 points, with own ROAS falling from 1.53× to 0.20×. | The deterministic rule handles a single recognised anchor in English, Russian or ISO format with a previous-week cue. Explicit pairs of date ranges retain their boundaries. UI filters still apply. |
| Q27 | In October–November, Email had the greatest drop in its own ROAS (9.37× to 8.19×). Facebook contributed most negatively to the overall change (−0.28 points vs Email's −0.03). The renderer includes signed contribution and spend shares even if the model selects only own ROAS fields. | Only selected rows are rendered. Interpretation still depends on the tool and group selected. The diagnosis is descriptive. |
| Q13 | Facebook conversion fell from 3.14% to 2.30%. The new display distinguishes −0.84 percentage points from a −26.81% relative change. The parser accepts the new English and Russian unit labels. | The historic parser mismatch remains in the original 91/92 score. |
| Missing observations | An unmatched filtered revenue request could display a zero. A coverage check now rejects absent rows and preserves actual zero revenue. Undefined group ROAS can be shown as unavailable beside a valid contribution. | No numeric imputation is used to fill missing ratios. |

The calendar fix preserves the original model turn including any Gemini signatures, passes the applied dates to the model and logs the actual Python arguments. The advice no longer treats a plain conversion count as a conversion rate. A causal refusal no longer asserts an association without evidence.

## Score audit and interpretation

The original response digest matched the [published SHA-256](EVALUATION.md). In a temporary copy the scorer reproduced the complete stored metrics, including ratings. All 20 non-quota responses from the first pass were retained. Forty HTTP 429 slots were retried separately. There were 60 final answers. This does **not** imply 60 API calls because tool rounds and retries consume additional requests.

| Check | Recalculated result |
|---|---|
| Expected successful calls in order, extra calls allowed | 24/25 = 96.0% |
| Expected numbers within the greater of 1% relative error and 0.000001 absolute error | Agent 60/62 = 96.8%, baseline 3/62 = 4.8% |
| Detected numbers supported by tool results at display precision | 91/92 = 98.9%. Baseline has no tool trace. |
| Correct clarification/refusal status with no detected number | Agent 5/5, baseline 2/5. Status alone matched 3/5 for baseline because Q20 mentioned a year. |
| Means across 30 equally weighted pairs of scores | Agent (72 + 124)/60 = 3.27. Baseline (123 + 78)/60 = 3.35. |

The README, team reflection, Lunara's defence guide and agent report agree after rounding. Differences in wording matter. The strict refusal rule detects numbers, including incidental years. The automatic parser is sensitive to free-form labels. It missed some distinctions in the text. The synthetic comparison and the separate [public check](../data/public/README.md) answer different questions. Shop A has blended revenue and no channel-level attribution.

**Why the quality target was missed.** The agent needed 240 total points for 4/5 and received 196. R1 averaged 2.40 for the agent, R2 averaged 4.13. They differed by at least two points on 20 of 30 agent answers and 18 of 30 baseline answers. Neither provided written comments. R1 selected her own scores with Claude Code presenting and recording them. The coordinator reports R2 worked without AI assistance. Codex helped with forms and aggregation. The scores provide no direct evidence of the reviewers' motives.

There are observable limitations worth testing. Nineteen of 30 agent answers had at most 20 whitespace-separated words, compared with zero baseline answers. Q17 used the wrong time window, Q27 omitted contributions, and Q30 did not name missing cost data. These are plausible improvement areas. They cannot establish that brevity or any single error caused the ratings. The 0.08-point gap is descriptive, with opposing reviewer preferences.

## Offline reproduction

From the repository root in the activated environment

```powershell
python -m evaluation.run --check
python -m pytest -ra
python -X utf8 -m pytest -q -s tests/test_agent.py::test_defence_demo
```

The [agent tests](../tests/test_agent.py) and [dispatcher tests](../tests/test_tools.py) require no Gemini key. For any later live comparison, first record the committed revision, model, seed, prompts, request settings and quota policy. Use a separate fresh run, preserve failed attempts, and repeat the blinded review on the new answers. Do not overwrite the original forms or reuse old ratings for new text.
