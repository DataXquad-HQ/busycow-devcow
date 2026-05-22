#!/usr/bin/env python3
"""
CrewAI Sprint Dev Script Template
----------------------------------
Use this for implementation sprints (Sprint N of a multi-sprint chain).
Key design decisions:
- Dev agent has tight max_iter (6-8) — only N Claude Code calls needed
- CALL commands go in task.description, NOT backstory
- task.description starts with "DO NOT run ls, cat, or any exploratory command."
- BashTool auto-loads backend .env for DATABASE_URL etc.
- Reviewer uses haiku, max_iter=5, exactly 2 actions
"""
import os, subprocess, pathlib
from crewai import Agent, Task, Crew, LLM
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type

PROJECT_ROOT = pathlib.Path("/home/hunter_lin/projects/<product>")
PRD_DIR      = pathlib.Path("/home/hunter_lin/projects/<product>-prd")
CLAUDE       = "/home/hunter_lin/.hermes/node/bin/claude"
ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
DEV_OUTPUT   = PRD_DIR / "dev-output"
DEV_OUTPUT.mkdir(exist_ok=True)
BUILD_LOG    = DEV_OUTPUT / "build-log-sprintN.txt"
REVIEW_NOTES = DEV_OUTPUT / "review-sprintN.md"
BACKEND      = PROJECT_ROOT / "backend"

class BashInput(BaseModel):
    command: str = Field(description="Shell command to run")

class BashTool(BaseTool):
    name: str = "bash"
    description: str = "Run a shell command"
    args_schema: Type[BaseModel] = BashInput
    def _run(self, command: str) -> str:
        env = os.environ.copy()
        env["PATH"] = "/home/hunter_lin/.bun/bin:/home/hunter_lin/.local/bin:" + env.get("PATH", "")
        env["ANTHROPIC_API_KEY"] = ANTHROPIC_KEY
        # Auto-load backend .env (DATABASE_URL, MINIO_ENDPOINT, etc.)
        _env_file = BACKEND / ".env"
        if _env_file.exists():
            for line in _env_file.read_text().splitlines():
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip()
        r = subprocess.run(command, shell=True, capture_output=True, text=True,
                           env=env, cwd=str(BACKEND), timeout=600)
        return (r.stdout + r.stderr)[-12000:]

class FileReadTool(BaseTool):
    name: str = "file_read"
    description: str = "Read a file"
    args_schema: Type[BaseModel] = BashInput
    def _run(self, command: str) -> str:
        try: return pathlib.Path(command.strip()).read_text(encoding="utf-8")[-6000:]
        except Exception as e: return f"Error: {e}"

bash = BashTool()
file_read = FileReadTool()
sonnet = LLM(model="anthropic/claude-sonnet-4-5-20250929")
haiku  = LLM(model="anthropic/claude-haiku-4-5-20251001")

# ── BUILD COMMANDS ─────────────────────────────────────────────────────────────
# Each CLAUDE_CMD should use --max-turns 30-40 and tee to BUILD_LOG
CLAUDE_CMD1 = (
    f"{CLAUDE} -p "
    "\"<implementation instructions for first Claude Code call>. "
    "Work in <PROJECT_ROOT>/backend/. "
    f"\" --dangerously-skip-permissions --max-turns 40 2>&1 | tee {BUILD_LOG}"
)

SMOKE_CMD = (
    f"source {BACKEND}/.venv/bin/activate && cd {BACKEND} && "
    "alembic upgrade head 2>&1 && "
    "pkill -f 'uvicorn app.main' 2>/dev/null; sleep 2 && "
    f"nohup uvicorn app.main:app --host 0.0.0.0 --port 8001 > /tmp/uvicornN.log 2>&1 & sleep 5 && "
    "curl -sf http://localhost:8001/health && echo ' /health OK'"
)

# ── AGENTS ────────────────────────────────────────────────────────────────────
# CRITICAL: keep max_iter LOW — if there are N claude calls, set max_iter = N+2
dev_agent = Agent(
    role="Sprint N Developer",
    goal="Execute exactly N bash commands to implement Sprint N. No exploration.",
    backstory=(
        "You execute exactly N bash commands in order and return DONE. "
        "DO NOT run ls, cat, or any exploratory command. "
        "CALL 1: <one-line description>. "
        "CALL 2: Migrate + restart + smoke test. "
        "After all calls return: DONE"
    ),
    tools=[bash],
    llm=sonnet,
    max_iter=6,   # adjust: N calls + 2 buffer
    verbose=True,
)

reviewer_agent = Agent(
    role="Sprint N Reviewer",
    goal="Verify Sprint N and write verdict",
    backstory=(
        "You execute exactly 2 actions then return the file content:\n"
        f"1. bash(command='{CLAUDE} -p \"Review Sprint N <product>. "
        f"Check: (1) <check1> (2) <check2> (3) <check3>. "
        f"Write results to {REVIEW_NOTES}. End with VERDICT: APPROVED or VERDICT: BLOCKED -- reason"
        f"\\\" --dangerously-skip-permissions --max-turns 15 2>&1')\n"
        f"2. file_read(command='{REVIEW_NOTES}')\n"
        "Return file content as Final Answer."
    ),
    tools=[bash, file_read],
    llm=haiku,
    max_iter=5,
    verbose=True,
)

# ── TASKS ─────────────────────────────────────────────────────────────────────
dev_task = Task(
    description=(
        # CRITICAL: start with this line to prevent agent exploration
        "Run these N bash commands IN ORDER. DO NOT run ls, cat, or any exploratory command.\n"
        f"CALL 1:\n{CLAUDE_CMD1}\n\n"
        f"CALL 2:\n{SMOKE_CMD}\n\n"
        "Return 'DONE' after all calls."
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
