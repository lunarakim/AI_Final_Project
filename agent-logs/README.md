# Agent logs

Real records of agentic coding sessions (Claude Code, Codex, OpenCode, Copilot). Required by the course.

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
