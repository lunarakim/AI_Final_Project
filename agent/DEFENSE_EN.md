# StatMind AI · Tomiris's defence guide

## Individual speech · about 90 seconds

I’m Tomiris Doshchanova. I developed the Gemini integration, the tool-calling agent and the evaluation pipeline for our marketing analytics project at Narxoz University. Lunara built the data and interface modules, and Radmila implemented the analytics.

Suppose a business owner asks which channel had the highest return on ad spend. Gemini requests a ranking by channel. Python checks the request, calculates the ratio from total revenue and total spend, and sorts the results. On our synthetic data Email leads at 8.98 times. That is historical revenue per unit of advertising spend. It does not tell us what would happen if we increased the budget.

I used Codex to help implement the interfaces, test failures and reproduce mistakes. One example was a question about the week of November ninth. The agent chose the right tool but compared the wrong dates. The new offline test checks Monday-to-Sunday boundaries before the calculation.

We compared both systems on thirty questions. The automated scorer matched sixty of sixty-two reference values for the agent and three for Gemini reading the CSV. The scoring method is sensitive to wording. Two reviewers rated explanation quality at 3.27 out of five for our agent and 3.35 for the baseline. We missed our target of four. I would next test explanations that show the evidence, clarify uncertainty and suggest a practical check, then have the new answers rated independently.

## The pipeline in plain language

The Streamlit interface passes the user's question, history and filtered table to `ask_agent`. The Gemini API carries messages between the application and Google's model. Function calling lets the model request a named function and structured arguments. Python validates and executes the request, returns a result linked to the call ID, and lets the model request more evidence. The model identifies a result, row and fields. Python formats the visible figures. The UI can display the trace.

For example, `rank_by_metric(group_by="channel", metric="roas", ascending=False, top_n=1)` selects the highest group. The baseline uses the same Gemini model with the entire synthetic CSV as text and no analytical tools. It has a different prompt, timeout and request budget. We compared complete workflows.

## Ten verified demo questions

Use the full synthetic demo, seed 42, with filters reset. The table gives expected results from offline calculations with scripted model decisions. Questions are translated here where needed. The original bilingual wording is in the test. Q17 and Q27 show the revised behaviour. The archived live answers had limitations.

| ID | Question | Expected answer |
|---|---|---|
| Q01 | What is our overall ROAS? | 394,624.95 / 160,335.92 = **2.46×**. |
| Q03 | What are the overall CTR and conversion rate? | **1.75%** and **2.80%** respectively. |
| Q04 | Which channel has the highest ROAS? | **Email, 8.98×**. Check spend volume before making a budget decision. |
| Q11 | How many conversions did Black Friday generate? | **630** conversions. |
| Q13 | How did Facebook conversion rate change from September to November? | **3.14% to 2.30%**, down **0.84 percentage points**, a **26.81%** relative drop using unrounded rates. |
| Q15 | Which week had the lowest ROAS? | Week starting **9 November 2026**, **1.81×**. |
| Q17 | Why did ROAS fall in the week of 9 November 2026 versus the week before? | **2–8 vs 9–15 November**, overall **2.17× to 1.81×**. Instagram contributed **−0.32 points**, its ROAS fell **1.53× to 0.20×**. A driver in the decomposition is not proof of causation. |
| Q21 | What is the overall CPA? | **31.10** per conversion in the dataset's currency. |
| Q22 | Which campaign had the highest CPA? | **Brand Awareness, 158.75**. |
| Q27 | Which channels reduced overall ROAS most from October to November 2026? | Facebook **−0.28** points, Email **−0.03**, TikTok **−0.03**. Email's own ROAS fell most. Its share of spend was small. |

## Demo plan and fallback

Start with Q04. Expand **Tools used**, locate the ranking and verify the first row. Follow with Q11 and Q27. Ask “Which channel performed best?” to demonstrate clarification, then request a revenue forecast to demonstrate refusal. A live model may choose different calls. Confirm the available quota before using it.

If Gemini is unavailable, say “I’ll show an offline replay with scripted model decisions and real analytics.” From the repository root on Windows run

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pytest -q -s tests/test_agent.py::test_defence_demo
```

If the environment also fails, use the [recorded T4 transcript](../agent-logs/tomiris_T4_2026-12-15_codex.md), [published results](EVALUATION.md) and [audit](FINAL_AUDIT.md). Identify the dates, version and limitations of the recorded run. Do not show API keys or personal rating files.

## Examiner questions and answers

**1. What did you implement?**

I implemented the Gemini client, tool dispatcher, agent loop, evidence rendering and evaluation runner. I also helped build the blind review workflow.

**2. How did you use Codex?**

I divided the work into sessions, approved plans and checked diffs, tests and live examples. Codex helped draft code, reproduce failures and write regression tests. I remain responsible for the implementation.

**3. What is the difference between Gemini and Codex here?**

Codex assisted development. Gemini interprets a user's question while the application runs.

**4. Where is the AI in this system?**

Gemini interprets natural language, chooses tools and arguments, and selects evidence or a reason to ask for clarification or refuse.

**5. What is an API?**

An API defines how programs exchange requests and responses. Our Python client uses Google's SDK to send content and receive structured model turns.

**6. What is function calling?**

The model returns a function name and arguments. Our code checks and executes that request and sends back a function response with the matching ID.

**7. Why eight tools?**

They cover dataset inspection, totals, grouping, ranking, period comparison, trends, contribution and recommendations. They use common filters.

**8. Can Gemini run Python or SQL?**

The dispatcher accepts only fixed tool names and validates arguments. It never executes model text as Python, SQL or shell commands.

**9. Why a five-round cap?**

It bounds the number of tool rounds. A round may contain multiple calls. One last model response is allowed after the fifth round. Retries also consume time and quota.

**10. What does the UI receive?**

AgentResponse holds answer, status, tool_calls and charts. The current agent leaves charts empty. The dashboard builds its own figures.

**11. How do you handle a follow-up?**

History supplies context. The agent needs current evidence from the selected table before returning a factual answer.

**12. How do filters work?**

The UI first selects rows. Python applies additional tool filters inside that selection. Both date endpoints are inclusive.

**13. What is the difference between zero and missing?**

A row can record zero conversions. When conversions are zero, CPA is undefined. An empty filtered selection does not establish zero revenue.

**14. How are the five KPIs computed?**

CTR is clicks/impressions, CPC is spend/clicks, conversion rate is conversions/clicks, CPA is spend/conversions, and ROAS is revenue/spend.

**15. Why sum first?**

A simple average gives a small row and a large row equal weight. The overall ratio uses the sum of each side of the ratio.

**16. Does a higher CPA mean better performance?**

Higher CPA means more spend per conversion. Lower is usually preferable when conversion value and measurement are comparable.

**17. How do you handle ambiguous questions?**

For “Which channel is best?” ask which KPI defines success. A simple ranking with a named KPI needs no date clarification when the current selection is intended.

**18. Can you forecast sales or prove causality?**

The tools analyse historical observations. A forecast needs a validated forecasting method. Causal claims require an appropriate study design, such as a controlled experiment.

**19. What does the trace prove?**

It records names, accepted arguments and results, including local follow-ups. It supports verification of values. It cannot prove that a selected time window answers the question.

**20. What did Q11 teach you?**

The summary returned the correct 630, but the reference expected calculate_kpis. The revision requests the KPI tool and checks a filtered total locally when necessary.

**21. What went wrong in Q17?**

The model treated 9 November as a week end. The two windows should be 2–8 and 9–15 November 2026. Python now resolves recognised previous-week comparisons from a dated anchor.

**22. How is Q27 different from a simple comparison?**

A channel's own ROAS is its revenue divided by its spend. Its contribution is the change in its revenue divided by total spend in each period. This incorporates spending mix.

**23. Why can Email fall more but contribute less?**

Email's ROAS fell from 9.37× to 8.19×, but its spending share stayed below 2%. Facebook accounted for roughly a third of spend. The contributions were about −0.03 and −0.28 points respectively.

**24. Why are percentage points important?**

A fall from 3.14% to 2.30% is 0.84 percentage points. The relative drop divides the change by the original rate and is 26.81% using unrounded data.

**25. What was the baseline?**

The same model received the full synthetic table as CSV text and each question without analytical tools. Neither pipeline saw the answer key.

**26. How independent are the references?**

Lunara computed them from the CSV with separate pandas code. The reference generator does not import the analytics or agent modules. Shared data assumptions can still introduce errors.

**27. What is tool-selection accuracy?**

Successful expected tool calls must occur in order. Additional calls are allowed. The agent passed 24 of 25 factual cases, or 96%. It measures the recorded workflow, including local follow-ups.

**28. What is numerical accuracy?**

It counts reference numbers matched by label, group and value. The tolerance is 1% relative with an absolute floor of 0.000001. Results were 60/62 and 3/62. These are values, not questions.

**29. What is faithfulness?**

The scorer linked 91 of 92 detected agent claims to successful tool outputs within display precision, or 98.9%. The baseline has no comparable tool trace.

**30. What is the difference between accuracy and faithfulness?**

A value can match a real calculation for the wrong week. It can be grounded in the trace and still miss the reference for the requested week.

**31. How did you score clarification and refusal?**

Five prompts expected one of those statuses and no detected number. The agent passed 5/5, baseline 2/5. The baseline matched 3/5 statuses, but a year in Q20 triggered the strict check.

**32. How was explanation quality calculated?**

Two people rated each of 60 answers from 1 to 5 for correctness, completeness, clarity and support. The average of the 30 pairs was 196/60 = 3.27 for the agent and 201/60 = 3.35 for the baseline.

**33. Did AI assign the ratings?**

R1 chose her scores. Claude Code presented the answers and recorded her choices. R2 rated without AI assistance according to our team. Codex helped prepare the forms and aggregate the exports. System identities were hidden, though writing styles differed.

**34. Why did the agent miss 4/5?**

The total was 196 points and the threshold was 240. Reviewers gave opposite preferences and no comments. Short answers and omitted context are plausible concerns. We cannot claim they caused the ratings.

**35. What happened during quota exhaustion?**

Forty of sixty answer slots initially hit HTTP 429. We preserved the other twenty and retried only quota failures with pauses. Model turns and retries mean the API request count exceeds the number of final answers.

**36. How are secrets and data protected?**

The key comes from environment settings or a local ignored file. Exceptions are translated into safe messages. Questions, history and analytics results can still leave the machine. Use authorised data only.

**37. What if the API is unavailable?**

Show the recorded T4 example or run the scripted offline demo. Label it clearly. Tests cover 403, 429, 503 and 504. A test cannot confirm current account quota.

**38. Did you test real data?**

The team ran a separate public-data check. Shop A had five correct numeric responses. Sales lacked channel attribution, so ROAS was blended. Shop B failed validation. Those cases are outside the 30-question benchmark.

**39. What is the biggest limitation of the comparison?**

One model and one synthetic benchmark cannot establish general performance. Different prompts, timeouts, context and the numeric parser can affect the gap. The 0.08 human-score difference does not show a consistent preference.

**40. What would you improve next?**

I would test new calendar phrasing, label missing context, compare explanation styles on unseen examples and collect reviewer comments. A fresh run would have a separate version, cache and ratings.
