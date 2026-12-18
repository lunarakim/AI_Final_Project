# Agent logs

Real records of agentic coding sessions (Claude Code, Codex, OpenCode, Copilot). Required by the course.

## Key sessions — start here

The five sessions that show best how we worked with coding agents:

| # | Session | Member, tool | Why it matters |
|---|---|---|---|
| 1 | [`lunara_L0-L5_2026-12-15_claude-code.md`](lunara_L0-L5_2026-12-15_claude-code.md) | Lunara, Claude Code | Plan and technical contract before any code, then data, interface, integration of all three modules and documentation; every commit shown with `git status` and test results first. |
| 2 | [`radmila_R4_2026-12-15_codex.md`](radmila_R4_2026-12-15_codex.md) | Radmila, Codex | Numerical checks against hand calculations; a false ranking difference found after all tests had passed. |
| 3 | [`tomiris_T3_2026-12-15_codex.md`](tomiris_T3_2026-12-15_codex.md) | Tomiris, Codex | The agent loop: Gemini chooses whitelisted tools, Python calculates, a limit on tool rounds. |
| 4 | [`tomiris_T7_2026-12-15_codex.md`](tomiris_T7_2026-12-15_codex.md) | Tomiris, Codex | A real agent mistake ("worst CPA") reproduced with live questions and fixed. |
| 5 | [`tomiris_evaluation-report_2026-12-15_codex.md`](tomiris_evaluation-report_2026-12-15_codex.md) | Tomiris, Codex | The 30-question evaluation, baseline comparison and blind human review. |

The other logs are supporting sessions and are kept unchanged: Radmila R1–R3 (KPIs, comparisons and
recommendations, charts) and Tomiris T1, T2, T4–T6, T8 (Gemini client, dispatcher, integration, evaluation runner,
documentation, review forms). They stay in this folder because other documents link to them.
Lunara's L6 (`lunara_L6_2026-12-18_claude-code.md`) adds flexible file import after the release and shows one more
agent mistake that only a browser test found (DECISIONS.md, row 14).

## Rules

- Only **real** logs: exported transcripts or copied conversations. Never write or "improve" logs afterwards.
- Remove API keys, passwords and personal data before committing (replace with `[REDACTED]`).
- One file per session.

## File naming

`<member>_<session>_<YYYY-MM-DD>_<tool>.md`, for example:

- `lunara_L0_2026-12-15_claude-code.md`
- `radmila_kpi_2026-12-16_codex.md`
- `tomiris_agent-loop_2026-12-17_opencode.md`

## Recommended header for each log

```markdown
# <session title>
- Member: ...
- Tool and model: ...
- Date: ...
- Goal: ...
- Result: (what was merged / what failed)
---
<exported transcript>
```
