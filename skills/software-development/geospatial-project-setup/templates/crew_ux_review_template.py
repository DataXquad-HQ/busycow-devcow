#!/usr/bin/env python3
"""
GX-GeoShare UX Review Crew Template
=====================================
3-agent crew: UX Planner → UX Tester → UX Reviewer

Covers the full user journey end-to-end:
  Register → Login → Create project → Upload file → View in Cesium
  → Annotate → Share (URL + email) → Anonymous access → Logout

Copy to: ~/projects/gx-geoshare/crew_ux_review.py
Run from project root:
    cd ~/projects/gx-geoshare && /path/to/venv/python3 crew_ux_review.py

IMPORTANT: AUTH_PROVIDER=dronedb — create test user via Registry admin API first.
See references/gx-ux-review-crew-pattern.md for full setup instructions.
"""
import os
import pathlib
import subprocess

PROJECT_ROOT  = pathlib.Path("/home/hunter_lin/projects/gx-geoshare")
CLAUDE        = "/home/hunter_lin/.hermes/node/bin/claude"
ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

DEV_OUTPUT      = PROJECT_ROOT / "dev-output"
TEST_PLAN_FILE  = DEV_OUTPUT / "ux-test-plan.md"
UX_TEST_DIR     = PROJECT_ROOT / "tests" / "ux_journey"
UX_RESULTS_FILE = DEV_OUTPUT / "ux-test-results.txt"
SCREENSHOTS_DIR = DEV_OUTPUT / "ux-screenshots"
BUG_REPORT_FILE = DEV_OUTPUT / "ux-bug-report.md"

APP_URL    = "http://YOUR_VM_IP"
API_BASE   = "http://localhost:8000"
REGISTRY   = "http://localhost:5000"
ADMIN_PASS = "password123"

DEV_OUTPUT.mkdir(exist_ok=True)

# ── Shared helpers ─────────────────────────────────────────────────────────────
def load(path, max_chars=8000):
    p = pathlib.Path(path)
    return p.read_text(encoding="utf-8")[:max_chars] if p.exists() else f"(not found: {path})"

from crewai import Agent, Task, Crew, LLM
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type

class BashInput(BaseModel):
    command: str = Field(description="Shell command to run")

class BashTool(BaseTool):
    name: str = "bash"
    description: str = "Run a shell command. Use bash(command='...')"
    args_schema: Type[BaseModel] = BashInput
    def _run(self, command: str) -> str:
        env = os.environ.copy()
        env["PATH"] = "/home/hunter_lin/.bun/bin:/home/hunter_lin/.local/bin:" + env.get("PATH", "")
        env["ANTHROPIC_API_KEY"] = ANTHROPIC_KEY
        r = subprocess.run(
            command, shell=True, capture_output=True, text=True,
            env=env, cwd=str(PROJECT_ROOT), timeout=600
        )
        return (r.stdout + r.stderr)[-10000:]

class FileReadTool(BaseTool):
    name: str = "file_read"
    description: str = "Read a file. Use file_read(command='<path>')"
    args_schema: Type[BaseModel] = BashInput
    def _run(self, command: str) -> str:
        try:
            return pathlib.Path(command.strip()).read_text(encoding="utf-8")[-6000:]
        except Exception as e:
            return f"Error reading file: {e}"

bash      = BashTool()
file_read = FileReadTool()
sonnet    = LLM(model="anthropic/claude-sonnet-4-5-20250929")
haiku     = LLM(model="anthropic/claude-haiku-4-5-20251001")

# ── Agent definitions ──────────────────────────────────────────────────────────
# See the full backstory / detailed prompts in:
# ~/projects/gx-geoshare/crew_ux_review.py (the full working version)
# or references/gx-ux-review-crew-pattern.md for the agent design notes.

# Agents take: role, goal, backstory, llm, verbose, max_iter, allow_delegation, tools
# Key parameters per role:
#   planner  → haiku, max_iter=6, tools=[bash, file_read]
#   tester   → sonnet, max_iter=20, tools=[bash, file_read]
#   reviewer → sonnet, max_iter=6,  tools=[bash, file_read]

# Tasks use output_file= for saved output + context=[prior_task] for chaining.
# All output_file paths must be RELATIVE to project CWD (not absolute).

# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n🔍 GX-GeoShare UX Review Crew")
    print(f"   App: {APP_URL}")
    print(f"   Screenshots → {SCREENSHOTS_DIR}")
    print(f"   Bug report  → {BUG_REPORT_FILE}\n")

    # crew.kickoff() — returns CrewOutput with .raw attribute
    # Save raw to DEV_OUTPUT / "ux-review-final.txt"
