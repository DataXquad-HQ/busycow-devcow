# Claude Code PM Agent Prompts

Reusable prompt templates for running Claude Code as PM/Architect agent for documentation tasks.

## PRD Generation

```bash
set -a; source ~/.hermes/.env; set +a
cd /path/to/project

claude -p "
You are the PM Agent for [PROJECT NAME]. Write a comprehensive PRD to docs/PRD.md.

Read all source files first, then write the PRD covering:
1. Executive Summary — problem, for whom, why now
2. Business Objectives — measurable KPIs (K-01, K-02...)
3. Stakeholders — users, operators, decision-makers
4. Problem Statement — current pain points
5. Product Scope — IN scope vs OUT of scope for this phase
6. Functional Requirements — numbered FR-01, FR-02... (MUST/SHOULD/MAY)
7. Non-Functional Requirements — NFR-01, NFR-02... (latency, accuracy, cost, availability, security)
8. System Architecture Summary — ASCII data flow diagram + component table
9. Hazard/Feature Categories & SLA Matrix (if applicable)
10. Acceptance Criteria — numbered AC-01, AC-02...
11. Out of Scope / Future Roadmap
12. Risks & Mitigations
13. Success Metrics

Write in clear professional English for both technical and non-technical stakeholders.
Create docs/ directory if it does not exist.
" \
--allowedTools "Read,Write,Bash" \
--max-turns 25 \
> dev-output/prd-build-log.txt 2>&1
```

**Background run:** Use `terminal(background=True, notify_on_complete=True)` — PRD generation takes 2–4 min.

## Rebuild Architecture Plan + Change Estimate

```bash
claude -p "
You are the Architect Agent. Produce two documents:
1. docs/REBUILD_PLAN.md — clean rebuild architecture
2. docs/CHANGE_ESTIMATE.md — file-by-file change analysis with effort estimates

Context: Read docs/PRD.md, graphify-out/GRAPH_REPORT.md, and all source files first.

REBUILD_PLAN.md must cover:
A. Problems with legacy codebase — audit EVERY file. Name specific functions, line numbers, bugs.
B. Proposed clean architecture — directory layout, module responsibilities (one sentence each)
C. New module breakdown — path, responsibility, exposes, imports, what it replaces
D. What gets deleted/consolidated — dead code, duplicate implementations

CHANGE_ESTIMATE.md must cover:
A. File-by-file: REWRITE/REFACTOR/KEEP/DELETE + reason + effort (S/M/L/XL)
B. New files to create with effort
C. Effort summary table
D. Sprint breakdown (3 sprints) + critical path
E. Technical risk register

Be specific and opinionated. If a god function has 12 mixed concerns, name all 12.
Reference Graphify god nodes and community cohesion scores to justify decisions.
" \
--allowedTools "Read,Write,Bash" \
--max-turns 40 \
> dev-output/rebuild-plan-log.txt 2>&1
```

**Background run required** — takes 5–10 min for a full audit. Use `--max-turns 40` minimum.

## Key Patterns

- Always read `graphify-out/GRAPH_REPORT.md` first — god nodes reveal what to audit first
- God nodes with cohesion < 0.10 = split candidates. Name all mixed concerns explicitly.
- For PRD: 25 turns is enough. For architecture audit: 40 turns minimum.
- Save all outputs to `dev-output/` so Hermes can monitor and report progress
- After Claude Code completes, Hermes reads `dev-output/` and presents summary to user for approval before any dev work begins
