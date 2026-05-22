"""
InfraInspect / Product Refinement Crew Template
================================================
Use this when a client adds new requirements after the initial PRD is complete.
3 agents: Standards Researcher + Product Manager + UX Designer.
Injects existing docs as context strings to avoid full re-run.

Customise:
  - PRODUCT_NAME
  - CLIENT_NAME / CLIENT_CONTEXT
  - NEW_REQUIREMENTS (numbered list)
  - OUTPUT_SUFFIX (e.g. "_twc", "_v2")
  - Existing doc paths
"""

import os
from crewai import Agent, Task, Crew, Process
from crewai.llm import LLM

OUTPUT_DIR = "/home/hunter_lin/projects/<PRODUCT>-prd/output"
OUTPUT_SUFFIX = "_client"  # e.g. "_twc", "_v2"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ── Inject existing docs as context (first 10K chars each) ──────────────────
def read_doc(path, max_chars=10000):
    try:
        with open(path) as f:
            return f.read()[:max_chars]
    except Exception:
        return ""

existing_prd      = read_doc(f"{OUTPUT_DIR}/prd.md")
existing_uxui     = read_doc(f"{OUTPUT_DIR}/uxui_design.md")
existing_features = read_doc(f"{OUTPUT_DIR}/features_list.md")
existing_research = read_doc(f"{OUTPUT_DIR}/research_report.md")

llm = LLM(model="claude-sonnet-4-5", temperature=0.3)

# ── AGENTS ───────────────────────────────────────────────────────────────────

standards_researcher = Agent(
    role="Infrastructure Inspection Standards Research Specialist",
    goal="Research applicable ISO, national standards, and industry codes for the client domain.",
    backstory=(
        "Senior standards specialist with expertise in ISO, CNS, AWWA, and domain-specific "
        "codes for infrastructure inspection. Advises utilities and government agencies on "
        "compliance frameworks."
    ),
    llm=llm, verbose=True, allow_delegation=False,
)

product_manager = Agent(
    role="Senior Product Manager",
    goal="Refine the PRD with client-specific requirements, integrating standards research.",
    backstory=(
        "B2B SaaS PM who ships products for government and utility clients. "
        "Writes precise PRDs that engineering teams can implement directly."
    ),
    llm=llm, verbose=True, allow_delegation=False,
)

ux_designer = Agent(
    role="Lead UX/Product Designer",
    goal="Refine the UI/UX spec for the client's brand, new screens, and domain requirements.",
    backstory=(
        "Senior product designer for geospatial and industrial inspection platforms. "
        "Designs for field engineers and government clients — clarity over aesthetics. "
        "Strong on bilingual (zh-TW/EN) and high-contrast accessible design."
    ),
    llm=llm, verbose=True, allow_delegation=False,
)

# ── TASKS ────────────────────────────────────────────────────────────────────

standards_task = Task(
    description="""
Research applicable standards for <CLIENT_NAME>'s domain.

Client: <CLIENT_NAME>
Infrastructure type: <INFRASTRUCTURE_TYPE>

Research and document:
1. Relevant ISO standards (ISO 13822, ISO 9001, etc.)
2. National/regional standards (CNS for Taiwan, JIS for Japan, BS for UK, etc.)
3. Industry-specific codes (AWWA for water, AASHTO for highways, etc.)
4. Recommended 5-level defect severity classification system with:
   - Level name (English + local language)
   - Colour code (hex)
   - Definition / threshold (crack width, area, etc.)
   - Required action
   - Re-inspection interval
5. Defect type taxonomy specific to this infrastructure type
6. Mandatory fields for a compliant inspection report

Be specific about standard numbers and clauses. Use tables.
    """,
    expected_output="Standards research markdown document with severity classification table.",
    agent=standards_researcher,
    output_file=f"{OUTPUT_DIR}/standards_research{OUTPUT_SUFFIX}.md",
)

refined_prd_task = Task(
    description=f"""
Refine the InfraInspect PRD for <CLIENT_NAME>.

**Existing PRD (context):**
{existing_prd}

**New client requirements:**
1. <REQUIREMENT_1>
2. <REQUIREMENT_2>
3. <REQUIREMENT_3>
... (add all requirements here)

Write a complete refined PRD covering:
1. Executive Summary (client-specific vision, KPIs, timeline)
2. Client Context & Background
3. User Personas (client-specific roles, zh-TW/EN labels if applicable)
4. Revised Data Model (add client-specific fields)
5. Feature Specifications (Must Have — all new features detailed)
6. API Endpoints (new endpoints only)
7. Defect Classification System (from standards research)
8. Revised Sprint Plan (8 sprints × 2 weeks)
9. Open Questions & Risks (client-specific)

Min 4000 words. Professional tone for government/utility client.
    """,
    expected_output="Complete refined PRD for the client, all 9 sections.",
    agent=product_manager,
    context=[standards_task],
    output_file=f"{OUTPUT_DIR}/prd{OUTPUT_SUFFIX}.md",
)

refined_uxui_task = Task(
    description=f"""
Refine the UI/UX spec for <CLIENT_NAME>.

**Existing UXUI (context):**
{existing_uxui}

**Brand & design requirements:**
- Primary colour: <HEX> (<brand rationale>)
- Accent colour: <HEX>
- Background: White + light <colour>-grey — bright, daytime feel
- Typography: <font> for <language> + Inter for Latin/numbers
- Bilingual: <language_primary> first, English secondary
  Example: "<zh label> <EN label>"

**New screens to design:**
1. <SCREEN_A> — <purpose>
2. <SCREEN_B> — <purpose>
3. <SCREEN_C> — <purpose>

For each screen specify:
- Layout (header, sidebar, main content, panels — pixel widths)
- All UI components (data, interactions, hover/click states)
- Empty state, loading state, error state
- Bilingual label examples

**New components to spec:**
1. <COMPONENT_1> — <description>
2. <COMPONENT_2> — <description>

**Complete colour system:**
- Primary scale (50→900)
- Accent scale
- Severity colours (5 levels, hex + accessibility notes)
- Semantic: success/warning/error/info
- Neutral/grey scale
- Data viz palette

Min 5000 words. Specific enough for frontend engineer to implement.
    """,
    expected_output="Complete refined UXUI spec with all new screens, components, colour system.",
    agent=ux_designer,
    context=[standards_task, refined_prd_task],
    output_file=f"{OUTPUT_DIR}/uxui{OUTPUT_SUFFIX}.md",
)

# ── CREW ─────────────────────────────────────────────────────────────────────

crew = Crew(
    agents=[standards_researcher, product_manager, ux_designer],
    tasks=[standards_task, refined_prd_task, refined_uxui_task],
    process=Process.sequential,
    verbose=True,
)

if __name__ == "__main__":
    print("=" * 60)
    print(f"Refinement Crew — <PRODUCT_NAME> for <CLIENT_NAME>")
    print(f"Output: {OUTPUT_DIR}/  (suffix: {OUTPUT_SUFFIX})")
    print("=" * 60)
    result = crew.kickoff()
    print("\nCOMPLETE")
    # NOTE: output_file= writes to doubled path bug — find files with:
    # find <project_dir> -name "*.md" -newer <reference_file> | sort
    # Then cp from doubled path to OUTPUT_DIR
