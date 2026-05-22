#!/usr/bin/env python3
"""
GX-GeoShare Sprint N Crew — Crash-Safe Template
================================================
Copy to dev-output/crew_sprintN.py, fill in SPRINT_NUM and SPRINT_SCOPE.

Crash-safe design proven across Sprints 1-5 (2026-05-16):
- Dev agent:      max_iter=15, 2-3 Claude Code bash calls (backend / frontend / tests)
- QA agent:       max_iter=6,  2 calls: qa_sprintN.sh + check_integrity.sh
- Reviewer agent: max_iter=5,  1 Claude Code call with WRITE-FIRST prompt
- Model:          claude-sonnet-4-5-20250929 (prefill-safe — sonnet-4-6 raises 400 on max_iter fallback)

Guardrails baked in (mandatory, every sprint):
- Dev: runs bash scripts/check_integrity.sh after implementation
- QA:  runs scripts/qa_sprintN.sh (with Section 2 Pyrefly+Biome) + check_integrity.sh
- Reviewer: reads integrity log; regression = BLOCKER

SPRINT_SCOPE: use string concatenation, NOT triple-quoted strings.
  Triple-quoted SPRINT_SCOPE breaks when content contains em-dashes (--),
  Unicode arrows (->), Python docstrings, or TypeScript JSX ({datum}).
  Pattern: SPRINT_SCOPE = ("line1\\n" "line2\\n" ...)

If any agent crashes: read log, fix crew.py, re-run. Hermes NEVER substitutes.
"""
import pathlib, os, subprocess

PROJECT_ROOT  = pathlib.Path("/home/hunter_lin/projects/gx-geoshare")
CLAUDE        = "/home/hunter_lin/.hermes/node/bin/claude"
PYREFLY       = "/home/hunter_lin/.hermes/hermes-agent/venv/bin/pyrefly"
BIOME         = str(PROJECT_ROOT / "node_modules/.bin/biome")
ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
DEV_OUTPUT    = PROJECT_ROOT / "dev-output"
DOCS          = PROJECT_ROOT / "docs"
DEV_OUTPUT.mkdir(exist_ok=True)

# ── FILL THESE IN ─────────────────────────────────────────────────────────────
SPRINT_NUM    = "N"
BUILD_LOG     = DEV_OUTPUT / f"build-log-sprint{SPRINT_NUM}.txt"
TEST_RESULTS  = DEV_OUTPUT / f"test-results-sprint{SPRINT_NUM}.txt"
REVIEW_NOTES  = DEV_OUTPUT / f"review-notes-sprint{SPRINT_NUM}.md"
INTEGRITY_LOG = DEV_OUTPUT / f"integrity-sprint{SPRINT_NUM}.txt"
QA_SCRIPT     = PROJECT_ROOT / f"scripts/qa_sprint{SPRINT_NUM}.sh"

# IMPORTANT: Use string concatenation to avoid SyntaxError.
# Triple-quoted f-strings with em-dash (--), arrows (->), docstrings, or JSX
# braces ({x}) cause SyntaxError at parse time.
SPRINT_SCOPE = (
    "SPRINT N -- <Name>\n"
    "Goal: <one sentence>\n"
    "\n"
    "Deliverables:\n"
    "1. <file path> -- <description>\n"
    "2. ...\n"
    "\n"
    "Formats addressed: <list>\n"
    "Risks to de-risk: <from RISK_REGISTER.md>\n"
    "Gate: <measurable binary criteria>\n"
    "\n"
    "CRITICAL: all get_db() functions must return AsyncGenerator[AsyncSession, None]\n"
    "CRITICAL: any Docker-only imports (osgeo, pdal, py3dtiles) need # pyrefly: ignore[missing-import]\n"
)

# ── Context loading ───────────────────────────────────────────────────────────
def load(path, max_chars=10000):
    p = pathlib.Path(path)
    return p.read_text(encoding="utf-8")[:max_chars] if p.exists() else f"(not found: {path})"

mvp_plan     = load(DOCS / "MVP_PLAN.md", 8000)
risk_reg     = load(DOCS / "RISK_REGISTER.md", 4000)
graph_report = load(PROJECT_ROOT / "graphify-out/GRAPH_REPORT.md", 6000)

# ── Tools ─────────────────────────────────────────────────────────────────────
from crewai import Agent, Task, Crew, LLM
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type

class BashInput(BaseModel):
    command: str = Field(description="Shell command. REQUIRED KEY: command")

class BashTool(BaseTool):
    name: str = "bash"
    description: str = "Run shell command. REQUIRED: bash(command='...')"
    args_schema: Type[BaseModel] = BashInput
    def _run(self, command: str) -> str:
        env = os.environ.copy()
        env["PATH"] = "/home/hunter_lin/.bun/bin:/home/hunter_lin/.local/bin:" + env.get("PATH", "")
        env["ANTHROPIC_API_KEY"] = ANTHROPIC_KEY
        r = subprocess.run(command, shell=True, capture_output=True, text=True,
                           env=env, cwd=str(PROJECT_ROOT), timeout=300)
        return (r.stdout + r.stderr)[-8000:]

class FileReadTool(BaseTool):
    name: str = "file_read"
    description: str = "Read a file. REQUIRED: file_read(command='<path>')"
    args_schema: Type[BaseModel] = BashInput
    def _run(self, command: str) -> str:
        try: return pathlib.Path(command.strip()).read_text(encoding="utf-8")[-6000:]
        except Exception as e: return f"Error: {e}"

bash      = BashTool()
file_read = FileReadTool()

# IMPORTANT: Use sonnet-4-5-20250929 not sonnet-4-6
# sonnet-4-6 causes 400 "does not support assistant message prefill" when max_iter is hit
sonnet = LLM(model="anthropic/claude-sonnet-4-5-20250929")
haiku  = LLM(model="anthropic/claude-haiku-4-5-20251001")

# ── Agents ─────────────────────────────────────────────────────────────────────
pm = Agent(
    role=f"Sprint {SPRINT_NUM} PM",
    goal="Write sprint task spec with acceptance criteria.",
    backstory=(
        f"PM for GX-GeoShare.\n"
        f"Graph report:\n{graph_report[:1500]}\n\n"
        f"Sprint scope:\n{SPRINT_SCOPE[:2000]}"
    ),
    llm=haiku, verbose=True, max_iter=5, allow_delegation=False,
    tools=[file_read],
)

dev = Agent(
    role=f"Sprint {SPRINT_NUM} Developer",
    goal=(
        "Implement all sprint deliverables via Claude Code CLI bash calls. "
        "Run check_integrity.sh after implementation and fix any new errors."
    ),
    backstory=(
        "Implement code EXCLUSIVELY via Claude Code CLI bash calls.\n"
        "Make 2-3 calls splitting work into logical groups (backend / frontend / tests):\n"
        f"  bash(command='{CLAUDE} -p \"<task>\" "
        f"--allowedTools \"Bash,Read,Write,Edit,MultiEdit\" --max-turns 80 "
        f"2>&1 | tee -a {BUILD_LOG}')\n\n"
        "After ALL calls, run the mandatory integrity check:\n"
        f"  bash(command='bash scripts/check_integrity.sh 2>&1 | tee {INTEGRITY_LOG}')\n"
        "Fix any NEW errors (do not exceed current Pyrefly/Biome baselines).\n\n"
        "CRITICAL in ALL Claude Code prompts:\\n"
        "  - All get_db() functions must return AsyncGenerator[AsyncSession, None]\\n"
        "  - Docker-only imports (osgeo, pdal, py3dtiles) need # pyrefly: ignore[missing-import]\\n"
        "  - Run bash scripts/check_integrity.sh after writing files\\n"
        "  - NEVER use db.refresh(user) followed by user.organisation_memberships access.\\n"
        "    Replace with: result = await db.execute(select(User).options(selectinload(User.organisation_memberships)).where(User.id == user.id)); user = result.scalar_one()\\n"
        "  - Remove @limiter.limit() from any NEW async endpoints that touch the DB (slowapi MissingGreenlet)\\n\\n"
        f"Project root: {PROJECT_ROOT}\\n"
        f"Full scope:\n{SPRINT_SCOPE}\n\n"
        f"Graph report:\n{graph_report[:2000]}\n\n"
        f"Risk register:\n{risk_reg[:2000]}"
    ),
    llm=sonnet, verbose=True, max_iter=15, allow_delegation=False,
    tools=[bash, file_read],
)

qa = Agent(
    role=f"Sprint {SPRINT_NUM} QA",
    goal=(
        f"Run QA script + integrity check. Write to {TEST_RESULTS}. "
        "GATE FAILS if integrity shows regression above baselines."
    ),
    backstory=(
        "Exactly 4 actions:\n"
        f"1. bash(command='bash {QA_SCRIPT} 2>&1 | tee {TEST_RESULTS}')\n"
        f"2. bash(command='bash scripts/check_integrity.sh 2>&1 | tee {INTEGRITY_LOG}')\n"
        f"3. file_read(command='{TEST_RESULTS}')\n"
        f"4. file_read(command='{INTEGRITY_LOG}')\n"
        "Return summary as Final Answer. QA GATE PASS = sprint script exits 0 "
        "AND integrity check exits 0 (no regression)."
    ),
    llm=haiku, verbose=True, max_iter=6, allow_delegation=False,
    tools=[bash, file_read],
)

reviewer = Agent(
    role=f"Sprint {SPRINT_NUM} Reviewer",
    goal=f"Review sprint code via ONE Claude Code call. Write to {REVIEW_NOTES}. Return verdict.",
    backstory=(
        "Exactly 2 actions:\n"
        "1. ONE bash call to Claude Code with WRITE-FIRST prompt:\n"
        f"   bash(command='{CLAUDE} -p \"\n"
        "   WRITE FIRST: create the review file with a skeleton as your first action.\n"
        f"   Sprint {SPRINT_NUM} GX-GeoShare review.\n"
        f"   FIRST read {INTEGRITY_LOG} -- regression (Pyrefly or Biome above baseline) = BLOCKER.\n"
        "   Verify: (1) no hardcoded secrets, (2) format validators reject unsupported with HTTP 422,\n"
        "   (3) all new get_db() returns AsyncGenerator[AsyncSession, None],\n"
        "   (4) all new routers registered in main.py include_router,\n"
        "   (5) no silent failures, all errors explicit.\n"
        "   Read docs/RISK_REGISTER.md first. Mark BLOCKER/WARN/NOTE.\n"
        f"   Write review to {REVIEW_NOTES}.\n"
        "   End with exactly: VERDICT: APPROVED or VERDICT: BLOCKED -- [list blockers]\"\n"
        "   --allowedTools Read,Write,Bash --max-turns 25 2>&1')\n\n"
        f"2. file_read(command='{REVIEW_NOTES}')\n\n"
        "Return file content as Final Answer."
    ),
    llm=sonnet, verbose=True, max_iter=5, allow_delegation=False,
    tools=[bash, file_read],
)

# ── Tasks ──────────────────────────────────────────────────────────────────────
spec_task = Task(
    description=f"Write sprint {SPRINT_NUM} spec with acceptance criteria.\n{SPRINT_SCOPE[:1000]}",
    agent=pm,
    expected_output="Sprint spec with acceptance criteria",
)
dev_task = Task(
    description=(
        f"Implement all sprint {SPRINT_NUM} deliverables via Claude Code bash calls.\n"
        "Run check_integrity.sh after and fix any new errors above baseline.\n"
        f"Scope:\n{SPRINT_SCOPE}"
    ),
    agent=dev,
    expected_output="All files created + integrity PASS",
)
qa_task = Task(
    description=(
        f"Run {QA_SCRIPT} then check_integrity.sh.\n"
        f"Write results to {TEST_RESULTS} and {INTEGRITY_LOG}.\n"
        "Report PASS/FAIL for both."
    ),
    agent=qa,
    expected_output="QA PASS/FAIL + Pyrefly N errors + Biome N errors",
)
review_task = Task(
    description=(
        f"ONE Claude Code call. WRITE-FIRST: create {REVIEW_NOTES} skeleton immediately.\n"
        "Read integrity log. Check all criteria. Return verdict as Final Answer."
    ),
    agent=reviewer,
    expected_output="VERDICT: APPROVED or BLOCKED",
)

crew = Crew(
    agents=[pm, dev, qa, reviewer],
    tasks=[spec_task, dev_task, qa_task, review_task],
    verbose=True,
)

if __name__ == "__main__":
    print(f"\n🚀 GX-GeoShare Sprint {SPRINT_NUM} Crew...")
    print(f"   Pyrefly: {PYREFLY}")
    print(f"   Biome:   {BIOME}")
    print(f"   Integrity check: scripts/check_integrity.sh\n")
    result = crew.kickoff()
    raw = getattr(result, "raw", None) or str(result)
    result_path = DEV_OUTPUT / f"sprint{SPRINT_NUM}-result.txt"
    result_path.write_text(raw, encoding="utf-8")
    print(f"\n✅ Sprint {SPRINT_NUM} complete --> {result_path}")
    print(raw[:500])
