#!/usr/bin/env python3
"""
Sprint N crew template — tight 2-agent pattern (dev + reviewer).

KEY RULES (validated 19 May 2026):
  - CALL commands go in task.description, NOT backstory.
    Backstory in dev agent should say "DO NOT explore, just run these commands".
    When CALL blocks are in backstory the LLM treats them as context and
    explores the codebase first (cat/ls/grep), exhausting max_iter on 87+ wasted calls.
  - max_iter=6-8 for dev agent (2-3 Claude Code calls max per sprint)
  - max_iter=5 for reviewer (1 Claude Code call + 1 file_read)
  - Failure mode: high max_iter + backstory CALLs → 87+ exploration calls → ValueError: None or empty
  See: references/crewai-tool-pitfalls.md#2c
"""
import os, subprocess, pathlib
from crewai import Agent, Task, Crew, LLM
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type

PROJECT_ROOT = pathlib.Path("/home/hunter_lin/projects/MY_PROJECT")
PRD_DIR      = pathlib.Path("/home/hunter_lin/projects/MY_PROJECT-prd")
CLAUDE       = "/home/hunter_lin/.hermes/node/bin/claude"
ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
DEV_OUTPUT   = PRD_DIR / "dev-output"
DEV_OUTPUT.mkdir(exist_ok=True)
BUILD_LOG    = DEV_OUTPUT / "build-log-sprintN.txt"
REVIEW_NOTES = DEV_OUTPUT / "review-sprintN.md"
BACKEND      = PROJECT_ROOT / "backend"

# ── Tools ──────────────────────────────────────────────────────────────────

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
        # Load backend .env if present (DATABASE_URL, MINIO_ENDPOINT, etc.)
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

# ── Claude Code commands (define these as plain strings, NOT in backstory) ──

CLAUDE_CMD1 = (
    f"{CLAUDE} -p "
    "\"You are implementing Sprint N. Work in /path/to/backend/. "
    "DO ALL of these in one session: "
    "(1) Task one description... "
    "(2) Task two description... "
    f"\" --dangerously-skip-permissions --max-turns 40 2>&1 | tee {BUILD_LOG}"
)

CLAUDE_CMD2 = (
    f"{CLAUDE} -p "
    "\"Continue Sprint N. "
    "(1) Task three... "
    "(2) Task four... "
    f"\" --dangerously-skip-permissions --max-turns 40 2>&1 | tee -a {BUILD_LOG}"
)

SMOKE_CMD = (
    f"source {BACKEND}/.venv/bin/activate && cd {BACKEND} && "
    "alembic upgrade head 2>&1 && "
    "pkill -f 'uvicorn app.main' 2>/dev/null; sleep 2 && "
    f"nohup uvicorn app.main:app --host 0.0.0.0 --port 8001 > /tmp/uvicornN.log 2>&1 & sleep 5 && "
    "curl -sf http://localhost:8001/health"
)

# ── Agents ─────────────────────────────────────────────────────────────────

dev_agent = Agent(
    role="Sprint N Developer",
    goal="Execute exactly N bash commands to implement Sprint N. No exploration.",
    backstory=(
        # CRITICAL: backstory says WHAT NOT TO DO, not what to do.
        # The CALL commands go in task.description below.
        "You execute exactly 3 bash commands in order and return DONE. "
        "DO NOT run ls, cat, grep, or any exploratory command before running the calls. "
        "DO NOT read files to understand context. "
        "After all calls return: DONE"
    ),
    tools=[bash],
    llm=sonnet,
    max_iter=8,   # 2-3 actual Claude Code calls + overhead; never use 20+ for dev agents
    verbose=True,
)

reviewer_agent = Agent(
    role="Sprint N Reviewer",
    goal="Verify Sprint N and write verdict",
    backstory=(
        "You execute exactly 2 actions then return the file content:\n"
        f"1. bash(command='{CLAUDE} -p \"Review Sprint N. "
        f"Check: (1) ls check... (2) curl check... (3) grep check... "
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

# ── Tasks ───────────────────────────────────────────────────────────────────

dev_task = Task(
    # CRITICAL: the CALL commands go HERE, not in backstory.
    # This is the direct instruction the agent reads first.
    description=(
        "Run these 3 bash commands IN ORDER. DO NOT explore or read files first.\n"
        f"CALL 1:\n{CLAUDE_CMD1}\n\n"
        f"CALL 2:\n{CLAUDE_CMD2}\n\n"
        f"CALL 3:\n{SMOKE_CMD}\n\n"
        "After all 3 complete, return 'DONE'."
    ),
    expected_output="DONE",
    agent=dev_agent,
)

review_task = Task(
    description=f"Verify Sprint N and write verdict to {REVIEW_NOTES}. Return file content.",
    expected_output=f"Content of {REVIEW_NOTES} with VERDICT: APPROVED or VERDICT: BLOCKED",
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
