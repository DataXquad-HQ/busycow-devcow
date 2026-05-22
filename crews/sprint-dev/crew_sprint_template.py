#!/usr/bin/env python3
"""
Sprint Dev Crew Template
2-agent pattern: Developer + Reviewer

USAGE:
  1. Copy this file into your project root
  2. Set the PROJECT_ROOT, PRD_DIR, and sprint-specific constants below
  3. Write your CLAUDE_CMD commands (what Claude Code should build)
  4. Run: python3 crew_sprint_template.py

KEY RULES (validated 2026-05-19):
  - CALL commands go in task.description, NOT backstory.
    Backstory should say "DO NOT explore, just run these commands".
    When CALL blocks are in backstory the LLM explores first (87+ wasted calls).
  - max_iter=6-8 for dev agent (2-3 Claude Code calls max per sprint)
  - max_iter=5 for reviewer (1 Claude Code call + 1 file_read)
"""

import os
import subprocess
import pathlib

from crewai import Agent, Task, Crew, LLM
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type

# ── Configure these for your project ────────────────────────────────────────
PROJECT_ROOT  = pathlib.Path.home() / "projects" / "YOUR_PROJECT"
DEV_OUTPUT    = PROJECT_ROOT / "dev-output"
SPRINT_NUM    = "N"           # e.g. "22"

# Claude Code binary (adjust if needed)
CLAUDE = str(pathlib.Path.home() / ".hermes" / "node" / "bin" / "claude")
if not pathlib.Path(CLAUDE).exists():
    import shutil
    CLAUDE = shutil.which("claude") or "claude"

ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
DEV_OUTPUT.mkdir(parents=True, exist_ok=True)
BUILD_LOG    = DEV_OUTPUT / f"build-log-sprint{SPRINT_NUM}.txt"
REVIEW_NOTES = DEV_OUTPUT / f"review-sprint{SPRINT_NUM}.md"

# ── Tools ────────────────────────────────────────────────────────────────────

class BashInput(BaseModel):
    command: str = Field(description="Shell command to run")

class BashTool(BaseTool):
    name: str = "bash"
    description: str = "Run a shell command"
    args_schema: Type[BaseModel] = BashInput

    def _run(self, command: str) -> str:
        env = os.environ.copy()
        env["PATH"] = (
            str(pathlib.Path.home() / ".bun" / "bin") + ":" +
            str(pathlib.Path.home() / ".local" / "bin") + ":" +
            env.get("PATH", "")
        )
        env["ANTHROPIC_API_KEY"] = ANTHROPIC_KEY
        r = subprocess.run(
            command, shell=True, capture_output=True, text=True,
            env=env, cwd=str(PROJECT_ROOT), timeout=600
        )
        return (r.stdout + r.stderr)[-12000:]


class FileReadTool(BaseTool):
    name: str = "file_read"
    description: str = "Read a file by path"
    args_schema: Type[BaseModel] = BashInput

    def _run(self, command: str) -> str:
        try:
            return pathlib.Path(command.strip()).read_text(encoding="utf-8")[-6000:]
        except Exception as e:
            return f"Error reading file: {e}"


bash      = BashTool()
file_read = FileReadTool()

# ── LLMs ─────────────────────────────────────────────────────────────────────
# Run pre-flight: python3 -c "import anthropic,os; [print(m.id) for m in anthropic.Anthropic(api_key=os.environ['ANTHROPIC_API_KEY']).models.list().data]"
sonnet = LLM(model="anthropic/claude-sonnet-4-5-20250929", api_key=ANTHROPIC_KEY)
haiku  = LLM(model="anthropic/claude-haiku-4-5-20251001",  api_key=ANTHROPIC_KEY)

# ── Define your Claude Code commands ─────────────────────────────────────────
# These go in task.description — not backstory.
# Each command is a full Claude Code invocation for one logical chunk of work.

CLAUDE_CMD1 = (
    f"{CLAUDE} -p "
    f"\"You are implementing Sprint {SPRINT_NUM} for project at {PROJECT_ROOT}. "
    "DO ALL of these in ONE session, in order: "
    "(1) Describe task 1 here. "
    "(2) Describe task 2 here. "
    "(3) Describe task 3 here. "
    "Commit everything with: git add -A && git commit -m 'feat: sprint {SPRINT_NUM}' "
    f"\" --dangerously-skip-permissions --max-turns 40 "
    f"2>&1 | tee {BUILD_LOG}"
)

SMOKE_CMD = (
    # Add your health check command here, e.g.:
    # "curl -sf http://localhost:8000/health && echo OK"
    "echo 'add your smoke test here'"
)

# ── Agents ────────────────────────────────────────────────────────────────────

dev_agent = Agent(
    role=f"Sprint {SPRINT_NUM} Developer",
    goal=f"Execute exactly the bash commands listed in the task to implement Sprint {SPRINT_NUM}. No exploration.",
    backstory=(
        # CRITICAL: backstory describes what NOT to do.
        # The actual CALL commands live in task.description below.
        "You execute bash commands in exact order and return DONE. "
        "DO NOT run ls, cat, grep, or any exploratory command. "
        "DO NOT read files to understand context. "
        "Just run each CALL block in order, then output: DONE"
    ),
    tools=[bash],
    llm=sonnet,
    max_iter=8,   # 2-3 Claude Code calls + overhead. NEVER use 20+ for dev agents.
    verbose=True,
)

reviewer_agent = Agent(
    role=f"Sprint {SPRINT_NUM} Reviewer",
    goal=f"Verify Sprint {SPRINT_NUM} succeeded and write a verdict file.",
    backstory=(
        "You run exactly 2 actions then write your verdict:\n"
        f"1. bash(command='{SMOKE_CMD}')\n"
        f"2. file_read(command='{BUILD_LOG}')\n"
        "Then write to REVIEW_NOTES: PASS or FAIL with 3 bullet points explaining what you checked."
    ),
    tools=[bash, file_read],
    llm=haiku,
    max_iter=5,
    verbose=True,
)

# ── Tasks ─────────────────────────────────────────────────────────────────────

task_dev = Task(
    description=(
        f"Implement Sprint {SPRINT_NUM}. Run these CALL blocks in order:\n\n"
        f"CALL 1:\n```\n{CLAUDE_CMD1}\n```\n\n"
        "After CALL 1 completes, output: DONE"
    ),
    expected_output=f"The word DONE and the path to {BUILD_LOG}",
    agent=dev_agent,
    output_file=str(DEV_OUTPUT / f"dev-sprint{SPRINT_NUM}.md"),
)

task_review = Task(
    description=(
        f"Review Sprint {SPRINT_NUM}. "
        f"Run smoke test: `{SMOKE_CMD}` "
        f"Read build log: `{BUILD_LOG}` "
        f"Write verdict to: `{REVIEW_NOTES}`"
    ),
    expected_output=f"PASS or FAIL verdict in {REVIEW_NOTES}",
    agent=reviewer_agent,
    context=[task_dev],
    output_file=str(REVIEW_NOTES),
)

# ── Crew ──────────────────────────────────────────────────────────────────────

crew = Crew(
    agents=[dev_agent, reviewer_agent],
    tasks=[task_dev, task_review],
    verbose=True,
)

if __name__ == "__main__":
    # Source .env before running
    env_path = pathlib.Path.home() / ".hermes" / ".env"
    if env_path.exists():
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())

    print(f"🚀 Starting Sprint {SPRINT_NUM} crew...")
    result = crew.kickoff()
    print(f"\n✅ Sprint {SPRINT_NUM} complete.")
    print(f"   Build log: {BUILD_LOG}")
    print(f"   Review:    {REVIEW_NOTES}")
