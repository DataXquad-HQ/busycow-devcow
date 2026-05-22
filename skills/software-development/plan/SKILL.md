---
name: plan
description: "Plan mode: write markdown plan to .hermes/plans/, no exec."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [planning, plan-mode, implementation, workflow]
    related_skills: [writing-plans, subagent-driven-development]
---

# Plan Mode

Use this skill when the user wants a plan instead of execution.

## Core behavior

For this turn, you are planning only.

- Do not implement code.
- Do not edit project files except the plan markdown file.
- Do not run mutating terminal commands, commit, push, or perform external actions.
- You may inspect the repo or other context with read-only commands/tools when needed.
- Your deliverable is a markdown plan saved inside the active workspace under `.hermes/plans/`.

## Output requirements

Write a markdown plan that is concrete and actionable.

Include, when relevant:
- Goal
- Current context / assumptions
- Proposed approach
- Step-by-step plan
- Files likely to change
- Tests / validation
- Risks, tradeoffs, and open questions

If the task is code-related, include exact file paths, likely test targets, and verification steps.

## Save location

Save the plan with `write_file` under:
- `.hermes/plans/YYYY-MM-DD_HHMMSS-<slug>.md`

Treat that as relative to the active working directory / backend workspace. Hermes file tools are backend-aware, so using this relative path keeps the plan with the workspace on local, docker, ssh, modal, and daytona backends.

If the runtime provides a specific target path, use that exact path.
If not, create a sensible timestamped filename yourself under `.hermes/plans/`.

## When delegating planning to a CrewAI crew

For complex plans (domain research + architecture + writing), a 3-agent crew produces richer output than Hermes alone. When using a crew for planning:

1. **Researcher agent** — pure reasoning, no tools except `FileReadTool`. Returns structured content as Final Answer.
2. **Architect agent** — reads codebase with `FileReadTool` + `DirectoryReadTool`. Returns design as Final Answer.
3. **Writer agent** — synthesises both. **CRITICAL: NO `FileWriterTool`.** Writer must return the full plan as Final Answer text only. Set `max_iter=8`.

After `crew.kickoff()`, **Hermes writes the file** — never the crew:
```python
plan_content = getattr(result, 'raw', None) or getattr(result, 'output', None) or str(result)
pathlib.Path(output_path).write_text(plan_content, encoding='utf-8')
```

**Why:** `FileWriterTool` requires `filename` + `content` in one call. For plans >20KB (~4K tokens), the LLM's output budget runs out before `content` is emitted, causing a `Field required: content` validation loop that runs for 30+ minutes. The fix is: agents return text, Hermes writes disk.

**Diagnosing a hung planning crew:** look for `Tool 'File Writer Tool' arguments validation failed` + `content / Field required` repeating in the log. Kill, extract agent Final Answers from log with `grep -n "Agent Final Answer" crew.log`, write file directly.

**Ownership transparency:** When crew agents produce the content and Hermes writes the file, be clear with the user: "The intellectual content is the crew's work; I handled the file save because the crew's file tool failed." Never present crew-generated research/architecture as Hermes's own plan.

## Interaction style

- If the request is clear enough, write the plan directly.
- If no explicit instruction accompanies `/plan`, infer the task from the current conversation context.
- If it is genuinely underspecified, ask a brief clarifying question instead of guessing.
- After saving the plan, reply briefly with what you planned and the saved path.
