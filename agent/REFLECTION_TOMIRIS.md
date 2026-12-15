### Doshchanova Tomiris — AI agent and evaluation (Codex)

_Draft prepared with Codex from my development logs and the recorded evaluation._

**What I asked the agent to do and how.** I split my work into small sessions. I asked Codex to build the Gemini client, connect eight approved analytics functions, and test how the assistant handles missing information. Before each implementation session I reviewed the plan. I asked for offline tests first, then checked the system with live Gemini requests on our synthetic data.

**Where the agent helped most.** After integration, the question “Which campaign has the worst CPA?” made the assistant ask for dates. Codex helped me reproduce the problem and trace it to the distinction between ranking campaigns and comparing periods. We clarified the instructions and tried both English and Russian questions. On the full demo dataset, “worst CPA” and “highest CPA” both returned Brand Awareness at 158.75. Asking why CPA had worsened still required comparison dates.

**Where a human decision was needed.** I wanted users to be able to check the numbers behind an answer. Gemini selects a tool and points to fields in its result. Python checks those references and displays the values. For the evaluation, two reviewers scored the answers with system names hidden. I kept both sets of scores even when the reviewers disagreed. The agent averaged 3.27/5 for explanation quality and the baseline averaged 3.35/5. We missed our target of 4/5. Without written comments, I cannot say why the reviewers preferred different systems.

**What went wrong or took longer than expected.** In the first evaluation pass, 40 of the 60 answer slots hit the API quota. We kept the other 20 responses, including wrong answers, and retried only the quota failures with pauses. The agent matched 60 of 62 reference numbers. Both misses came from Q17. It used the right function but treated 9 November as the end of the week instead of the start. Checking the calculation alone would have missed that mistake.

**What I would do differently.** I would test calendar boundaries and ambiguous wording earlier. I would also have the reviewers practise on a few separate examples before scoring independently and ask for a short explanation of each difficult rating. That would help us distinguish a factual error from an explanation that was accurate but hard to use.
