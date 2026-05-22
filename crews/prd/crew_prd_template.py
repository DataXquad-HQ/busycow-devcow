#!/usr/bin/env python3
"""
PRD Crew Template
3-agent pattern: Product Manager + UX Designer + Research Analyst

Produces a full PRD, features list, UX spec, and research report.

USAGE:
  1. Set PRODUCT_NAME and PRODUCT_BRIEF below
  2. Run: python3 crew_prd_template.py
"""

import os
import pathlib

from crewai import Agent, Task, Crew, LLM
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type

# ── Configure ──────────────────────────────────────────────────────────────
OUTPUT_DIR = pathlib.Path.home() / "projects" / "prd-output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

PRODUCT_NAME = "YOUR_PRODUCT_NAME"

PRODUCT_BRIEF = """
Describe your product here.

Key questions to answer:
- What problem does it solve?
- Who are the target users?
- What is the competitive landscape?
- What are the key differentiators?
- What does v1 look like?
"""

# ── Tools ─────────────────────────────────────────────────────────────────

class QueryInput(BaseModel):
    query: str = Field(description="Query or file path")

class ReadFile(BaseTool):
    name: str = "read_file"
    description: str = "Read a file by path"
    args_schema: Type[BaseModel] = QueryInput

    def _run(self, query: str) -> str:
        try:
            return pathlib.Path(query.strip()).read_text(encoding="utf-8")[-8000:]
        except Exception as e:
            return f"Error: {e}"

read_file = ReadFile()

# ── LLMs ──────────────────────────────────────────────────────────────────
opus   = LLM(model="anthropic/claude-opus-4-20250514",      api_key=ANTHROPIC_KEY)
sonnet = LLM(model="anthropic/claude-sonnet-4-5-20250929",  api_key=ANTHROPIC_KEY)

# ── Agents ────────────────────────────────────────────────────────────────

pm_agent = Agent(
    role="Senior Product Manager",
    goal=f"Write a complete Product Requirements Document (PRD) for {PRODUCT_NAME}",
    backstory=(
        "You are a senior PM with experience at top-tier tech companies. "
        "You write clear, actionable PRDs that engineering teams can build from immediately. "
        "You focus on user outcomes, measurable success criteria, and phased delivery."
    ),
    tools=[read_file],
    llm=opus,
    max_iter=6,
    verbose=True,
)

ux_agent = Agent(
    role="UX Designer",
    goal=f"Produce a UX specification and user flow diagrams for {PRODUCT_NAME}",
    backstory=(
        "You are a senior UX designer who thinks in systems and user journeys. "
        "You describe screens, interactions, and edge cases clearly enough for any engineer "
        "to implement without ambiguity."
    ),
    tools=[read_file],
    llm=sonnet,
    max_iter=5,
    verbose=True,
)

research_agent = Agent(
    role="Research Analyst",
    goal=f"Produce a competitive analysis and market research report for {PRODUCT_NAME}",
    backstory=(
        "You are a strategic analyst with deep knowledge of B2B SaaS markets. "
        "You identify competitors, differentiation opportunities, pricing strategies, "
        "and go-to-market approaches from first principles."
    ),
    tools=[read_file],
    llm=sonnet,
    max_iter=5,
    verbose=True,
)

# ── Tasks ─────────────────────────────────────────────────────────────────

task_research = Task(
    description=(
        f"Research the market for: {PRODUCT_NAME}\n\n"
        f"Brief:\n{PRODUCT_BRIEF}\n\n"
        "Produce a research report covering:\n"
        "1. Target customer segments and personas\n"
        "2. Top 5 competitors with feature comparison table\n"
        "3. Market size estimate (TAM/SAM/SOM)\n"
        "4. Key differentiators and positioning\n"
        "5. Recommended pricing model\n"
        "6. Go-to-market strategy"
    ),
    expected_output="Competitive analysis and market research report in markdown",
    agent=research_agent,
    output_file=str(OUTPUT_DIR / "research_report.md"),
)

task_prd = Task(
    description=(
        f"Write a complete PRD for {PRODUCT_NAME}.\n\n"
        f"Brief:\n{PRODUCT_BRIEF}\n\n"
        f"Read the research report at {OUTPUT_DIR}/research_report.md first.\n\n"
        "PRD must include:\n"
        "1. Executive Summary\n"
        "2. Problem Statement + User Stories\n"
        "3. Success Metrics (KPIs)\n"
        "4. Feature List with priority tiers (P0/P1/P2)\n"
        "5. Non-goals and out-of-scope\n"
        "6. Technical constraints\n"
        "7. MVP definition + v1 scope\n"
        "8. Phased roadmap (v1 → v2 → v3)"
    ),
    expected_output="Complete PRD in markdown format",
    agent=pm_agent,
    context=[task_research],
    output_file=str(OUTPUT_DIR / "prd.md"),
)

task_ux = Task(
    description=(
        f"Write a UX specification for {PRODUCT_NAME}.\n\n"
        f"Read the PRD at {OUTPUT_DIR}/prd.md first.\n\n"
        "UX spec must include:\n"
        "1. Information architecture (sitemap)\n"
        "2. User flows for each P0 feature (numbered steps)\n"
        "3. Key screens description (enough detail to wireframe)\n"
        "4. Component inventory\n"
        "5. Empty states, error states, loading states\n"
        "6. Mobile vs desktop differences\n"
        "7. Accessibility requirements"
    ),
    expected_output="Complete UX specification in markdown format",
    agent=ux_agent,
    context=[task_research, task_prd],
    output_file=str(OUTPUT_DIR / "ux_spec.md"),
)

# ── Crew ──────────────────────────────────────────────────────────────────

crew = Crew(
    agents=[research_agent, pm_agent, ux_agent],
    tasks=[task_research, task_prd, task_ux],
    verbose=True,
)

if __name__ == "__main__":
    env_path = pathlib.Path.home() / ".hermes" / ".env"
    if env_path.exists():
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())

    print(f"📋 Starting PRD crew for {PRODUCT_NAME}...")
    result = crew.kickoff()
    print(f"\n✅ PRD crew complete.")
    print(f"   Research: {OUTPUT_DIR}/research_report.md")
    print(f"   PRD:      {OUTPUT_DIR}/prd.md")
    print(f"   UX Spec:  {OUTPUT_DIR}/ux_spec.md")
