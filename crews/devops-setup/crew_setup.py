#!/usr/bin/env python3
"""
DevOps Setup Crew Template
4-agent pattern: Architect → Prompt Engineer → Executor → Validator

This crew orchestrates full Docker stack deployments via Claude Code.

USAGE:
  1. Set PROJECT_DIR below
  2. Ensure PROJECT_DIR has: docker-compose.yml, Dockerfile, .env.example, README.md
  3. Run: python3 crew_setup.py

Pattern:
  Architect     → reads project files, produces step-by-step deployment plan
  Prompt Eng    → reads arch plan, writes complete Claude Code prompt
  Executor      → fires Claude Code subprocess with the prompt
  Validator     → runs health checks, produces ✅/❌ report
"""

import os
import subprocess
import pathlib

from crewai import Agent, Task, Crew, LLM
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type

# ── Configure ──────────────────────────────────────────────────────────────
PROJECT_DIR       = pathlib.Path.home() / "projects" / "YOUR_PROJECT"
OUTPUT_DIR        = PROJECT_DIR / "dev-output"
SETUP_PROMPT_FILE = OUTPUT_DIR / "setup_prompt.md"

CLAUDE = str(pathlib.Path.home() / ".hermes" / "node" / "bin" / "claude")
if not pathlib.Path(CLAUDE).exists():
    import shutil
    CLAUDE = shutil.which("claude") or "claude"

ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ── Tools ─────────────────────────────────────────────────────────────────

class QueryInput(BaseModel):
    query: str = Field(default="", description="File path or action")

class ReadProjectFiles(BaseTool):
    name: str = "read_project_files"
    description: str = "Read all key project files in one call (docker-compose, Dockerfile, .env.example, README)"
    args_schema: Type[BaseModel] = QueryInput

    def _run(self, query: str = "") -> str:
        files = [
            PROJECT_DIR / "docker-compose.yml",
            PROJECT_DIR / "Dockerfile",
            PROJECT_DIR / ".env.example",
            PROJECT_DIR / "README.md",
            PROJECT_DIR / "Caddyfile",
        ]
        parts = []
        for f in files:
            if f.exists():
                content = f.read_text(encoding="utf-8")[:3000]
                parts.append(f"=== {f.name} ===\n{content}")
        return "\n\n".join(parts) if parts else "No project files found at " + str(PROJECT_DIR)


class ReadFile(BaseTool):
    name: str = "read_file"
    description: str = "Read a specific file by path"
    args_schema: Type[BaseModel] = QueryInput

    def _run(self, query: str) -> str:
        try:
            p = pathlib.Path(query.strip())
            if not p.is_absolute():
                p = OUTPUT_DIR / p
            return p.read_text(encoding="utf-8")[-6000:]
        except Exception as e:
            return f"Error: {e}"


class ExecuteSetupPrompt(BaseTool):
    name: str = "execute_setup_prompt"
    description: str = "Read the setup prompt file and execute it via Claude Code"
    args_schema: Type[BaseModel] = QueryInput

    def _run(self, action: str = "run") -> str:
        try:
            prompt = SETUP_PROMPT_FILE.read_text(encoding="utf-8")
        except FileNotFoundError:
            return f"ERROR: {SETUP_PROMPT_FILE} not found. Prompt Engineer must create it first."

        result = subprocess.run(
            [CLAUDE, "-p", prompt, "--dangerously-skip-permissions",
             "--max-turns", "50", "--output-format", "text"],
            cwd=str(PROJECT_DIR),
            capture_output=True, text=True, timeout=600,
            env={**os.environ, "ANTHROPIC_API_KEY": ANTHROPIC_KEY},
        )
        status = "SUCCESS" if result.returncode == 0 else f"EXIT {result.returncode}"
        return f"[{status}]\n{result.stdout[-4000:]}\n{result.stderr[-500:]}"


class RunShellCheck(BaseTool):
    name: str = "run_shell_check"
    description: str = "Run a shell command for validation (health checks, curl, docker ps)"
    args_schema: Type[BaseModel] = QueryInput

    def _run(self, query: str) -> str:
        result = subprocess.run(
            query, shell=True, capture_output=True, text=True,
            timeout=60, env=os.environ.copy()
        )
        return f"exit={result.returncode}\n{result.stdout[:2000]}\n{result.stderr[:500]}"


read_project_files    = ReadProjectFiles()
read_file             = ReadFile()
execute_setup_prompt  = ExecuteSetupPrompt()
run_shell_check       = RunShellCheck()

# ── LLMs ──────────────────────────────────────────────────────────────────
sonnet = LLM(model="anthropic/claude-sonnet-4-5-20250929", api_key=ANTHROPIC_KEY)
haiku  = LLM(model="anthropic/claude-haiku-4-5-20251001",  api_key=ANTHROPIC_KEY)

# ── Agents ────────────────────────────────────────────────────────────────

architect = Agent(
    role="Deployment Architect",
    goal=f"Read all project files and produce a numbered step-by-step deployment plan for {PROJECT_DIR.name}",
    backstory="Expert Docker/DevOps architect. You read project files and produce clear deployment plans.",
    tools=[read_project_files, read_file],
    llm=sonnet,
    max_iter=5,
    verbose=True,
)

prompt_engineer = Agent(
    role="Prompt Engineer",
    goal="Read the architect's plan and write a complete, self-contained Claude Code prompt",
    backstory=(
        "Expert at writing Claude Code prompts. "
        "You translate deployment plans into precise instructions that Claude Code can execute "
        "without any ambiguity. The prompt must be fully self-contained — no assumptions."
    ),
    tools=[read_file],
    llm=sonnet,
    max_iter=4,
    verbose=True,
)

executor = Agent(
    role="Setup Executor",
    goal="Execute the setup prompt via Claude Code and report the result",
    backstory="You call execute_setup_prompt() exactly once and return the result.",
    tools=[execute_setup_prompt],
    llm=haiku,
    max_iter=3,
    verbose=True,
)

validator = Agent(
    role="Setup Validator",
    goal="Run health checks on all deployed services and produce a ✅/❌ report",
    backstory=(
        "Expert at validating Docker deployments. "
        "You run shell health checks and verify each service is running correctly."
    ),
    tools=[run_shell_check, read_file],
    llm=haiku,
    max_iter=5,
    verbose=True,
)

# ── Tasks ─────────────────────────────────────────────────────────────────

task_architect = Task(
    description=(
        f"Read all project files for {PROJECT_DIR} using read_project_files(). "
        "Then produce a numbered step-by-step deployment plan. "
        "Include: required env vars, Docker build commands, compose up command, "
        "expected ports, and health check commands."
    ),
    expected_output="Numbered deployment plan with exact commands",
    agent=architect,
    output_file=str(OUTPUT_DIR / "arch_plan.md"),
)

task_prompt_eng = Task(
    description=(
        f"Read {OUTPUT_DIR}/arch_plan.md using read_file(). "
        f"Write a complete Claude Code prompt to {SETUP_PROMPT_FILE}. "
        "The prompt must include: "
        f"- Project path: {PROJECT_DIR} "
        "- Use `sudo docker` for all docker commands (required on this GCP VM) "
        "- Generate secrets with python3 -m secrets module "
        "- Run docker compose up --build -d "
        "- Health check loop with curl "
        "- Print service URLs and credentials at the end"
    ),
    expected_output=f"A complete Claude Code prompt written to {SETUP_PROMPT_FILE}",
    agent=prompt_engineer,
    context=[task_architect],
    output_file=str(SETUP_PROMPT_FILE),
)

task_executor = Task(
    description=(
        "Call execute_setup_prompt() with action='run'. "
        "Return the full output including any errors."
    ),
    expected_output="Full output of the Claude Code execution",
    agent=executor,
    context=[task_prompt_eng],
)

task_validator = Task(
    description=(
        "Validate the deployment by running health checks. "
        "Run: run_shell_check('sudo docker compose ps') "
        "Then check each service with curl or docker logs. "
        "Write a ✅/❌ report."
    ),
    expected_output="Service health report with ✅/❌ per service",
    agent=validator,
    context=[task_executor],
    output_file=str(OUTPUT_DIR / "validation_report.md"),
)

# ── Crew ──────────────────────────────────────────────────────────────────

crew = Crew(
    agents=[architect, prompt_engineer, executor, validator],
    tasks=[task_architect, task_prompt_eng, task_executor, task_validator],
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

    print(f"🏗️  Starting DevOps Setup crew for {PROJECT_DIR.name}...")
    result = crew.kickoff()
    print(f"\n✅ Setup crew complete.")
    print(f"   Validation report: {OUTPUT_DIR}/validation_report.md")
