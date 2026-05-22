# PRD Compliance Crew Pattern

## When to Use
After a batch of sprints, before a Phase 2 go/no-go decision, or when the user asks
"are we done / does what we built match the PRD?". Use a single-agent crew to
cross-reference sprint deliverables against PRD KPIs and functional requirements.

## Crew Setup (single agent, no bash tool needed)

```python
from crewai import Agent, Task, Crew, LLM

llm = LLM(model="anthropic/claude-haiku-4-5-20251001", temperature=0.2, max_tokens=6000)

prd_reviewer = Agent(
    role="PRD Compliance Analyst",
    goal="Cross-check every PRD KPI and functional requirement against what has been delivered and planned. Identify MET, PARTIAL, NOT MET.",
    backstory="Senior product assurance analyst for transit AI systems. Reads PRDs and sprint deliverables carefully, produces gap matrix with clear pass/fail verdicts.",
    llm=llm, verbose=True, max_iter=6, allow_delegation=False,
)

task = Task(
    description=f"""
=== PRD ===
{prd_content}

=== WHAT HAS BEEN BUILT (sprint summary) ===
{sprint_summary}

=== WHAT IS PLANNED (next sprint) ===
{next_sprint_scope}

For each PRD KPI and FR, state:
- ✅ MET — fully delivered in completed sprints
- 🔶 PARTIAL — partially delivered, next sprint closes the gap
- ❌ NOT MET — not addressed in any sprint plan

Then give an overall PRD compliance score (% of requirements met after next sprint).
Flag any PRD requirements that NO sprint addresses.

Return a clean structured Final Answer with a compliance matrix table.
""",
    expected_output="PRD compliance matrix table, overall compliance score, unaddressed requirements list.",
    agent=prd_reviewer,
)

crew = Crew(agents=[prd_reviewer], tasks=[task], verbose=True)
result = crew.kickoff()
```

## Context to provide the crew
The richer the sprint summary, the better the audit. Include:
- What service is running / inactive
- Known gaps flagged during E2E testing
- Test counts by sprint
- Any known partial implementations (e.g., "clip_url is local path not HTTP-served")

## Output structure the crew produces
1. **Executive summary** — overall % compliance, 2–3 top gaps
2. **KPI table** (K-01 through K-N) — Status | Target | Evidence | Notes
3. **FR table by section** — FR-XX | Priority | Status | Evidence | Notes
4. **Section summaries** — "Scanner: 10 MET, 2 PARTIAL"
5. **Unaddressed requirements** — items no sprint covers at all

## MTR-AVIS example result (Sprint 1–6)
- KPI compliance: 90% (9/10 MET, 1 PARTIAL = K-02 cost audit)
- FR compliance: ~96% (all MUST FRs MET or will be closed by Sprint 6)
- 3 items no sprint addresses: K-02 production billing audit, NFR-07 load test, AC-15 README DX
- Overall: **87% compliant post-Sprint 6; production-ready for Phase 2** pending 3 validation gaps

## Key insight
The crew flags items that are *validation gaps* (need measurement, not new code) vs
*feature gaps* (missing functionality). This distinction is critical for go/no-go:
a system at 87% compliance where the remaining 13% is "run a load test" and "audit billing"
is Phase 2 ready. A system at 87% where the gaps are missing FRs is not.

## Pitfall
Do NOT give this agent BashTool — it should reason from the context you provide,
not try to read files or run commands. Keep it a pure reasoning task.
Max token budget: 6000 (the output matrix can be long). Use haiku-4-5 which is fast
and sufficient for this structured cross-reference task.
