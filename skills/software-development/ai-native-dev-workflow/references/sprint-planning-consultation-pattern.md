# Sprint Planning Consultation Pattern

## When to Use
When the user asks:
- "What should Sprint N contain?"
- "How many sprints are left in the plan?"
- "Ask the crew what comes next"

This is a **single-agent consultation crew** — different from the PRD compliance audit.
It reasons from the improvement plan + CHANGELOG + live system state to produce a
prioritised sprint proposal with concrete deliverables, file paths, test targets, and risks.

## Crew Setup

```python
from crewai import Agent, Task, Crew, LLM

llm = LLM(model="anthropic/claude-haiku-4-5-20251001", temperature=0.3, max_tokens=4096)

with open("docs/plans/IMPROVEMENT_PLAN_v1.md") as f:
    plan = f.read()
with open("docs/ARCHITECTURE.md") as f:
    arch = f.read()
with open("CHANGELOG.md") as f:
    changelog = f.read()

analyst = Agent(
    role="MTR-AVIS Sprint Planning Analyst",
    goal="Analyse the improvement plan and completed sprints, then propose what Sprint N should contain and how many sprints remain.",
    backstory="Senior technical PM specialising in AI-powered FM and transit safety systems. Reads all provided documents carefully before answering.",
    llm=llm, verbose=True, max_iter=6, allow_delegation=False,
)

task = Task(
    description=f"""
=== IMPROVEMENT PLAN ===
{plan[:15000]}

=== ARCHITECTURE ===
{arch[:3000]}

=== CHANGELOG (completed sprints) ===
{changelog[:2000]}

=== LIVE SYSTEM STATE ===
- Sprint N-1: COMPLETE — [test count, key deliverables]
- Known gaps from E2E testing: [list specific gaps]
- Services running: [which systemd services are active/inactive]
- Known limitations: [e.g., "IM card cannot render image inline", "token not cached"]

YOUR TASK:
1. Based on all gaps and the improvement plan, propose what Sprint N should contain.
   List 5-8 concrete deliverables with file paths and descriptions.
2. State how many total sprints are planned (including Sprint N and beyond).
3. Give an estimated test count target for Sprint N gate.
4. Flag any risks or blockers for Sprint N.

Return as a clean structured Final Answer.
""",
    expected_output="Sprint planning report: scope+deliverables, total sprints remaining, test gate, risks.",
    agent=analyst,
)

crew = Crew(agents=[analyst], tasks=[task], verbose=True)
result = crew.kickoff()
print(result)
```

## Context to provide
- Full improvement plan text (first 15K chars if very long)
- Architecture doc (first 3K chars)
- CHANGELOG entries for completed sprints
- **Live system state** (critical — include which services are inactive, known gaps from E2E, test counts)

## Output structure the crew produces
1. **Sprint N Scope & Deliverables** — numbered list, each with file path + description + acceptance criteria
2. **Total Sprints Remaining** — how many planned, how many optional
3. **Sprint N Test Gate** — table: current count → target count, coverage %, latency targets
4. **Risks & Blockers** — severity, description, mitigation per risk

## MTR-AVIS Sprint 6 example output
- 8 deliverables (S6-T1 through S6-T8) with exact file paths
- Total: 6 planned, 7 optional (Sprint 7 = observability, only if production reveals issues)
- Gate: 151 → 211 tests (+60), coverage ≥85%, p99 latency <5s
- Risks: `/im/v1/images` endpoint less documented (MEDIUM), mock RTSP complexity (MEDIUM)

## Key distinctions from PRD compliance audit

| Attribute | Sprint Planning | PRD Compliance |
|---|---|---|
| Question answered | "What should we build next?" | "Does what we built match the PRD?" |
| Agent | Planning analyst | Compliance analyst |
| Tools | None (pure reasoning) | None (pure reasoning) |
| Context in | Plan + CHANGELOG + live state | PRD + sprint deliverables + live state |
| Output | Deliverable list + test gate + risks | MET/PARTIAL/NOT MET matrix + % score |
| When to use | Before starting a new sprint | Before Phase 2 go/no-go |
| Model | haiku-4-5 (fast, sufficient) | haiku-4-5 (structured cross-ref task) |

## Pitfalls
- Do NOT give this agent BashTool — pure reasoning only.
- Keep improvement plan to first 15K chars if very long (>20KB plans cause context overflow).
- The "live system state" block is the most valuable context — without it, the crew will
  propose deliverables already done or miss gaps that were discovered during E2E testing.
- Set `max_iter=6` — if the agent loops, it's trying to write files. The task description
  should say "Return as Final Answer" explicitly.
