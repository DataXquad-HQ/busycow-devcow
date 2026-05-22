"""
crew_sprint.py — canonical template for a GX-GeoShare sprint crew.
Copy, rename to crew_sprintNN.py, fill in SPRINT_N, TASKS, and CONTEXT.

Run with: cd ~/projects/gx-geoshare && python3 crew_sprintNN.py

⚠️  Docker commands need sudo on this VM:
    sudo docker compose -f ~/projects/gx-geoshare/docker-compose.yml exec -T gx-api <cmd>
    sudo docker exec gx-postgres psql -U gxadmin -d gx -c "<sql>"
"""
import os, textwrap, subprocess
from crewai import Agent, Crew, Process, Task
from crewai.tools import BaseTool

# ── Load env ─────────────────────────────────────────────────────────────────
with open(os.path.expanduser("~/.hermes/.env")) as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k, v)

REPO = "/home/hunter_lin/projects/gx-geoshare"
API  = f"{REPO}/services/gx-api"
LLM  = "anthropic/claude-sonnet-4-6"

# ── BashTool ─────────────────────────────────────────────────────────────────
class BashTool(BaseTool):
    name: str = "bash"
    description: str = "Run a bash command and return stdout+stderr."
    def _run(self, command: str) -> str:
        r = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=120, cwd=REPO)
        out = r.stdout + r.stderr
        return out[:8000] if len(out) > 8000 else out

bash = BashTool()

# ── Context ───────────────────────────────────────────────────────────────────
CONTEXT = f"""
## Project: GX-GeoShare
## Sprint N — <Title>

### Repo: {REPO}
### API:  {API}
### Docker postgres user: gxadmin (NOT 'gx')
### sudo required for docker commands on this VM

### Sprint History: Sprints 1–N-1 COMPLETE. This is Sprint N.
### Alembic head: <current head revision>

### TASKS:
... fill in ...

### ACCEPTANCE CRITERIA:
... fill in ...
"""

# ── Agents ────────────────────────────────────────────────────────────────────
developer = Agent(
    role="Senior Python Developer",
    goal="Implement sprint tasks exactly as specified.",
    backstory="Expert FastAPI/SQLAlchemy developer. Read files before editing. Never remove existing functionality.",
    llm=LLM, tools=[bash], verbose=True,
)

qa = Agent(
    role="QA Engineer",
    goal="Verify every acceptance criterion with actual shell commands. Report PASS/FAIL with evidence.",
    backstory="Thorough QA — runs commands, reads output, never assumes.",
    llm=LLM, tools=[bash], verbose=True,
)

reviewer = Agent(
    role="Senior Code Reviewer",
    goal="Review code quality, safety, correctness. Give APPROVED or BLOCKED verdict.",
    backstory="Senior engineer. Checks migration safety, no data loss, no debug code.",
    llm=LLM, tools=[bash], verbose=True,
)

# ── Tasks ─────────────────────────────────────────────────────────────────────
dev_task = Task(
    description=textwrap.dedent(f"""
        Implement Sprint N tasks.
        {CONTEXT}
        ... specific instructions ...
    """),
    expected_output="All sprint files implemented and verified.",
    agent=developer,
)

qa_task = Task(
    description=textwrap.dedent(f"""
        QA verification for Sprint N.
        Run these checks and report PASS/FAIL with evidence:
        1. [ ] ...
        2. [ ] ...
    """),
    expected_output="QA report: PASS/FAIL for all acceptance criteria.",
    agent=qa,
    context=[dev_task],
)

review_task = Task(
    description=textwrap.dedent(f"""
        Code review for Sprint N.
        Review checklist:
        1. ...
        Final verdict: APPROVED or BLOCKED.
    """),
    expected_output="APPROVED or BLOCKED with findings.",
    agent=reviewer,
    context=[dev_task, qa_task],
)

# ── Crew ──────────────────────────────────────────────────────────────────────
crew = Crew(
    agents=[developer, qa, reviewer],
    tasks=[dev_task, qa_task, review_task],
    process=Process.sequential,
    verbose=True,
)

print(f"\n{'='*60}\nGX-GeoShare — Sprint N\n{'='*60}\n")
result = crew.kickoff()

# Hermes writes output — never rely on agent file I/O
output_path = f"{REPO}/sprint_N_result.md"
with open(output_path, "w") as f:
    f.write(f"# Sprint N Result\n\n{result}\n")

print(f"\n✅ Result saved to {output_path}")
