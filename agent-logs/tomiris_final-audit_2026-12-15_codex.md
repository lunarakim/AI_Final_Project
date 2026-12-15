# Final AI audit · offline checks
- Member: Tomiris
- Tool: Codex
- Date: 2026-12-15
- Base: v1.0, 61c4c86
- Goal: Check the recorded experiment, reproduce integration failures and test fixes.
- Result: Local changes on tomiris/agent. No new Gemini requests or human ratings.

## Copied terminal excerpts

### Initial tests and secret scan

```text
418 passed in 71.13s (0:01:11)
```

```text
blobs 153 matching candidates 0 known key checked True
```

### New regression checks before fixes

```text
7 failed, 1 passed, 77 deselected in 3.65s
```

### Archive check using a temporary copy

```text
agent [72, 124] 3.2666666666666666 disagreement>=2 20 comments 0
```

```text
baseline [123, 78] 3.35 disagreement>=2 18 comments 0
```

```text
Archive, refs, ratings and metrics match
```

```text
46 calls reproduced, discrepancies: []
Model SDK 3.9.0
Model configured as expected True
```

### Offline walkthrough

```text
OFFLINE: scripted Gemini decisions, real Python tools, synthetic demo data
Q01
What is the overall ROAS for the whole period?
calculate_kpis
ROAS — 2.46×
```

```text
Q17
Why did ROAS drop in the week of 9 November 2026 compared with the week before?
roas_change_contribution
Observed dates: A (2026-11-02 – 2026-11-08) · B (2026-11-09 – 2026-11-15)

Largest negative contribution · Instagram · ROAS A — 1.53× · ROAS B — 0.20× · ROAS contribution — -0.32 · spend share A — 24.31% · spend share B — 24.21%
```

### Final tests and browser checks

```text
434 passed in 65.95s (0:01:05)
```

```text
Edge: RU + EN, 10 demos and 40 questions each, search and answer toggle passed.
```
