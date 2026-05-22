#!/usr/bin/env python3
"""
Investigation Crew Template
3-agent evidence-first pattern: Network Investigator + App Config Investigator + Root Cause Analyst

USAGE:
  1. Collect evidence OUTSIDE the crew using Hermes terminal() calls
  2. Paste all evidence into the EVIDENCE string below
  3. Set PROJECT_DIR
  4. Run: python3 crew_investigate.py

WHY evidence-first:
  - Shell commands inside CrewAI tools are unreliable (timeouts, subprocess nesting)
  - Docker commands need sudo which breaks inside sandboxed tool calls
  - Evidence gathered once = all 3 agents share the same ground truth
  - Crew runs faster and produces better analysis
"""

import os
import pathlib
from crewai import Agent, Task, Crew, LLM
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type

# ── Configure ──────────────────────────────────────────────────────────────
PROJECT_DIR = pathlib.Path.home() / "projects" / "YOUR_PROJECT"
OUTPUT_DIR  = PROJECT_DIR / "dev-output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

# ── Paste your pre-collected evidence here ────────────────────────────────
# Collect with Hermes before running this crew:
#   sudo docker compose ps
#   sudo docker compose logs <service> 2>&1 | tail -40
#   sudo docker exec <container> env | grep -E '<relevant>'
#   curl -sv http://localhost:<port>/<path> 2>&1 | head -30
#   cat <config_file>

EVIDENCE = """
=== docker compose ps ===
PASTE docker compose ps output here

=== Service Logs ===
PASTE relevant logs here

=== Environment Variables ===
PASTE relevant env vars here

=== HTTP Response ===
PASTE curl output here

=== Config Files ===
PASTE relevant config file contents here
"""

# ── Tools ─────────────────────────────────────────────────────────────────

class QueryInput(BaseModel):
    query: str = Field(description="Query or file path")

class ReadEvidence(BaseTool):
    name: str = "read_evidence"
    description: str = "Return the pre-collected evidence bundle"
    args_schema: Type[BaseModel] = QueryInput

    def _run(self, query: str = "") -> str:
        return EVIDENCE

class ReadFile(BaseTool):
    name: str = "read_file"
    description: str = "Read a file from the project directory"
    args_schema: Type[BaseModel] = QueryInput

    def _run(self, query: str) -> str:
        try:
            p = pathlib.Path(query.strip())
            if not p.is_absolute():
                p = PROJECT_DIR / p
            return p.read_text(encoding="utf-8")[:6000]
        except Exception as e:
            return f"Error: {e}"

read_evidence = ReadEvidence()
read_file     = ReadFile()

# ── LLMs ──────────────────────────────────────────────────────────────────
sonnet = LLM(model="anthropic/claude-sonnet-4-5-20250929", api_key=ANTHROPIC_KEY)

# ── Agents ────────────────────────────────────────────────────────────────

network_investigator = Agent(
    role="Network Investigator",
    goal="Investigate proxy routing, port mapping, DNS, and network access issues",
    backstory=(
        "You are a network and infrastructure specialist. "
        "You analyze docker networking, Caddy/nginx proxy configs, port conflicts, "
        "and access control issues. You base ALL findings on evidence only — "
        "never guess. If the evidence doesn't contain the answer, say so."
    ),
    tools=[read_evidence, read_file],
    llm=sonnet,
    max_iter=4,
    verbose=True,
)

app_investigator = Agent(
    role="App Config Investigator",
    goal="Investigate environment variables, URL mismatches, and application-layer failures",
    backstory=(
        "You are an application configuration specialist. "
        "You analyze env vars, API URL configs, CORS settings, database connections, "
        "and frontend/backend mismatches. You base ALL findings on evidence only."
    ),
    tools=[read_evidence, read_file],
    llm=sonnet,
    max_iter=4,
    verbose=True,
)

root_cause_analyst = Agent(
    role="Root Cause Analyst",
    goal="Synthesise all findings into a structured report with actionable fix options",
    backstory=(
        "You synthesise the network and app findings into a concise report. "
        "You never implement fixes — you only propose 2-3 options per root cause "
        "with pros/cons and effort estimates. The human decides which to approve."
    ),
    tools=[read_evidence, read_file],
    llm=sonnet,
    max_iter=5,
    verbose=True,
)

# ── Tasks ─────────────────────────────────────────────────────────────────

ISSUE_DESCRIPTION = "Describe the problem you're investigating here"

task_network = Task(
    description=(
        f"Investigate network/proxy issues for: {ISSUE_DESCRIPTION}\n"
        "1. Call read_evidence() to get the full evidence bundle\n"
        "2. Analyze: docker networking, proxy config, port mapping, DNS\n"
        "3. Write findings to output/network_findings.md"
    ),
    expected_output="Markdown report of network-layer findings with evidence citations",
    agent=network_investigator,
    output_file=str(OUTPUT_DIR / "network_findings.md"),
)

task_app = Task(
    description=(
        f"Investigate app-layer issues for: {ISSUE_DESCRIPTION}\n"
        "1. Read output/network_findings.md for context\n"
        "2. Call read_evidence() for the evidence bundle\n"
        "3. Analyze: env vars, API URL configs, CORS, DB connections\n"
        "4. Write findings to output/app_findings.md"
    ),
    expected_output="Markdown report of app-layer findings with evidence citations",
    agent=app_investigator,
    context=[task_network],
    output_file=str(OUTPUT_DIR / "app_findings.md"),
)

task_report = Task(
    description=(
        "Synthesise all findings into a structured investigation report.\n"
        "1. Read output/network_findings.md\n"
        "2. Read output/app_findings.md\n"
        "3. Write investigation_report.md with this structure:\n"
        "   ## 1. Executive Summary (one-sentence root cause)\n"
        "   ## 2. What the User Experiences (symptom table: action → what they see → cause)\n"
        "   ## 3. Root Causes (numbered, Critical → High → Medium, each with causal chain)\n"
        "   ## 4. What Is Working Correctly ✅\n"
        "   ## 5. Proposed Fix Options (2-3 per root cause, pros/cons, effort estimate)\n"
        "   ## 6. Recommended Fix Order\n"
        "DO NOT implement any fixes — propose options only."
    ),
    expected_output="Complete investigation report as structured markdown",
    agent=root_cause_analyst,
    context=[task_network, task_app],
    output_file=str(OUTPUT_DIR / "investigation_report.md"),
)

# ── Crew ──────────────────────────────────────────────────────────────────

crew = Crew(
    agents=[network_investigator, app_investigator, root_cause_analyst],
    tasks=[task_network, task_app, task_report],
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

    print("🔍 Starting investigation crew...")
    result = crew.kickoff()
    print(f"\n✅ Investigation complete.")
    print(f"   Report: {OUTPUT_DIR}/investigation_report.md")
