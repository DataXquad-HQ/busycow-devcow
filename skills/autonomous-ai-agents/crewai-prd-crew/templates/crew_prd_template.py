"""
CrewAI PRD Crew — Template
===========================
Copy this file, fill in PRODUCT_NAME, PRODUCT_CONTEXT, STACK_CONTEXT, and OUTPUT_DIR.
Agents: Research Analyst → Product Manager (Features) → Product Manager (PRD) → UX Designer
Runtime: 15–25 minutes. Run as background with notify_on_complete=True.

IMPORTANT: output_file= paths may fail silently. Always extract from process log as backup.
See skills/autonomous-ai-agents/crewai-prd-crew/scripts/extract_crew_output.py
"""

import os
from crewai import Agent, Task, Crew, Process
from crewai.llm import LLM

# ─── CONFIGURE THESE ──────────────────────────────────────────────────────────
PRODUCT_NAME = "MyProduct"
PRODUCT_CONTEXT = """
Replace with 3-5 sentences describing:
- Who the client is
- What the use case / problem is
- Scale and key data (e.g. "140 bridges inspected annually")
- Key differentiating features (e.g. "AI defect detection overlaid on 3D models")
"""
STACK_CONTEXT = """
Backend: FastAPI + PostgreSQL + MinIO + Celery + Redis
Frontend: React + TypeScript + Vite + Tailwind
Proxy: Caddy
Deployment: Docker Compose on GCP VM
"""
OUTPUT_DIR = f"/home/hunter_lin/projects/{PRODUCT_NAME.lower().replace(' ', '-')}-prd/output"
# ──────────────────────────────────────────────────────────────────────────────

os.makedirs(OUTPUT_DIR, exist_ok=True)

llm = LLM(model="claude-sonnet-4-5", temperature=0.3)

# ─────────────────────────────────────────────
# AGENTS
# ─────────────────────────────────────────────

researcher = Agent(
    role=f"{PRODUCT_NAME} Platform Research Analyst",
    goal=f"Research existing platforms, user workflows, and best practices for {PRODUCT_NAME}.",
    backstory=(
        "Senior technology research analyst with 10 years in enterprise SaaS, "
        "industrial inspection, and geospatial platforms. Deep knowledge of how "
        "domain experts actually work and what tools they use."
    ),
    llm=llm,
    verbose=True,
    allow_delegation=False,
)

product_manager = Agent(
    role=f"Senior Product Manager – {PRODUCT_NAME}",
    goal=f"Define features list, user stories, and full PRD for {PRODUCT_NAME}.",
    backstory=(
        "Product manager who has shipped B2B SaaS in industrial, infrastructure, "
        "and geospatial verticals. Writes clear, actionable PRDs with user stories, "
        "acceptance criteria, and technical constraints. "
        f"Knows the backend stack: {STACK_CONTEXT[:100]}."
    ),
    llm=llm,
    verbose=True,
    allow_delegation=False,
)

ux_designer = Agent(
    role=f"Lead UX/Product Designer – {PRODUCT_NAME}",
    goal=f"Design complete UI/UX specification for {PRODUCT_NAME}: screens, flows, components.",
    backstory=(
        "Senior product designer who has designed complex data-heavy platforms for "
        "industrial and enterprise clients. Thinks in user journeys first, pixels second. "
        "Writes detailed screen specs an engineer can implement without ambiguity."
    ),
    llm=llm,
    verbose=True,
    allow_delegation=False,
)

# ─────────────────────────────────────────────
# TASKS
# ─────────────────────────────────────────────

research_task = Task(
    description=f"""
Research and produce a comprehensive Research Report for {PRODUCT_NAME}.

Product context:
{PRODUCT_CONTEXT}

Cover ALL 6 sections in detail:

1. **Market Landscape** — 6-8 competing or comparable platforms.
   For each: key features, strengths, weaknesses, pricing model, target user.
   Include a comparison table.

2. **User Workflow Analysis** — Step-by-step how target users work today.
   Pre-task → on-site/data collection → processing → review → reporting.
   Include typical timelines, roles involved, pain points at each step.

3. **Data Types & Volumes** — File formats, typical sizes, storage math.
   Calculate annual storage needs at the stated scale.

4. **Key UX Pain Points** — At least 8 specific pains with root cause analysis.
   Cite real user behaviour, not generic complaints.

5. **Best Practices & Design Patterns** — Proven patterns for:
   - Navigation and information hierarchy
   - Data-heavy table/list views
   - Timeline / historical comparison
   - Geospatial/visual data display (if applicable)
   - Report generation workflows

6. **Technical Recommendations** — Given the existing stack:
{STACK_CONTEXT}
   What additional services, libraries, or integrations are needed?

Be specific. Use tables. Minimum 2500 words.
    """,
    expected_output="Detailed markdown research report, 6 sections, min 2500 words, with tables.",
    agent=researcher,
    output_file=f"{OUTPUT_DIR}/research_report.md",
)

features_task = Task(
    description=f"""
Using the research, create the {PRODUCT_NAME} Features List & User Stories document.

Product context:
{PRODUCT_CONTEXT}

Stack:
{STACK_CONTEXT}

### Part A: MoSCoW Features List

For each of these categories, list Must Have / Should Have / Could Have / Won't Have (v1):
1. Asset/Entity Management (core registry, metadata, search)
2. Record/Event Management (create, assign, schedule, status workflow)
3. Data Upload & Processing (file types relevant to this product)
4. Core Analysis / Detection Features (the main value-add)
5. Historical Comparison & Timeline
6. Search & Discovery
7. Evidence Drill-down (click to see source data)
8. Reporting & Export
9. User & Access Management (roles and permissions)
10. Notifications & Workflow
11. Mobile / Field Access
12. API & Integrations

### Part B: Top 20 User Stories

Format: **US-XXX**: As a [role], I want to [action] so that [outcome].
Include 3-5 acceptance criteria per story.
Cover all key user personas.

Min 2000 words. Be specific and actionable.
    """,
    expected_output="Full MoSCoW features list (12 categories) + 20 user stories with ACs. Min 2000 words.",
    agent=product_manager,
    context=[research_task],
    output_file=f"{OUTPUT_DIR}/features_list.md",
)

prd_task = Task(
    description=f"""
Write the full Product Requirements Document (PRD) for {PRODUCT_NAME} v1.0.

Product context:
{PRODUCT_CONTEXT}

Stack:
{STACK_CONTEXT}

Cover ALL 10 sections:

### 1. Executive Summary
- Vision statement, problem statement, target users, KPIs, high-level timeline

### 2. Background & Context
- Why this product exists, current pain points, what we're building on, out of scope

### 3. User Personas (4 personas)
- Field/on-site user, Office reviewer/analyst, Manager/portfolio owner, External client/read-only

### 4. Information Architecture
- Site map / page hierarchy, data model overview (key entities)

### 5. Feature Specifications (Must Have only — detailed)
For each feature: name, description, user story, acceptance criteria (numbered),
technical notes (API endpoints, DB schema hints), edge cases

### 6. Data Model
Define key entities with fields and relationships.
Use format: EntityName (field: type, field: type, ...) — relationship → OtherEntity

### 7. API Design
Key REST endpoints grouped by resource.
Format: METHOD /path — description — key request/response fields

### 8. Non-Functional Requirements
Performance, storage estimates, security, accessibility (WCAG 2.1 AA), scalability

### 9. Sprint Plan (6-8 sprints)
For each sprint: goal, key deliverables, dependencies

### 10. Open Questions & Risks (top 8-10)
Risk → mitigation → detection test

Min 4000 words. Specific enough for engineers to implement.
    """,
    expected_output="Complete PRD covering all 10 sections. Min 4000 words. Data model, API endpoints, sprint plan included.",
    agent=product_manager,
    context=[research_task, features_task],
    output_file=f"{OUTPUT_DIR}/prd.md",
)

uxui_task = Task(
    description=f"""
Design the complete UI/UX Specification for {PRODUCT_NAME} v1.0.

Product context:
{PRODUCT_CONTEXT}

Cover ALL 8 sections:

### 1. Design Principles (5-6 principles with rationale)

### 2. User Flows (5 key journeys — step-by-step)
1. Primary creation/upload flow
2. Core review/analysis flow
3. Historical comparison flow
4. Search & find flow
5. Report generation flow

### 3. Information Architecture
Full sitemap as hierarchical list, navigation structure, URL structure

### 4. Screen Specifications (15 screens)
For each screen: purpose, layout description, key UI components (with data + interactions),
empty state, loading state, error state.

Screens to cover:
1. Dashboard / Home (portfolio overview)
2. List page (search, filter, sort all entities)
3. Detail page (entity info + history timeline)
4. Primary data viewer (main interaction screen)
5. Secondary data viewer (if applicable, e.g. 3D vs 2D)
6. Detail panel / drawer (slide-in from viewer)
7. Evidence viewer (drill-down to source files)
8. Timeline comparison view
9. Data table / list view (filterable, sortable)
10. Cross-entity search results
11. Upload / creation wizard (multi-step)
12. Report generator
13. User management
14. Settings / admin
15. Public / shared view (read-only access)

### 5. Component Library (8-10 reusable components)
For each: name, purpose, props/variants, interaction states

### 6. Visual Design Direction
Colour palette (primary, semantic, neutral, data viz), typography, spacing, icon style, dark mode

### 7. Responsive & Mobile
Which screens must work on tablet (field use), touch interaction patterns

### 8. Accessibility
WCAG 2.1 AA requirements, keyboard navigation, screen reader considerations

Min 4000 words. Detailed enough for a frontend engineer to implement.
    """,
    expected_output="Complete UX spec: 8 sections, 15 screen specs, component library, design system. Min 4000 words.",
    agent=ux_designer,
    context=[research_task, features_task, prd_task],
    output_file=f"{OUTPUT_DIR}/uxui_design.md",
)

# ─────────────────────────────────────────────
# CREW
# ─────────────────────────────────────────────

crew = Crew(
    agents=[researcher, product_manager, ux_designer],
    tasks=[research_task, features_task, prd_task, uxui_task],
    process=Process.sequential,
    verbose=True,
)

if __name__ == "__main__":
    print("=" * 60)
    print(f"{PRODUCT_NAME} PRD Crew — Starting")
    print(f"Output dir: {OUTPUT_DIR}")
    print("=" * 60)
    result = crew.kickoff()
    print("\n" + "=" * 60)
    print("CREW COMPLETE — check output/ directory")
    print("If output/ is empty, extract from process log using:")
    print("  python3 <skill>/scripts/extract_crew_output.py <log.txt> output/")
    print("=" * 60)
    print(result)
