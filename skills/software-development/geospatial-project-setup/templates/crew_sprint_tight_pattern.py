#!/usr/bin/env python3
"""
CrewAI Sprint Script — Tight Pattern (prevents exploration trap)
Replace SPRINT_N, NAME, CALL1/2/3, CHECK commands, REVIEW_NOTES path.
"""
import os, subprocess, pathlib
from crewai import Agent, Task, Crew, LLM
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type

PROJECT_ROOT = pathlib.Path("/home/hunter_lin/projects/YOUR_PROJECT")
PRD_DIR      = pathlib.Path("/home/hunter_lin/projects/YOUR_PROJECT-prd")
CLAUDE       = "/home/hunter_lin/.hermes/node/bin/claude"
BUN          = "/home/hunter_lin/.bun/bin/bun"
ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
DEV_OUTPUT   = PRD_DIR / "dev-output"
DEV_OUTPUT.mkdir(exist_ok=True)
BACKEND      = PROJECT_ROOT / "backend"
BUILD_LOG    = DEV_OUTPUT / "build-log-sprintN.txt"
REVIEW_NOTES = DEV_OUTPUT / "review-sprintN.md"

# ── Tools ────────────────────────────────────────────────────────────────────
class BashInput(BaseModel):
    command: str = Field(description="Shell command to run")

class BashTool(BaseTool):
    name: str = "bash"
    description: str = "Run a shell command"
    args_schema: Type[BaseModel] = BashInput
    def _run(self, command: str) -> str:
        env = os.environ.copy()
        env["PATH"] = f"/home/hunter_lin/.bun/bin:/home/hunter_lin/.local/bin:{env.get('PATH','')}"
        env["ANTHROPIC_API_KEY"] = ANTHROPIC_KEY
        _env = BACKEND / ".env"
        if _env.exists():
            for line in _env.read_text().splitlines():
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1); env[k.strip()] = v.strip()
        r = subprocess.run(command, shell=True, capture_output=True, text=True,
                           env=env, cwd=str(PROJECT_ROOT), timeout=900)
        return (r.stdout + r.stderr)[-14000:]

class FileReadTool(BaseTool):
    name: str = "file_read"
    description: str = "Read a file"
    args_schema: Type[BaseModel] = BashInput
    def _run(self, command: str) -> str:
        try: return pathlib.Path(command.strip()).read_text(encoding="utf-8")[-8000:]
        except Exception as e: return f"Error: {e}"

bash = BashTool(); file_read = FileReadTool()
sonnet = LLM(model="anthropic/claude-sonnet-4-5-20250929")
haiku  = LLM(model="anthropic/claude-haiku-4-5-20251001")

# ── Commands (write full Claude Code commands here, no variables needed at runtime) ──
CALL1 = (
    f"{CLAUDE} -p "
    '"YOUR FULL PROMPT HERE. Work in /path/to/project/. '
    "Implement ALL of: (1) ... (2) ... (3) ..."
    f'" --dangerously-skip-permissions --max-turns 40 2>&1 | tee {BUILD_LOG}'
)

CALL2 = (
    f"{CLAUDE} -p "
    '"YOUR SECOND PROMPT HERE." '
    f"--dangerously-skip-permissions --max-turns 40 2>&1 | tee -a {BUILD_LOG}"
)

SMOKE_CMD = (
    "EXPORT DATABASE_URL=... && "
    "curl -sf http://localhost:PORT/health && echo OK && "
    "curl -sf http://localhost:PORT/api/v1/your-endpoint"
)

# ── Agents ────────────────────────────────────────────────────────────────────
# KEY: dev_agent backstory is minimal — all work goes in dev_task.description
dev_agent = Agent(
    role="Sprint N Developer",
    goal="Execute exactly 3 bash commands to implement Sprint N. No exploration.",
    backstory=(
        "You execute exactly 3 bash commands in order and return DONE. "
        "DO NOT run ls, cat, or any exploratory command. "
        "CALL 1: [brief label]. CALL 2: [brief label]. CALL 3: [brief label]. "
        "After 3 calls return: DONE"
    ),
    tools=[bash],
    llm=sonnet,
    max_iter=8,   # 3 calls + some retries = never needs more than 8
    verbose=True,
)

reviewer_agent = Agent(
    role="Sprint N Reviewer",
    goal="Verify Sprint N deliverables and write verdict",
    backstory=(
        "You execute exactly 2 actions:\n"
        f"1. bash(command='{CLAUDE} -p \"Review Sprint N. "
        "Run checks: (1) curl ... (2) ls ... (3) grep ... "
        f"Write results to {REVIEW_NOTES}. "
        "End with VERDICT: APPROVED or VERDICT: BLOCKED -- reason"
        f"\" --dangerously-skip-permissions --max-turns 15 2>&1')\n"
        f"2. file_read(command='{REVIEW_NOTES}')\n"
        "Return file content as Final Answer."
    ),
    tools=[bash, file_read],
    llm=haiku,    # haiku is sufficient for review
    max_iter=5,   # only 2 actions needed
    verbose=True,
)

# ── Tasks ─────────────────────────────────────────────────────────────────────
# KEY: ALL call commands go in task description, not backstory
dev_task = Task(
    description=(
        "Run these 3 bash commands IN ORDER. DO NOT explore first.\n"
        f"CALL 1:\n{CALL1}\n\n"
        f"CALL 2:\n{CALL2}\n\n"
        f"CALL 3:\n{SMOKE_CMD}\n\n"
        "Return 'DONE' after all 3."
    ),
    expected_output="DONE",
    agent=dev_agent,
)

review_task = Task(
    description=f"Verify Sprint N and write verdict to {REVIEW_NOTES}. Return file content.",
    expected_output=f"Content of {REVIEW_NOTES} with VERDICT",
    agent=reviewer_agent,
    context=[dev_task],
)

crew = Crew(agents=[dev_agent, reviewer_agent], tasks=[dev_task, review_task], verbose=True)

if __name__ == "__main__":
    print("Sprint N running...")
    result = crew.kickoff()
    raw = getattr(result, "raw", None) or str(result)
    (DEV_OUTPUT / "sprintN-result.txt").write_text(raw)
    txt = REVIEW_NOTES.read_text() if REVIEW_NOTES.exists() else raw
    verdict = "APPROVED" if "VERDICT: APPROVED" in txt else "BLOCKED" if "VERDICT: BLOCKED" in txt else "UNKNOWN"
    print(f"Sprint N — {verdict}")
