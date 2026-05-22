"""
CrewAI Strategy Challenge Crew Template
4 agents: Tech Advisor → CTO → Senior Engineer → VC Due Diligence Partner
Sequential process — each agent feeds context to the next.

PURPOSE: Stress-test a product/tech architecture and produce:
  1. tech_gap_analysis.md    — architecture gaps + risk register
  2. product_roadmap.md      — investor-grade product roadmap
  3. engineering_feasibility.md — stack validation + effort estimates
  4. vc_challenge_report.md  — 20 hard questions + red flags + scorecard

USE WHEN: You have an architecture spec or product plan and want multi-perspective challenge
before pitching investors or committing engineering resources.
"""

import os
from crewai import Agent, Task, Crew, Process, LLM

OUTPUT_DIR = "/home/hunter_lin/projects/PRODUCT_NAME-roadmap/output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

llm = LLM(model="anthropic/claude-sonnet-4-5")

# ─────────────────────────────────────────────────────────────────────────────
# CUSTOMISE THESE
# ─────────────────────────────────────────────────────────────────────────────
PRODUCT_NAME = "PRODUCT_NAME"

ARCH_DOC = """
[Paste architecture specification here — 500-2000 words]
[Include: current state, target state, tech choices, hardware, business context]
"""

BUSINESS_CONTEXT = """
[Paste business context here]
[Include: markets, pricing model, team, funding targets, Series A triggers]
"""

# ─────────────────────────────────────────────────────────────────────────────
# AGENTS
# ─────────────────────────────────────────────────────────────────────────────

tech_advisor = Agent(
    role="Chief Technology Advisor",
    goal="Stress-test the architecture. Find every technical gap, assumption risk, and missing specification.",
    backstory=(
        "Independent technology advisor with 20+ years in industrial AI and edge ML deployment. "
        "Known for finding hidden complexity. Not here to validate — here to find what's missing."
    ),
    llm=llm, verbose=True, max_iter=4,
)

cto = Agent(
    role="CTO / Product Roadmap Owner",
    goal="Transform the architecture spec and gap analysis into an investor-grade product roadmap.",
    backstory=(
        "Experienced CTO who has taken two deep-tech startups from prototype to Series B. "
        "Thinks in terms of de-risking milestones, capital efficiency, and board-level evidence."
    ),
    llm=llm, verbose=True, max_iter=4,
)

engineer = Agent(
    role="Senior ML/Systems Engineer",
    goal="Validate the roadmap from an engineering execution perspective. Estimate effort, flag blockers.",
    backstory=(
        "Hands-on senior engineer with expertise in production ML on edge hardware. "
        "Gives honest effort estimates including things PMs don't want to hear."
    ),
    llm=llm, verbose=True, max_iter=4,
)

vc_challenger = Agent(
    role="VC Due Diligence Partner",
    goal="Conduct rigorous due diligence. Find every claim requiring evidence, every assumption to validate.",
    backstory=(
        "Partner at a Southeast Asia deep-tech VC fund. Has seen 200+ pitches. "
        "Relentless but constructive — goal is to make the company fundable, not to kill it."
    ),
    llm=llm, verbose=True, max_iter=4,
)

# ─────────────────────────────────────────────────────────────────────────────
# TASKS — customise the description blocks for your specific product
# ─────────────────────────────────────────────────────────────────────────────

gap_analysis_task = Task(
    description=f"""
Review the {PRODUCT_NAME} architecture and produce a TECHNICAL GAP ANALYSIS AND RISK REGISTER.

Architecture:
---
{ARCH_DOC}
---

Cover:
1. Architecture Gaps (at least 10 specific unspecified requirements)
2. Integration Complexity Underestimates
3. Technology Risks (stack choices)
4. Data & Operational Readiness Risks
5. Regulatory & Procurement Risks
6. Prioritised Risk Register Table (12+ risks, H/M/L probability + impact)

Min 2500 words. Markdown with headers and tables.
""",
    expected_output="Technical gap analysis and risk register. Min 2500 words.",
    agent=tech_advisor,
    output_file="output/tech_gap_analysis.md",
)

roadmap_task = Task(
    description=f"""
Build the {PRODUCT_NAME} investor-grade product roadmap using the architecture spec and gap analysis.

Architecture: {ARCH_DOC[:2000]}
Business context: {BUSINESS_CONTEXT}

Cover:
1. Roadmap Vision & North Star
2. Phase Overview Table (timeline, goal, exit criteria, capital required)
3. Phase 1 detail (with exact install procedure, dependencies)
4. Phase 2 detail (ML development, validation criteria)
5. Phase 3 detail (product differentiation)
6. Phase 4 detail (commercial scaling, second client)
7. Pricing & Business Model
8. Team & Resource Plan
9. Key Milestones & KPIs (12-15 specific milestones)
10. Risks & Mitigations (from gap analysis)

Min 4000 words. Investor-grade — precise and quantitative.
""",
    expected_output="Investor-grade product roadmap. Min 4000 words.",
    agent=cto,
    context=[gap_analysis_task],
    output_file="output/product_roadmap.md",
)

engineering_feasibility_task = Task(
    description=f"""
Validate the {PRODUCT_NAME} roadmap from engineering execution perspective.

Cover:
1. Stack Validation (every technology choice with verdict: correct/wrong/acceptable + why)
2. Phase-by-Phase Effort Estimates table (effort, critical path, MVP deliverable, top blocker)
3. The 5 Hardest Engineering Problems
4. Data Pipeline Architecture (missing from most specs)
5. Testing & Validation Strategy
6. Engineering Verdict (go/no-go on timeline, what to change, what to prototype in next 4 weeks)

Min 3000 words. Technical, specific, honest about hard problems.
""",
    expected_output="Engineering feasibility report. Min 3000 words.",
    agent=engineer,
    context=[gap_analysis_task, roadmap_task],
    output_file="output/engineering_feasibility.md",
)

vc_challenge_task = Task(
    description=f"""
Conduct Series A due diligence on {PRODUCT_NAME}.

Business summary: {BUSINESS_CONTEXT}

Cover:
1. Investment Thesis (as presented) + immediate counter-thesis for each belief
2. 20 Hard Questions (A: technology 6Q, B: market/sales 5Q, C: unit economics 4Q, D: team 3Q, E: competition 2Q)
   For each: why it matters, weak answer, strong answer
3. Red Flag Register (10+ flags, severity 🔴/🟡/🟢, evidence required to resolve)
4. Competitive Threat Analysis (top 5 threats + nightmare scenario)
5. Unit Economics Deep Dive (ARPU, payback, CAC, gross margin at 10/100/500 stations)
6. What Would Make This Investable (5-7 concrete conditions)
7. Overall Scorecard (8 dimensions, 1-10 with 2-sentence justification each)

Min 3500 words. Tough but constructive.
""",
    expected_output="VC due diligence challenge report. Min 3500 words.",
    agent=vc_challenger,
    context=[gap_analysis_task, roadmap_task, engineering_feasibility_task],
    output_file="output/vc_challenge_report.md",
)

# ─────────────────────────────────────────────────────────────────────────────
# CREW
# ─────────────────────────────────────────────────────────────────────────────
crew = Crew(
    agents=[tech_advisor, cto, engineer, vc_challenger],
    tasks=[gap_analysis_task, roadmap_task, engineering_feasibility_task, vc_challenge_task],
    process=Process.sequential,
    verbose=True,
)

if __name__ == "__main__":
    print(f"🚀 {PRODUCT_NAME} Strategy Challenge Crew starting...")
    result = crew.kickoff()
    print("\n✅ Crew complete.")
    print(f"Output files in: {OUTPUT_DIR}")
    print("NOTE: Check file sizes with `tail -20 output/*.md` — output_file truncates at ~15KB.")
    print("If truncated, use references/output-file-truncation-recovery.md build-script pattern.")
